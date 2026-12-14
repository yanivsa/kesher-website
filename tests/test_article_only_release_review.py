"""Rehearsal-only acceptance: no network or production credentials."""
import tempfile
import unittest
from unittest.mock import Mock, patch
from pathlib import Path
from scripts.kesher_runtime import article_only_release_review as r
from scripts.kesher_runtime.identity import digest

BASE='a'*40; CODE=BASE; HEAD='c'*40; TREE='d'*40; SOURCE='e'*64; HERO='f'*64; POLICY='1'*64; BUILD='2'*64

def proposal():
    return {'schema':'kesher-article-only-review-v2','repo':r.REPO,'policy_sha256':POLICY,'base_sha':BASE,'reviewed_code_sha':CODE,'pr':1545,'head_sha':HEAD,'tree_sha':TREE,'pr_body_sha256':'3'*64,'source':{'type':'source','slot':'2026-11-30','slug':'family-gathering-conflict-children','content_sha256':SOURCE},'hero_sha256':HERO,'build_sha256':BUILD,'firefly_evidence_sha256':'4'*64,'cloudflare_project_id':'fixture-project','cloudflare_account_id':'fixture-account'}

def approval(p):
    run={'id':123,'run_attempt':1,'event':'workflow_dispatch','head_branch':'main','head_sha':CODE,'path':r.WORKFLOW,'display_title':'kesher-article-only:'+digest(p),'status':'in_progress'}
    reviews=[{'state':'approved','user':{'login':'yanivsa'},'environments':[{'name':r.ENVIRONMENT}]}]
    environment={'name':r.ENVIRONMENT,'can_admins_bypass':False,'deployment_branch_policy':{'protected_branches':True,'custom_branch_policies':False},'protection_rules':[{'type':'required_reviewers','prevent_self_review':True,'reviewers':[{'type':'User','reviewer':{'login':'yanivsa'}}]},{'type':'branch_policy'}]}
    return run,reviews,environment

class ArticleOnlyReleaseReviewTests(unittest.TestCase):
    def test_exact_scope_and_no_media(self):
        p=proposal();self.assertEqual(r.proposal_id(p),digest(p))
        for change in ({'pr':1552},{'media_required':True},{'source':{**p['source'],'slug':'../other'}}):
            with self.assertRaises(ValueError):r.proposal_id({**p,**change})

    def test_protected_native_approval_bound_to_exact_proposal(self):
        p=proposal();run,reviews,env=approval(p)
        self.assertEqual(r.verify_approval(p,run=run,reviews=reviews,environment=env,expected_run_id=123),{'proposal_sha256':digest(p),'run_id':123,'run_attempt':1,'environment':r.ENVIRONMENT,'review_only':True})
        for bad in ({'run_attempt':2},{'head_sha':HEAD},{'display_title':'unrelated'},{'path':'another.yml'},{'id':124}):
            with self.assertRaises(ValueError):r.verify_approval(p,run={**run,**bad},reviews=reviews,environment=env,expected_run_id=123)
        with self.assertRaises(ValueError):r.verify_approval({**p,'hero_sha256':'4'*64},run=run,reviews=reviews,environment=env,expected_run_id=123)
        with self.assertRaises(ValueError):r.verify_approval(p,run=run,reviews=[],environment=env,expected_run_id=123)
        with self.assertRaises(ValueError):r.verify_approval(p,run=run,reviews=reviews+[{'state':'rejected','user':{'login':'yanivsa'},'environments':[{'name':r.ENVIRONMENT}]}],environment=env,expected_run_id=123)
        with self.assertRaises(ValueError):r.verify_approval(p,run=run,reviews=reviews,environment={**env,'protection_rules':[]},expected_run_id=123)

    def test_native_approval_rejects_admin_bypass_or_missing_setting(self):
        p=proposal();run,reviews,env=approval(p)
        for setting in (True,None,0,"false"):
            with self.assertRaisesRegex(ValueError,'ARTICLE_ENVIRONMENT_ADMIN_BYPASS_NOT_EXCLUDED'):
                r.verify_approval(p,run=run,reviews=reviews,environment={**env,'can_admins_bypass':setting},expected_run_id=123)
        env.pop('can_admins_bypass')
        with self.assertRaisesRegex(ValueError,'ARTICLE_ENVIRONMENT_ADMIN_BYPASS_NOT_EXCLUDED'):
            r.verify_approval(p,run=run,reviews=reviews,environment=env,expected_run_id=123)

    def test_no_live_native_merge_when_required_check_not_strict(self):
        branch={'name':'main','protected':True,'commit':{'sha':BASE}}
        protection={'enforce_admins':{'enabled':True},'required_status_checks':{'strict':True,'checks':[{'context':'article-only-trusted','app_id':42}]},'required_pull_request_reviews':{'required_approving_review_count':1,'dismiss_stale_reviews':True,'bypass_pull_request_allowances':{'users':[],'teams':[],'apps':[]}},'allow_force_pushes':{'enabled':False},'allow_deletions':{'enabled':False}}
        r.verify_protection(branch,protection,expected_base=BASE,check_app_id=42)
        for patch in ({'required_status_checks':{'strict':False,'checks':[]}},{'enforce_admins':{'enabled':False}},{'required_pull_request_reviews':None}):
            with self.assertRaises(ValueError):r.verify_protection(branch,{**protection,**patch},expected_base=BASE,check_app_id=42)
        with self.assertRaises(ValueError):r.verify_protection({**branch,'commit':{'sha':HEAD}},protection,expected_base=BASE,check_app_id=42)

    def test_persist_before_effect_and_never_retry_uncertain(self):
        p=proposal();pid=r.proposal_id(p)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'review.sqlite';j=r.ReviewJournal(path)
            self.assertEqual(j.begin(pid,'merge',{'head':HEAD}), 'SEND_ONCE')
            j.close();j=r.ReviewJournal(path)
            self.assertEqual(j.begin(pid,'merge',{'head':HEAD}), 'OBSERVE_ONLY')
            with self.assertRaises(ValueError):j.begin(pid,'merge',{'head':BASE})
            with self.assertRaises(ValueError):j.begin(pid,'deploy',{'build':BUILD})
            j.observe(pid,'merge',{'head':HEAD},None)
            self.assertEqual(j.begin(pid,'merge',{'head':HEAD}), 'OBSERVE_ONLY')
            j.observe(pid,'merge',{'head':HEAD},{'request_sha256':digest({'head':HEAD}),'verified':True,'merge_sha':HEAD})
            self.assertEqual(j.begin(pid,'merge',{'head':HEAD}), 'OBSERVE_ONLY')
            self.assertEqual(j.begin(pid,'deploy',{'build':BUILD}), 'SEND_ONCE')
            j.close()

