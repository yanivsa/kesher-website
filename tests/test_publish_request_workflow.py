"""Unit tests for the Kesher Publish Request workflow and Cloud Publisher."""

import json
import unittest
from pathlib import Path
import yaml

import scripts.kesher_cloud_publisher as publisher
from tests.test_cloud_candidate_stale_branch_recovery import StaleCandidateRecoveryTests  # Included in the registered publisher CI suite.


class PublishRequestWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow_path = Path(".github/workflows/kesher-publish-request.yml")

    def test_workflow_file_exists_and_schema(self):
        self.assertTrue(self.workflow_path.is_file())
        content = yaml.safe_load(self.workflow_path.read_text(encoding="utf-8"))
        self.assertEqual(content.get("name"), "Kesher Publish Request")
        on_block = content.get("on") or content.get(True) or {}
        self.assertIn("workflow_dispatch", on_block)

        inputs = on_block["workflow_dispatch"]["inputs"]
        self.assertIn("action", inputs)
        allowed_actions = inputs["action"]["options"]
        for expected in ("daily", "run_now", "resume", "audit", "repair"):
            self.assertIn(expected, allowed_actions)

        # Single Scheduler policy: Must NOT contain any schedule triggers
        self.assertNotIn("schedule", on_block)
        self.assertNotIn("push", on_block)

    def test_recovery_rerun_guard_precedes_resolution(self):
        text=self.workflow_path.read_text(encoding="utf-8")
        self.assertLess(text.index('if [ "$GITHUB_RUN_ATTEMPT" != "1" ]'), text.index('if [ -n "$RECOVERY_RUN_ID" ]'))

    def test_resume_resolves_existing_recent_article_without_recovery_or_effects(self):
        from unittest.mock import Mock, patch
        from scripts.kesher_daily_pipeline import source_metadata

        post = {"id": "recent-exact", "title": "מאמר חדש", "date": "2026-11-30",
                "category": "הדרכת הורים", "excerpt": "תקציר בעברית", "content": "<p>תוכן בעברית</p>"}
        sha = source_metadata(post)["content_sha256"]
        client = Mock()
        with patch.object(publisher, "POSTS_FILE", Mock(read_text=Mock(return_value="[]"))), \
             patch.object(publisher, "RECENT_POSTS_FILE", Mock(read_text=Mock(return_value=json.dumps([post])))), \
             patch.object(publisher, "recover_candidate") as recover, \
             patch.object(publisher, "run_supervisor_audit", return_value={"complete": False}) as audit:
            result = publisher.handle_resume(post["date"], client, target_slug=post["id"], expected_source_sha=sha)
        self.assertEqual(result["status"], "published_article_pending_protected_authority")
        self.assertEqual(result["source_sha256"], sha)
        self.assertFalse(result["contract_complete"])
        audit.assert_called_once_with(post["date"], target_slug=post["id"])
        recover.assert_not_called()
        self.assertEqual(client.mock_calls, [])

    def test_resume_blocks_duplicate_wrong_slot_or_unreadable_catalog_before_recovery(self):
        from unittest.mock import Mock, patch
        from scripts.kesher_daily_pipeline import PipelineError

        post = {"id": "recent-exact", "date": "2026-11-30"}
        cases = [
            ([post], [post], PipelineError, "Duplicate article identity"),
            ([], [dict(post, date="2026-11-29")], RuntimeError, "RESUME_TARGET_SLOT_MISMATCH"),
            ([], [dict(post, date=None)], RuntimeError, "RESUME_CATALOG_INVALID"),
            ([], [dict(post, date="2026-11-31")], RuntimeError, "RESUME_CATALOG_INVALID"),
            ([], [dict(post, id=" recent-exact ")], RuntimeError, "RESUME_CATALOG_INVALID"),
            ([], [dict(post, slug="different")], RuntimeError, "RESUME_CATALOG_INVALID"),
            ([], [dict(post, slug=0)], RuntimeError, "RESUME_CATALOG_INVALID"),
            ([], [dict(post, slug=None)], RuntimeError, "RESUME_CATALOG_INVALID"),
            ([], [dict(post, id="../recent-exact")], RuntimeError, "RESUME_CATALOG_INVALID"),
            ([], [{"slug":"recent-exact","date":"2026-11-30"}], RuntimeError, "RESUME_CATALOG_INVALID"),
            ([], {}, PipelineError, "Article catalogs must contain lists"),
        ]
        for historical, recent, error, message in cases:
            with self.subTest(message=message), \
                 patch.object(publisher, "POSTS_FILE", Mock(read_text=Mock(return_value=json.dumps(historical)))), \
                 patch.object(publisher, "RECENT_POSTS_FILE", Mock(read_text=Mock(return_value=json.dumps(recent)))), \
                 patch.object(publisher, "recover_candidate") as recover, \
                 patch.object(publisher, "run_supervisor_audit") as audit:
                client = Mock()
                with self.assertRaisesRegex(error, message):
                    publisher.handle_resume("2026-11-30", client, target_slug="recent-exact", expected_source_sha="a"*64)
                recover.assert_not_called()
                audit.assert_not_called()
                self.assertEqual(client.mock_calls, [])

    def test_resume_rejects_ambiguous_raw_json_before_recovery(self):
        from unittest.mock import Mock, patch

        raw_cases = [
            '[{"id":"recent-exact","id":"other","date":"2026-11-30"}]',
            '[{"id":"other","date":"2026-11-30","metadata":{"id":1,"id":2}}]',
            '[{"id":"other","date":"2026-11-30","value":NaN}]',
            '[{"id":"other","date":"2026-11-30","value":1e999}]',
        ]
        for raw in raw_cases:
            with self.subTest(raw=raw), \
                 patch.object(publisher, "POSTS_FILE", Mock(read_text=Mock(return_value="[]"))), \
                 patch.object(publisher, "RECENT_POSTS_FILE", Mock(read_text=Mock(return_value=raw))), \
                 patch.object(publisher, "recover_candidate") as recover, \
                 patch.object(publisher, "run_supervisor_audit") as audit:
                client = Mock()
                with self.assertRaisesRegex(RuntimeError, "RESUME_CATALOG_INVALID"):
                    publisher.handle_resume("2026-11-30", client, target_slug="recent-exact", expected_source_sha="a"*64)
                recover.assert_not_called()
                audit.assert_not_called()
                self.assertEqual(client.mock_calls, [])

    def test_client_headers(self):
        client = publisher.GitHubActionsClient("dummy_token", "yanivsa/kesher-website")
        headers = client._headers()
        self.assertEqual(headers["Authorization"], "Bearer dummy_token")
        self.assertEqual(headers["X-GitHub-Api-Version"], "2022-11-28")

    def test_handle_audit_slot(self):
        from unittest.mock import patch

        with patch.object(publisher, "run_supervisor_audit", return_value={"complete": True}):
            res = publisher.handle_audit("2026-11-21")
        self.assertEqual(res["action"], "audit")
        self.assertEqual(res["slot"], "2026-11-21")
        self.assertTrue(res["contract_complete"])
        self.assertEqual(res["status"], "success")

    def test_handle_daily_already_complete_guarantee(self):
        from unittest.mock import patch

        with patch.object(publisher, "run_supervisor_audit", return_value={"complete": True}):
            res = publisher.handle_daily("2026-11-21", client=None, dry_run=True)
        self.assertEqual(res["action"], "daily")
        self.assertEqual(res["slot"], "2026-11-21")
        self.assertEqual(res["status"], "already_complete")
        self.assertTrue(res["contract_complete"])

    def test_daily_holds_new_article_while_existing_candidates_wait(self):
        from unittest.mock import Mock, patch
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "posts.json"
            catalog.write_text("[]")
            client = Mock()
            client.pending_cloud_candidate_numbers.return_value = [1474, 1545]
            checkpoint = Mock()
            with patch.object(publisher, "POSTS_FILE", catalog), patch.object(publisher, "RECENT_POSTS_FILE", catalog), patch.object(publisher, "run_supervisor_audit", return_value={"complete": False, "article_count": 0}), patch.object(publisher, "handle_run_now") as create:
                result = publisher.handle_daily("2026-12-01", client, checkpoint=checkpoint)
                self.assertEqual(result["status"], "backlog_hold_existing_candidates")
                self.assertFalse(result["contract_complete"])
                self.assertTrue(result["stage_only"])
                self.assertEqual(result["pending_candidate_prs"], [1474, 1545])
                checkpoint.assert_called_once_with(stage_only=True, phase="backlog_hold", pending_candidate_prs=[1474, 1545])
                create.assert_not_called()
                client.pending_cloud_candidate_numbers.side_effect = RuntimeError("CLOUD_ARTICLE_PR_SEARCH_INCOMPLETE")
                with self.assertRaisesRegex(RuntimeError, "SEARCH_INCOMPLETE"):
                    publisher.handle_daily("2026-12-01", client)
                create.assert_not_called()

    def test_daily_stages_reviewed_brief_only_behind_one_exact_stranded_candidate(self):
        from unittest.mock import Mock, patch
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "posts.json"
            old = {"id": "other-published", "date": "2026-12-21"}
            catalog.write_text(json.dumps([old]))
            client = Mock()
            client.pending_cloud_candidate_numbers.return_value = [1680]
            client.prior_occupied_candidate_is_exact.return_value = True
            checkpoint = Mock()
            post = {"slug": "today-reviewed"}
            with patch.object(publisher, "POSTS_FILE", catalog), patch.object(publisher, "RECENT_POSTS_FILE", catalog), patch.object(publisher, "run_supervisor_audit", return_value={"complete": False, "article_count": 0}), patch.dict(publisher.os.environ, {"GITHUB_ACTIONS": "true"}), patch("scripts.kesher_cloud_article_generator.load_all_posts", return_value=[old]), patch("scripts.kesher_daily_trend.load_daily_trend", return_value=(1692, post)) as load, patch.object(publisher, "handle_run_now", return_value={"status": "candidate_pr_pending_ci_and_authority", "contract_complete": False}) as create:
                result = publisher.handle_daily("2026-12-22", client, checkpoint=checkpoint)
                create.assert_called_once_with("2026-12-22", client, article_json=post, stage_only=True, checkpoint=checkpoint)
                checkpoint.assert_called_once_with(stage_only=True, trend_brief_issue=1692, pending_candidate_prs=[1680])
                self.assertFalse(result["contract_complete"])
                self.assertTrue(result["stage_only"])
                self.assertEqual(result["pending_candidate_prs"], [1680])
                create.reset_mock()
                load.return_value = None
                self.assertEqual(publisher.handle_daily("2026-12-22", client)["status"], "backlog_hold_existing_candidates")
                create.assert_not_called()
                client.pending_cloud_candidate_numbers.return_value = [1680, 1699]
                load.return_value = (1692, post)
                self.assertEqual(publisher.handle_daily("2026-12-22", client)["status"], "backlog_hold_existing_candidates")
                create.assert_not_called()

    def test_prior_occupied_candidate_requires_exact_remote_source_and_inventory(self):
        from unittest.mock import Mock, MagicMock, patch
        slug, source, head = "older-candidate", "a"*64, "b"*40
        pr = {"number": 1680, "state": "open", "merged": False,
              "body": f"Publication slot: `2026-12-21`\nCanonical article slug: `{slug}`\nNotebookLM source SHA256: `{source}`",
              "base": {"ref": "main", "repo": {"full_name": publisher.DEFAULT_REPO}},
              "head": {"ref": f"content/kesher-{slug}-{source[:12]}", "sha": head,
                       "repo": {"full_name": publisher.DEFAULT_REPO}}}
        client = publisher.GitHubActionsClient("dummy")
        posts = [{"id": "other-published", "date": "2026-12-21"}]
        response = MagicMock(__enter__=Mock(return_value=Mock(read=Mock(return_value=json.dumps(pr).encode()))), __exit__=Mock(return_value=False))
        receipt = {"status": "candidate_pr_pending_ci_and_authority", "pr_number": 1680,
                   "pr_head_sha": head, "source_sha256": source}
        with patch.object(publisher.urllib.request, "urlopen", return_value=response), patch.object(publisher, "recover_candidate", return_value=receipt) as audit, patch.object(client, "pending_cloud_candidate_numbers", return_value=[1680]) as inventory:
            self.assertTrue(client.prior_occupied_candidate_is_exact(1680, "2026-12-22", posts))
            audit.assert_called_once_with("2026-12-21", client, slug, source, explicit_adoption_only=True)
            self.assertFalse(client.prior_occupied_candidate_is_exact(1680, "2026-12-21", posts))
            self.assertFalse(client.prior_occupied_candidate_is_exact(1680, "2026-12-22", []))
            self.assertFalse(client.prior_occupied_candidate_is_exact(1680, "2026-12-22", posts + [{"id": slug, "date": "2026-12-20"}]))
            audit.return_value = dict(receipt, pr_head_sha="c"*40)
            self.assertFalse(client.prior_occupied_candidate_is_exact(1680, "2026-12-22", posts))
            audit.return_value = receipt
            inventory.return_value = [1680, 1699]
            self.assertFalse(client.prior_occupied_candidate_is_exact(1680, "2026-12-22", posts))

    def test_held_extra_draft_cannot_block_after_exact_backlog_completion(self):
        from unittest.mock import Mock, patch
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "posts.json"
            catalog.write_text("[]")
            client = Mock()
            client.pending_cloud_candidate_numbers.return_value = [1552]
            client.held_extra_candidate_is_exact.return_value = True
            with patch.object(publisher, "POSTS_FILE", catalog), patch.object(publisher, "RECENT_POSTS_FILE", catalog), patch.object(publisher, "run_supervisor_audit", return_value={"complete": False, "article_count": 0}), patch.object(publisher, "original_backlog_publicly_complete", return_value=False) as complete, patch("scripts.kesher_cloud_article_generator.load_all_posts", return_value=[]), patch("scripts.kesher_autonomous_writer.generate_autonomous_article", return_value=None), patch.dict(publisher.os.environ, {"GITHUB_ACTIONS": "false"}):
                self.assertEqual(publisher.handle_daily("2026-12-01", client)["status"], "backlog_hold_existing_candidates")
                complete.return_value=True
                self.assertEqual(publisher.handle_daily("2026-12-01", client)["status"], "validated_editorial_input_required")
                client.held_extra_candidate_is_exact.return_value=False
                self.assertEqual(publisher.handle_daily("2026-12-01", client)["status"], "backlog_hold_existing_candidates")

    def test_backlog_completion_requires_all_exact_public_source_hashes(self):
        from unittest.mock import patch
        self.assertEqual(len(publisher.ORIGINAL_BACKLOG_SOURCES),11)
        expected={slug:(slot,sha) for slot,slug,sha in publisher.ORIGINAL_BACKLOG_SOURCES}
        def audit(slot,target_slug=None):
            date,sha=expected[target_slug]
            return {"complete":True,"triads":[{"date":date,"slug":target_slug,"expected_source_sha256":sha,"complete":True,"quality_verified":True,"cross_links_verified":True}]}
        with patch.object(publisher,"run_supervisor_audit",side_effect=audit) as read:
            self.assertTrue(publisher.original_backlog_publicly_complete())
            self.assertEqual(read.call_count,11)
        def changed(slot,target_slug=None):
            row=audit(slot,target_slug);row["triads"][0]["expected_source_sha256"]="0"*64;return row
        with patch.object(publisher,"run_supervisor_audit",side_effect=changed):
            self.assertFalse(publisher.original_backlog_publicly_complete())

    def test_daily_can_stage_when_backlog_is_empty(self):
        from unittest.mock import Mock, patch
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            catalog = Path(tmp) / "posts.json"
            catalog.write_text("[]")
            client = Mock()
            client.pending_cloud_candidate_numbers.return_value = []
            with patch.object(publisher, "POSTS_FILE", catalog), patch.object(publisher, "RECENT_POSTS_FILE", catalog), patch.object(publisher, "run_supervisor_audit", return_value={"complete": False, "article_count": 0}), patch("scripts.kesher_cloud_article_generator.load_all_posts", return_value=[]), patch("scripts.kesher_autonomous_writer.generate_autonomous_article", return_value=None), patch.dict(publisher.os.environ, {"GITHUB_ACTIONS": "false"}), patch.object(publisher, "handle_run_now") as create:
                result = publisher.handle_daily("2026-12-01", client)
                self.assertEqual(result["status"], "validated_editorial_input_required")
                self.assertFalse(result["contract_complete"])
                create.assert_not_called()

    def test_daily_existing_slot_recovery_is_not_blocked_by_other_candidates(self):
        from unittest.mock import Mock, patch
        client = Mock()
        with patch.object(publisher, "run_supervisor_audit", return_value={"complete": False, "article_count": 1, "triad_slugs": ["existing-article"]}), patch.object(publisher, "handle_resume", return_value={"contract_complete": False}) as resume:
            publisher.handle_daily("2026-12-01", client)
        resume.assert_called_once_with("2026-12-01", client, target_slug="existing-article", dry_run=False, checkpoint=None)
        client.pending_cloud_candidate_numbers.assert_not_called()

    def test_pending_candidate_inventory_distinguishes_article_and_dependency_prs(self):
        from unittest.mock import Mock, MagicMock, patch
        def row(number, ref, repo="yanivsa/kesher-website"):
            return {"number": number, "state": "open", "base": {"ref": "main", "repo": {"full_name": "yanivsa/kesher-website"}}, "head": {"ref": ref, "repo": {"full_name": repo} if repo else None}}
        def response(rows):
            return MagicMock(__enter__=Mock(return_value=Mock(read=Mock(return_value=json.dumps(rows).encode()))), __exit__=Mock(return_value=False))
        client = publisher.GitHubActionsClient("dummy")
        rows = [row(1545, "content/kesher-family-gathering-conflict-children-d32dc4ff9228"), row(1482, "dependabot/npm"), row(1474, "content/kesher-child-photo-consent-sharenting-family-privacy-275bf4c338ff"), row(1559, "content/kesher-external", "other/fork"), row(1560, "content/kesher-deleted", None)]
        with patch.object(publisher.urllib.request, "urlopen", return_value=response(rows)) as read:
            self.assertEqual(client.pending_cloud_candidate_numbers(), [1474, 1545])
            self.assertIn("state=open&base=main", read.call_args.args[0].full_url)
        for malformed in ([None], [row(1, "content/kesher-test")]*100, [row(2, "content/kesher-test")]*2):
            with patch.object(publisher.urllib.request, "urlopen", return_value=response(malformed)), self.assertRaises(RuntimeError):
                client.pending_cloud_candidate_numbers()

    def test_handle_audit_does_not_claim_success_on_missing_evidence(self):
        from unittest.mock import patch

        with patch.object(publisher, "run_supervisor_audit", return_value={"complete": False}):
            result = publisher.handle_audit("2026-11-21")
        self.assertFalse(result["contract_complete"])
        self.assertEqual(result["status"], "pending_or_unverified")

    def test_supervisor_audit_requires_exact_slug(self):
        from unittest.mock import patch, Mock, MagicMock

        payload = {
            "delivery": {
                "complete": True,
                "article_count": 1,
                "triads": [{"slug": "another-article", "date": "2026-11-21", "complete": True}],
            },
            "controller_health": {"direct_takeover_required": False},
        }
        with patch.object(publisher.subprocess, "run", return_value=Mock(
            stdout=json.dumps(payload), stderr="", returncode=0,
        )):
            audit = publisher.run_supervisor_audit("2026-11-21", target_slug="requested-article")
            self.assertFalse(audit["complete"])
            audit_ok = publisher.run_supervisor_audit("2026-11-21", target_slug="another-article")
            self.assertTrue(audit_ok["complete"])

    def test_supervisor_audit_refuses_empty_success(self):
        from unittest.mock import patch, Mock

        payload = {"delivery": {"complete": True, "article_count": 0, "triads": []}}
        with patch.object(publisher.subprocess, "run", return_value=Mock(
            stdout=json.dumps(payload), stderr="", returncode=0,
        )):
            self.assertFalse(publisher.run_supervisor_audit("2026-11-22")["complete"])

    def test_get_latest_run_does_not_adopt_stale_or_ambiguous_dispatch(self):
        from unittest.mock import patch, Mock, MagicMock

        client = publisher.GitHubActionsClient("dummy_token")
        def response(rows):
            return MagicMock(__enter__=Mock(return_value=Mock(
                read=Mock(return_value=json.dumps({"workflow_runs": rows}).encode("utf-8"))
            )), __exit__=Mock(return_value=False))

        start = "2026-11-22T05:27:52+00:00"
        with patch.object(publisher.urllib.request, "urlopen", return_value=response([
            {"id": 111, "created_at": "2026-11-21T00:00:00Z", "event": "workflow_dispatch"},
        ])):
            self.assertIsNone(client.get_latest_run("kesher-daily-video.yml", start))

        rows = [
            {"id": 222, "created_at": "2026-11-22T05:27:53Z", "event": "workflow_dispatch"},
            {"id": 333, "created_at": "2026-11-22T05:27:54Z", "event": "workflow_dispatch"},
        ]
        with patch.object(publisher.urllib.request, "urlopen", return_value=response(rows)):
            with self.assertRaisesRegex(RuntimeError, "AMBIGUOUS_WORKFLOW_DISPATCH"):
                client.get_latest_run("kesher-daily-video.yml", start)

        # REST runs report second-granularity created_at even if the dispatch
        # timestamp includes microseconds within that same second.
        with patch.object(publisher.urllib.request, "urlopen", return_value=response([
            {"id": 444, "created_at": "2026-11-22T05:27:52Z", "event": "workflow_dispatch"},
        ])):
            found = client.get_latest_run(
                "kesher-daily-video.yml", "2026-11-22T05:27:52.987654+00:00"
            )
            self.assertEqual(found["id"], 444)

    def test_new_article_retains_exact_snapshot_without_opening_pr(self):
        from unittest.mock import Mock, patch

        sha = "a" * 64
        post = {
            "id": "cloud-publishing-safe-test",
            "slug": "cloud-publishing-safe-test",
            "title": "מאמר ניסוי",
            "content": "תוכן",
            "source_sha256": sha,
            "date": "2026-11-22",
        }
        article = {
            "slug": "cloud-publishing-safe-test",
            "title": "מאמר ניסוי",
            "source_sha256": sha,
            "canonical_url": "https://kesher.saharoni.com/blog/cloud-publishing-safe-test",
            "hero_image": "/images/generated/blog/cloud-publishing-safe-test.jpg",
            "post": post,
        }
        hero = {
            "image": "/images/generated/blog/cloud-publishing-safe-test.jpg",
            "imageAlt": "תמונת שער צילומית למאמר ניסוי",
            "imageProvider": "Pexels",
            "imageIsFallback": False,
            "imageSha256": "e" * 64,
        }
        client = Mock()
        client.lookup_cloud_candidate.side_effect = [
            None,
            {"number": 8888, "html_url": "https://github.com/yanivsa/kesher-website/pull/8888", "head": {"sha": "f" * 40}},
        ]
        mock_posts = Mock()
        mock_posts.read_text.return_value = "[]"
        with patch("scripts.kesher_cloud_article_generator.generate_article", return_value=article) as gen, \
             patch("scripts.kesher_cloud_article_generator.load_all_posts", return_value=[]), \
             patch("scripts.kesher_hero_image_engine.ensure_hero_image", return_value=hero) as ensure_hero, \
             patch.object(publisher.subprocess, "run", side_effect=lambda args, **kw: Mock(returncode=2 if args[:2]==["git","ls-remote"] else 0)) as run, \
             patch.object(publisher.subprocess, "check_output", return_value="https://github.com/yanivsa/kesher-website/pull/8888\n"), \
             patch.object(publisher, "POSTS_FILE", mock_posts):
            out = publisher.handle_run_now("2026-11-22", client, stage_only=True)
        self.assertEqual(out["status"], "candidate_pr_pending_ci_and_authority")
        self.assertFalse(out["contract_complete"])
        self.assertEqual(out["pr_number"], 8888)
        self.assertEqual(out["source_sha256"], sha)
        self.assertFalse(gen.call_args.kwargs["commit"])
        ensure_hero.assert_called_once()
        # stage_only must never auto-merge, deploy, or push directly to main
        self.assertFalse(any(c.args[0][:3] == ["gh", "pr", "merge"] for c in run.call_args_list))
        self.assertFalse(any(c.args[0][:2] == ["git", "push"] and "main" in c.args[0] for c in run.call_args_list))
        client.create_cloud_candidate_pr.assert_not_called()
        client.dispatch.assert_not_called()
        client.merge_pr.assert_not_called()
        client.poll_workflow.assert_not_called()

    def test_fresh_request_preserves_existing_orphan_before_hero_generation(self):
        from unittest.mock import Mock, patch
        slug,sha="existing-orphan-test","a"*64
        post={"slug":slug,"date":"2026-11-22","title":"מאמר"}
        article={"slug":slug,"title":post["title"],"source_sha256":sha,"canonical_url":f"https://kesher.saharoni.com/blog/{slug}","post":post}
        client=Mock();client.lookup_cloud_candidate.return_value=None
        with patch("scripts.kesher_cloud_article_generator.generate_article",return_value=article),patch.object(publisher.subprocess,"run",return_value=Mock(returncode=0)) as shell,patch.object(publisher,"recover_candidate",return_value={"contract_complete":False}) as recover,patch("scripts.kesher_hero_image_engine.ensure_hero_image") as hero:
            publisher.handle_run_now("2026-11-22",client)
        recover.assert_called_once_with("2026-11-22",client,slug,sha,checkpoint=None,candidate_post=post)
        hero.assert_not_called()
        self.assertEqual(shell.call_count,1)
        self.assertEqual(shell.call_args.args[0][:2],["git","ls-remote"])

    def test_retired_cloud_pr_creation_refuses_before_network(self):
        from unittest.mock import patch
        with patch.object(publisher.urllib.request, "urlopen") as net:
            with self.assertRaisesRegex(RuntimeError, "PROTECTED_PRE_PR_IMAGE_ADMISSION_REQUIRED"):
                publisher.GitHubActionsClient("test-only").create_cloud_candidate_pr(
                    "slug", "title", "a"*64, "2026-11-22", "content/test")
        net.assert_not_called()

    def test_new_candidate_rejects_untrusted_image_claim_before_mutation(self):
        from unittest.mock import Mock, patch

        slug, sha = "cloud-image-claim-test", "a" * 64
        article = {"slug": slug, "title": "מאמר", "source_sha256": sha,
                   "canonical_url": f"https://kesher.saharoni.com/blog/{slug}",
                   "post": {"id": slug, "imageProvider": "CuratedEditorial"}}
        verified_hero = {
            "image": f"/images/generated/blog/{slug}.jpg",
            "imageAlt": "תמונת שער מאומתת למאמר",
            "imageProvider": "Pexels",
            "imageIsFallback": False,
            "imageSha256": "b" * 64,
        }
        client = Mock()
        client.lookup_cloud_candidate.side_effect = [
            None,
            {"number": 8889, "html_url": "https://github.com/yanivsa/kesher-website/pull/8889", "head": {"sha": "f" * 40}},
        ]
        mock_posts = Mock()
        mock_posts.read_text.return_value = "[]"
        with patch("scripts.kesher_cloud_article_generator.generate_article", return_value=article), \
             patch("scripts.kesher_cloud_article_generator.load_all_posts", return_value=[]), \
             patch("scripts.kesher_hero_image_engine.ensure_hero_image", return_value=verified_hero) as ensure_hero, \
             patch.object(publisher.subprocess, "run", side_effect=lambda args, **kw: Mock(returncode=2 if args[:2]==["git","ls-remote"] else 0)) as shell, \
             patch.object(publisher.subprocess, "check_output", return_value="https://github.com/yanivsa/kesher-website/pull/8889\n"), \
             patch.object(publisher, "POSTS_FILE", mock_posts):
            publisher.handle_run_now("2026-11-22", client, stage_only=True)
        # Engine always overwrites caller-supplied imageProvider with verified hero metadata
        ensure_hero.assert_called_once()
        self.assertEqual(article["post"]["imageProvider"], "Pexels")
        self.assertFalse(any(c.args[0][:3] == ["gh", "pr", "merge"] for c in shell.call_args_list))
        client.create_cloud_candidate_pr.assert_not_called()

    def test_live_publish_adopts_existing_same_source_candidate(self):
        from unittest.mock import Mock, patch

        sha = "b" * 64
        article = {
            "slug": "existing-cloud-candidate",
            "title": "מאמר",
            "source_sha256": sha,
            "canonical_url": "https://kesher.saharoni.com/blog/existing-cloud-candidate",
            "hero_image": "/images/generated/blog/existing-cloud-candidate.jpg",
        }
        client = Mock()
        client.lookup_cloud_candidate.return_value = {
            "number": 7777, "html_url": "https://github.com/yanivsa/kesher-website/pull/7777"
        }
        with patch("scripts.kesher_cloud_article_generator.generate_article", return_value=article):
            with patch.object(publisher.subprocess, "run") as run:
                out = publisher.handle_run_now("2026-11-22", client, stage_only=True)
        self.assertEqual(out["status"], "candidate_pr_exists")
        self.assertFalse(out["contract_complete"])
        run.assert_not_called()
        client.create_cloud_candidate_pr.assert_not_called()
        client.dispatch.assert_not_called()
        client.merge_pr.assert_not_called()

    def test_non_stage_only_candidate_cannot_publish_even_with_green_ci(self):
        from unittest.mock import Mock, patch

        sha = "c" * 64
        slug = "cloud-publishing-full-test"
        post = {"id": slug, "slug": slug, "title": "מאמר מלא", "content": "תוכן מלא",
                "source_sha256": sha, "date": "2026-11-22"}
        article = {"slug": slug, "title": post["title"], "source_sha256": sha,
                   "canonical_url": f"https://kesher.saharoni.com/blog/{slug}",
                   "hero_image": f"/images/generated/blog/{slug}.jpg", "post": post}
        branch = f"content/kesher-{slug}-{sha[:12]}"
        pr = {"number": 9999, "html_url": "https://github.com/yanivsa/kesher-website/pull/9999",
              "head": {"ref": branch, "sha": "d" * 40}, "draft": False}
        hero = {
            "image": f"/images/generated/blog/{slug}.jpg",
            "imageAlt": "תמונת שער צילומית למאמר מלא",
            "imageProvider": "Pexels",
            "imageIsFallback": False,
            "imageSha256": "e" * 64,
        }
        for existing in (None, pr):
            with self.subTest(existing=bool(existing)):
                client = Mock()
                if existing is None:
                    client.lookup_cloud_candidate.side_effect = [None, pr]
                else:
                    client.lookup_cloud_candidate.return_value = existing
                client.create_cloud_candidate_pr.return_value = pr
                client.get_latest_run.return_value = {"status": "completed", "conclusion": "success", "id": 101,
                                                      "head_sha": "d" * 40}
                client.poll_workflow.return_value = client.get_latest_run.return_value
                client.merge_pr.return_value = {"merged": True}
                mock_posts = Mock()
                mock_posts.read_text.return_value = "[]"
                checkpoint = Mock()
                with patch("scripts.kesher_cloud_article_generator.generate_article", return_value=article), \
                     patch("scripts.kesher_cloud_article_generator.load_all_posts", return_value=[]), \
                     patch("scripts.kesher_hero_image_engine.ensure_hero_image", return_value=hero), \
                     patch.object(publisher.subprocess, "run", side_effect=lambda args, **kw: Mock(returncode=2 if args[:2]==["git","ls-remote"] else 0, stdout="MERGED\n")) as run, \
                     patch.object(publisher.subprocess, "check_output", return_value=pr["html_url"] + "\n"), \
                     patch.object(publisher.time, "sleep"), \
                     patch.object(publisher, "POSTS_FILE", mock_posts), \
                     patch.object(publisher, "deploy_to_cloudflare") as deploy, \
                     patch.object(publisher, "update_article_videos") as update:
                    out = publisher.handle_run_now("2026-11-22", client, stage_only=False, checkpoint=checkpoint)
                self.assertFalse(out["contract_complete"])
                self.assertFalse(out["publication_authorized"])
                self.assertEqual(out["status"], "candidate_pr_pending_ci_and_authority")
                self.assertEqual(out["pr_head_sha"], "d" * 40)
                if existing is not None:
                    checkpoint.assert_called_with(stage_only=True, pr_number=9999, phase="candidate_pr")
                client.get_latest_run.assert_not_called()
                client.poll_workflow.assert_not_called()
                client.dispatch.assert_not_called()
                client.merge_pr.assert_not_called()
                self.assertFalse(any(c.args[0][:3] == ["gh", "pr", "merge"] for c in run.call_args_list))
                self.assertFalse(any(c.args[0][:3] == ["gh", "workflow", "run"] for c in run.call_args_list))
                deploy.assert_not_called()
                update.assert_not_called()
                self.assertFalse(any(c.args[0][:2] == ["git", "push"] and "main" in c.args[0]
                                     for c in run.call_args_list))

    def test_finish_candidate_direct_call_cannot_turn_ci_into_authority(self):
        from unittest.mock import Mock, patch
        client = Mock()
        client.get_latest_run.return_value = {"status": "completed", "conclusion": "success", "head_sha": "a" * 40}
        with patch.object(publisher.subprocess, "run") as run, \
             patch.object(publisher, "deploy_to_cloudflare") as deploy, \
             patch.object(publisher, "update_article_videos") as update:
            result = publisher.finish_candidate("2026-11-22", client, "test", "test", "b" * 64,
                                                "https://kesher.saharoni.com/blog/test", "content/test",
                                                {"number": 9999, "head": {"sha": "a" * 40}})
        self.assertFalse(result["contract_complete"])
        self.assertEqual(result["status"], "candidate_pr_pending_ci_and_authority")
        self.assertEqual(client.mock_calls, [])
        run.assert_not_called()
        deploy.assert_not_called()
        update.assert_not_called()

    def test_live_publish_refuses_missing_github_client_before_content_creation(self):
        from unittest.mock import patch

        with patch("scripts.kesher_cloud_article_generator.generate_article") as gen:
            with self.assertRaisesRegex(RuntimeError, "GITHUB_CLIENT_REQUIRED"):
                publisher.handle_run_now("2026-11-22", None, dry_run=False)
        gen.assert_not_called()

    def test_handle_run_now_dry_run(self):
        from unittest.mock import patch
        from scripts import kesher_cloud_article_generator as generator
        from tests.test_cloud_article_generator import reviewed_fixture

        # Exercise the actual generator and publisher without depending on
        # today's live catalog or reviving an exhausted template.
        with patch.object(generator, "load_all_posts", return_value=[]), \
             patch.object(generator, "select_original_topic", return_value=reviewed_fixture()), \
             patch.object(generator, "generate_hero_image") as hero:
            res = publisher.handle_run_now("2026-11-21", client=None, dry_run=True)
        hero.assert_not_called()
        self.assertEqual(res["action"], "run_now")
        self.assertEqual(res["status"], "dry_run_success")
        self.assertFalse(res["contract_complete"])
        self.assertTrue(res["slug"])
        self.assertTrue(res["article_url"].startswith("https://kesher.saharoni.com/blog/"))

    def test_handle_run_now_dry_run_exhausted_catalog_fails_closed(self):
        from unittest.mock import patch
        from scripts import kesher_cloud_article_generator as generator

        occupied = [dict(topic) for topic in generator.TOPIC_RESERVOIR]
        with patch.object(generator, "load_all_posts", return_value=occupied), \
             patch.object(generator, "generate_hero_image") as hero, \
             patch.object(generator, "synthesize_article_from_brief") as synth:
            with self.assertRaisesRegex(ValueError, "DAILY_EDITORIAL_INPUT_REQUIRED"):
                publisher.handle_run_now("2026-11-21", client=None, dry_run=True)
        hero.assert_not_called()
        synth.assert_not_called()

    def test_extract_video_state_rejection_allows_retry(self):
        import io
        import zipfile
        from unittest.mock import MagicMock

        state_data = {
            "version": 1,
            "items": [
                {
                    "id": "video-attempt-1",
                    "status": "rejected",
                    "technical_reasons": ["Detected male voice pitch"],
                    "failure_signature": "wrong_narrator_gender",
                    "source": {"slug": "test-slug", "content_sha256": "current"},
                }
            ],
        }
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("state.json", json.dumps(state_data))

        mock_client = MagicMock()
        mock_client.get_run_artifact_zip.return_value = buf.getvalue()

        item_id, yt_id = publisher.extract_video_state(mock_client, 12345, "test-slug", "current")
        self.assertEqual(item_id, "video-attempt-1")
        self.assertEqual(yt_id, "")

    def test_extract_video_state_uploaded(self):
        import io
        import zipfile
        from unittest.mock import MagicMock

        state_data = {
            "version": 1,
            "items": [
                {
                    "id": "video-attempt-1",
                    "status": "rejected",
                    "source": {"slug": "test-slug", "content_sha256": "current"},
                },
                {
                    "id": "video-attempt-2",
                    "status": "uploaded",
                    "youtube_id": "yt-real-id-999",
                    "source": {"slug": "test-slug", "content_sha256": "current"},
                },
                {
                    "id": "video-previous-revision",
                    "status": "uploaded",
                    "youtube_id": "yt-stale",
                    "source": {"slug": "test-slug", "content_sha256": "previous"},
                },
            ],
        }
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("state.json", json.dumps(state_data))

        mock_client = MagicMock()
        mock_client.get_run_artifact_zip.return_value = buf.getvalue()

        item_id, yt_id = publisher.extract_video_state(mock_client, 12345, "test-slug", "current")
        self.assertEqual(item_id, "video-attempt-2")
        self.assertEqual(yt_id, "yt-real-id-999")

    def test_extract_short_state_rejection_allows_retry(self):
        import io
        import zipfile
        from unittest.mock import MagicMock

        state_data = {
            "version": 1,
            "items": [
                {
                    "id": "short-attempt-1",
                    "status": "rejected",
                    "technical_reasons": ["Voice retry"],
                    "source": {"slug": "test-slug", "content_sha256": "current"},
                }
            ],
        }
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("state.json", json.dumps(state_data))

        mock_client = MagicMock()
        mock_client.get_run_artifact_zip.return_value = buf.getvalue()

        yt_id = publisher.extract_short_state(mock_client, 12345, "test-slug", "current")
        self.assertEqual(yt_id, "")

    def test_workflow_supports_issue_opened_trigger(self):
        content = yaml.safe_load(self.workflow_path.read_text(encoding="utf-8"))
        on_block = content.get("on") or content.get(True) or {}
        self.assertIn("issues", on_block)
        self.assertEqual(on_block["issues"].get("types"), ["opened"])

        permissions = content.get("permissions", {})
        self.assertEqual(permissions.get("issues"), "write")


if __name__ == "__main__":
    unittest.main()
