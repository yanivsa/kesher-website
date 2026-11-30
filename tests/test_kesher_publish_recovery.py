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

    def test_nightly_dispatch_has_repo_context_and_recovery_guard(self):
        import yaml
        workflow = Path(__file__).resolve().parents[1] / '.github/workflows/kesher-content-controller.yml'
        steps = yaml.safe_load(workflow.read_text())['jobs']['nightly_daily']['steps']
        guard = next(step for step in steps if step.get('id') == 'guard')
        dispatch = next(step for step in steps if step['name'].startswith('Dispatch KESHER'))
        self.assertEqual(guard['run'], 'python3 scripts/kesher_publish_recovery.py select')
        self.assertEqual(dispatch['env']['GH_REPO'], '${{ github.repository }}')
        self.assertIn('-f action=daily', dispatch['run'])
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

    def test_three_integrated_failure_recovery_cycles(self):
        import sys, io, zipfile
        from contextlib import ExitStack
        from scripts.kesher_daily_pipeline import source_metadata
        slot=SLOT; slug='controlled-recovery-fixture'
        post={'id':slug,'slug':slug,'title':'תקשורת במשפחה','date':slot,'category':'הדרכת הורים',
              'excerpt':'הקשבה ושיתוף פעולה בבית','content':'<p>תוכן בדיקה בעברית.</p>'}
        sha=source_metadata(post)['content_sha256']; long='abcdefghijk'; short='lmnopqrstuv'
        def artifact(items):
            out=io.BytesIO()
            with zipfile.ZipFile(out,'w') as z:
                z.writestr('state.json',json.dumps({'items':items}))
            return out.getvalue()
        src={'slug':slug,'content_sha256':sha}
        longstate=artifact([{'source':src,'id':'existing-item','status':'uploaded','youtube_id':long}])
        shortstate=artifact([{'source':src,'uploaded':True,'youtube_id':short}])
        def audit(complete):
            return {'complete':complete,'triads':[{'complete':complete,'slug':slug,'date':slot,
                    'expected_source_sha256':sha,'article':{'url':f'https://kesher.saharoni.com/blog/{slug}'},
                    'long_video':{'youtube_url':f'https://www.youtube.com/watch?v={long}'},
                    'short':{'youtube_url':f'https://www.youtube.com/shorts/{short}'}}]}
        for fault in ('long_auth','short_failure','deploy_failure'):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
                root=Path(tmp); posts=root/'posts.json'; videos=root/'videos.json'; out=root/'result.json'
                posts.write_text(json.dumps([post])); videos.write_text('{}')
                client=Mock(); state={'long':False,'short':False,'deployed':False,'faulted':False}; dispatches=[]
                def dispatch(workflow, *a, **k):
                    dispatches.append(workflow)
                    return True
                def poll(workflow,*a,**k):
                    if workflow=='kesher-daily-video.yml':
                        if fault=='long_auth' and not state['faulted']:
                            state['faulted']=True; return {'conclusion':'failure','id':1}
                        state['long']=True; return {'conclusion':'success','id':2}
                    if workflow=='kesher-short-v4.yml':
                        if fault=='short_failure' and not state['faulted']:
                            state['faulted']=True; return {'conclusion':'failure','id':3}
                        state['short']=True; return {'conclusion':'success','id':4}
                    raise AssertionError(workflow)
                def latest(name):
                    return (longstate if state['long'] else None) if name=='kesher-video-controller-state' else (shortstate if state['short'] else None)
                def bind(s,long_id,short_id):
                    assert s==slug and long_id==long and short_id==short
                    videos.write_text(json.dumps({slug:{'youtubeId':long,'youtubeShortId':short}}))
                    posts.write_text(json.dumps([{**post,'youtubeVideoId':long,'youtubeShortId':short}]))
                def deploy(*a,**k):
                    if fault=='deploy_failure' and not state['faulted']:
                        state['faulted']=True; raise RuntimeError('simulated deploy timeout')
                    state['deployed']=True
                client.dispatch.side_effect=dispatch; client.poll_workflow.side_effect=poll
                client.get_latest_artifact_zip.side_effect=latest
                client.get_run_artifact_zip.side_effect=lambda i,n: longstate if 'video-controller' in n else shortstate
                for name,value in [('POSTS_FILE',posts),('ARTICLE_VIDEOS_FILE',videos),('GitHubActionsClient',Mock(return_value=client)),('run_supervisor_audit',Mock(side_effect=lambda *a,**k:audit(state['deployed']))),('verify_live_article',Mock(return_value=True)),('deploy_to_cloudflare',Mock(side_effect=deploy)),('update_article_videos',Mock(side_effect=bind))]:
                    stack.enter_context(patch.object(p,name,value))
                stack.enter_context(patch.object(p.subprocess,'run',return_value=Mock(returncode=0)))
                stack.enter_context(patch.dict(os.environ,{'GITHUB_TOKEN':'fake-no-network','GITHUB_RUN_ID':'10','KESHER_REQUEST_ROOT':'10','KESHER_REQUEST_ISSUE':'42','KESHER_RECOVERY_ATTEMPT':'0'}))
                args=['publisher','resume','--slot',slot,'--target-slug',slug,'--expected-source-sha',sha,'--output-json',str(out)]
                with patch.object(sys,'argv',[a for a in args if a not in ('--expected-source-sha',sha)]): assert p.main()==1
                failed=json.loads(out.read_text()); assert failed['contract_complete'] is False and failed['source_sha256']==sha
                rootrun={'id':10,'path':r.WORKFLOW_PATH,'head_branch':'main','status':'completed','event':'issues','display_title':'Kesher Publish from Issue #42: [Publish] test','conclusion':'failure','updated_at':'2026-11-25T19:00:00Z'}
                identity=r.retry_identity(failed,rootrun,lambda _:rootrun)
                assert identity and identity['target_slug']==slug and identity['expected_source_sha']==sha
                with patch.dict(os.environ,{'KESHER_RECOVERY_ATTEMPT':'1','GITHUB_RUN_ID':'11'}),patch.object(sys,'argv',args): assert p.main()==0
                receipt=json.loads(out.read_text()); assert r.complete_receipt(receipt,issue='42')
                before=dispatches[:]
                with patch.object(sys,'argv',args): assert p.main()==0
                assert dispatches==before
                assert dispatches.count('kesher-daily-video.yml')==(2 if fault=='long_auth' else 1)
                assert dispatches.count('kesher-short-v4.yml')==(2 if fault=='short_failure' else 1)
                self.assertTrue(state['deployed'])

if __name__=='__main__':
    unittest.main()
