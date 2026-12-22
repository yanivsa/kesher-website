import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch, Mock
import tempfile, json, os
from pathlib import Path
from scripts import kesher_publish_recovery as r
from scripts import kesher_cloud_publisher as p

NOW = datetime(2026, 11, 25, 20, tzinfo=timezone.utc)
SLOT = '2026-11-25'
SHA = 'a'*64
SLUG = 'existing-article'

def run(id=10, **kw):
    return dict(id=id, path=r.WORKFLOW_PATH, head_branch='main', status='completed',
                event='issues', display_title='Kesher Publish from Issue #42: [Publish] Topic',
                conclusion='failure', updated_at='2026-11-25T19:00:00Z', **kw)

def receipt(**kw):
    return dict(dict(action='run_now', slot=SLOT, request_issue='42', request_root='10',
                     recovery_attempt=0, slug=SLUG, source_sha256=SHA, dry_run=False,
                     stage_only=False, status='error', contract_complete=False), **kw)

def complete(**kw):
    return receipt(**dict(dict(status='success', contract_complete=True,
                     article_url='https://kesher.saharoni.com/blog/'+SLUG,
                     long_video_url='https://www.youtube.com/watch?v=abcdefghijk',
                     short_video_url='https://www.youtube.com/shorts/lmnopqrstuv'), **kw))

