"""Regression tests for deploy SHA supersession and durable attempt budget."""
from __future__ import annotations

import copy
import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from scripts import kesher_content_controller as controller
from scripts import kesher_content_controller_stabilized as stabilized
from scripts.kesher_content_controller_stabilized import _DuplicateDispatchSuppressed

TZ = ZoneInfo("Asia/Jerusalem")
SITE_URL = controller.SITE_URL


def make_post(slug: str = "test-post", title: str = "כותרת בדיקה", image: str = "/images/generated/blog/test-post.png") -> dict:
    return {
        "id": slug,
        "slug": slug,
        "title": title,
        "date": "2026-08-19",
        "category": "זוגיות",
        "excerpt": "תקציר בדיקה ארוך מספיק לצורך המבחן",
        "content": "<p>תוכן בדיקה מלא</p>",
        "image": image,
    }


def make_html(post: dict, content_sha: str | None = None) -> str:
    slug = post.get("slug") or post.get("id")
    canonical_url = f"{SITE_URL}/blog/{slug}"
    image = post.get("image")
    sha = content_sha or controller._post_source_sha256(post)
    return (
        f"<!doctype html><html><head><title>{post['title']}</title>"
        f"<link rel='canonical' href='{canonical_url}'>"
        f"<meta property='og:url' content='{canonical_url}'>"
        f"<meta property='og:image' content='{SITE_URL}{image}'>"
        f"<meta name='kesher:content-sha256' content='{sha}'>"
        f"</head><body><h1>{post['title']}</h1><div>{post['content']}</div></body></html>"
    )


class MockGitHub:
    def __init__(self, main_sha: str = "sha_main_a") -> None:
        self._main_sha = main_sha
        self.dispatches: list[tuple[str, dict | None]] = []
        self.runs: list[dict] = []
        self.posts: list[dict] = [make_post()]
        self.saved_state: dict = {}

    def main_sha(self) -> str:
        return self._main_sha

    def posts_on_main(self, ref: str = "main") -> list[dict]:
        return copy.deepcopy(self.posts)

    def contents_json(self, path: str, ref: str = "main") -> list[dict]:
        return copy.deepcopy(self.posts)

    def active_workflow_run(self, workflow: str, *, production_only: bool = False) -> dict | None:
        for r in self.runs:
            if r.get("workflow") == workflow and r.get("status") != "completed":
                return copy.deepcopy(r)
        return None

    def workflow_runs(self, workflow: str) -> list[dict]:
        return [copy.deepcopy(r) for r in self.runs if r.get("workflow") == workflow]

    def dispatch(self, workflow: str, inputs: dict | None = None) -> None:
        self.dispatches.append((workflow, copy.deepcopy(inputs)))

    def save_controller_state(self, state: dict) -> None:
        self.saved_state = copy.deepcopy(state)

    def open_article_prs(self, target_slot: str | None = None) -> list:
        return []


