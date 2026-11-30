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
    def test_staging_schedule_fail_closed_on_backlog_and_uncertain_inputs(self):
        args = dict(local=NOW, reviewed_main='a'*40, actual_main='a'*40,
                    workflow_state='active', runs=[], pulls=[], posts=[],
                    trend=(42, {'slug':'future-candidate'}))
        self.assertEqual(r.scheduled_staging_decision(**args),
                         {'allow':'true','slot':SLOT,'stage_only':'true'})
        holds = [
            ({'actual_main':'b'*40}, 'staging_scheduler_identity_changed'),
            ({'workflow_state':'disabled_manually'}, 'staging_scheduler_identity_changed'),
            ({'local':NOW.replace(hour=0)}, 'before_daily_window'),
            ({'runs':[{'status':'queued'}]}, 'publisher_active'),
            ({'runs':[{}]}, 'publisher_inventory_incomplete'),
            ({'runs':[{'status':'completed','display_title':'Kesher Scheduled Editorial Stage - '+SLOT,'actor':{'login':'github-actions[bot]'}}]*3}, 'daily_staging_attempt_budget_exhausted'),
            ({'pulls':[{'head':{'ref':'content/kesher-older-article'},'title':'older'}]}, 'existing_candidate_backlog'),
            ({'pulls':[{'head':{'ref':'owner/old'},'title':'Publish Kesher article: old'}]}, 'existing_candidate_backlog'),
            ({'pulls':[{}]}, 'candidate_inventory_incomplete'),
            ({'posts':[{'date':SLOT}]}, 'slot_already_occupied'),
            ({'trend':None}, 'validated_editorial_input_required'),
        ]
        for changes,reason in holds:
            with self.subTest(reason=reason):
                self.assertEqual(r.scheduled_staging_decision(**dict(args,**changes)),
                                 {'allow':'false','reason':reason})

    def test_staging_scheduler_is_not_a_recovery_dispatcher(self):
        import yaml
        root=Path(__file__).resolve().parents[1]
        data=yaml.safe_load((root/'.github/workflows/kesher-content-controller.yml').read_text())
        job=data['jobs']['nightly_daily']
        self.assertIn("github.event_name == 'schedule'",job['if'])
        self.assertNotIn("needs.control.result",job['if'])
        self.assertNotIn("needs.canonical_tick.result",job['if'])
        self.assertEqual(job['permissions']['contents'],'read')
        self.assertIn('select-staging',job['steps'][2]['run'])
        cmd=job['steps'][3]['run']
        self.assertIn('-f stage_only=true',cmd)
        self.assertNotIn('action=resume',cmd)
        self.assertNotIn('recovery_run_id',cmd)
        publisher=(root/r.WORKFLOW_PATH).read_text()
        self.assertNotIn('CLOUDFLARE_API_TOKEN:',publisher)
        self.assertIn('-f scheduler_identity=', cmd)
        jobs=yaml.safe_load(publisher)['jobs']
        stage=jobs['scheduled_stage']
        self.assertEqual(set(stage['permissions'].values()), {'read'})
        self.assertIn("inputs.scheduler_identity == ''",jobs['publish']['if'])
        self.assertIn('scheduled-stage', stage['steps'][2]['run'])
        self.assertNotIn('kesher_cloud_publisher.py',str(stage))

    def test_downstream_stage_is_exact_artifact_only(self):
        from scripts import kesher_cloud_article_generator as gen, kesher_daily_trend as trend
        sha='a'*40
        post={'slug':'future-candidate'}
        identity=sha+':122:1:'+r.trend_identity((42,post))
        env=dict(GITHUB_SHA=sha,GITHUB_REF='refs/heads/main',
                 GITHUB_WORKFLOW_REF='yanivsa/kesher-website/'+r.WORKFLOW_PATH+'@refs/heads/main',
                 GITHUB_EVENT_NAME='workflow_dispatch',GITHUB_RUN_ID='123',GITHUB_RUN_ATTEMPT='1',
                 GITHUB_ACTOR='github-actions[bot]',SCHEDULER_IDENTITY=identity,SCHEDULER_SLOT=SLOT)
        own={'id':123,'head_sha':sha,'head_branch':'main','status':'in_progress','path':r.WORKFLOW_PATH,'event':'workflow_dispatch','run_attempt':1}
        def read(repo,endpoint):
            if endpoint=='actions/runs/122': return {'id':122,'workflow_id':337960554,'event':'schedule','head_sha':sha,'head_branch':'main','run_attempt':1,'path':'.github/workflows/kesher-content-controller.yml','created_at':'2026-11-25T19:50:00Z'}
            if endpoint=='actions/runs/122/attempts/1/jobs?per_page=100':
                return {'total_count':1,'jobs':[{'name':'nightly_daily','steps':[{'name':'Dispatch candidate-only KESHER daily request','status':'completed','conclusion':'success'}]}]}
            if endpoint=='branches/main': return {'commit':{'sha':sha}}
            if endpoint=='actions/workflows/337960554': return {'state':'active'}
            if endpoint.startswith('pulls?'): return []
            if 'created=' in endpoint: return {'total_count':1,'workflow_runs':[own]}
            return {'total_count':0,'workflow_runs':[]}
        with patch.dict(os.environ,env,clear=True),patch.object(r,'api',side_effect=read),patch.object(gen,'load_all_posts',return_value=[]),patch.object(trend,'load_daily_trend',return_value=(42,post)),patch.object(p,'handle_run_now') as mutate:
            result=r.scheduled_stage_receipt('yanivsa/kesher-website',NOW,Mock())
            self.assertEqual(result['candidate_post'],post)
            self.assertFalse(result['contract_complete'])
            self.assertFalse(result['publication_authorized'])
            self.assertTrue(result['stage_only'])
            with patch.dict(os.environ,{'SCHEDULER_IDENTITY':'changed'}):
                result=r.scheduled_stage_receipt('yanivsa/kesher-website',NOW,Mock())
                self.assertEqual(result['status'],'staging_input_changed')
                self.assertIsNone(result['candidate_post'])
            with patch.dict(os.environ,{'GITHUB_ACTOR':'owner'}):
                self.assertEqual(r.scheduled_stage_receipt('yanivsa/kesher-website',NOW,Mock())['status'],'staging_scheduler_wrong_invocation')
            mutate.assert_not_called()
            previous=dict(own,id=124,status='completed',conclusion='success',
                          display_title='Kesher Scheduled Editorial Stage - '+SLOT,
                          actor={'login':'github-actions[bot]'})
            def history_with_prior(repo,endpoint):
                if 'created=' in endpoint:
                    return {'total_count':2,'workflow_runs':[own,previous]}
                return read(repo,endpoint)
            with patch.object(r,'api',side_effect=history_with_prior),patch.object(r,'read_receipt',return_value=None):
                self.assertEqual(r.scheduled_stage_receipt('yanivsa/kesher-website',NOW,Mock())['candidate_post'],post)
            with patch.object(r,'api',side_effect=history_with_prior),patch.object(r,'read_receipt',return_value={
                'status':'editorial_candidate_ready_image_authority_required','contract_complete':False,
                'publication_authorized':False,'stage_only':True,'snapshot_only':True,'requires_revalidation_before_consumption':True,'slot':SLOT,'candidate_post':post,
                'scheduler_identity':identity}):
                self.assertEqual(r.scheduled_stage_receipt('yanivsa/kesher-website',NOW,Mock())['status'],
                                 'exact_editorial_artifact_already_staged')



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

    def test_nightly_dispatch_has_repo_context_and_recovery_guard(self):
        import yaml
        workflow = Path(__file__).resolve().parents[1] / '.github/workflows/kesher-content-controller.yml'
        steps = yaml.safe_load(workflow.read_text())['jobs']['nightly_daily']['steps']
        guard = next(step for step in steps if step.get('id') == 'guard')
        dispatch = next(step for step in steps if step['name'].startswith('Dispatch candidate-only KESHER'))
        self.assertEqual(guard['run'], 'python3 scripts/kesher_publish_recovery.py select-staging')
        self.assertEqual(dispatch['env']['GH_REPO'], '${{ github.repository }}')
        self.assertIn('-f action=daily', dispatch['run'])
        self.assertIn('-f stage_only=true', dispatch['run'])
        self.assertIn('-f scheduler_identity=', dispatch['run'])
        self.assertIn("steps.guard.outputs.allow == 'true'", dispatch['if'])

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

    def test_slot_inventory_reads_both_catalogs_at_one_main_revision(self):
        revision = 'a' * 40
        paths = ('src/data/posts.json', 'src/data/postsRecent.json')
        for populated in paths:
            with self.subTest(populated=populated):
                def fetch(repo, endpoint, *, raw=False):
                    if endpoint == 'branches/main':
                        return {'commit': {'sha': revision}}
                    if endpoint == 'pulls?state=open&per_page=100':
                        return []
                    self.assertTrue(raw)
                    self.assertIn(endpoint, [f'contents/{path}?ref={revision}' for path in paths])
                    return [{'date': SLOT, 'slug': SLUG}] if endpoint == f'contents/{populated}?ref={revision}' else []
                with patch.object(r, 'api', side_effect=fetch) as api:
                    self.assertEqual(r.catalog_and_candidates('owner/repo', SLOT), ({SLUG}, []))
                    self.assertEqual(api.call_count, 4)

    def test_slot_inventory_rejects_incomplete_pr_listing(self):
        for bad in ([{}] * 100, {'message': 'partial'}, [None]):
            with self.subTest(bad=type(bad)):
                with patch.object(r, 'api', side_effect=[{'commit': {'sha': 'a'*40}}, [], [], bad]):
                    with self.assertRaisesRegex(ValueError, 'RECOVERY_CANDIDATE_INVENTORY_INCOMPLETE'):
                        r.catalog_and_candidates('owner/repo', SLOT)

    def test_slot_inventory_fails_closed_on_invalid_or_unavailable_catalog(self):
        for bad in ({'posts': []}, [{'slug': SLUG}], RuntimeError('unavailable')):
            with self.subTest(bad=bad):
                with patch.object(r, 'api', side_effect=[{'commit': {'sha': 'a'*40}}, [], bad]):
                    with self.assertRaises((ValueError, RuntimeError)):
                        r.catalog_and_candidates('owner/repo', SLOT)

    def test_recovery_skips_blocked_identityless_daily_but_keeps_exact_resume(self):
        daily = dict(run(), id=11, event='workflow_dispatch',
                     display_title='Kesher Publish (daily) - '+SLOT)
        planning = receipt(action='daily', request_issue='', request_root='11',
                           slug='', source_sha256='')
        rows = [daily, run()]
        receipt_for = lambda row: planning if row['id'] == 11 else receipt()
        lookup = lambda _: run()
        def select(allowed):
            return r.choose_recovery(rows, receipt_for, lookup, lambda _:True,
                                     today=date.fromisoformat(SLOT), now=NOW,
                                     planning_allowed=allowed)
        self.assertEqual(select(lambda _:False)[0], 10)
        self.assertEqual(select(None)[0], 10)
        self.assertEqual(select(lambda _:True)[0], 11)
        self.assertEqual(select(lambda _:False)[1]['action'], 'resume')

    def test_daily_recovery_selection_and_resolve_recheck_occupied_slot(self):
        daily = dict(run(), event='workflow_dispatch',
                     display_title='Kesher Publish (daily) - '+SLOT,
                     actor={'login':'github-actions[bot]'})
        planning = receipt(action='daily', request_issue='', slug='', source_sha256='')
        def fetch(repo, endpoint, **kwargs):
            if endpoint.endswith('/runs?per_page=100'):
                return {'workflow_runs': [daily]}
            if endpoint.endswith('/runs?per_page=30'):
                return {'workflow_runs': []}
            if endpoint == 'actions/runs/10':
                return daily
            raise AssertionError(endpoint)
        clock = Mock(wraps=datetime)
        clock.now.return_value = NOW
        for inventory in (({SLUG}, []), (set(), [{'number': 1}])):
            with self.subTest(inventory=inventory), patch.dict(os.environ, {'GH_TOKEN':'test-only'}), patch.object(r, 'datetime', clock), patch.object(r, 'api', side_effect=fetch), patch.object(r, 'read_receipt', return_value=planning), patch.object(r, 'catalog_and_candidates', return_value=inventory), patch.object(r, 'output') as output:
                with patch('sys.argv',['recovery','select']):
                    self.assertEqual(r.main(), 0)
                    output.assert_called_once_with({'allow':'false','reason':'no_safe_work'})
                output.reset_mock()
                with patch('sys.argv',['recovery','resolve','--run-id','10']):
                    with self.assertRaisesRegex(ValueError, 'RECOVERY_PLANNING_SLOT_'):
                        r.main()
                output.assert_not_called()

    def test_empty_slot_daily_recovery_is_still_admitted(self):
        daily = dict(run(), event='workflow_dispatch',
                     display_title='Kesher Publish (daily) - '+SLOT,
                     actor={'login':'github-actions[bot]'})
        planning = receipt(action='daily', request_issue='', slug='', source_sha256='')
        def fetch(repo, endpoint, **kwargs):
            if endpoint.endswith('/runs?per_page=100'):
                return {'workflow_runs': [daily]}
            if endpoint.endswith('/runs?per_page=30'):
                return {'workflow_runs': []}
            if endpoint == 'actions/runs/10':
                return daily
            raise AssertionError(endpoint)
        clock = Mock(wraps=datetime)
        clock.now.return_value = NOW
        with patch.dict(os.environ, {'GH_TOKEN':'test-only'}), patch.object(r, 'datetime', clock), patch.object(r, 'api', side_effect=fetch), patch.object(r, 'read_receipt', return_value=planning), patch.object(r, 'catalog_and_candidates', return_value=(set(), [])), patch.object(r, 'output') as output:
            with patch('sys.argv',['recovery','select']):
                self.assertEqual(r.main(), 0)
                output.assert_called_once_with({'allow':'true','slot':SLOT,'recovery_run_id':10})
            output.reset_mock()
            with patch('sys.argv',['recovery','resolve','--run-id','10']):
                self.assertEqual(r.main(), 0)
                self.assertEqual(output.call_args.args[0]['action'], 'daily')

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

    def test_daily_missing_research_holds_for_every_invocation(self):
        with tempfile.TemporaryDirectory() as d:
            catalog=Path(d)/"posts.json"; catalog.write_text("[]")
            for env, client, dry_run, stage_only in (
                ({"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"github-actions[bot]"}, Mock(), False, True),
                ({"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"owner"}, Mock(), False, False),
                ({"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"owner"}, Mock(), False, True),
                ({}, Mock(), False, False), ({}, None, False, False), ({}, None, True, False),
            ):
                with self.subTest(env=env,dry_run=dry_run,stage_only=stage_only), patch.dict(os.environ,env,clear=True), patch.object(p,"POSTS_FILE",catalog), patch.object(p,"RECENT_POSTS_FILE",catalog), patch.object(p,"run_supervisor_audit",return_value={"complete":False,"article_count":0}), patch("scripts.kesher_cloud_article_generator.load_all_posts",return_value=[]), patch("scripts.kesher_daily_trend.load_daily_trend",return_value=None), patch.object(p,"handle_run_now") as create:
                    result=p.handle_daily(SLOT,client,dry_run=dry_run,stage_only=stage_only)
                    self.assertEqual(result["status"],"validated_editorial_input_required")
                    self.assertFalse(result["contract_complete"])
                    create.assert_not_called()

    def test_daily_validated_research_only_stages_exact_article(self):
        with tempfile.TemporaryDirectory() as d:
            catalog=Path(d)/"posts.json"; catalog.write_text("[]")
            client=Mock(); post={"slug":"reviewed-topic"}; checkpoint=Mock()
            with patch.dict(os.environ,{"GITHUB_ACTIONS":"true","GITHUB_ACTOR":"owner"},clear=True), patch.object(p,"POSTS_FILE",catalog), patch.object(p,"RECENT_POSTS_FILE",catalog), patch.object(p,"run_supervisor_audit",return_value={"complete":False,"article_count":0}), patch("scripts.kesher_cloud_article_generator.load_all_posts",return_value=[]), patch("scripts.kesher_daily_trend.load_daily_trend",return_value=(1546,post)), patch.object(p,"handle_run_now",return_value={"contract_complete":False}) as create:
                result=p.handle_daily(SLOT,client,checkpoint=checkpoint)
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
                    p.handle_daily(SLOT,Mock())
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

if __name__=='__main__':
    unittest.main()
