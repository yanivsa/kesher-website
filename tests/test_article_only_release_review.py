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
    environment={'name':r.ENVIRONMENT,'deployment_branch_policy':{'protected_branches':True,'custom_branch_policies':False},'protection_rules':[{'type':'required_reviewers','prevent_self_review':True,'reviewers':[{'type':'User','reviewer':{'login':'yanivsa'}}]},{'type':'branch_policy'}]}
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


if __name__=='__main__':unittest.main()