class ProtectedNativeMergeTests(unittest.TestCase):
    def fixture(self):
        p=proposal(); p['cloudflare_project_id']=r.PROJECT_ID; p['cloudflare_account_id']='7'*32
        p['pr_body_sha256']=digest('exact approved body')
        pr={'number':1545,'state':'open','draft':False,'merged':False,'mergeable':True,'mergeable_state':'clean','body':'exact approved body','base':{'ref':'main','sha':BASE,'repo':{'full_name':r.REPO}},'head':{'ref':'content/kesher-family-gathering-conflict-children','sha':HEAD,'repo':{'full_name':r.REPO}}}
        evidence={'pr':p['pr'],'base_sha':BASE,'head_sha':HEAD,'tree_sha':TREE,'source':p['source'],'slug':p['source']['slug'],'source_sha256':SOURCE,'proposed_hero_sha256':HERO,'verification_method':'fresh_normalized_head','review_only':True,'production_image_receipt':False,'publication_authorized':False,'screening':{'eligible_for_independent_review':True},**{k:'4'*64 for k in ('fresh_report_sha256','original_sha256','normalized_post_sha256','trust_anchors_sha256','verifier_sha256','previous_review_sha256')}}
        p['firefly_evidence_sha256']=digest(evidence);self.evidence=evidence
        check={'name':r.CHECK,'app':{'id':42},'head_sha':HEAD,'status':'completed','conclusion':'success','external_id':digest(p)}
        checks={'total_count':1,'check_runs':[check]}
        return p,pr,checks

    def test_request_binds_exact_native_pr_head_and_trusted_check(self):
        p,pr,checks=self.fixture()
        self.assertEqual(r.prepare_native_merge(p,pr=pr,checks=checks,main_sha=BASE,check_app_id=42,firefly_evidence=self.evidence),{'method':'PUT','path':'/repos/'+r.REPO+'/pulls/1545/merge','body':{'sha':HEAD,'merge_method':'merge'}})
        for changed in ({'draft':True},{'body':'changed'},{'mergeable_state':'blocked'},{'head':{**pr['head'],'sha':'9'*40}},{'base':{**pr['base'],'sha':'9'*40}}):
            with self.assertRaises(ValueError):r.prepare_native_merge(p,pr={**pr,**changed},checks=checks,main_sha=BASE,check_app_id=42,firefly_evidence=self.evidence)
        with self.assertRaises(ValueError):r.prepare_native_merge(p,pr=pr,checks=checks,main_sha='9'*40,check_app_id=42,firefly_evidence=self.evidence)
        for changed in ({'app':{'id':7}},{'external_id':'wrong'},{'conclusion':'neutral'},{'head_sha':BASE}):
            with self.assertRaises(ValueError):r.prepare_native_merge(p,pr=pr,checks={'total_count':1,'check_runs':[{**checks['check_runs'][0],**changed}]},main_sha=BASE,check_app_id=42,firefly_evidence=self.evidence)
        with self.assertRaises(ValueError):r.prepare_native_merge(p,pr=pr,checks={'total_count':2,'check_runs':checks['check_runs']},main_sha=BASE,check_app_id=42,firefly_evidence=self.evidence)

    def test_native_admission_observes_actual_ports_and_refuses_stale_protection(self):
        p,pr,checks=self.fixture();checks['check_runs'][0]['id']=100
        run,reviews,env=approval(p)
        branch={'name':'main','protected':True,'commit':{'sha':BASE}}
        protection={'enforce_admins':{'enabled':True},'required_status_checks':{'strict':True,'checks':[{'context':r.CHECK,'app_id':42}]},'required_pull_request_reviews':{'required_approving_review_count':1,'dismiss_stale_reviews':True,'bypass_pull_request_allowances':{'users':[],'teams':[],'apps':[]}},'allow_force_pushes':{'enabled':False},'allow_deletions':{'enabled':False}}
        from scripts.kesher_runtime.deployment_artifact import COMPATIBILITY
        pages=Mock(account_id=p['cloudflare_account_id']);pages.project.return_value={'id':r.PROJECT_ID,'name':r.PROJECT,'production_branch':'main','compatibility':COMPATIBILITY}
        prefix='/repos/'+r.REPO
        responses={prefix+'/branches/main':branch,prefix+'/branches/main/protection':protection,prefix+'/pulls/'+str(p['pr']):pr,prefix+'/actions/runs/123':run,prefix+'/actions/runs/123/approvals':reviews,prefix+'/environments/'+r.ENVIRONMENT:env,prefix+'/commits/'+HEAD+'/check-runs?filter=all&per_page=100&page=1':checks,prefix+'/git/ref/heads/main':{'object':{'sha':BASE}}}
        gh=Mock()
        def read(method,path):
            self.assertEqual(method,'GET');return responses[path]
        gh.request.side_effect=read
        def inspect():return r.observe_native_admission(p,github=gh,pages=pages,root=Path('.'),verifier=Path('v'),anchors=Path('a'),check_app_id=42,expected_run_id=123)
        with patch('scripts.kesher_backlog_hero_review.verify_normalized_candidate',return_value=self.evidence) as verify:
            result=inspect();self.assertFalse(result['publication_authorized']);self.assertFalse(result['contract_complete']);self.assertEqual(result['request']['body']['sha'],HEAD)
            verify.assert_called_once()
            responses[prefix+'/git/ref/heads/main']={'object':{'sha':'9'*40}}
            with self.assertRaises(ValueError):inspect()
            responses[prefix+'/git/ref/heads/main']={'object':{'sha':BASE}}
            responses[prefix+'/branches/main/protection']={**protection,'required_status_checks':{'strict':False,'checks':[]}}
            with self.assertRaisesRegex(ValueError,'ARTICLE_TRUSTED_STRICT_CHECK_MISSING'):inspect()

    def test_fresh_normalized_firefly_binding_is_not_reusable_for_changed_head(self):
        p,pr,checks=self.fixture()
        r.verify_firefly_binding(p,self.evidence)
        for change in ({'head_sha':'9'*40},{'proposed_hero_sha256':'8'*64},{'publication_authorized':True},{'verification_method':'reused_exact_prior_review'}):
            bad={**self.evidence,**change}
            with self.assertRaises(ValueError):r.verify_firefly_binding(p,bad)
            with self.assertRaises(ValueError):r.verify_firefly_binding({**p,'firefly_evidence_sha256':digest(bad)},bad)

    def test_observer_never_accepts_merged_flag_without_exact_parents_tree_and_main(self):
        p,pr,checks=self.fixture(); merged='8'*40
        pr.update(state='closed',merged=True,merge_commit_sha=merged)
        commit={'sha':merged,'tree':{'sha':TREE},'parents':[{'sha':BASE},{'sha':HEAD}]}
        out=r.observe_native_merge(p,pr=pr,commit=commit,main_sha=merged)
        self.assertEqual(out['merge_sha'],merged);self.assertFalse(out['public_article_verified']);self.assertFalse(out['contract_complete'])
        for bad in ({'tree':{'sha':'9'*40}},{'parents':[{'sha':'9'*40},{'sha':HEAD}]},{'sha':HEAD}):
            with self.assertRaises(ValueError):r.observe_native_merge(p,pr=pr,commit={**commit,**bad},main_sha=merged)
        with self.assertRaises(ValueError):r.observe_native_merge(p,pr=pr,commit=commit,main_sha=BASE)
        with self.assertRaises(ValueError):r.observe_native_merge(p,pr={**pr,'merged':False},commit=commit,main_sha=merged)

    def test_no_deploy_request_for_unverified_merge_or_other_pages_project(self):
        p,pr,checks=self.fixture(); merged='8'*40;pr.update(state='closed',merged=True,merge_commit_sha=merged)
        commit={'sha':merged,'tree':{'sha':TREE},'parents':[{'sha':BASE},{'sha':HEAD}]}
        evidence=r.observe_native_merge(p,pr=pr,commit=commit,main_sha=merged)
        deployed_build='6'*64
        archive={'code_sha':merged,'build_sha256':deployed_build,'source':p['source'],'tree_sha':TREE,'artifact_id':1234,'publication_manifest_sha256':'5'*64}
        dp=r.deployment_proposal(p,merge=evidence,archive=archive,main_sha=merged)
        run,reviews,env=approval(p);run.update(head_sha=merged,display_title='kesher-article-deploy:'+digest(dp))
        receipt=r.verify_deployment_approval(dp,run=run,reviews=reviews,environment=env,expected_run_id=123)
        request=r.prepare_pages_request(p,merge=evidence,main_sha=merged,archive=archive,deployment_review=receipt)
        self.assertEqual(request['code_sha'],merged);self.assertEqual(request['project_id'],r.PROJECT_ID)
        self.assertEqual(request['marker'],'kesher-article-only:'+digest(dp));self.assertEqual(request['build_sha256'],deployed_build)
        for changed in ({'merge_sha':BASE},{'proposal_sha256':'9'*64},{'contract_complete':True}):
            with self.assertRaises(ValueError):r.prepare_pages_request(p,merge={**evidence,**changed},main_sha=merged,archive=archive,deployment_review=receipt)
        with self.assertRaises(ValueError):r.prepare_pages_request(p,merge=evidence,main_sha=merged,archive={**archive,'build_sha256':'9'*64},deployment_review=receipt)
        with self.assertRaises(ValueError):r.prepare_pages_request({**p,'cloudflare_project_id':'other'},merge=evidence,main_sha=merged,archive=archive,deployment_review=receipt)
        with self.assertRaises(ValueError):r.verify_deployment_approval(dp,run={**run,'head_sha':BASE},reviews=reviews,environment=env,expected_run_id=123)
        with self.assertRaises(ValueError):r.prepare_pages_request(p,merge=evidence,main_sha=merged,archive=archive,deployment_review=None)


