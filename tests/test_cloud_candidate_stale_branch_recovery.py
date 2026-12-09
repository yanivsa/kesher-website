"""Exact, non-publishing recovery of an editorially corrected cloud article PR."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from scripts import kesher_cloud_publisher as publisher
from scripts.kesher_daily_pipeline import source_metadata


class StaleCandidateRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.slug = 'black-friday-kids-shopping-boundaries'
        self.slot = '2026-11-29'
        self.post = {
            'id': self.slug, 'slug': self.slug, 'date': self.slot,
            'title': 'בלאק פריידי עם ילדים: מציבים גבולות',
            'category': 'הדרכת הורים', 'excerpt': 'מסגרת משפחתית',
            'content': '<p>שיחה משפחתית על קניות ומסגרת תקציבית</p>',
        }
        self.sha = source_metadata(self.post)['content_sha256']
        self.branch = f'content/kesher-{self.slug}-e5df064f2aba'
        self.expected_branch = f'content/kesher-{self.slug}-{self.sha[:12]}'
        self.head = 'a' * 40
        self.pr = {
            'number': 1537, 'state': 'open', 'draft': True,
            'head': {'ref': self.branch, 'sha': self.head,
                     'repo': {'full_name': publisher.DEFAULT_REPO}},
            'base': {'ref': 'main'},
            'body': (f'Daily slot: `{self.slot}` (`automatic_daily`)\n'
                     f'Canonical article slug: `{self.slug}`\n'
                     f'NotebookLM source SHA256: `{self.sha}`\n'
                     'Original superseded SHA: `e5df064f2aba4d4fec15c2ef23e882269ec28cba06ee78a327e23a29c281c7d1`'),
            'html_url': 'https://github.com/yanivsa/kesher-website/pull/1537',
        }
        self.client = Mock()
        self.client.repo = publisher.DEFAULT_REPO
        self.client.lookup_cloud_candidate.return_value = self.pr

    def recover(self, *, post=None, remote_head=None, fetch_head=None, pr=None,
                candidate_post=None, source_sha=None, explicit_adoption_only=True, execute_finish=False):
        if pr is not None:
            self.client.lookup_cloud_candidate.return_value = pr
        remote_sha = remote_head or self.head
        fetched_sha = fetch_head or self.head
        record = post if post is not None else self.post
        refs = f'{remote_sha}\trefs/heads/{self.branch}\n'

        def run(args, **kwargs):
            if args[:2] == ['git', 'ls-remote']:
                return Mock(returncode=0, stdout=refs)
            if args[:2] == ['git', 'fetch']:
                return Mock(returncode=0)
            raise AssertionError(f'Unexpected mutation: {args}')

        def check_output(args, **kwargs):
            if args[:2] == ['git', 'rev-parse']:
                return fetched_sha
            if args[:2] == ['git', 'show']:
                return json.dumps([record], ensure_ascii=False)
            raise AssertionError(f'Unexpected read: {args}')

        checkpoint = Mock()
        with (patch.object(publisher.subprocess, 'run', side_effect=run) as git_run,
              patch.object(publisher.subprocess, 'check_output', side_effect=check_output),
              patch.object(publisher, 'finish_candidate', **({'wraps': publisher.finish_candidate} if execute_finish else {})) as finish):
            result = publisher.recover_candidate(
                self.slot, self.client, self.slug,
                source_sha or self.sha, checkpoint=checkpoint,
                candidate_post=candidate_post, explicit_adoption_only=explicit_adoption_only,
            )
        return result, checkpoint, finish, git_run

    def test_unique_stale_branch_adopts_original_pr_without_merge_or_media(self):
        result, checkpoint, finish, git_run = self.recover()
        self.assertEqual(result['pr_number'], 1537)
        self.assertEqual(result['branch'], self.branch)
        self.assertEqual(result['pr_head_sha'], self.head)
        self.assertEqual(result['source_sha256'], self.sha)
        self.assertEqual(result['status'], 'candidate_pr_pending_ci_and_authority')
        self.assertFalse(result['contract_complete'])
        checkpoint.assert_called_once_with(
            slug=self.slug, source_sha256=self.sha, phase='candidate_pr',
            branch=self.branch, pr_number=1537)
        self.client.lookup_cloud_candidate.assert_called_with(
            self.slug, self.expected_branch, allow_stale_branch=True)
        self.client.create_cloud_candidate_pr.assert_not_called()
        self.client.merge_pr.assert_not_called()
        self.client.dispatch.assert_not_called()
        finish.assert_not_called()
        self.assertEqual([c.args[0][:2] for c in git_run.call_args_list],
                         [['git', 'ls-remote'], ['git', 'fetch']])

    def test_run_now_reuses_exact_corrected_candidate_without_duplicate_or_release(self):
        article = {"slug": self.slug, "title": self.post["title"],
                   "source_sha256": self.sha, "post": self.post,
                   "canonical_url": f"https://kesher.saharoni.com/blog/{self.slug}"}
        self.client.lookup_cloud_candidate.side_effect = [
            RuntimeError(f"CLOUD_ARTICLE_PR_SOURCE_CONFLICT: {self.slug}"), self.pr]
        refs = f"{self.head}\\trefs/heads/{self.branch}\\n"

        def run(args, **kwargs):
            if args[:2] == ["git", "ls-remote"]:
                return Mock(returncode=0, stdout=refs)
            if args[:2] == ["git", "fetch"]:
                return Mock(returncode=0)
            raise AssertionError(f"Unexpected mutation: {args}")

        def read(args, **kwargs):
            if args[:2] == ["git", "rev-parse"]:
                return self.head
            if args[:2] == ["git", "show"]:
                return json.dumps([self.post], ensure_ascii=False)
            raise AssertionError(f"Unexpected read: {args}")

        with (patch("scripts.kesher_cloud_article_generator.generate_article", return_value=article),
              patch.object(publisher.subprocess, "run", side_effect=run),
              patch.object(publisher.subprocess, "check_output", side_effect=read),
              patch("scripts.kesher_hero_image_engine.ensure_hero_image") as hero):
            result = publisher.handle_run_now(
                self.slot, self.client, article_json=self.post, stage_only=False)
        self.assertEqual(result["action"], "run_now")
        self.assertEqual(result["pr_number"], self.pr["number"])
        self.assertEqual(result["pr_head_sha"], self.head)
        self.assertEqual(result["source_sha256"], self.sha)
        self.assertEqual(result["status"], "candidate_pr_pending_ci_and_authority")
        self.assertFalse(result["contract_complete"])
        hero.assert_not_called()
        self.client.create_cloud_candidate_pr.assert_not_called()
        self.client.merge_pr.assert_not_called()
        self.client.dispatch.assert_not_called()

    def test_run_now_rejects_corrected_candidate_with_wrong_source_binding(self):
        article = {"slug": self.slug, "title": self.post["title"],
                   "source_sha256": self.sha, "post": self.post,
                   "canonical_url": f"https://kesher.saharoni.com/blog/{self.slug}"}
        self.pr["body"] = self.pr["body"].replace(self.sha, "f" * 64)
        self.client.lookup_cloud_candidate.side_effect = [
            RuntimeError(f"CLOUD_ARTICLE_PR_SOURCE_CONFLICT: {self.slug}"), self.pr]
        with (patch("scripts.kesher_cloud_article_generator.generate_article", return_value=article),
              patch.object(publisher.subprocess, "run") as shell):
            with self.assertRaisesRegex(RuntimeError, "RECOVERY_STALE_CANDIDATE_IDENTITY_MISMATCH"):
                publisher.handle_run_now(self.slot, self.client, article_json=self.post)
        shell.assert_not_called()
        self.client.create_cloud_candidate_pr.assert_not_called()
        self.client.merge_pr.assert_not_called()
        self.client.dispatch.assert_not_called()

    def test_orphan_branch_is_preserved_without_creating_unverified_pr(self):
        self.branch = self.expected_branch
        self.client.lookup_cloud_candidate.return_value = None
        result, checkpoint, finish, git_run = self.recover(explicit_adoption_only=False)
        self.assertEqual(result['status'], 'editorial_candidate_ready_image_authority_required')
        self.assertEqual(result['preserved_remote_head'], self.head)
        self.assertEqual(result['candidate_post'], self.post)
        self.assertFalse(result['publication_authorized'])
        self.assertFalse(result['contract_complete'])
        self.assertNotIn('pr_number', result)
        self.client.create_cloud_candidate_pr.assert_not_called()
        finish.assert_not_called()
        self.assertEqual([c.args[0][:2] for c in git_run.call_args_list],
                         [['git', 'ls-remote'], ['git', 'fetch']])

    def test_adoption_stays_pending_even_if_pr_is_no_longer_draft(self):
        self.pr['draft'] = False
        result, _, finish, _ = self.recover()
        self.assertFalse(result['contract_complete'])
        finish.assert_not_called()

    def test_matching_suffix_explicit_sha_also_never_merges_or_dispatches(self):
        self.branch = self.expected_branch
        self.pr['head']['ref'] = self.expected_branch
        self.pr['draft'] = False  # No release authority, even when the PR is ready for review.
        result, _, finish, _ = self.recover()
        self.assertEqual(result['pr_number'], 1537)
        self.assertEqual(result['branch'], self.expected_branch)
        self.assertFalse(result['contract_complete'])
        self.assertEqual(result['status'], 'candidate_pr_pending_ci_and_authority')
        finish.assert_not_called()
        self.client.create_cloud_candidate_pr.assert_not_called()
        self.client.merge_pr.assert_not_called()
        self.client.dispatch.assert_not_called()

    def test_explicit_sha_requires_existing_pr_even_when_remote_branch_exists(self):
        self.client.lookup_cloud_candidate.return_value = None
        with self.assertRaisesRegex(RuntimeError, 'CANDIDATE_AUDIT_EXISTING_PR_REQUIRED'):
            self.recover()
        self.client.create_cloud_candidate_pr.assert_not_called()
        self.client.merge_pr.assert_not_called()
        self.client.dispatch.assert_not_called()

    def test_matching_suffix_recovery_is_pending_even_with_green_ci(self):
        self.branch = self.expected_branch
        self.pr['head']['ref'] = self.expected_branch
        self.pr['draft'] = False
        self.client.get_latest_run.return_value = {'status': 'completed', 'conclusion': 'success', 'head_sha': self.head}
        # Exercise the real continuation after exact remote identity verification.
        result, checkpoint, finish, _ = self.recover(explicit_adoption_only=False, execute_finish=True)
        finish.assert_called_once()
        checkpoint.assert_called_with(stage_only=True, pr_number=1537, phase='candidate_pr')
        self.assertEqual(result['status'], 'candidate_pr_pending_ci_and_authority')
        self.assertFalse(result['contract_complete'])
        self.client.merge_pr.assert_not_called()
        self.client.dispatch.assert_not_called()
        self.client.get_latest_run.assert_not_called()
        self.client.poll_workflow.assert_not_called()

    def test_stale_branch_requires_exact_body_and_provenance(self):
        cases = [
            ('old body hash', lambda pr: pr.update(body=pr['body'].replace(self.sha, 'e5df064f2aba' + '1'*52))),
            ('wrong slot', lambda pr: pr.update(body=pr['body'].replace(self.slot, '2026-11-28'))),
            ('wrong slug', lambda pr: pr.update(body=pr['body'].replace(self.slug, 'different-article'))),
            ('duplicate binding', lambda pr: pr.update(body=pr['body'] + f'\nNotebookLM source SHA256: `{self.sha}`')),
            ('missing body', lambda pr: pr.update(body='')),
            ('fork', lambda pr: pr['head'].update(repo={'full_name': 'attacker/fork'})),
            ('different base', lambda pr: pr['base'].update(ref='develop')),
            ('closed PR', lambda pr: pr.update(state='closed')),
            ('malformed branch suffix', lambda pr: pr['head'].update(ref=f'content/kesher-{self.slug}-broken')),
        ]
        for label, mutation in cases:
            with self.subTest(label=label):
                candidate = json.loads(json.dumps(self.pr))
                mutation(candidate)
                self.client.lookup_cloud_candidate.return_value = candidate
                with self.assertRaisesRegex(RuntimeError, 'RECOVERY_STALE_CANDIDATE_IDENTITY_MISMATCH'):
                    self.recover()
                self.client.create_cloud_candidate_pr.assert_not_called()
                self.client.merge_pr.assert_not_called()

    def test_remote_and_post_head_identity_must_be_exact(self):
        with self.assertRaisesRegex(RuntimeError, 'RECOVERY_REMOTE_HEAD_CHANGED'):
            self.recover(fetch_head='b'*40)
        self.pr['head']['sha'] = 'b'*40
        with self.assertRaisesRegex(RuntimeError, 'RECOVERY_CANDIDATE_HEAD_MISMATCH'):
            self.recover()
        self.pr['head']['sha'] = self.head
        with self.assertRaisesRegex(RuntimeError, 'RECOVERY_CANDIDATE_SOURCE_MISMATCH'):
            self.recover(post={**self.post, 'content': '<p>תוכן אחר</p>'})
        with self.assertRaisesRegex(RuntimeError, 'RECOVERY_CANDIDATE_SOURCE_MISMATCH'):
            self.recover(post={**self.post, 'date': '2026-11-28'})
        with self.assertRaisesRegex(RuntimeError, 'RECOVERY_STALE_CANDIDATE_PAYLOAD_MISMATCH'):
            self.recover(candidate_post={**self.post, 'content': '<p>תוכן אחר</p>'})

    def test_lookup_fails_closed_on_duplicate_or_truncated_pr_list(self):
        client = publisher.GitHubActionsClient('test')
        def response(rows):
            return MagicMock(__enter__=Mock(return_value=Mock(
                read=Mock(return_value=json.dumps(rows).encode('utf-8')))),
                __exit__=Mock(return_value=False))
        with patch.object(publisher.urllib.request, 'urlopen', return_value=response([self.pr])):
            with self.assertRaisesRegex(RuntimeError, 'CLOUD_ARTICLE_PR_SOURCE_CONFLICT'):
                client.lookup_cloud_candidate(self.slug, self.expected_branch)
            self.assertEqual(client.lookup_cloud_candidate(
                self.slug, self.expected_branch, allow_stale_branch=True)['number'], 1537)
        second = json.loads(json.dumps(self.pr))
        second['number'] = 1538
        with patch.object(publisher.urllib.request, 'urlopen', return_value=response([self.pr, second])):
            with self.assertRaisesRegex(RuntimeError, 'AMBIGUOUS_CLOUD_ARTICLE_PR'):
                client.lookup_cloud_candidate(self.slug, self.expected_branch, allow_stale_branch=True)
        with patch.object(publisher.urllib.request, 'urlopen', return_value=response([self.pr] * 100)):
            with self.assertRaisesRegex(RuntimeError, 'CLOUD_ARTICLE_PR_SEARCH_INCOMPLETE'):
                client.lookup_cloud_candidate(self.slug, self.expected_branch, allow_stale_branch=True)

    def test_explicit_sha_workflow_input_is_read_only_action(self):
        import yaml
        workflow = Path(__file__).resolve().parents[1] / '.github/workflows/kesher-publish-request.yml'
        data = yaml.safe_load(workflow.read_text(encoding='utf-8'))
        inputs = data.get('on', data.get(True))['workflow_dispatch']['inputs']
        self.assertIn('expected_source_sha', inputs)
        self.assertIn('audit_candidate', inputs['action']['options'])
        source = workflow.read_text(encoding='utf-8')
        self.assertIn('if expected_source_sha and action != "audit_candidate":', source)
        self.assertIn('if action == "audit_candidate"', source)
        self.assertIn('INPUT_EXPECTED_SOURCE_SHA: ${{ inputs.expected_source_sha }}', source)
        self.assertIn('expected_source_sha = os.environ.get("INPUT_EXPECTED_SOURCE_SHA")', source)
        self.assertIn('expected_source_sha=expected_source_sha', source)
        self.assertIn('EXPECTED_SOURCE_SHA: ${{ steps.params.outputs.expected_source_sha }}', source)
        self.assertIn('if [ -n "$EXPECTED_SOURCE_SHA" ]; then extra_args+=(--expected-source-sha "$EXPECTED_SOURCE_SHA"); fi', source)

    def test_workflow_parameter_resolver_blocks_sha_on_resume(self):
        """Execute the actual workflow resolver, not a reimplemented policy."""
        import yaml
        workflow = Path(__file__).resolve().parents[1] / '.github/workflows/kesher-publish-request.yml'
        data = yaml.safe_load(workflow.read_text(encoding='utf-8'))
        step = next(s for s in data['jobs']['publish']['steps']
                    if s['name'] == 'Resolve execution parameters')
        code = step['run'].split("python3 - <<'PY'\n", 1)[1].split('\nPY\n', 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            def resolve(action, source_sha):
                env = {**os.environ, 'EVENT_NAME': 'workflow_dispatch',
                       'INPUT_ACTION': action, 'INPUT_SLOT': self.slot,
                       'INPUT_TARGET_SLUG': self.slug,
                       'INPUT_EXPECTED_SOURCE_SHA': source_sha,
                       'GITHUB_OUTPUT': str(Path(tmp)/'out'), 'GITHUB_RUN_ID': '42'}
                return subprocess.run([sys.executable, '-c', code], env=env,
                                      text=True, capture_output=True, timeout=10)
            denied = resolve('resume', self.sha)
            self.assertNotEqual(denied.returncode, 0)
            self.assertIn('EXPLICIT_SOURCE_SHA_AUDIT_ONLY', denied.stderr)
            self.assertEqual(resolve('audit_candidate', self.sha).returncode, 0)
            missing = resolve('audit_candidate', '')
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn('CANDIDATE_AUDIT_REQUIRES_EXACT_SLOT_SLUG_SHA', missing.stderr)
            # Existing receipt-resolved resume inputs (no manually provided
            # source SHA in the direct dispatch parser) remain accepted.
            self.assertEqual(resolve('resume', '').returncode, 0)

    def test_explicit_audit_cli_reaches_existing_pr_without_media(self):
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            posts = Path(tmp) / 'posts.json'
            output = Path(tmp) / 'result.json'
            posts.write_text('[]', encoding='utf-8')
            def pending(*args, **kwargs):
                return {'action': 'audit_candidate', 'slot': self.slot, 'slug': self.slug,
                        'source_sha256': self.sha, 'status': 'candidate_pr_pending_ci_and_authority',
                        'contract_complete': False, 'pr_number': 1537}
            with (patch.object(publisher, 'POSTS_FILE', posts),
                  patch.object(publisher, 'GitHubActionsClient', return_value=self.client),
                  patch.object(publisher, 'recover_candidate', side_effect=pending) as recover,
                  patch.dict('os.environ', {'GITHUB_TOKEN': 'test', 'GITHUB_RUN_ID': '1234'}),
                  patch.object(sys, 'argv', ['publisher', 'audit_candidate', '--slot', self.slot,
                                            '--target-slug', self.slug,
                                            '--expected-source-sha', self.sha,
                                            '--output-json', str(output)])):
                self.assertEqual(publisher.main(), 0)
            recover.assert_called_once()
            self.assertEqual(recover.call_args.args[1:4], (self.client, self.slug, self.sha))
            self.assertTrue(recover.call_args.kwargs['explicit_adoption_only'])
            receipt = json.loads(output.read_text(encoding='utf-8'))
            self.assertFalse(receipt['contract_complete'])
            self.assertEqual(receipt['pr_number'], 1537)


if __name__ == '__main__':
    unittest.main()
