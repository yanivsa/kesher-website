"""Canonical writer creation uses exact durable GitHub receipts; Jules only reads legacy PRs."""
import copy
import json
import unittest
from unittest.mock import Mock, patch

from scripts.kesher_runtime.article_worker import run_article, assert_article_quiescent
from scripts.kesher_runtime.article_quiescence import SOURCE_CONTEXT, canonical_writer_pr
from scripts.kesher_runtime.github import GitHubError, GitHubStateStore
from scripts.kesher_runtime.jules import JulesError
from scripts.kesher_runtime.identity import SlotIdentity
from scripts.kesher_runtime.state import plan_command
from scripts.kesher_runtime.worker import WorkerContext
from scripts.kesher_autonomous_writer import RouterQuotaWait, RouterAuthBlocked
from tests.test_kesher_canonical_state import CODE, DAY, NOW, ContentsServer
from tests.test_kesher_jules_sessions import JulesServer

POST = {'id':'unique-writer-fixture', 'slug':'unique-writer-fixture', 'date':DAY, 'title':'כותרת לדוגמה',
        'category':'הדרכת הורים', 'excerpt':'תקציר בעברית', 'content':'<p>תוכן בעברית</p>'}
SOURCE_SHA = 'd'*64
HEAD = 'a'*40
PR = {'number':42, 'head_sha':HEAD, 'slot':DAY}


class Repository:
    repo = 'yanivsa/kesher-website'
    def __init__(self):
        self.data = {'main_sha': CODE, 'published': [], 'prs': [], 'posts': []}
        self.github = self
        self.reader = self
        self.ref = None
        self.writes = []
        self.lose_pr = False
    def snapshot(self, slot):
        return copy.deepcopy(self.data)
    def content(self, sha, path):
        return json.dumps([])
    def request(self, method, path, body=None, **kwargs):
        if method == 'POST':
            self.writes.append((path, body))
        if '/git/ref/heads/' in path:
            return {'object':{'sha': self.ref}} if self.ref else None
        if method == 'GET' and '/git/commits/' in path:
            return {'tree':{'sha':'b'*40}}
        if path.endswith('/git/blobs'): return {'sha':'c'*40}
        if path.endswith('/git/trees'): return {'sha':'e'*40}
        if path.endswith('/git/commits'): return {'sha':HEAD}
        if path.endswith('/git/refs'):
            self.ref = body['sha']; return {}
        if path.endswith('/pulls'):
            pull = {'number':42, 'state':'open', 'title':body['title'], 'body':body['body'],
                    'head':{'ref':body['head'], 'sha':self.ref, 'repo':{'full_name':self.repo}}, 'base':{'ref':'main'}}
            self.data['prs'] = [{**PR, 'pull':pull}]
            if self.lose_pr:
                raise GitHubError(None, 'lost response', uncertain=True)
            return pull
        raise AssertionError(path)