class NativeCasJournalReviewTests(unittest.TestCase):
    def fixture(self):
        from scripts.kesher_runtime import article_release_cas_review as c
        p=proposal()
        doc={'schema':c.SCHEMA,'repo':c.REPO,'policy_sha256':p['policy_sha256'],
             'epoch':'review-epoch','entries':{}}
        req={'method':'PUT','path':'/repos/'+c.REPO+'/pulls/1545/merge',
             'body':{'sha':HEAD,'merge_method':'merge'}}
        args={'epoch':'review-epoch','main_sha':BASE,'run':'123:1'}
        return c,p,doc,req,args

    def test_claim_cannot_be_reopened_by_changed_proposal_or_run(self):
        c,p,doc,req,args=self.fixture()
        decision,planned=c.reserve_review_claim(doc,p,'merge',req,**args)
        self.assertEqual(decision,'CLAIM_REQUIRED')
        self.assertEqual(doc['entries'],{})
        self.assertEqual(c.reserve_review_claim(planned,p,'merge',req,**{**args,'run':'124:1'}),
                         ('OBSERVE_ONLY',planned))
        with self.assertRaisesRegex(ValueError,'ARTICLE_PRIOR_INTENT_UNRESOLVED'):
            c.reserve_review_claim(planned,{**p,'hero_sha256':'9'*64},'merge',req,**args)
        with self.assertRaisesRegex(ValueError,'ARTICLE_DEPLOY_ADAPTER_NOT_ADMITTED'):
            c.reserve_review_claim(planned,p,'deploy',req,**args)
        with self.assertRaisesRegex(ValueError,'ARTICLE_JOURNAL_RUN_OR_BASE_INVALID'):
            c.reserve_review_claim(doc,p,'merge',req,**{**args,'run':'123:2'})
        with self.assertRaisesRegex(ValueError,'ARTICLE_JOURNAL_REQUEST_INVALID'):
            c.reserve_review_claim(doc,p,'merge',{**req,'path':'/repos/other/repo/pulls/1/merge'},**args)

    def test_cas_is_atomic_and_rejects_other_tree_changes(self):
        c,p,doc,req,args=self.fixture()
        _,planned=c.reserve_review_claim(doc,p,'merge',req,**args)
        from scripts.kesher_runtime.identity import canonical_json
        def tree(value,sha):
            return {'sha':sha,'truncated':False,'tree':[
                {'path':c.PATH,'type':'blob','mode':'100644',
                 'sha':c._git_blob((canonical_json(value)+'\n').encode())},
                {'path':'other.json','type':'blob','mode':'100644','sha':'7'*40}]}
        state='5'*40; old=tree(doc,'6'*40); new=tree(planned,'8'*40)
        commit={'sha':'9'*40,'parents':[{'sha':state}],'tree':{'sha':new['sha']}}
        old_commit={'sha':state,'tree':{'sha':old['sha']}}
        params=dict(document=doc,proposed=planned,proposal=p,request=req,repo_id='fixture',
                    state_sha=state,old_commit=old_commit,new_commit=commit,old_tree=old,new_tree=new,**args)
        result=c.prepare_ref_cas(**params)
        self.assertEqual(result['query'],c.UPDATE_REFS)
        updates=result['variables']['input']['refUpdates']
        self.assertEqual(updates,[{'name':'refs/heads/main','beforeOid':BASE,'afterOid':BASE,'force':False},
                                   {'name':'refs/heads/'+c.REF,'beforeOid':state,'afterOid':commit['sha'],'force':False}])
        bad={**new,'tree':[new['tree'][0],{**new['tree'][1],'sha':'0'*40}]}
        with self.assertRaisesRegex(ValueError,'ARTICLE_STATE_OTHER_PATH_CHANGED'):
            c.prepare_ref_cas(**{**params,'new_tree':bad})
        with self.assertRaisesRegex(ValueError,'ARTICLE_STATE_OLD_COMMIT_MISMATCH'):
            c.prepare_ref_cas(**{**params,'old_commit':{**old_commit,'tree':{'sha':'0'*40}}})
        empty={**new,'tree':new['tree']+[{'path':'unexpected-empty','type':'tree','mode':'040000','sha':'1'*40}]}
        with self.assertRaisesRegex(ValueError,'ARTICLE_STATE_OTHER_PATH_CHANGED'):
            c.prepare_ref_cas(**{**params,'new_tree':empty})
        with self.assertRaisesRegex(ValueError,'ARTICLE_STATE_TREE_INCOMPLETE'):
            c.prepare_ref_cas(**{**params,'new_tree':{**new,'truncated':True}})
        with self.assertRaisesRegex(ValueError,'ARTICLE_STATE_COMMIT_PARENT_CHANGED'):
            c.prepare_ref_cas(**{**params,'new_commit':{**commit,'parents':[{'sha':BASE}]}})
        with self.assertRaisesRegex(ValueError,'ARTICLE_JOURNAL_RUN_OR_BASE_INVALID'):
            c.prepare_ref_cas(**{**params,'main_sha':HEAD})
        with self.assertRaisesRegex(ValueError,'ARTICLE_JOURNAL_TRANSITION_INVALID'):
            c.prepare_ref_cas(**{**params,'proposed':doc})