class RecoveryTest(unittest.TestCase):
    def test_publisher_retains_pending_requests_without_parallel_execution(self):
        workflow = Path(__file__).resolve().parents[1] / r.WORKFLOW_PATH
        lines = workflow.read_text(encoding='utf-8').splitlines()
        start = lines.index('concurrency:')
        end = next(i for i in range(start + 1, len(lines))
                   if lines[i] and not lines[i].startswith(' '))
        settings = dict(line.strip().split(': ', 1)
                        for line in lines[start + 1:end] if line.strip())
        self.assertEqual(settings, {
            'group': 'kesher-publish-request',
            'cancel-in-progress': 'false',
            'queue': 'max',
        })

    def test_contract_requires_three_distinct_exact_links_and_identity(self):
        self.assertTrue(r.complete_receipt(complete(), issue='42'))
        for bad in ({'contract_complete':False}, {'short_video_url':None}, {'long_video_url':None},
                    {'article_url':'https://example.com/blog/'+SLUG}, {'dry_run':True},
                    {'stage_only':True}, {'request_issue':'43'}, {'source_sha256':''},
                    {'short_video_url':'https://www.youtube.com/shorts/abcdefghijk'}):
            self.assertFalse(r.complete_receipt(complete(**bad), issue='42'), bad)

    def test_failed_issue_recovery_exact_identity_and_bound(self):
        result = r.retry_identity(receipt(), run(), lambda _:run())
        self.assertEqual(result['target_slug'], SLUG)
        self.assertEqual(result['expected_source_sha'], SHA)
        self.assertEqual(result['issue_number'], '42')
        self.assertEqual(result['action'], 'resume')
        self.assertEqual(result['recovery_attempt'], '1')
        self.assertIsNone(r.retry_identity(receipt(recovery_attempt=3), run(), lambda _:run()))
        self.assertIsNone(r.retry_identity(receipt(request_issue='43'), run(), lambda _:run()))

    def test_quota_wait_preserves_budget_and_utc_deadline(self):
        data = receipt(error_code=r.QUOTA_WAIT, quota_retry_at='2026-11-25T21:00:00Z')
        pick = lambda rows, now: r.choose_recovery(rows, lambda _: data, lambda _:run(), lambda _:True,
                                                   today=date.fromisoformat(SLOT), now=now)
        self.assertIsNone(pick([run()], NOW))
        selected = pick([run()], NOW.replace(hour=21))[1]
        self.assertEqual(selected['recovery_attempt'], '0')
        self.assertEqual(selected['quota_deferrals'], '1')
        child = dict(run(), id=11, event='workflow_dispatch', display_title='Kesher Publish recovery #10')
        later_receipt = dict(data, quota_deferrals=1)
        selected = r.retry_identity(later_receipt, child, lambda _:run())
        self.assertEqual(selected['recovery_attempt'], '0')
        self.assertEqual(selected['quota_deferrals'], '2')
        self.assertIsNone(r.retry_identity(receipt(error_code=r.AUTH_BLOCKED), run(), lambda _:run()))
        self.assertIsNone(r.retry_identity(receipt(status='external_action_required'), run(), lambda _:run()))

    def test_missing_child_receipt_never_replays_parent(self):
        child = dict(run(), id=11, event='workflow_dispatch', display_title='Kesher Publish recovery #10')
        self.assertIsNone(r.choose_recovery([child, run()], lambda row: receipt() if row['id'] == 10 else None,
            lambda _:run(), lambda _:True, today=date.fromisoformat(SLOT), now=NOW))

    def test_generic_fifth_retry_and_voice_seventh_retry_are_bounded(self):
        child = dict(run(), id=11, event='workflow_dispatch', display_title='Kesher Publish recovery #10')
        self.assertEqual(r.retry_identity(receipt(recovery_attempt=4), child, lambda _:run())['recovery_attempt'], '5')
        self.assertIsNone(r.retry_identity(receipt(recovery_attempt=5), child, lambda _:run()))
        self.assertEqual(r.retry_identity(receipt(recovery_attempt=6, error_code=r.VOICE_REJECTED), child,
                                          lambda _:run())['recovery_attempt'], '7')
        self.assertIsNone(r.retry_identity(receipt(recovery_attempt=7, error_code=r.VOICE_REJECTED), child, lambda _:run()))

    def test_editorial_exhaustion_and_protected_holds_do_not_auto_retry(self):
        daily = dict(run(), event='workflow_dispatch', display_title='Kesher Publish (daily) - '+SLOT)
        data = receipt(action='daily', request_issue='', slug='', source_sha256='',
                       error='DAILY_EDITORIAL_INPUT_REQUIRED: no unused curated topic')
        self.assertIsNone(r.retry_identity(data, daily, lambda _: daily))
        for state in ('editorial_candidate_ready_image_authority_required',
                      'candidate_pr_pending_ci_and_authority',
                      'published_article_pending_protected_authority'):
            self.assertIsNone(r.retry_identity(receipt(status=state), run(), lambda _:run()))

    def test_retired_mutators_refuse_before_effect(self):
        with patch.object(p.urllib.request, 'urlopen') as net, patch.object(p.subprocess, 'run') as shell:
            with self.assertRaisesRegex(RuntimeError, 'PROTECTED_MERGE_REQUIRED'):
                p.GitHubActionsClient('unused').merge_pr(1, SHA[:40])
            with self.assertRaisesRegex(RuntimeError, 'PROTECTED_DEPLOY_REQUIRED'):
                p.deploy_to_cloudflare(Mock())
            with self.assertRaisesRegex(RuntimeError, 'PROTECTED_MEDIA_BINDING_REQUIRED'):
                p.update_article_videos(SLUG, 'abcdefghijk', 'lmnopqrstuv')
            self.assertFalse(p.handle_repair()['contract_complete'])
            net.assert_not_called()
            shell.assert_not_called()

    def test_planning_issue_preserves_original_topic(self):
        data = receipt(slug='', source_sha256='', request_payload={'topic_brief':'topic'})
        self.assertEqual(r.retry_identity(data, run(), lambda _:run())['topic_brief'], 'topic')
        self.assertIsNone(r.retry_identity(receipt(slug='', source_sha256=''), run(), lambda _:run()))

    def test_manual_topic_quota_recovers_exact_original_input(self):
        root = dict(run(), event='workflow_dispatch', display_title='Kesher Publish (run_now) - today')
        data = receipt(request_issue='',slug='',source_sha256='',error_code=r.QUOTA_WAIT,quota_retry_at='2026-11-25T19:00:00Z',request_payload={'topic_brief':'original topic','idea_id':'exact-topic-idea','primary_keyword':'מילת מפתח'})
        recovered = r.retry_identity(data,root,lambda _:root)
        self.assertEqual(recovered['topic_brief'],'original topic')
        self.assertEqual(recovered['idea_id'],'exact-topic-idea')
        self.assertEqual(recovered['quota_deferrals'],'1')
        self.assertEqual(recovered['recovery_attempt'],'0')
        self.assertIsNone(r.retry_identity(dict(data,request_payload={}),root,lambda _:root))
        self.assertIsNone(r.retry_identity(data,dict(root,display_title='Kesher Publish (daily) - today'),lambda _:root))

    def test_no_duplicate_retry_when_pending_or_issue_closed(self):
        pick = lambda runs, opened=True: r.choose_recovery(runs, lambda _:receipt(), lambda _:run(), lambda _:opened, today=date.fromisoformat(SLOT), now=NOW)
        self.assertEqual(pick([run()])[0],10)
        self.assertIsNone(pick([run(), {'status':'queued'}]))
        self.assertIsNone(pick([run()], False))

    def test_newest_receipt_prevents_old_failure_replay(self):
        newer = dict(run(), id=11, event='workflow_dispatch', display_title='Kesher Publish recovery #10', conclusion='success')
        data = complete(request_issue='', request_root='10', recovery_attempt=1)
        self.assertIsNone(r.choose_recovery([newer,run()], lambda v: data if v['id']==11 else receipt(), lambda _:run(), lambda _:True, today=date.fromisoformat(SLOT), now=NOW))

    def test_recover_cancelled_daily_before_any_mutation(self):
        daily = dict(run(), event='workflow_dispatch', display_title='Kesher Publish (daily) - '+SLOT, conclusion='cancelled', actor={'login':'github-actions[bot]'})
        data = r.unstarted_receipt(daily, {'total_count':0, 'jobs':[]}, lambda _:None)
        self.assertEqual(r.retry_identity(data,daily,lambda _:daily)['action'],'daily')
        jobs={'total_count':1,'jobs':[{'steps':[{'name':'Execute Kesher Cloud Publisher','conclusion':'cancelled'}]}]}
        self.assertIsNone(r.unstarted_receipt(daily,jobs,lambda _:None))

    def test_cancelled_manual_daily_cannot_be_replayed_as_live(self):
        daily = dict(run(), event='workflow_dispatch', display_title='Kesher Publish (daily) - '+SLOT, conclusion='cancelled', actor={'login':'owner'})
        self.assertIsNone(r.unstarted_receipt(daily, {'total_count':0, 'jobs':[]}, lambda _:None))

    def test_daily_candidate_guard_excludes_only_exact_custom_stage_receipt(self):
        branch = f'content/kesher-{SLUG}-{SHA[:12]}'
        pr = {'number': 123, 'head': {'ref': branch},
              'body': f'Publication slot: `{SLOT}`\nSource slug: `{SLUG}`\nNotebookLM source SHA256: `{SHA}`'}
        root = dict(run(), conclusion='success')
        staged = receipt(pr_number=123, stage_only=True,
                         status='candidate_pr_pending_ci_and_authority')
        classify = lambda data, runs=None: r.daily_candidate_blockers(
            [pr], [root] if runs is None else runs, lambda item: data,
            slot=SLOT, now=NOW)
        self.assertEqual(classify(staged), [])
        for changes in ({'action':'daily'}, {'stage_only':False},
                        {'dry_run':True}, {'contract_complete':True},
                        {'request_issue':'43'}, {'request_root':'11'},
                        {'source_sha256':'b'*64}, {'slot':'2026-11-24'},
                        {'pr_number':124}, {'recovery_attempt':1}):
            self.assertEqual(classify(dict(staged, **changes)), [pr], changes)
        self.assertEqual(classify(None), [pr])
        self.assertEqual(classify(staged, []), [pr])
        self.assertEqual(classify(staged, [dict(root, conclusion='failure')]), [pr])
        self.assertEqual(classify(staged, [dict(root, updated_at='2026-11-20T19:00:00Z')]), [pr])
        self.assertEqual(r.daily_candidate_blockers([pr], [root, dict(root,id=11)],
            lambda item: staged if item['id']==10 else dict(staged,action='daily'),
            slot=SLOT, now=NOW), [pr])

    def test_missing_receipt_cannot_report_success(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'missing.json'
            with patch.dict(os.environ, {'PUBLISH_OUTCOME':'success','GITHUB_RUN_ID':'10'}), patch('sys.argv',['recovery','report','--issue','42','--receipt',str(path)]), patch.object(r.subprocess,'run') as call:
                self.assertEqual(r.main(),1)
                self.assertEqual(call.call_args.args[0][:3],['gh','issue','comment'])

    def test_wrong_branch_artifact_rejected_before_read(self):
        client=Mock()
        with self.assertRaisesRegex(ValueError,'NOT_TRUSTED'):
            r.read_receipt(client, dict(run(),head_branch='feature'))
        client.get_run_artifact_zip.assert_not_called()

    def test_failure_never_closes_issue(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'result.json'
            path.write_text(json.dumps(complete(short_video_url=None)))
            with patch.dict(os.environ, {'PUBLISH_OUTCOME':'success','GITHUB_RUN_ID':'10'}), patch('sys.argv',['recovery','report','--issue','42','--receipt',str(path)]), patch.object(r.subprocess,'run') as call:
                self.assertEqual(r.main(),1)
                self.assertEqual(call.call_args.args[0][:3],['gh','issue','comment'])

    def test_checkpoint_survives_failure_and_incomplete_exit(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'result.json'
            def fail(*args, **kw):
                kw['checkpoint'](slug=SLUG,source_sha256=SHA,phase='published_article')
                raise RuntimeError('provider timeout')
            with patch('sys.argv',['publisher','run_now','--slot',SLOT,'--output-json',str(path)]), patch.dict(os.environ,{'GITHUB_RUN_ID':'10','KESHER_REQUEST_ISSUE':'42'}), patch.object(p,'handle_run_now',side_effect=fail):
                self.assertEqual(p.main(),1)
            data=json.loads(path.read_text())
            self.assertEqual(data['slug'],SLUG)
            self.assertEqual(data['source_sha256'],SHA)
            self.assertFalse(data['contract_complete'])
            self.assertEqual(data['request_root'],'10')

    def test_daily_bot_stage_requires_validated_research_even_if_inventory_is_empty(self):
        with tempfile.TemporaryDirectory() as d:
            catalog=Path(d)/"posts.json"; catalog.write_text("[]")
            with patch.object(p,"POSTS_FILE",catalog), patch.object(p,"RECENT_POSTS_FILE",catalog), patch.dict(os.environ,{"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"github-actions[bot]"}), patch.object(p,"run_supervisor_audit",return_value={"complete":False,"article_count":0}), patch("scripts.kesher_cloud_article_generator.load_all_posts",return_value=[]), patch("scripts.kesher_daily_trend.load_daily_trend",return_value=None), patch("scripts.kesher_autonomous_writer.generate_autonomous_article",return_value=None), patch.object(p,"handle_run_now") as create:
                result=p.handle_daily(SLOT,Mock(pending_cloud_candidate_numbers=Mock(return_value=[])),stage_only=True)
                self.assertEqual(result["status"],"validated_editorial_input_required")
                self.assertFalse(result["contract_complete"])
                create.assert_not_called()

    def test_daily_missing_research_holds_for_every_invocation(self):
        with tempfile.TemporaryDirectory() as d:
            catalog=Path(d)/"posts.json"; catalog.write_text("[]")
            for env, client, dry_run, stage_only in (
                ({"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"github-actions[bot]"}, Mock(), False, True),
                ({"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"owner"}, Mock(), False, False),
                ({"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"owner"}, Mock(), False, True),
                ({}, Mock(), False, False), ({}, None, False, False), ({}, None, True, False),
            ):
                with self.subTest(env=env,dry_run=dry_run,stage_only=stage_only), patch.dict(os.environ,env,clear=True), patch.object(p,"POSTS_FILE",catalog), patch.object(p,"RECENT_POSTS_FILE",catalog), patch.object(p,"run_supervisor_audit",return_value={"complete":False,"article_count":0}), patch("scripts.kesher_cloud_article_generator.load_all_posts",return_value=[]), patch("scripts.kesher_daily_trend.load_daily_trend",return_value=None), patch("scripts.kesher_autonomous_writer.generate_autonomous_article",return_value=None), patch.object(p,"handle_run_now") as create:
                    if client is not None:
                        client.pending_cloud_candidate_numbers.return_value=[]
                    result=p.handle_daily(SLOT,client,dry_run=dry_run,stage_only=stage_only)
                    self.assertEqual(result["status"],"validated_editorial_input_required")
                    self.assertFalse(result["contract_complete"])
                    create.assert_not_called()

    def test_daily_validated_research_only_stages_exact_article(self):
        with tempfile.TemporaryDirectory() as d:
            catalog=Path(d)/"posts.json"; catalog.write_text("[]")
            client=Mock(pending_cloud_candidate_numbers=Mock(return_value=[])); post={"slug":"reviewed-topic"}; checkpoint=Mock()
            with patch.dict(os.environ,{"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"owner"},clear=True), patch.object(p,"POSTS_FILE",catalog), patch.object(p,"RECENT_POSTS_FILE",catalog), patch.object(p,"run_supervisor_audit",return_value={"complete":False,"article_count":0}), patch("scripts.kesher_cloud_article_generator.load_all_posts",return_value=[]), patch("scripts.kesher_daily_trend.load_daily_trend",return_value=(1546,post)), patch.object(p,"handle_run_now",return_value={"contract_complete":False}) as create:
                result=p.handle_daily(SLOT,client,stage_only=True,checkpoint=checkpoint)
                self.assertFalse(result["contract_complete"])
                create.assert_called_once_with(SLOT,client,article_json=post,stage_only=True,checkpoint=checkpoint)
                checkpoint.assert_called_once_with(stage_only=True,trend_brief_issue=1546)

    def test_daily_audit_error_refuses_even_with_partial_rows(self):
        audit={"complete":False,"error":"INVALID_SUPERVISOR_JSON","article_count":1,"triad_slugs":[SLUG]}
        with patch.object(p,"run_supervisor_audit",return_value=audit), patch.object(p,"handle_run_now") as create, patch.object(p,"handle_resume") as resume:
            with self.assertRaisesRegex(RuntimeError,"DAILY_AUDIT_UNAVAILABLE"):
                p.handle_daily(SLOT,Mock())
            create.assert_not_called()
            resume.assert_not_called()

    def test_daily_invalid_or_unavailable_trend_is_not_replaced_by_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            catalog=Path(d)/"posts.json"; catalog.write_text("[]")
            with patch.object(p,"POSTS_FILE",catalog), patch.object(p,"RECENT_POSTS_FILE",catalog), patch.dict(os.environ,{"GITHUB_ACTIONS":"true"}), patch.object(p,"run_supervisor_audit",return_value={"complete":False,"article_count":0}), patch("scripts.kesher_cloud_article_generator.load_all_posts",return_value=[]), patch("scripts.kesher_daily_trend.load_daily_trend",side_effect=ValueError("TREND_PACKET_AMBIGUOUS")), patch.object(p,"handle_run_now") as create:
                with self.assertRaisesRegex(ValueError,"DAILY_EDITORIAL_INPUT_REQUIRED"):
                    p.handle_daily(SLOT,Mock(pending_cloud_candidate_numbers=Mock(return_value=[])))
                create.assert_not_called()

    def test_daily_accepts_verified_triad_without_touching_unrelated_pending_article(self):
        row = {'slug': SLUG, 'date': SLOT, 'complete': True,
               'expected_source_sha256': SHA,
               'article': {'url': 'https://kesher.saharoni.com/blog/'+SLUG},
               'long_video': {'youtube_url': 'https://www.youtube.com/watch?v=abcdefghijk'},
               'short': {'youtube_url': 'https://www.youtube.com/shorts/lmnopqrstuv'}}
        other = {'slug': 'unrelated-pending', 'date': SLOT, 'complete': False}
        aggregate = {'complete': False, 'article_count': 2, 'triads': [row, other]}
        exact = {'complete': True, 'article_count': 1, 'triads': [row]}
        with patch.object(p, 'run_supervisor_audit', side_effect=[aggregate, exact]) as audit, patch.object(p, 'handle_run_now') as create, patch.object(p, 'handle_resume') as resume:
            result = p.handle_daily(SLOT, Mock())
        self.assertTrue(r.complete_receipt(dict(result, dry_run=False, stage_only=False)))
        self.assertEqual(result['other_slot_articles_unverified'], ['unrelated-pending'])
        audit.assert_called_with(SLOT, target_slug=SLUG)
        create.assert_not_called()
        resume.assert_not_called()

    def test_published_resume_without_protected_authority_never_mutates(self):
        import sys
        from contextlib import ExitStack
        from scripts.kesher_daily_pipeline import source_metadata
        slot = SLOT; slug = 'controlled-recovery-fixture'
        post = {'id': slug, 'slug': slug, 'title': 'תקשורת במשפחה', 'date': slot, 'category': 'הדרכת הורים',
                'excerpt': 'הקשבה ושיתוף פעולה בבית', 'content': '<p>תוכן בדיקה בעברית.</p>'}
        sha = source_metadata(post)['content_sha256']; long = 'abcdefghijk'; short = 'lmnopqrstuv'
        def audit(complete):
            return {'complete': complete, 'triads': [{'complete': complete, 'slug': slug, 'date': slot,
                    'expected_source_sha256': sha, 'article': {'url': f'https://kesher.saharoni.com/blog/{slug}'},
                    'long_video': {'youtube_url': f'https://www.youtube.com/watch?v={long}'},
                    'short': {'youtube_url': f'https://www.youtube.com/shorts/{short}'}}]}
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            root = Path(tmp); posts = root / 'posts.json'; out = root / 'result.json'
            posts.write_text(json.dumps([post])); before = posts.read_bytes()
            client = Mock(); client.poll_workflow.return_value = {'conclusion': 'success', 'id': 123}
            supervisor = Mock(return_value=audit(False))
            deploy = Mock(); update = Mock(); verify = Mock(side_effect=TimeoutError('not live'))
            for name, value in [('POSTS_FILE', posts), ('GitHubActionsClient', Mock(return_value=client)),
                                ('run_supervisor_audit', supervisor), ('verify_live_article', verify),
                                ('deploy_to_cloudflare', deploy), ('update_article_videos', update)]:
                stack.enter_context(patch.object(p, name, value))
            run = stack.enter_context(patch.object(p.subprocess, 'run'))
            stack.enter_context(patch.dict(os.environ, {'GITHUB_TOKEN': 'fake-no-network', 'GITHUB_RUN_ID': '10',
                                                       'KESHER_REQUEST_ROOT': '10', 'KESHER_REQUEST_ISSUE': '42',
                                                       'KESHER_RECOVERY_ATTEMPT': '0'}))
            args = ['publisher', 'resume', '--slot', slot, '--target-slug', slug, '--expected-source-sha', sha,
                    '--output-json', str(out)]
            with patch.object(sys, 'argv', args):
                self.assertEqual(p.main(), 1)
            pending = json.loads(out.read_text())
            self.assertEqual(pending['status'], 'published_article_pending_protected_authority')
            self.assertFalse(pending['contract_complete'])
            self.assertFalse(r.complete_receipt(pending, issue='42'))
            # Only a later independently completed protected pipeline may be audited as complete.
            supervisor.return_value = audit(True)
            with patch.object(sys, 'argv', args):
                self.assertEqual(p.main(), 0)
            self.assertTrue(r.complete_receipt(json.loads(out.read_text()), issue='42'))
            self.assertEqual(client.mock_calls, [])
            self.assertEqual(posts.read_bytes(), before)
            for effect in (deploy, update, verify, run):
                effect.assert_not_called()


    def test_stale_queued_ghost_run_does_not_block_active_check(self):
        now = datetime(2026, 12, 18, 23, 20, tzinfo=timezone.utc)
        ghost = {'id': 47900189915, 'status': 'queued', 'created_at': '2026-12-07T19:21:34Z', 'updated_at': '2026-12-07T19:21:34Z'}
        fresh_queued = {'id': 50409341728, 'status': 'queued', 'created_at': '2026-12-18T23:18:00Z', 'updated_at': '2026-12-18T23:18:00Z'}
        running = {'id': 50409341729, 'status': 'in_progress', 'created_at': '2026-12-07T19:21:34Z', 'updated_at': '2026-12-07T19:21:34Z'}
        self.assertFalse(r.is_active_run(ghost, now=now))
        self.assertTrue(r.is_active_run(fresh_queued, now=now))
        self.assertTrue(r.is_active_run(running, now=now))

if __name__=='__main__':
    unittest.main()
