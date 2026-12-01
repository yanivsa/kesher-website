"""Rehearsal-only acceptance: no network or production credentials."""
import tempfile
import unittest
from pathlib import Path
from scripts.kesher_runtime import article_only_release_review as r
from scripts.kesher_runtime.identity import digest

BASE='a'*40; CODE=BASE; HEAD='c'*40; TREE='d'*40; SOURCE='e'*64; HERO='f'*64; POLICY='1'*64; BUILD='2'*64

def proposal():
    return {'schema':'kesher-article-only-review-v1','repo':r.REPO,'policy_sha256':POLICY,'base_sha':BASE,'reviewed_code_sha':CODE,'pr':1545,'head_sha':HEAD,'tree_sha':TREE,'pr_body_sha256':'3'*64,'source':{'type':'source','slot':'2026-11-30','slug':'family-gathering-conflict-children','content_sha256':SOURCE},'hero_sha256':HERO,'build_sha256':BUILD,'cloudflare_project_id':'fixture-project','cloudflare_account_id':'fixture-account'}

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

if __name__=='__main__':unittest.main()