class NativeJournalPersistenceTests(unittest.TestCase):
    def fixture(self):
        import base64
        from scripts.kesher_runtime import article_release_cas_review as c
        from scripts.kesher_runtime.article_release_journal_review import NativeReviewJournal
        from scripts.kesher_runtime.identity import canonical_json
        p=proposal()
        doc={'schema':c.SCHEMA,'repo':c.REPO,'policy_sha256':POLICY,'epoch':'review-epoch','entries':{}}
        request={'method':'PUT','path':'/repos/'+c.REPO+'/pulls/1545/merge',
                 'body':{'sha':HEAD,'merge_method':'merge'}}
        class FakeGit:
            def __init__(self):
                self.api='/repos/'+c.REPO
                self.refs={'main':BASE,c.REF:'5'*40}
                self.blobs={};self.trees={};self.commits={};self.writes=[]
                self.mode='ok';self.fail_readback=False
                raw=(canonical_json(doc)+'\n').encode()
                b=c._git_blob(raw);self.blobs[b]=raw
                self.trees['6'*40]={'sha':'6'*40,'truncated':False,'tree':[
                    {'path':c.PATH,'mode':'100644','type':'blob','sha':b},
                    {'path':'other.json','mode':'100644','type':'blob','sha':'7'*40}]}
                self.commits['5'*40]={'sha':'5'*40,'tree':{'sha':'6'*40},'parents':[]}
            def request(self,method,path,body=None):
                from copy import deepcopy
                if method=='GET':
                    if path==self.api:return {'full_name':c.REPO,'node_id':'fixture'}
                    if '/git/ref/heads/' in path:
                        name=path.split('/git/ref/heads/')[1]
                        return {'ref':'refs/heads/'+name,'object':{'type':'commit','sha':self.refs[name]}}
                    if '/git/commits/' in path:return deepcopy(self.commits[path.rsplit('/',1)[1]])
                    if '/git/trees/' in path:return deepcopy(self.trees[path.rsplit('/',1)[1].split('?')[0]])
                    if '/git/blobs/' in path:
                        b=path.rsplit('/',1)[1];raw=self.blobs[b]
                        return {'sha':b,'size':len(raw),'encoding':'base64','content':base64.b64encode(raw).decode()}
                    raise AssertionError(path)
                self.writes.append((method,path,body))
                if path.endswith('/git/blobs'):
                    raw=base64.b64decode(body['content']);b=c._git_blob(raw);self.blobs[b]=raw;return {'sha':b}
                if path.endswith('/git/trees'):
                    tree=deepcopy(self.trees[body['base_tree']]);tree['sha']='8'*40
                    tree['tree'][0]=deepcopy(body['tree'][0]);self.trees[tree['sha']]=tree
                    if self.mode=='other-tree':tree['tree'][1]['sha']='0'*40
                    return {'sha':tree['sha']}
                if path.endswith('/git/commits'):
                    sha='9'*40
                    self.commits[sha]={'sha':sha,'tree':{'sha':body['tree']},'parents':[{'sha':x} for x in body['parents']]}
                    if self.mode=='pre-cas-drift':self.refs['main']=HEAD
                    return {'sha':sha}
                if path=='/graphql':
                    from scripts.kesher_runtime.github import GitHubError
                    args=body['variables']['input']
                    assert body['query']==c.UPDATE_REFS
                    for x in args['refUpdates']:
                        if self.refs[x['name'].removeprefix('refs/heads/')]!=x['beforeOid']:
                            return {'errors':[{'message':'stale'}]}
                    if self.mode=='reject':return {'errors':[{'message':'conflict'}]}
                    for x in args['refUpdates']:self.refs[x['name'].removeprefix('refs/heads/')]=x['afterOid']
                    if self.mode=='lost':raise GitHubError(None,'lost',uncertain=True)
                    if self.mode=='bad-ack':return {'data':{'updateRefs':{'clientMutationId':'wrong'}}}
                    if self.mode=='readback-drift':self.refs[c.REF]='5'*40
                    return {'data':{'updateRefs':{'clientMutationId':args['clientMutationId']}}}
                raise AssertionError(path)
        g=FakeGit();guard=Mock(return_value=None)
        store=NativeReviewJournal(g,access_guard=guard,policy_sha=POLICY,epoch='review-epoch')
        return c,p,request,g,guard,store

    def test_native_commit_cas_and_observe_only_after_restart(self):
        c,p,request,g,guard,store=self.fixture()
        loaded=store.load(main_sha=BASE)
        self.assertEqual(g.writes,[])
        outcome,saved=store.claim(loaded,p,request,run='123:1')
        self.assertEqual(outcome,'CLAIMED_REVIEW_ONLY')
        self.assertEqual(saved.state_sha,'9'*40)
        self.assertEqual([x[1].rsplit('/',1)[1] for x in g.writes],['blobs','trees','commits','graphql'])
        self.assertEqual(saved.document['entries'][p['source']['slug']]['merge']['run'],'123:1')
        from scripts.kesher_runtime.article_release_journal_review import NativeReviewJournal
        restarted=NativeReviewJournal(g,access_guard=guard,policy_sha=POLICY,epoch='review-epoch')
        observed=restarted.load(main_sha=BASE)
        self.assertEqual(restarted.claim(observed,p,request,run='124:1'),('OBSERVE_ONLY',saved))
        self.assertEqual(len(g.writes),4)

    def test_missing_bootstrap_guard_and_noncanonical_bytes_refuse_without_writes(self):
        c,p,request,g,guard,store=self.fixture()
        guard.side_effect=ValueError('access refused')
        with self.assertRaisesRegex(ValueError,'access refused'):store.load(main_sha=BASE)
        self.assertEqual(g.writes,[])
        guard.side_effect=None
        tree=g.trees['6'*40]
        item=tree['tree'].pop(0)
        with self.assertRaisesRegex(ValueError,'NOT_BOOTSTRAPPED'):store.load(main_sha=BASE)
        tree['tree'].insert(0,item)
        raw=g.blobs[item['sha']]+b' '
        item['sha']=c._git_blob(raw);g.blobs[item['sha']]=raw
        with self.assertRaisesRegex(ValueError,'NONCANONICAL'):store.load(main_sha=BASE)
        self.assertEqual(g.writes,[])

    def test_lost_acknowledgement_never_resends_claim(self):
        from scripts.kesher_runtime.github import GitHubError
        for mode in ('lost','bad-ack'):
            c,p,request,g,guard,store=self.fixture()
            g.mode=mode
            with self.assertRaises(GitHubError) as caught:store.claim(store.load(main_sha=BASE),p,request,run='123:1')
            self.assertTrue(caught.exception.uncertain)
            observed=store.load(main_sha=BASE)
            self.assertEqual(store.claim(observed,p,request,run='124:1')[0],'OBSERVE_ONLY')
            self.assertEqual(sum(x[1]=='/graphql' for x in g.writes),1)

    def test_stale_or_altered_claim_never_produces_success(self):
        from scripts.kesher_runtime.state import StateConflict
        for mode,exception,expected,cas in (
            ('pre-cas-drift',StateConflict,'PRE_CAS_DRIFT',0),
            ('other-tree',ValueError,'OTHER_PATH_CHANGED',0),
            ('reject',StateConflict,'CAS_REJECTED',1),
            ('readback-drift',StateConflict,'READBACK_CHANGED',1)):
            c,p,request,g,guard,store=self.fixture();g.mode=mode
            with self.assertRaisesRegex(exception,expected):store.claim(store.load(main_sha=BASE),p,request,run='123:1')
            self.assertEqual(sum(x[1]=='/graphql' for x in g.writes),cas)