class ArticleWorkerTests(unittest.TestCase):
    def setUp(self):
        self.target = SlotIdentity(DAY)
        self.server = ContentsServer()
        self.store = GitHubStateStore(self.server, 'yanivsa/kesher-website')
        self.api, self.repo = JulesServer(), Repository()
        self.worker = self.command('create_article')
        self.generate = Mock(return_value=POST)
        self.patches = [patch('scripts.kesher_daily_pipeline.source_metadata', return_value={'content_sha256': SOURCE_SHA}),
                        patch('scripts.kesher_cloud_article_generator.validate_article_candidate'),
                        patch('scripts.kesher_editorial_quality.candidate_errors', return_value=[])]
        for p in self.patches:
            p.start(); self.addCleanup(p.stop)

    def command(self, operation, inputs=None):
        loaded = self.store.load()
        ordinal = len(loaded.state['commands']) + 1
        state, command = plan_command(loaded.state, self.target, operation, ordinal, inputs or {}, code_sha=CODE, now=NOW)
        self.store.save(loaded, state)
        worker = WorkerContext(self.store, command, f'{ordinal}/1', self.target, code_sha=CODE, now=lambda: NOW)
        worker.claim()
        return worker

    def run_once(self, worker=None):
        worker = worker or self.worker
        result = run_article(worker, self.api, self.repo, generate=self.generate)
        worker.finish()
        return result

    def legacy_session(self, state='IN_PROGRESS', outputs=None):
        self.api.rows = [{'title':'Kesher article '+DAY, 'sourceContext':SOURCE_CONTEXT,
                         'name':'sessions/legacy', 'state':state, 'outputs':outputs or []}]

    def test_text_only_creation_and_later_quiescence_without_jules(self):
        result = self.run_once()
        self.assertEqual(result['status'], 'pr_ready')
        self.generate.assert_called_once_with(DAY, existing_posts=[])
        self.assertEqual(self.api.creates, 0)
        self.assertFalse(self.server.document['slots'].get(DAY, {}).get('complete'))
        writes = self.repo.writes
        self.assertEqual(sum(path.endswith('/pulls') for path,_ in writes), 1)
        self.assertEqual(sum(path.endswith('/git/refs') for path,_ in writes), 1)
        tree = next(body for path,body in writes if path.endswith('/git/trees'))
        self.assertEqual([row['path'] for row in tree['tree']], ['src/data/posts.json'])
        worker = self.command('normalize_article')
        pr = self.repo.data['prs'][0]['pull']
        self.assertTrue(canonical_writer_pr(worker, pr))
        pr['body'] += '\nImage Provider: `verified`'
        self.assertEqual(assert_article_quiescent(worker, self.api, pr), [])
        self.assertEqual(self.api.creates, 0)

    def test_lost_pr_response_adopt_exact_once(self):
        self.repo.lose_pr = True
        with self.assertRaises(GitHubError): self.run_once()
        self.worker.finish(failure={'class':'TRANSIENT_API'})
        result = self.run_once(self.command('settle_article'))
        self.assertEqual(result['status'], 'pr_ready')
        self.assertEqual(sum(path.endswith('/pulls') for path,_ in self.repo.writes), 1)
        self.generate.assert_called_once()

    def test_unadmitted_orphan_ref_is_never_overwritten(self):
        self.repo.ref = 'f'*40
        with self.assertRaisesRegex(JulesError, 'ARTICLE_ORPHAN_REF_UNADMITTED'): self.run_once()
        self.assertEqual(self.repo.writes, [])

    def test_quota_and_auth_create_no_mutating_request(self):
        self.generate.side_effect = RouterQuotaWait('2026-11-25T21:00:00+00:00')
        result = self.run_once()
        self.assertEqual(result['failure_class'], 'WRITER_QUOTA_WAIT')
        self.assertEqual(result['retry_at'], '2026-11-25T21:00:00+00:00')
        self.generate.side_effect = RouterAuthBlocked('KESHER_ROUTER_AUTH_BLOCKED')
        with self.assertRaisesRegex(JulesError, 'AUTH_SCOPE_INVALID'):
            self.run_once(self.command('create_article'))
        self.assertEqual(self.repo.writes, [])

    def test_visible_legacy_pr_only_settles_after_session_finishes(self):
        self.repo.data['prs'] = [PR]
        self.legacy_session()
        self.assertEqual(self.run_once()['status'], 'waiting')
        self.api.rows[0]['state'] = 'COMPLETED'
        self.assertEqual(self.run_once(self.command('settle_article'))['status'], 'pr_ready')
        worker = self.command('normalize_article')
        pr = {'number':42, 'head':{'sha':HEAD}}
        self.assertEqual(assert_article_quiescent(worker, self.api, pr), ['sessions/legacy'])
        self.api.rows[0]['state'] = 'IN_PROGRESS'
        with self.assertRaisesRegex(JulesError, 'JULES_PENDING'):
            assert_article_quiescent(worker, self.api, pr)
        self.generate.assert_not_called()
        self.assertEqual(self.api.creates, 0)

    def test_existing_article_is_adopted_without_creation(self):
        self.repo.data['published'] = [{'id':'existing','date':DAY}]
        self.assertEqual(self.run_once()['status'], 'article_merged')
        self.generate.assert_not_called()

    def test_settle_operation_cannot_create_when_pr_disappears(self):
        self.worker.finish(failure={'class':'TRANSIENT_API'})
        with self.assertRaisesRegex(JulesError, 'ARTICLE_PR_MISSING'):
            self.run_once(self.command('settle_article'))
        self.generate.assert_not_called()

    def test_foreign_legacy_pr_output_cannot_settle_local_article(self):
        self.repo.data['prs'] = [PR]
        self.legacy_session('COMPLETED', [{'pullRequest':{'url':'https://github.com/foreign/repo/pull/42'}}])
        with self.assertRaisesRegex(JulesError, 'JULES_OUTPUT_IDENTITY_MISMATCH'): self.run_once()

    def test_duplicate_article_prs_fail_before_any_provider_mutation(self):
        self.repo.data['prs'] = [PR, dict(PR, number=43)]
        with self.assertRaisesRegex(JulesError, 'DUPLICATE_PR'): self.run_once()
        self.generate.assert_not_called()
        self.assertEqual(self.api.creates, 0)