class MockSite:
    def __init__(self, responses: dict[str, tuple[int, str]] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[str] = []

    def get(self, url: str) -> tuple[int, str]:
        self.calls.append(url)
        return self.responses.get(url, (404, "Not Found"))


class DeployShaSupersessionAndBudgetTests(unittest.TestCase):
    def test_completed_deploy_sha_a_superseded_by_newer_main_sha_b(self) -> None:
        gh = MockGitHub(main_sha="sha_b" * 8)
        site = MockSite()  # All 404
        ctrl = stabilized.StabilizedRuntimeV5Controller(
            gh, site, now=datetime(2026, 8, 19, 10, 0, tzinfo=TZ)
        )
        post = make_post()
        gh.posts = [post]

        state = {
            "schema_version": 5,
            "cycle": "2026-08-19",
            "status": "article_deploying",
            "article": {
                "slug": post["slug"],
                "quality_content_sha256": "sha_content_b" * 4,
                "deploy_attempts": 1,
            },
            "pending_dispatches": {
                controller.DEPLOY_WORKFLOW: {
                    "workflow": controller.DEPLOY_WORKFLOW,
                    "cycle": "2026-08-19",
                    "inputs": {},
                    "intent_at": "2026-08-19T06:00:00+00:00",
                    "status": "completed_success",
                    "dispatch_head_sha": "sha_a" * 8,
                    "observed_active_run_id": 101,
                    "conclusion": "success",
                }
            },
            "history": [],
        }

        # Guarded dispatch must detect that main is now sha_b != sha_a, record supersession,
        # clear the completed_success intent for sha_a, and permit dispatching sha_b
        raw_dispatched = []
        def raw_dispatch(wf, inp):
            raw_dispatched.append((wf, inp))

        ctrl._guarded_dispatch(
            state, controller.DEPLOY_WORKFLOW, None, raw_dispatch
        )

        self.assertEqual(len(raw_dispatched), 1)
        self.assertEqual(raw_dispatched[0][0], controller.DEPLOY_WORKFLOW)

        # Deploy history must record the supersession
        deploy_history = state.get("deploy_history", [])
        self.assertEqual(len(deploy_history), 1)
        self.assertEqual(deploy_history[0]["superseded_sha"], "sha_a" * 8)
        self.assertEqual(deploy_history[0]["current_sha"], "sha_b" * 8)
        self.assertEqual(deploy_history[0]["superseded_status"], "completed_success")

        # New pending dispatch must be for sha_b
        pending = state["pending_dispatches"][controller.DEPLOY_WORKFLOW]
        self.assertEqual(pending["dispatch_head_sha"], "sha_b" * 8)
        self.assertEqual(pending["status"], "dispatched")

    def test_repeated_tick_suppresses_duplicate_b_dispatch(self) -> None:
        gh = MockGitHub(main_sha="sha_b" * 8)
        site = MockSite()
        ctrl = stabilized.StabilizedRuntimeV5Controller(
            gh, site, now=datetime(2026, 8, 19, 10, 0, tzinfo=TZ)
        )
        state = {
            "schema_version": 5,
            "cycle": "2026-08-19",
            "pending_dispatches": {
                controller.DEPLOY_WORKFLOW: {
                    "workflow": controller.DEPLOY_WORKFLOW,
                    "cycle": "2026-08-19",
                    "inputs": {},
                    "intent_at": "2026-08-19T07:00:00+00:00",
                    "dispatched_at": "2026-08-19T07:00:00+00:00",
                    "status": "dispatched",
                    "dispatch_head_sha": "sha_b" * 8,
                }
            },
        }

        raw_dispatched = []
        with self.assertRaises(_DuplicateDispatchSuppressed):
            ctrl._guarded_dispatch(
                state, controller.DEPLOY_WORKFLOW, None, lambda w, i: raw_dispatched.append((w, i))
            )
        self.assertEqual(raw_dispatched, [])

    def test_late_completion_of_a_cannot_satisfy_b(self) -> None:
        gh = MockGitHub(main_sha="sha_b" * 8)
        # Old run for sha_a completes on GitHub
        gh.runs = [{
            "id": 999,
            "workflow": controller.DEPLOY_WORKFLOW,
            "event": "workflow_dispatch",
            "head_sha": "sha_a" * 8,
            "head_branch": "main",
            "status": "completed",
            "conclusion": "success",
            "created_at": "2026-08-19T07:01:00+00:00",
        }]
        ctrl = stabilized.StabilizedRuntimeV5Controller(
            gh, MockSite(), now=datetime(2026, 8, 19, 10, 0, tzinfo=TZ)
        )
        state = {
            "schema_version": 5,
            "cycle": "2026-08-19",
            "pending_dispatches": {
                controller.DEPLOY_WORKFLOW: {
                    "workflow": controller.DEPLOY_WORKFLOW,
                    "cycle": "2026-08-19",
                    "inputs": {},
                    "intent_at": "2026-08-19T07:00:00+00:00",
                    "status": "dispatched",
                    "dispatch_head_sha": "sha_b" * 8,
                }
            },
        }

        # Run 999 for sha_a must NOT match dispatch_head_sha sha_b
        with self.assertRaises(_DuplicateDispatchSuppressed):
            ctrl._guarded_dispatch(
                state, controller.DEPLOY_WORKFLOW, None, lambda w, i: None
            )
        pending = state["pending_dispatches"][controller.DEPLOY_WORKFLOW]
        # Must still be waiting for sha_b run visibility, not marked completed_success
        self.assertNotEqual(pending.get("status"), "completed_success")
        self.assertNotEqual(pending.get("observed_active_run_id"), 999)

    def test_deploy_attempt_budget_exhaustion_blocks(self) -> None:
        post = make_post()
        gh = MockGitHub(main_sha="sha_main" * 8)
        gh.posts = [post]
        site = MockSite()  # 404
        ctrl = stabilized.StabilizedRuntimeV5Controller(
            gh, site, now=datetime(2026, 8, 19, 10, 0, tzinfo=TZ)
        )
        state = {
            "schema_version": 5,
            "cycle": "2026-08-19",
            "status": "article_deploying",
            "article": {
                "slug": post["slug"],
                "quality_content_sha256": controller._post_source_sha256(post),
                "deploy_attempts": controller.MAX_DEPLOY_ATTEMPTS,  # 5
            },
            "history": [],
        }

        is_pub, action = ctrl._ensure_article_public_and_deployed(state)
        self.assertFalse(is_pub)
        self.assertIsNotNone(action)
        self.assertEqual(action.kind, "block")
        self.assertEqual(state.get("status"), "blocked")
        self.assertEqual(state["article"].get("deploy_status"), "exhausted")
        self.assertEqual(state.get("last_error", {}).get("code"), "DEPLOY_ATTEMPTS_EXHAUSTED")
        self.assertEqual(gh.dispatches, [])  # Zero dispatches!

        # Subsequent heartbeat emits zero dispatches and stays blocked
        is_pub2, action2 = ctrl._ensure_article_public_and_deployed(state)
        self.assertFalse(is_pub2)
        self.assertEqual(action2.kind, "block")
        self.assertEqual(gh.dispatches, [])

    def test_external_deployment_reconciliation_does_not_consume_budget(self) -> None:
        post = make_post()
        gh = MockGitHub(main_sha="sha_main" * 8)
        gh.posts = [post]
        content_sha = controller._post_source_sha256(post)
        url = f"{SITE_URL}/blog/{post['slug']}"
        site = MockSite({
            url: (200, make_html(post, content_sha)),
            f"{SITE_URL}{post['image']}": (200, "PNG_BYTES"),
        })
        ctrl = stabilized.StabilizedRuntimeV5Controller(
            gh, site, now=datetime(2026, 8, 19, 10, 0, tzinfo=TZ)
        )
        state = {
            "schema_version": 5,
            "cycle": "2026-08-19",
            "status": "blocked",
            "article": {
                "slug": post["slug"],
                "quality_content_sha256": content_sha,
                "deploy_attempts": controller.MAX_DEPLOY_ATTEMPTS,  # 5
                "deploy_status": "exhausted",
            },
            "history": [],
        }

        is_pub, action = ctrl._ensure_article_public_and_deployed(state)
        self.assertTrue(is_pub)
        self.assertIsNone(action)
        self.assertEqual(state.get("status"), "article_live")
        self.assertTrue(state["article"].get("live"))
        self.assertEqual(state["article"].get("deploy_attempts"), 5)  # Did NOT increment!
        self.assertEqual(gh.dispatches, [])


if __name__ == "__main__":
    unittest.main()

class ExistingDeployReceiptTests(unittest.TestCase):
    """Actual byte proof fixture; green run or title alone is insufficient."""
    def setUp(self):
        import base64, hashlib, json
        from tests.test_kesher_article_public import HERO, html_fixture, post_fixture
        from scripts.kesher_publication_manifest import generate
        from pathlib import Path
        import tempfile
        self.base64, self.hashlib, self.json = base64, hashlib, json
        self.hero = HERO
        self.main = "b" * 40
        self.deploy = "a" * 40
        self.post = {**post_fixture(), "id": "exact-deploy-test", "slug": "exact-deploy-test",
                     "image": "/images/blog/exact-legacy.png"}
        self.source_sha = controller._post_source_sha256(self.post)
        self.state = {"cycle": self.post["date"], "status": "blocked", "history": [],
                      "article": {"slug": self.post["slug"], "quality_content_sha256": self.source_sha,
                                  "deploy_run_id": 123, "deploy_attempts": 5, "deploy_status": "exhausted"},
                      "last_error": {"stage": "article", "code": "DEPLOY_ATTEMPTS_EXHAUSTED"}}
        self.gh = MockGitHub(main_sha=self.main)
        self.gh.posts = [self.post]
        self.run = {"id": 123, "workflow_id": 286470682, "path": ".github/workflows/deploy.yml",
                    "head_branch": "main", "status": "completed", "conclusion": "success",
                    "event": "workflow_dispatch", "run_attempt": 1, "head_sha": self.deploy,
                    "repository": {"full_name": "yanivsa/kesher-website"},
                    "head_repository": {"full_name": "yanivsa/kesher-website"}}
        self.gh.workflow_run_by_id = lambda rid: copy.deepcopy(self.run) if rid == 123 else None
        self.gh.request = lambda method, url: {
            "encoding": "base64", "type": "file",
            "content": base64.b64encode(self.hero).decode(),
            "sha": hashlib.sha1(b"blob " + str(len(self.hero)).encode() + b"\0" + self.hero).hexdigest(),
        }
        self.page = html_fixture(self.post, markers=False).decode()
        self.manifest = {"schema_version": 1, "deploy_sha": self.deploy, "articles": {},
                         "exclusions": [{"id": self.post["slug"], "reason": "unsupported_legacy_hero_path"}]}
        self.site = MockSite({SITE_URL + "/blog/" + self.post["slug"]: (200, self.page)})
        self.site.get_bytes = self.get_bytes
        self.ctrl = stabilized.StabilizedRuntimeV5Controller(
            self.gh, self.site, now=datetime(2026, 9, 17, 10, 0, tzinfo=TZ))

    def get_bytes(self, url):
        if url == SITE_URL + "/.well-known/kesher-publication.json":
            return 200, self.json.dumps(self.manifest).encode()
        if url == SITE_URL + self.post["image"]:
            return 200, self.hero
        if url == SITE_URL + "/blog/" + self.post["slug"]:
            return 200, self.page.encode("utf-8")
        return 404, b""

    def test_exact_legacy_exclusion_is_durable_hold_not_success_or_retry(self):
        observed = self.ctrl._observe_existing_deploy(self.state, self.post, self.page)
        self.assertIsNotNone(observed)
        self.assertEqual(observed["outcome"], "unsupported_legacy_hero_path")
        self.assertFalse(observed["publication_authorized"])
        # Reconciliation is deliberately limited to this fixture's exact article.
        self.ctrl._reconcile_existing_current_day_article = lambda state, posts: [self.post]
        self.assertFalse(self.ctrl._ensure_article_public_and_deployed(self.state)[0])
        self.assertEqual(self.state["article"]["deploy_attempts"], 5)
        self.assertEqual(self.state["article"]["deploy_status"], "hero_contract_hold")
        self.assertEqual(self.state["last_error"]["code"], "ARTICLE_HERO_CONTRACT_HOLD")
        self.assertFalse(self.state["article"]["live"])
        history = copy.deepcopy(self.state["history"])
        self.assertFalse(self.ctrl._ensure_article_public_and_deployed(self.state)[0])
        self.assertEqual(history, self.state["history"])
        self.assertEqual(self.gh.dispatches, [])

    def test_green_run_wrong_source_or_manifest_does_not_create_receipt(self):
        self.run["head_sha"] = "c" * 40
        self.assertIsNone(self.ctrl._observe_existing_deploy(self.state, self.post, self.page))
        self.run["head_sha"] = self.deploy
        self.manifest["exclusions"].append(self.manifest["exclusions"][0])
        self.assertIsNone(self.ctrl._observe_existing_deploy(self.state, self.post, self.page))
        self.manifest["exclusions"].pop()
        self.assertIsNone(self.ctrl._observe_existing_deploy(self.state, self.post,
            self.page.replace("תוכן", "תוכן שונה")))
        self.state["article"]["quality_content_sha256"] = "d" * 64
        self.assertIsNone(self.ctrl._observe_existing_deploy(self.state, self.post, self.page))

    def test_exact_manifest_record_is_observed_without_schema6_authority(self):
        from tests.test_kesher_article_public import html_fixture
        from scripts.kesher_publication_manifest import generate
        from pathlib import Path
        import tempfile
        self.post["image"] = "/images/generated/blog/exact.png"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            route = root / "blog" / self.post["slug"] / "index.html"
            route.parent.mkdir(parents=True)
            route.write_bytes(html_fixture(self.post, markers=False))
            path = root / self.post["image"].lstrip("/")
            path.parent.mkdir(parents=True)
            path.write_bytes(self.hero)
            self.manifest = generate(root, [self.post], self.deploy)
            self.page = route.read_text()
        self.site.responses[SITE_URL + "/blog/" + self.post["slug"]] = (200, self.page)
        observed = self.ctrl._observe_existing_deploy(self.state, self.post, self.page)
        self.assertIsNotNone(observed)
        self.assertEqual(observed["outcome"], "exact_public_manifest_record")
        self.assertFalse(observed["publication_authorized"])
        self.ctrl._reconcile_existing_current_day_article = lambda state, posts: [self.post]
        self.assertTrue(self.ctrl._ensure_article_public_and_deployed(self.state)[0])
        self.assertEqual(self.state["article"]["deploy_attempts"], 5)
        self.assertEqual(self.state["article"]["deploy_status"], "completed_success")
        self.assertEqual(self.gh.dispatches, [])

    def test_inconsistent_second_read_never_settles(self):
        from unittest.mock import Mock
        original = self.get_bytes
        target = SITE_URL + "/blog/" + self.post["slug"]
        reads = []
        def moving(url):
            if url == target:
                reads.append(url)
                if len(reads) > 1:
                    return 200, b"different public bytes"
            return original(url)
        self.site.get_bytes = moving
        self.assertIsNone(self.ctrl._observe_existing_deploy(self.state, self.post, self.page))
        self.assertEqual(len(reads), 2)
        reads.clear()
        def moving_hero(url):
            if url == SITE_URL + self.post["image"]:
                reads.append(url)
                if len(reads) > 1:
                    return 200, b"different hero bytes"
            return original(url)
        self.site.get_bytes = moving_hero
        self.assertIsNone(self.ctrl._observe_existing_deploy(self.state, self.post, self.page))
        self.assertEqual(len(reads), 2)

    def test_exact_recovery_holds_unsettled_intents_and_archives_exact_terminal_intent(self):
        from tests.test_kesher_article_public import html_fixture
        from scripts.kesher_publication_manifest import generate
        from pathlib import Path
        import tempfile
        self.post["image"] = "/images/generated/blog/exact.png"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            route = root / "blog" / self.post["slug"] / "index.html"
            route.parent.mkdir(parents=True)
            route.write_bytes(html_fixture(self.post, markers=False))
            path = root / self.post["image"].lstrip("/")
            path.parent.mkdir(parents=True)
            path.write_bytes(self.hero)
            self.manifest = generate(root, [self.post], self.deploy)
            self.page = route.read_text()
        self.site.responses[SITE_URL + "/blog/" + self.post["slug"]] = (200, self.page)
        self.ctrl._reconcile_existing_current_day_article = lambda state, posts: [self.post]
        workflow = controller.DEPLOY_WORKFLOW
        pending = {"cycle": self.state["cycle"], "status": "uncertain", "dispatch_head_sha": self.deploy}
        self.state["pending_dispatches"] = {workflow: pending}
        self.assertFalse(self.ctrl._ensure_article_public_and_deployed(self.state)[0])
        self.assertEqual(self.state["pending_dispatches"][workflow], pending)
        self.assertEqual(self.state["article"]["deploy_attempts"], 5)
        pending.update(status="completed_success", conclusion="success", observed_active_run_id=123)
        self.gh.runs = [{"workflow": workflow, "status": "in_progress"}]
        self.assertFalse(self.ctrl._ensure_article_public_and_deployed(self.state)[0])
        self.assertEqual(self.state["pending_dispatches"][workflow], pending)
        self.gh.runs = []
        self.assertTrue(self.ctrl._ensure_article_public_and_deployed(self.state)[0])
        self.assertNotIn(workflow, self.state["pending_dispatches"])
        self.assertEqual(self.state["article"]["settled_deploy_intents"][0]["settled_pending_deploy"], pending)
        self.assertEqual(self.state["article"]["deploy_attempts"], 5)
        self.assertTrue(self.ctrl._ensure_article_public_and_deployed(self.state)[0])
        self.assertEqual(len(self.state["article"]["settled_deploy_intents"]), 1)
        self.assertEqual(self.gh.dispatches, [])