class NativeGatewayIntegrationTests(unittest.TestCase):
    def fixture(self):
        from scripts.kesher_runtime import article_release_gateway_review as a
        c,p,request,g,guard,store=NativeJournalPersistenceTests().fixture()
        gateway=a.ArticleReleaseAdmission(g, Mock(), access_guard=guard,
            policy_sha=POLICY, epoch='review-epoch',root=Path('.'),
            verifier=Path('v'),anchors=Path('a'),check_app_id=42)
        pid=digest(p)
        def report(run=123):
            return {'proposal_sha256':pid,'approval':{'proposal_sha256':pid,
                'run_id':run,'run_attempt':1,'environment':r.ENVIRONMENT,'review_only':True},
                'request':request,'firefly_evidence_sha256':p['firefly_evidence_sha256'],
                'publication_authorized':False,'contract_complete':False,'review_only':True}
        return a,c,p,request,g,guard,gateway,report

    def test_real_journal_claim_after_native_admission_then_observe_only(self):
        a,c,p,request,g,guard,gateway,report=self.fixture()
        with patch.object(a,'observe_native_admission',side_effect=lambda *x,**kw:report(kw['expected_run_id'])) as observer:
            result=gateway.prepare_merge_claim(p,run_id=123)
            self.assertEqual(result['status'],'CLAIMED_REVIEW_ONLY')
            self.assertFalse(result['publication_authorized'])
            self.assertEqual(result['state_sha'],'9'*40)
            self.assertEqual(observer.call_count,2)
            self.assertEqual(gateway.prepare_merge_claim(p,run_id=124)['status'],'OBSERVE_ONLY')
            self.assertEqual(observer.call_count,3)
        self.assertEqual(len(g.writes),4)
        self.assertFalse(any(x[0]=='PUT' or '/deployments' in x[1] for x in g.writes))

    def test_native_denial_or_changed_receipt_cannot_claim(self):
        a,c,p,request,g,guard,gateway,report=self.fixture()
        with patch.object(a,'observe_native_admission',side_effect=ValueError('native refusal')):
            with self.assertRaisesRegex(ValueError,'native refusal'):gateway.prepare_merge_claim(p,run_id=123)
        with patch.object(a,'observe_native_admission',return_value=report(124)):
            with self.assertRaisesRegex(ValueError,'ADMISSION_BINDING_CHANGED'):gateway.prepare_merge_claim(p,run_id=123)
        self.assertEqual(g.writes,[])

    def test_postclaim_denial_preserves_claim_no_replay(self):
        a,c,p,request,g,guard,gateway,report=self.fixture()
        with patch.object(a,'observe_native_admission',side_effect=[report(),ValueError('review revoked')]):
            with self.assertRaisesRegex(ValueError,'review revoked'):gateway.prepare_merge_claim(p,run_id=123)
        self.assertEqual(g.refs[c.REF],'9'*40)
        with patch.object(a,'observe_native_admission',return_value=report(124)):
            self.assertEqual(gateway.prepare_merge_claim(p,run_id=124)['status'],'OBSERVE_ONLY')
        self.assertEqual(sum(x[1]=='/graphql' for x in g.writes),1)

    def test_reconcile_reads_actual_merge_and_never_sends(self):
        a,c,p,request,g,guard,gateway,report=self.fixture()
        p['pr_body_sha256']=digest('exact')
        with self.assertRaisesRegex(ValueError,'NO_EXACT_INTENT'):gateway.reconcile_merge(p)
        with patch.object(a,'observe_native_admission',side_effect=lambda *x,**kw:{**report(kw['expected_run_id']),
            'proposal_sha256':digest(p),'approval':{**report(kw['expected_run_id'])['approval'],'proposal_sha256':digest(p)}}):
            gateway.prepare_merge_claim(p,run_id=123)
        original=g.request
        pr={'number':1545,'state':'open','merged':False,'body':'exact',
            'base':{'ref':'main','sha':BASE,'repo':{'full_name':r.REPO}},
            'head':{'ref':'content/kesher-family','sha':HEAD,'repo':{'full_name':r.REPO}}}
        def read(method,path,body=None):
            if method=='GET' and path.endswith('/pulls/1545'):return pr
            return original(method,path,body)
        g.request=read
        self.assertEqual(gateway.reconcile_merge(p)['status'],'OBSERVE_ONLY')
        merged='4'*40
        pr.update(state='closed',merged=True,merge_commit_sha=merged)
        g.refs['main']=merged
        g.commits[merged]={'sha':merged,'tree':{'sha':TREE},'parents':[{'sha':BASE},{'sha':HEAD}]}
        proof=gateway.reconcile_merge(p)
        self.assertEqual(proof['status'],'MERGE_OBSERVED_REVIEW_ONLY')
        self.assertFalse(proof['publication_authorized'])
        self.assertFalse(proof['contract_complete'])
        g.commits[merged]['tree']['sha']='0'*40
        with self.assertRaisesRegex(ValueError,'MERGED_TREE_OR_MAIN_CHANGED'):gateway.reconcile_merge(p)
        self.assertEqual(len(g.writes),4)


