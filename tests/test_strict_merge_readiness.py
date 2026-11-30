import copy
import unittest
from unittest.mock import Mock, patch
from scripts.kesher_runtime.strict_merge_readiness import inspect_readiness
from scripts.kesher_runtime.identity import digest


class StrictReadinessTests(unittest.TestCase):
    def setUp(self):
        self.base, self.head, self.tree = 'a'*40, 'b'*40, 'c'*40
        self.repo = 'owner/repo'
        self.inputs = dict(validation_base_sha=self.base, pr_head_sha=self.head,
                           pr_number='1', pr_body_sha256=digest('body'))
        self.rows = {
            '/git/ref/heads/main': {'object': {'sha': self.base}},
            '': dict(node_id='repo', archived=False, default_branch='main', allow_merge_commit=True),
            '/branches/main': dict(name='main', protected=True, commit={'sha':self.base}),
            '/branches/main/protection': dict(required_status_checks=dict(strict=True, contexts=['verify'],
                checks=[dict(context='verify',app_id=15368)]), enforce_admins={'enabled':True},
                **{k:{'enabled':False} for k in ('allow_force_pushes','allow_deletions','required_linear_history','lock_branch')}),
            '/rules/branches/main?per_page=100&page=1': [],
            '/pulls/1': dict(number=1,state='open',draft=False,merged=False,title='Publish Kesher article: test',
                body='body', head=dict(sha=self.head,ref='article',repo={'full_name':self.repo}),
                base=dict(sha=self.base,ref='main',repo={'full_name':self.repo})),
            '/git/commits/'+self.head: dict(sha=self.head,tree={'sha':self.tree},parents=[{'sha':self.base}]),
            '/commits/'+self.head+'/check-runs?filter=all&per_page=100&page=1': dict(total_count=1,
                check_runs=[dict(name='verify',id=12,head_sha=self.head,app={'id':15368},status='completed',conclusion='success')]),
        }
        self.github = Mock()
        self.github.request.side_effect = self.get
        self.validation = dict(status='verified',evidence=dict(base_sha=self.base,head_sha=self.head,
            tree_sha=self.tree,pr_number=1,body_sha256=digest('body')))

    def get(self, method, path):
        self.assertEqual(method,'GET')
        return copy.deepcopy(self.rows[path.removeprefix('/repos/'+self.repo)])

    def inspect(self):
        with patch('scripts.kesher_runtime.strict_merge_readiness.validation_for_pr',return_value=self.validation):
            return inspect_readiness(self.github,self.repo,{},'2026-11-30',self.inputs,required_context='verify')

    def test_deterministic_hold_even_when_readbacks_match(self):
        result=self.inspect()
        self.assertEqual(result,self.inspect())
        self.assertEqual(len(result['blockers']),3)
        self.assertFalse(result['native_merge_authorized'])
        self.assertEqual(result['receipt_sha256'],digest({k:v for k,v in result.items() if k!='receipt_sha256'}))

    def test_missing_rules_and_wrong_check(self):
        self.rows['/rules/branches/main?per_page=100&page=1']=None
        self.rows['/branches/main/protection']['required_status_checks']['strict']=False
        self.rows['/commits/'+self.head+'/check-runs?filter=all&per_page=100&page=1']['check_runs'][0]['app']['id']=1
        self.assertTrue({'APPLICABLE_RULES_NOT_EMPTY_OR_UNKNOWN','STRICT_APP_CHECK_POLICY_REQUIRED',
                         'EXACT_REQUIRED_CHECK_NOT_VERIFIED'} <= set(self.inspect()['blockers']))

    def test_parent_and_tree(self):
        self.rows['/git/commits/'+self.head]['parents'].append({'sha':'d'*40})
        self.validation['evidence']['tree_sha']='d'*40
        self.assertTrue({'HEAD_SOLE_PARENT_REQUIRED','EXACT_CANONICAL_CI_REQUIRED'} <= set(self.inspect()['blockers']))

    def test_main_race(self):
        original=self.get
        count=0
        def changed(method,path):
            nonlocal count
            row=original(method,path)
            if path.endswith('/git/ref/heads/main'):
                count+=1
                if count==2: row['object']['sha']='d'*40
            return row
        self.github.request.side_effect=changed
        self.assertIn('READBACK_CHANGED',self.inspect()['blockers'])