class ArticleDeploySeparationTests(unittest.TestCase):
    def test_article_deploy_admission_does_not_depend_on_media(self):
        from scripts.kesher_runtime import article_release_gateway_review as g
        from scripts.kesher_runtime.deployment_artifact import COMPATIBILITY
        p=proposal()
        p.update(cloudflare_account_id='a'*32,cloudflare_project_id=r.PROJECT_ID)
        main='8'*40
        merge={'proposal_sha256':digest(p),'merge_sha':main,'tree_sha':TREE,
            'public_article_verified':False,'contract_complete':False,'review_only':True}
        archive={'code_sha':main,'tree_sha':TREE,'source':p['source'],'artifact_id':52,
                 'build_sha256':'6'*64,'publication_manifest_sha256':'5'*64}
        dp=r.deployment_proposal(p,merge=merge,archive=archive,main_sha=main)
        run,reviews,env=approval(p)
        run.update(head_sha=main,display_title='kesher-article-deploy:'+digest(dp))
        github=Mock()
        def read(method,path):
            self.assertEqual(method,'GET')
            return reviews if path.endswith('/approvals') else env if '/environments/' in path else run
        github.request.side_effect=read
        pages=Mock(account_id='a'*32)
        pages.project.return_value={'id':r.PROJECT_ID,'name':r.PROJECT,
                                    'production_branch':'main','compatibility':COMPATIBILITY}
        gateway=g.ArticleReleaseAdmission(github,pages,access_guard=lambda **kw:None,
            policy_sha=POLICY,epoch='review-epoch',root=Path('.'),verifier=Path('v'),
            anchors=Path('a'),check_app_id=42)
        observed={'status':'MERGE_OBSERVED_REVIEW_ONLY','merge':merge,'state_sha':'9'*40,
                  'publication_authorized':False,'contract_complete':False,'review_only':True}
        with patch.object(gateway,'reconcile_merge',return_value=observed), \
             patch.object(g,'verify_native_build_archive',return_value=archive) as verify:
            result=gateway.prepare_deployment_review(p,artifact_id=52,run_id=123,download=Mock())
            self.assertEqual(result['status'],'DEPLOY_ADMISSION_REVIEW_ONLY')
            self.assertFalse(result['media_required'])
            self.assertFalse(result['publication_authorized'])
            self.assertFalse(result['contract_complete'])
            self.assertEqual(result['request']['marker'],'kesher-article-only:'+digest(dp))
            verify.assert_called_once()
            pages.create.assert_not_called()
            pages.upload_assets.assert_not_called()
            with patch.object(gateway,'reconcile_merge',side_effect=[observed,{**observed,'state_sha':'0'*40}]):
                with self.assertRaisesRegex(Exception,'ARTICLE_DEPLOY_ADMISSION_DRIFT'):
                    gateway.prepare_deployment_review(p,artifact_id=52,run_id=123,download=Mock())
            with patch.object(gateway,'reconcile_merge',return_value={'status':'OBSERVE_ONLY'}):
                with self.assertRaisesRegex(ValueError,'ARTICLE_DEPLOY_REQUIRES_OBSERVED_MERGE'):
                    gateway.prepare_deployment_review(p,artifact_id=52,run_id=123,download=Mock())
        pages.create.assert_not_called()

    def test_archive_bytes_and_both_canonical_route_layouts(self):
        import hashlib
        import json
        import zipfile
        from scripts.kesher_runtime import deployment_artifact as a
        from scripts.kesher_runtime.article_release_gateway_review import verify_native_build_archive
        from scripts.kesher_runtime.identity import canonical_json
        def sha(data):
            return hashlib.sha256(data).hexdigest()
        p=proposal()
        main='8'*40
        hero=b'fixture hero bytes'
        p['hero_sha256']=sha(hero)
        slug=p['source']['slug']
        hero_path='/images/generated/blog/'+slug+'.jpg'
        routes=['dist/blog/'+slug+'/index.html','dist/blog/'+slug+'.html']
        manifest_path='dist/.well-known/kesher-publication.json'
        for layout in ([routes[0]], [routes[1]], routes, []):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as td:
                root=Path(td)
                zipped=root/'artifact.zip'
                html=b'<html>article fixture</html>'
                files={name:b'fixture' for name in a.REQUIRED}
                files.update({name:html for name in layout})
                files['dist'+hero_path]=hero
                files[manifest_path]=json.dumps({'schema_version':1,'deploy_sha':main,
                    'articles':{slug:{'identity':p['source'],'hero':{'path':hero_path,
                    'sha256':sha(hero)},'html_sha256':sha(html)}}}).encode()
                desc={'schema_version':1,'repository':r.REPO,'code_sha':main,
                      'source':p['source'],'compatibility':a.COMPATIBILITY,
                      'files':{name:{'size':len(data),'sha256':sha(data)}
                               for name,data in files.items()}}
                with zipfile.ZipFile(zipped,'w') as z:
                    z.writestr('deployment.json',canonical_json(desc))
                    for name,data in files.items():z.writestr(name,data)
                raw=zipped.read_bytes()
                metadata={'id':52,'name':'kesher-article-build-'+digest(p),'expired':False,
                    'size_in_bytes':len(raw),'digest':'sha256:'+sha(raw),
                    'workflow_run':{'id':777,'repository_id':100,'head_repository_id':100,
                                    'head_sha':main,'head_branch':'main'}}
                run={'id':777,'run_attempt':1,'head_sha':main,'head_branch':'main',
                    'event':'workflow_dispatch','path':r.WORKFLOW,
                    'display_title':'kesher-article-build:'+digest(p),
                    'status':'completed','conclusion':'success',
                    'repository':{'id':100},'head_repository':{'id':100}}
                github=Mock()
                def read(method,path):
                    self.assertEqual(method,'GET')
                    if path=='/repos/'+r.REPO:return {'full_name':r.REPO,'id':100}
                    if path.endswith('/artifacts/52'):return metadata
                    if path.endswith('/runs/777/attempts/1'):return run
                    raise AssertionError(path)
                github.request.side_effect=read
                def download(artifact_id,target):
                    self.assertEqual(artifact_id,52)
                    target.write_bytes(raw)
                args=dict(github=github,merged_sha=main,artifact_id=52,download=download)
                if len(layout)==1:
                    result=verify_native_build_archive(p,**args)
                    self.assertEqual(result['build_sha256'],digest(desc))
                    self.assertEqual(result['publication_manifest_sha256'],sha(files[manifest_path]))
                    self.assertEqual(result['source'],p['source'])
                    metadata['digest']='sha256:'+'0'*64
                    with self.assertRaisesRegex(ValueError,'ARTICLE_BUILD_SERVICE_DIGEST_MISMATCH'):
                        verify_native_build_archive(p,**args)
                else:
                    with self.assertRaisesRegex(ValueError,'ARTICLE_BUILD_RENDER_OR_HERO_MISMATCH'):
                        verify_native_build_archive(p,**args)

    def test_native_archive_rejects_wrong_repository_before_download(self):
        from scripts.kesher_runtime.article_release_gateway_review import verify_native_build_archive
        p=proposal(); github=Mock(); download=Mock()
        github.request.side_effect=[{'full_name':r.REPO,'id':100},
            {'id':52,'name':'kesher-article-build-'+digest(p),'expired':False,
             'size_in_bytes':123,'digest':'sha256:'+'1'*64,
             'workflow_run':{'id':777,'repository_id':101,'head_repository_id':101,
                             'head_sha':'8'*40,'head_branch':'main'}}]
        with self.assertRaisesRegex(ValueError,'ARTICLE_BUILD_ARTIFACT_IDENTITY_INVALID'):
            verify_native_build_archive(p,github=github,merged_sha='8'*40,
                                        artifact_id=52,download=download)
        download.assert_not_called()



class PrePrSnapshotReviewTests(unittest.TestCase):
    def fixture(self):
        from scripts.kesher_cloud_article_generator import compute_article_sha256
        from scripts.kesher_runtime.identity import SourceIdentity
        post={'id':'pacifier-weaning-age-four','slug':'pacifier-weaning-age-four',
              'title':'גמילה ממוצץ בגיל ארבע','date':'2026-12-03','excerpt':'תקציר',
              'category':'הדרכת הורים',
              'content':'<p>גמילה ממוצץ בגיל ארבע</p>','controllerManaged':True}
        source=SourceIdentity(post['date'],post['slug'],compute_article_sha256(post))
        run={'id':123,'run_attempt':1,'path':'.github/workflows/kesher-publish-request.yml',
             'head_branch':'main','head_sha':BASE,'event':'workflow_dispatch',
             'status':'completed','conclusion':'success','repository':{'full_name':r.REPO},
             'head_repository':{'full_name':r.REPO}}
        receipt={'request_root':'123','request_issue':'','recovery_attempt':0,'action':'run_now',
                 'slot':source.slot,'slug':source.slug,'source_sha256':source.content_sha256,
                 'article_url':'https://kesher.saharoni.com/blog/'+source.slug,
                 'branch':'content/kesher-'+source.slug+'-'+source.content_sha256[:12],
                 'phase':'pre_pr_image_hold','status':'editorial_candidate_ready_image_authority_required',
                 'hero_status':'pre_pr_image_verification_required','stage_only':True,'dry_run':False,
                 'snapshot_only':True,'requires_revalidation_before_consumption':True,
                 'contract_complete':False,'publication_authorized':False,
                 'title':post['title'],'candidate_post':post}
        args=dict(run=run,source=source,snapshot_sha256=digest(post),reviewed_run_sha=BASE,
                  expected_run_id=123,catalog=[])
        return receipt,args

    def test_exact_snapshot_only_and_quality_checks(self):
        receipt,args=self.fixture()
        with patch('scripts.kesher_cloud_article_generator.validate_article_candidate') as validate, patch('scripts.kesher_editorial_quality.candidate_errors',return_value=[]) as quality:
            report=r.verify_pre_pr_snapshot(receipt,**args)
            self.assertEqual(report['status'],'PRE_PR_SNAPSHOT_REVALIDATED_REVIEW_ONLY')
            self.assertIs(report['publication_authorized'],False)
            self.assertIs(report['contract_complete'],False)
            self.assertNotIn(args['source'].slug,r.SCOPE.values())
            validate.assert_called_once_with(receipt['candidate_post'])
            quality.assert_called_once_with(receipt['candidate_post'],[])

    def daily_fixture(self):
        receipt, args = self.fixture()
        receipt.update(action='daily', trend_brief_issue=1586)
        args['run']['display_title'] = 'Kesher Publish (daily) - ' + args['source'].slot
        args['daily_trend_issue'] = {
            'number': 1586, 'title': '[TrendBrief] ' + args['source'].slot,
            'state': 'open', 'author_association': 'OWNER',
            'user': {'login': 'yanivsa'},
        }
        return receipt, args

    def test_daily_snapshot_requires_matching_owner_trend_and_full_post(self):
        receipt, args = self.daily_fixture()
        original = {**receipt['candidate_post'], 'imageAlt': 'תיאור תמונה'}
        with patch('scripts.kesher_daily_trend.parse_issue', return_value=original) as parse, \
             patch('scripts.kesher_cloud_article_generator.validate_article_candidate'), \
             patch('scripts.kesher_editorial_quality.candidate_errors', return_value=[]):
            report = r.verify_pre_pr_snapshot(receipt, **args)
            parse.assert_called_once_with(args['daily_trend_issue'], args['source'].slot, [])
            self.assertIs(report['publication_authorized'], False)
            self.assertIs(report['contract_complete'], False)
            self.assertIn('imageAlt', original)
        with patch('scripts.kesher_daily_trend.parse_issue',
                   return_value={**original, 'category': 'ייעוץ זוגי'}):
            with self.assertRaisesRegex(ValueError, 'ARTICLE_SNAPSHOT_DAILY_TREND_CHANGED'):
                r.verify_pre_pr_snapshot(receipt, **args)

    def test_daily_snapshot_refuses_missing_wrong_or_non_owner_trend(self):
        receipt, args = self.daily_fixture()
        issue = args['daily_trend_issue']
        for wrong in (None, {**issue, 'number': 1585},
                      {**issue, 'number': True}, {**issue, 'pull_request': {}}):
            with self.assertRaisesRegex(ValueError, 'ARTICLE_SNAPSHOT_DAILY_TREND_IDENTITY_MISMATCH'):
                r.verify_pre_pr_snapshot(receipt, **{**args, 'daily_trend_issue': wrong})
        with self.assertRaisesRegex(ValueError, 'ARTICLE_SNAPSHOT_DAILY_TREND_IDENTITY_MISMATCH'):
            r.verify_pre_pr_snapshot(receipt, **{**args, 'run': {
                **args['run'], 'display_title': 'Kesher Publish (run_now)'}})
        with self.assertRaisesRegex(ValueError, 'TREND_ISSUE_OWNER'):
            r.verify_pre_pr_snapshot(receipt, **{**args, 'daily_trend_issue': {
                **issue, 'author_association': 'MEMBER'}})
        with self.assertRaisesRegex(ValueError, 'ARTICLE_SNAPSHOT_DAILY_TREND_IDENTITY_MISMATCH'):
            r.verify_pre_pr_snapshot({**receipt, 'action': 'run_now'}, **args)

    def test_native_snapshot_reader_uses_real_archive_and_exact_run(self):
        import hashlib
        import io
        import json
        import zipfile
        from scripts.kesher_runtime.article_release_gateway_review import read_native_pre_pr_snapshot
        for daily in (False, True):
            with self.subTest(daily=daily):
                receipt, args = self.daily_fixture() if daily else self.fixture()
                issue = args.pop('daily_trend_issue', None)
                run = args.pop('run')
                for key in ('repository', 'head_repository'):
                    run[key]['id'] = 100
                archive = io.BytesIO()
                with zipfile.ZipFile(archive, 'w') as zipped:
                    zipped.writestr('kesher-publish-result.json', json.dumps(receipt))
                raw = archive.getvalue()
                metadata = {'id': 52, 'name': 'kesher-publish-result-123',
                    'expired': False, 'size_in_bytes': len(raw),
                    'digest': 'sha256:' + hashlib.sha256(raw).hexdigest(),
                    'workflow_run': {'id': 123, 'repository_id': 100,
                        'head_repository_id': 100, 'head_sha': BASE, 'head_branch': 'main'}}
                github = Mock()
                def read(method, path):
                    self.assertEqual(method, 'GET')
                    if path == '/repos/' + r.REPO:
                        return {'id': 100, 'full_name': r.REPO}
                    if path.endswith('/artifacts/52'):
                        return metadata
                    if path.endswith('/runs/123/attempts/1'):
                        return run
                    if daily and path.endswith('/issues/1586'):
                        return issue
                    raise AssertionError(path)
                github.request.side_effect = read
                download = Mock(side_effect=lambda artifact_id, target: target.write_bytes(raw))
                native_args = dict(github=github, download=download, artifact_id=52, **args)
                with patch('scripts.kesher_daily_trend.parse_issue', return_value=receipt['candidate_post']), \
                     patch('scripts.kesher_cloud_article_generator.validate_article_candidate'), \
                     patch('scripts.kesher_editorial_quality.candidate_errors', return_value=[]):
                    result = read_native_pre_pr_snapshot(**native_args)
                    self.assertEqual(result['candidate_post'], receipt['candidate_post'])
                    self.assertIs(result['review']['publication_authorized'], False)
                    self.assertIs(result['review']['contract_complete'], False)
                    download.assert_called_once()
                    metadata['workflow_run']['repository_id'] = 101
                    with self.assertRaisesRegex(ValueError, 'ARTICLE_SNAPSHOT_ARTIFACT_IDENTITY_INVALID'):
                        read_native_pre_pr_snapshot(**native_args)
                    self.assertEqual(download.call_count, 1)
                    metadata['workflow_run']['repository_id'] = 100
                    metadata['digest'] = 'sha256:' + '0' * 64
                    with self.assertRaisesRegex(ValueError, 'ARTICLE_SNAPSHOT_SERVICE_DIGEST_MISMATCH'):
                        read_native_pre_pr_snapshot(**native_args)

    def test_pre_pr_stock_preparation_requires_native_snapshot_and_owned_image(self):
        from scripts.kesher_article_contract import article_sha256
        from scripts.kesher_runtime import article_release_gateway_review as gateway

        receipt, args = self.fixture()
        post = receipt['candidate_post']
        source = args['source']
        image_worker = Mock()
        snapshot = {'candidate_post': post, 'review': {'publication_authorized': False}}
        options = {'source': source, 'reviewed_run_sha': args['reviewed_run_sha']}
        with patch.object(gateway, 'read_native_pre_pr_snapshot', return_value=snapshot) as read:
            image_worker.local_fallback.return_value = None
            result = gateway.prepare_native_pre_pr_stock_image(image_worker=image_worker, **options)
            self.assertEqual(result['image_status'], 'NO_ELIGIBLE_OWNED_IMAGE')
            image_worker.v3.prepare_image_attachment.assert_not_called()
            read.assert_called_once_with(**options)

            candidate = Mock(provider='Local', data=b'fixture')
            image_worker.local_fallback.return_value = candidate
            evidence = {'Image Article ID': source.slug,
                        'Image Article SHA-256': article_sha256(post)}
            image_worker.v3.prepare_image_attachment.return_value = (
                post, 'public/images/fixture.jpg', evidence)
            result = gateway.prepare_native_pre_pr_stock_image(image_worker=image_worker, **options)
            self.assertEqual(result['image_status'], 'OWNED_IMAGE_PREPARED_REVIEW_ONLY')
            self.assertEqual(result['image_bytes'], b'fixture')
            self.assertIs(result['review']['publication_authorized'], False)

            evidence['Image Article SHA-256'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'ARTICLE_SNAPSHOT_IMAGE_BINDING_MISMATCH'):
                gateway.prepare_native_pre_pr_stock_image(image_worker=image_worker, **options)
        image_worker.reset_mock()
        with patch.object(gateway, 'read_native_pre_pr_snapshot', side_effect=ValueError('invalid snapshot')):
            with self.assertRaisesRegex(ValueError, 'invalid snapshot'):
                gateway.prepare_native_pre_pr_stock_image(image_worker=image_worker, **options)
        image_worker.local_fallback.assert_not_called()

    def test_wrong_run_or_receipt_is_refused(self):
        receipt,args=self.fixture()
        for change in ({'run_attempt':2},{'head_sha':HEAD},{'repository':{'full_name':'other/repo'}},
                       {'head_repository':{'full_name':'other/repo'}},{'status':'in_progress'}):
            with self.assertRaisesRegex(ValueError,'ARTICLE_SNAPSHOT_RUN_MISMATCH'):
                r.verify_pre_pr_snapshot(receipt,**{**args,'run':{**args['run'],**change}})
        for change in ({'request_root':'124'},{'recovery_attempt':True},{'stage_only':False},
                       {'contract_complete':True},{'publication_authorized':True},{'pr_number':1}):
            with self.assertRaisesRegex(ValueError,'ARTICLE_SNAPSHOT_RECEIPT_MISMATCH'):
                r.verify_pre_pr_snapshot({**receipt,**change},**args)

    def test_non_source_metadata_drift_image_claim_and_source_change(self):
        receipt,args=self.fixture()
        original=receipt['candidate_post']
        for change in ({'category':'ייעוץ זוגי'},{'imageAlt':'צילום'},{'date':'2026-12-04'}):
            with self.assertRaisesRegex(ValueError,'ARTICLE_SNAPSHOT_POST_MISMATCH'):
                r.verify_pre_pr_snapshot({**receipt,'candidate_post':{**original,**change}},**args)
        altered={**original,'content':'<p>תוכן אחר</p>'}
        with self.assertRaisesRegex(ValueError,'ARTICLE_SNAPSHOT_SOURCE_CHANGED'):
            r.verify_pre_pr_snapshot({**receipt,'candidate_post':altered},**{**args,'snapshot_sha256':digest(altered)})

    def test_catalog_collision_or_editorial_failure_is_refused(self):
        receipt,args=self.fixture()
        with patch('scripts.kesher_cloud_article_generator.validate_article_candidate'), patch('scripts.kesher_editorial_quality.candidate_errors',return_value=['slug_collision']):
            with self.assertRaisesRegex(ValueError,'ARTICLE_SNAPSHOT_EDITORIAL_HOLD'):
                r.verify_pre_pr_snapshot(receipt,**{**args,'catalog':[receipt['candidate_post']]})
        with patch('scripts.kesher_cloud_article_generator.validate_article_candidate',side_effect=ValueError('ARTICLE_QUALITY_VIOLATIONS')):
            with self.assertRaisesRegex(ValueError,'ARTICLE_QUALITY_VIOLATIONS'):
                r.verify_pre_pr_snapshot(receipt,**args)


class AutomatedQaReviewOnlyTests(unittest.TestCase):
    def inventory(self, p):
        return {'total_count': 1, 'check_runs': [
            {'id': 71, 'name': r.CHECK, 'head_sha': p['head_sha'],
             'app': {'id': 42}, 'external_id': digest(p),
             'status': 'completed', 'conclusion': 'success'}]}

    def test_machine_review_needs_no_per_article_human_approval_but_grants_no_authority(self):
        p = proposal()
        evidence = r.verify_automated_merge_qa(
            p, checks=self.inventory(p), check_app_id=42,
            approved_policy_sha256=POLICY)
        self.assertEqual(evidence['proposal_sha256'], digest(p))
        self.assertEqual(evidence['status'], 'AUTOMATED_QA_EVIDENCE_REVIEW_ONLY')
        self.assertIs(evidence['publication_authorized'], False)
        self.assertIs(evidence['contract_complete'], False)
        run, _, env = approval(p)
        with self.assertRaises(ValueError):
            r.verify_approval(p, run=run, reviews=[], environment=env, expected_run_id=123)

    def test_wrong_app_sha_proposal_or_status_is_rejected(self):
        p = proposal()
        for change in ({'app': {'id': 43}}, {'head_sha': BASE},
                       {'external_id': SOURCE}, {'conclusion': 'neutral'},
                       {'status': 'in_progress'}, {'app': {'id': True}}):
            inv = self.inventory(p)
            inv['check_runs'][0].update(change)
            with self.assertRaisesRegex(ValueError, 'ARTICLE_AUTOMATED_CHECK_NOT_PROVEN'):
                r.verify_automated_merge_qa(p, checks=inv, check_app_id=42,
                                            approved_policy_sha256=POLICY)

    def test_incomplete_or_duplicate_inventory_and_policy_drift_are_rejected(self):
        p = proposal()
        inv = self.inventory(p)
        for bad in ({'total_count': 2, 'check_runs': inv['check_runs']},
                    {'total_count': 2, 'check_runs': inv['check_runs'] * 2},
                    {'total_count': 2, 'check_runs': inv['check_runs'] +
                     [{**inv['check_runs'][0], 'id': 72}]}):
            with self.assertRaises(ValueError):
                r.verify_automated_merge_qa(p, checks=bad, check_app_id=42,
                                            approved_policy_sha256=POLICY)
        with self.assertRaisesRegex(ValueError, 'ARTICLE_AUTOMATED_POLICY_CHANGED'):
            r.verify_automated_merge_qa(p, checks=inv, check_app_id=42,
                                        approved_policy_sha256=SOURCE)

    def test_deploy_needs_separate_exact_postmerge_build_check(self):
        p = proposal()
        p['cloudflare_project_id'] = r.PROJECT_ID
        p['cloudflare_account_id'] = '7' * 32
        main = '8' * 40
        merge = {'proposal_sha256': digest(p), 'merge_sha': main,
                 'tree_sha': p['tree_sha'], 'public_article_verified': False,
                 'contract_complete': False, 'review_only': True}
        archive = {'code_sha': main, 'build_sha256': BUILD, 'source': p['source'],
                   'tree_sha': TREE, 'artifact_id': 123,
                   'publication_manifest_sha256': SOURCE}
        dp = r.deployment_proposal(p, merge=merge, archive=archive, main_sha=main)
        inv = {'total_count': 1, 'check_runs': [
            {'id': 72, 'name': 'article-only-deploy-trusted', 'head_sha': main,
             'app': {'id': 42}, 'external_id': digest(dp),
             'status': 'completed', 'conclusion': 'success'}]}
        args = dict(merge=merge, archive=archive, main_sha=main, checks=inv,
                    check_app_id=42, approved_policy_sha256=POLICY)
        result = r.verify_automated_deploy_qa(p, **args)
        self.assertIs(result['publication_authorized'], False)
        with self.assertRaises(ValueError):
            r.verify_automated_deploy_qa(p, **{**args, 'checks': self.inventory(p)})
        with self.assertRaises(ValueError):
            r.verify_automated_deploy_qa(p, **{**args, 'archive': {
                **archive, 'build_sha256': HERO}})


if __name__=='__main__':unittest.main()
