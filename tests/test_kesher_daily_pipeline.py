from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from tests.test_media_provenance_contract import audio_fixture
from scripts.kesher_runtime.github import GitHubStateStore
from scripts.kesher_runtime.identity import MediaIdentity, SourceIdentity
from scripts.kesher_runtime.media_state import CanonicalMediaState
from scripts.kesher_runtime.state import bind_source, new_state, plan_command
from scripts.kesher_runtime.worker import WorkerContext
from tests.test_kesher_canonical_state import CODE, NOW, ContentsServer


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "kesher_daily_pipeline.py"
SPEC = importlib.util.spec_from_file_location("kesher_daily_pipeline", MODULE_PATH)
pipeline = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(pipeline)

REVIEWER_PATH = Path(__file__).resolve().parents[1] / "scripts" / "jules_video_reviewer.py"
REVIEWER_SPEC = importlib.util.spec_from_file_location("jules_video_reviewer", REVIEWER_PATH)
reviewer = importlib.util.module_from_spec(REVIEWER_SPEC)
assert REVIEWER_SPEC and REVIEWER_SPEC.loader
REVIEWER_SPEC.loader.exec_module(reviewer)

EVIDENCE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "prepare_jules_video_evidence.py"
EVIDENCE_SPEC = importlib.util.spec_from_file_location("prepare_jules_video_evidence", EVIDENCE_PATH)
evidence = importlib.util.module_from_spec(EVIDENCE_SPEC)
assert EVIDENCE_SPEC and EVIDENCE_SPEC.loader
EVIDENCE_SPEC.loader.exec_module(evidence)


def hebrew_post(slug: str = "new-post", published: str = "2026-08-10") -> dict:
    return {
        "id": slug,
        "slug": slug,
        "title": "איך עוזרים לילד להסתגל לשינוי?",
        "date": published,
        "category": "הדרכת הורים",
        "subcategory": "ילדים מחוננים",
        "excerpt": "שינוי במסגרת עלול לעורר חשש. הנה דרך מעשית לעזור לילד.",
        "content": "<p>הקשיבו לחשש, הגדירו תקופת ניסיון ודברו שוב לאחר כמה מפגשים.</p>",
    }


class PipelineTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.state_dir = self.root / "state"
        self.posts_file = self.root / "posts.json"
        self.patches = [
            mock.patch.object(pipeline, "STATE_DIR", self.state_dir),
            mock.patch.object(pipeline, "STATE_FILE", self.state_dir / "state.json"),
            mock.patch.object(pipeline, "POSTS_FILE", self.posts_file),
        ]
        for patcher in self.patches:
            patcher.start()

    def tearDown(self) -> None:
        for patcher in reversed(self.patches):
            patcher.stop()
        self.temporary.cleanup()

    def write_posts(self, posts: list[dict]) -> None:
        self.posts_file.write_text(json.dumps(posts, ensure_ascii=False), encoding="utf-8")

    def claimed_media_state(self, item: dict) -> CanonicalMediaState:
        """Media effects require a claimed command, not a legacy artifact dictionary."""
        source = item["source"]
        identity = SourceIdentity(source["date"], source["slug"], source["content_sha256"])
        target = MediaIdentity(identity, "overview")
        canonical = bind_source(new_state(), identity, now=NOW)
        canonical, command_id = plan_command(canonical, target, "publish", 1, {}, code_sha=CODE, now=NOW)
        store = GitHubStateStore(ContentsServer(canonical), "owner/repo")
        context = WorkerContext(store, command_id, "123/1", target, code_sha=CODE, now=lambda: NOW)
        context.claim()
        self.state_dir.mkdir(parents=True, exist_ok=True)
        return CanonicalMediaState(context, item, encryption_key="test-only-upload-capability-key")

    def test_selects_newest_unused_published_hebrew_article(self) -> None:
        older = hebrew_post("older", "2026-08-01")
        newest = hebrew_post("newest", "2026-08-10")
        future = hebrew_post("future", "2099-01-01")
        self.write_posts([older, newest, future])
        state = {"version": 1, "items": [], "updated_at": pipeline.utc_now()}
        selected = pipeline.select_newest_unused_article(state)
        self.assertEqual(selected["slug"], "newest")
        state["items"].append({"source": {"slug": "newest", "content_sha256": selected["content_sha256"]}})
        selected = pipeline.select_newest_unused_article(state)
        self.assertEqual(selected["slug"], "older")

    def test_source_metadata_has_no_default_or_unsupported_metadata(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        metadata = source["youtube_metadata"]
        self.assertEqual(metadata["title"], "איך עוזרים לילד להסתגל לשינוי?")
        lines = [line.strip() for line in metadata["description"].splitlines() if line.strip()]
        self.assertIn(source["canonical_url"], lines)
        self.assertIn(pipeline.SITE_URL, lines)
        self.assertIn(pipeline.APPOINTMENT_URL, lines)
        self.assertEqual(metadata["tags"], ["הדרכת הורים", "ילדים מחוננים"])
        pipeline.require_hebrew(metadata["description"], "description", allow_url=True)

    def test_source_metadata_supports_distinct_media_seo(self) -> None:
        post = hebrew_post()
        post.update({
            "videoTitle": "איך מחזירים אמון בזוגיות אחרי משבר?",
            "videoTags": ["אמון בזוגיות", "תקשורת זוגית"],
            "shortTitle": "מריבות בזוגיות: שלושה סימנים שהוויכוח יצא משליטה",
            "shortTags": ["מריבות בזוגיות", "איך לריב נכון"],
            "shortHook": "כששני אנשים נלחמים על ההגה — אף אחד כבר לא מנווט את הקשר.",
        })
        source = pipeline.source_metadata(post)
        self.assertEqual(source["youtube_metadata"]["title"], post["videoTitle"])
        self.assertIn("אמון בזוגיות", source["youtube_metadata"]["tags"])
        self.assertEqual(source["short_youtube_metadata"]["title"], post["shortTitle"])
        self.assertIn("מריבות בזוגיות", source["short_youtube_metadata"]["tags"])
        self.assertEqual(source["short_hook"], post["shortHook"])
        self.assertIn(post["videoTitle"], pipeline.generation_prompt(source))

    def test_enhancement_media_credits_are_added_only_when_stock_is_used(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        item = {
            "youtube_metadata": source["youtube_metadata"],
            "enhancement_assets_used": [{"provider": "pexels", "type": "broll"}],
        }
        metadata = pipeline.apply_enhancement_media_credits(item)
        lines = [line.strip() for line in metadata["description"].splitlines() if line.strip()]
        self.assertIn("קטעי וידאו משלימים מפקסלס: https://www.pexels.com/", lines)
        pipeline.require_hebrew(metadata["description"], "description", allow_url=True)

        item["enhancement_assets_used"] = []
        metadata_without_new_credit = pipeline.apply_enhancement_media_credits(item)
        self.assertEqual(
            metadata_without_new_credit["description"].count("https://www.pexels.com/"),
            1,
        )

    def test_youtube_description_requires_three_separate_links(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        article_only = f"תיאור בעברית\n{source['canonical_url']}"
        with self.assertRaisesRegex(pipeline.PipelineError, "standalone Kesher site URL"):
            pipeline.validate_youtube_description_links(article_only, source["canonical_url"])

        without_appointment = (
            f"תיאור בעברית\n{source['canonical_url']}\n{pipeline.SITE_URL}"
        )
        with self.assertRaisesRegex(pipeline.PipelineError, "appointment URL"):
            pipeline.validate_youtube_description_links(without_appointment, source["canonical_url"])

    def test_article_body_uses_id_when_published_post_has_no_slug(self) -> None:
        post = hebrew_post("id-only-article")
        post.pop("slug")
        self.write_posts([post])
        source = pipeline.source_metadata(post)

        self.assertEqual(pipeline.article_body_for_item({"source": source}), source["body"])

    def test_article_body_ignores_unrelated_posts_with_invalid_metadata(self) -> None:
        valid_post = hebrew_post("valid-slug")
        invalid_post = hebrew_post("unrelated-invalid-slug")
        invalid_post["title"] = "Title with Latin"
        self.write_posts([invalid_post, valid_post])
        source = pipeline.source_metadata(valid_post)

        self.assertEqual(pipeline.article_body_for_item({"source": source}), source["body"])

    def test_generation_prompt_always_requests_female_hebrew_voice(self) -> None:
        prompt = pipeline.generation_prompt(pipeline.source_metadata(hebrew_post()))
        self.assertIn("כל הקריינות, מתחילת הסרטון ועד סופו, בקול נשי בלבד", prompt)
        self.assertIn("אין להשתמש בקול גברי", prompt)
        self.assertIn("אם אין אפשרות להבטיח קול נשי — אל תפיק תוצר", prompt)
        self.assertIn("תזכורת מחייבת: הקריינות כולה בקול נשי ישראלי בלבד", prompt)
        self.assertIn("בעברית טבעית בלבד", prompt)

    def test_voice_constraint_version_and_failure_fingerprint_are_durable(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        item = pipeline.new_item(source)
        item["generation_prompt_sha256"] = "prompt-sha"
        self.assertEqual(item["voice_constraint_version"], "female-he-v2")
        self.assertEqual(
            pipeline.voice_failure_fingerprint(item),
            f"wrong_narrator_gender:prompt-sha:{source['content_sha256']}",
        )

    def test_voice_runtime_rejects_male_audio_on_all_attempts(self) -> None:
        with mock.patch.object(pipeline, "estimate_voice_pitch", return_value=129.0):
            early = pipeline.validate_female_voice(
                Path("unused.mp4"),
                {"fresh_generation_attempt": 2},
            )
            fallback = pipeline.validate_female_voice(
                Path("unused.mp4"),
                {"fresh_generation_attempt": 3},
            )

        self.assertFalse(early[0])
        self.assertFalse(fallback[0])
        self.assertIn("Israeli female voice required", fallback[2])

    def test_latin_visible_metadata_is_rejected(self) -> None:
        post = hebrew_post()
        post["title"] = "טיפ Parenting"
        with self.assertRaisesRegex(pipeline.PipelineError, "Latin"):
            pipeline.source_metadata(post)

    def test_gta6_owner_keyword_only_in_exact_article_title(self) -> None:
        post = hebrew_post("gta-6-parental-boundaries")
        post["title"] = "GTA 6 לילדים: למה דווקא לי אסור?"
        post["videoTitle"] = "איך מדברים עם ילדים על משחקים וגבולות?"
        post["shortTitle"] = "גבולות משחקים בקצרה"
        source = pipeline.source_metadata(post)
        self.assertEqual(source["title"], post["title"])
        self.assertTrue(source["body"].startswith(post["title"]))
        self.assertEqual(source["video_title"], post["videoTitle"])
        self.assertEqual(source["short_title"], post["shortTitle"])
        self.assertEqual(source["youtube_metadata"]["title"], post["videoTitle"])
        self.assertEqual(source["short_youtube_metadata"]["title"], post["shortTitle"])
        self.assertNotIn("GTA", source["youtube_metadata"]["title"])
        self.assertIn(post["videoTitle"], pipeline.generation_prompt(source))

    def test_gta6_title_exception_never_weakens_other_language_guards(self) -> None:
        original = hebrew_post("gta-6-parental-boundaries")
        original.update({
            "title": "GTA 6 לילדים: למה דווקא לי אסור?",
            "videoTitle": "שיחה עם ילדים על משחקים",
            "shortTitle": "גבולות במשחקים",
        })
        cases = [
            ("different article", {"id": "different-article", "slug": "different-article"}),
            ("divergent slug", {"slug": "unrelated-article"}),
            ("lowercase", {"title": "gta 6 לילדים?"}),
            ("not at start", {"title": "האם GTA 6 מתאים לילדים?"}),
            ("changed number", {"title": "GTA 7 לילדים?"}),
            ("missing separator", {"title": "GTA 6לילדים?"}),
            ("no Hebrew after acronym", {"title": "GTA 6 !"}),
            ("extra title Latin", {"title": "GTA 6 לילדים – online"}),
            ("excerpt Latin", {"excerpt": "הדרכה על screen time"}),
            ("visible body Latin", {"content": "<p>דיון על GTA 6 בבית</p>"}),
            ("media title Latin", {"videoTitle": "GTA 6 סרטון"}),
            ("short media title Latin", {"shortTitle": "GTA 6 בקצרה"}),
            ("tags Latin", {"videoTags": ["GTA 6"]}),
        ]
        for label, changed in cases:
            with self.subTest(label=label):
                with self.assertRaisesRegex(pipeline.PipelineError, "Latin|no Hebrew"):
                    pipeline.source_metadata({**original, **changed})

    def test_auth_json_must_be_nonempty_storage_state(self) -> None:
        with mock.patch.dict(os.environ, {"NOTEBOOKLM_HOME": str(self.root / "missing")}, clear=True):
            with self.assertRaisesRegex(pipeline.PipelineError, "missing"):
                pipeline.notebooklm_env()
        with mock.patch.dict(os.environ, {"NOTEBOOKLM_AUTH_JSON": "{}"}, clear=True):
            with self.assertRaisesRegex(pipeline.PipelineError, "storage-state"):
                pipeline.notebooklm_env()

    def test_auth_file_allows_master_token_recovery_path(self) -> None:
        profile = self.root / "notebooklm" / "profiles" / "default"
        profile.mkdir(parents=True)
        (profile / "storage_state.json").write_text(
            json.dumps({"cookies": [{"name": "fixture", "value": "redacted"}]}),
            encoding="utf-8",
        )
        with mock.patch.dict(os.environ, {"NOTEBOOKLM_HOME": str(self.root / "notebooklm")}, clear=True):
            env = pipeline.notebooklm_env()
        self.assertNotIn("NOTEBOOKLM_AUTH_JSON", env)
        self.assertEqual(env["NOTEBOOKLM_HOME"], str(self.root / "notebooklm"))

    def test_preflight_requires_exact_pinned_version_and_live_token(self) -> None:
        with mock.patch.object(pipeline.importlib.metadata, "version", return_value=pipeline.NOTEBOOKLM_REQUIRED_VERSION), mock.patch.object(
            pipeline, "run_notebooklm", return_value={"status": "ok", "checks": {"token_fetch": True}}
        ):
            self.assertEqual(pipeline.auth_preflight()["auth_status"], "ok")
        with mock.patch.object(pipeline.importlib.metadata, "version", return_value="0.8.1"):
            with self.assertRaisesRegex(pipeline.PipelineError, rf"must be {re.escape(pipeline.NOTEBOOKLM_REQUIRED_VERSION)}"):
                pipeline.auth_preflight()

    def test_generation_persists_exact_task_and_source_ids(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        self.write_posts([hebrew_post()])
        with mock.patch.object(pipeline, "NEW_SOURCE_NOTEBOOK_ID", "production-notebook"):
            state = self.claimed_media_state(pipeline.new_item(source))
        item = state.item
        pipeline.save_state(state)
        with mock.patch.object(pipeline, "run_notebooklm", return_value={"source": {"id": "source-exact"}}) as source_run:
            pipeline.add_source(state, item)
        source_args = source_run.call_args.args[0]
        self.assertEqual(source_args[source_args.index("--notebook") + 1], "production-notebook")
        self.assertEqual(item["source_id"], "source-exact")
        with mock.patch.object(pipeline, "run_notebooklm", return_value={"task_id": "task-exact"}) as run:
            pipeline.start_generation(state, item)
        self.assertEqual(item["task_id"], "task-exact")
        self.assertEqual(item["artifact_id"], "task-exact")
        self.assertEqual(item["status"], "generating")
        self.assertIn("כל הקריינות, מתחילת הסרטון ועד סופו, בקול נשי בלבד", item["generation_prompt"])
        self.assertEqual(item["generation_prompt_sha256"], pipeline.sha256_text(item["generation_prompt"]))
        arguments = run.call_args.args[0]
        self.assertEqual(arguments[arguments.index("--notebook") + 1], "production-notebook")
        self.assertEqual(arguments[arguments.index("--style") + 1], "auto")
        self.assertNotIn("--style-prompt", arguments)
        restored = CanonicalMediaState(state.context, item)
        self.assertEqual(restored.item["source_id"], "source-exact")
        self.assertEqual(restored.item["task_id"], "task-exact")
        self.assertEqual(restored.item["artifact_id"], "task-exact")
        effects = state.context.store.load().state["commands"][state.context.command_id]["effects"]
        self.assertEqual(effects["provider_source"]["receipt"], {"source_id": "source-exact"})
        self.assertEqual(effects["provider_generation"]["receipt"], {"task_id": "task-exact", "artifact_id": "task-exact"})
        self.assertFalse((self.state_dir / "state.json").exists())

    def test_rejected_same_day_item_allows_different_unused_source(self) -> None:
        prior_post = hebrew_post(slug="prior")
        prior_post["title"] = "מאמר קודם על הורות"
        prior_source = pipeline.source_metadata(prior_post)
        prior = pipeline.new_item(prior_source)
        prior["status"] = "rejected"
        state = {"version": 1, "items": [prior], "updated_at": pipeline.utc_now()}
        pipeline.save_state(state)

        next_post = hebrew_post(slug="next")
        next_post["title"] = "מאמר חדש על הסתגלות"
        self.write_posts([prior_post, next_post])

        next_source = pipeline.source_metadata(next_post)
        with mock.patch.object(pipeline, "auth_preflight"), mock.patch.object(
            pipeline, "select_newest_unused_article", return_value=next_source
        ) as select, mock.patch.object(pipeline, "add_source"):
            self.assertEqual(pipeline.run_generation(0, None), 0)
        select.assert_called_once()
        saved = pipeline.load_state()["items"]
        self.assertEqual(len(saved), 2)
        self.assertNotEqual(saved[0]["source"]["content_sha256"], saved[1]["source"]["content_sha256"])

    def test_exact_recovery_advances_source_selected_item_without_duplicate(self) -> None:
        post = hebrew_post("shared-laughter-couples-intimacy", "2026-10-30")
        self.write_posts([post])
        source = pipeline.source_metadata(post)
        item = pipeline.new_item(source)
        item["status"] = "source_selected"
        item["source_id"] = None
        item["task_id"] = None
        item["artifact_id"] = None
        original_id = item["id"]
        pipeline.save_state({"version": 1, "items": [item], "updated_at": pipeline.utc_now()})

        def fake_add_source(state, current, *, allow_exact_recovery=False):
            self.assertTrue(allow_exact_recovery)
            self.assertEqual(current["id"], original_id)
            current["source_id"] = "source-exact"
            current["status"] = "source_added"

        def fake_start_generation(state, current, *, allow_exact_recovery=False):
            self.assertTrue(allow_exact_recovery)
            self.assertEqual(current["id"], original_id)
            current["task_id"] = "task-exact"
            current["artifact_id"] = "task-exact"
            current["status"] = "generating"

        with mock.patch.dict(os.environ, {
            "TARGET_ITEM_ID": original_id,
            "TARGET_SLUG": source["slug"],
            "TARGET_CONTENT_SHA256": source["content_sha256"],
            "OPERATION": "recovery",
            "KESHER_RECOVERY_MODE": "true",
        }, clear=False), mock.patch.object(pipeline, "auth_preflight"), mock.patch.object(
            pipeline, "add_source", side_effect=fake_add_source
        ) as add_source, mock.patch.object(
            pipeline, "start_generation", side_effect=fake_start_generation
        ) as start_generation, mock.patch.object(
            pipeline, "wait_for_generation", return_value=False
        ):
            self.assertEqual(pipeline.run_generation(0, None, slug=source["slug"], item_id=original_id), 0)

        add_source.assert_called_once()
        start_generation.assert_called_once()
        saved = pipeline.load_state()["items"]
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["id"], original_id)
        self.assertEqual(saved[0]["source"]["content_sha256"], source["content_sha256"])

    def test_exact_recovery_refuses_source_selected_with_existing_provider_identifier(self) -> None:
        row = hebrew_post("shared-laughter-couples-intimacy", "2026-10-30")
        self.write_posts([row])
        source = pipeline.source_metadata(row)
        item = pipeline.new_item(source)
        item.update({
            "status": "source_selected",
            "source_id": None,
            "task_id": "already-started",
            "artifact_id": "already-started",
        })
        pipeline.save_state({"version": 1, "items": [item], "updated_at": pipeline.utc_now()})

        with mock.patch.dict(os.environ, {
            "TARGET_ITEM_ID": item["id"],
            "TARGET_SLUG": source["slug"],
            "TARGET_CONTENT_SHA256": source["content_sha256"],
            "OPERATION": "recovery",
            "KESHER_RECOVERY_MODE": "true",
        }, clear=False), mock.patch.object(pipeline, "auth_preflight"), mock.patch.object(
            pipeline, "run_notebooklm"
        ) as provider_call:
            with self.assertRaisesRegex(pipeline.PipelineError, "provider identifiers already exist"):
                pipeline.run_generation(0, None, slug=source["slug"], item_id=item["id"])

        provider_call.assert_not_called()
        saved = pipeline.load_state()["items"]
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["id"], item["id"])

    def test_active_item_concurrency_prevention(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        self.write_posts([hebrew_post()])

        # Test active statuses that skip or resume pipeline
        for status in ("source_selected", "source_added", "generating", "downloaded", "pending_review", "approved", "uploading"):
            item = pipeline.new_item(source)
            item["status"] = status
            if status == "downloaded":
                item["raw_mp4"] = "synthetic-raw.mp4"
            state = {"version": 1, "items": [item], "updated_at": pipeline.utc_now()}
            pipeline.save_state(state)

            with mock.patch.object(pipeline, "auth_preflight"), mock.patch.object(
                pipeline, "select_newest_unused_article"
            ) as select, mock.patch.object(pipeline, "add_source"), mock.patch.object(
                pipeline, "start_generation"
            ), mock.patch.object(pipeline, "wait_for_generation", return_value=False), mock.patch.object(
                pipeline, "validate_and_manifest"
            ):
                self.assertEqual(pipeline.run_generation(0, None), 0)
            select.assert_not_called()

        # Test duplicate active items raises PipelineError
        item1 = pipeline.new_item(source)
        item1["id"] = "video-active-1"
        item1["status"] = "generating"
        item2 = pipeline.new_item(source)
        item2["id"] = "video-active-2"
        item2["status"] = "downloaded"
        state = {"version": 1, "items": [item1, item2], "updated_at": pipeline.utc_now()}
        pipeline.save_state(state)
        with mock.patch.object(pipeline, "auth_preflight"):
            with self.assertRaisesRegex(pipeline.PipelineError, "More than one active video exists"):
                pipeline.run_generation(0, None)

    def test_exact_revision_ignores_known_stale_item_without_rebinding_it(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        previous = pipeline.new_item(source)
        previous["source"] = dict(previous["source"], content_sha256="a" * 64)
        previous["status"] = "generating"
        state = {"version": 1, "items": [previous]}

        with mock.patch.dict(os.environ, {
            "TARGET_CONTENT_SHA256": source["content_sha256"],
            "TARGET_ITEM_ID": "",
        }):
            self.assertIsNone(pipeline.active_item(state, slug=source["slug"]))
            with self.assertRaisesRegex(pipeline.PipelineError, "EXACT_MEDIA_IDENTITY_MISMATCH"):
                pipeline.active_item(state, slug=source["slug"], item_id=previous["id"])
            self.assertEqual(previous["source"]["content_sha256"], "a" * 64)

    def test_pending_poll_never_starts_a_second_generation(self) -> None:
        item = {"id": "one", "task_id": "task-one", "status": "generating"}
        state = {"version": 1, "items": [item], "updated_at": pipeline.utc_now()}
        with mock.patch.object(pipeline, "run_notebooklm", return_value={"status": "processing"}) as run:
            self.assertFalse(pipeline.wait_for_generation(state, item, 0))
        run.assert_called_once_with(["artifact", "poll", "task-one", "--notebook", pipeline.NOTEBOOK_ID], timeout=120)
        self.assertEqual(item["status"], "generating")

    def test_wait_for_generation_retries_transient_network_error(self) -> None:
        item = {"id": "one", "task_id": "task-one", "status": "generating"}
        state = {"version": 1, "items": [item], "updated_at": pipeline.utc_now()}
        side_effects = [
            pipeline.PipelineError("NotebookLMCommandError: Network error: Request timed out calling LIST_ARTIFACTS"),
            {"status": "completed"},
        ]
        with mock.patch.object(pipeline, "run_notebooklm", side_effect=side_effects) as run, \
             mock.patch.object(pipeline.time, "sleep", return_value=None):
            self.assertTrue(pipeline.wait_for_generation(state, item, 60))
        self.assertEqual(run.call_count, 2)
        self.assertEqual(item["last_provider_status"], "completed")

    @mock.patch.dict(os.environ, {"KESHER_MEDIA_RENDERER": "remotion"})
    def test_technical_validation_rejects_wrong_duration_or_aspect(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        item = pipeline.new_item(source)
        item.update({"raw_mp4": "raw.mp4", "raw_sha256": "0" * 64})
        state = {"version": 1, "items": [item], "updated_at": pipeline.utc_now()}
        raw = self.state_dir / "raw.mp4"
        raw.parent.mkdir(parents=True)
        raw.write_bytes(b"raw")
        final = self.state_dir / "final.mp4"
        final.write_bytes(b"final")
        review = self.state_dir / "review.png"
        review.write_bytes(b"review")
        transcript = self.state_dir / "transcript.txt"
        transcript.write_text("תמלול בדיקה", encoding="utf-8")
        frame_dir = self.state_dir / f"{item['id']}-frames"
        frame_dir.mkdir()
        for index in range(1, 9):
            (frame_dir / f"frame-{index}.png").write_bytes(f"frame-{index}".encode())
        with mock.patch.object(pipeline, "render_remotion_video", return_value=final), mock.patch.object(
            pipeline, "ffprobe", return_value={"codec": "h264", "width": 1280, "height": 720, "duration": 60.0, "format": "mp4"}
        ), mock.patch.object(
            pipeline, "create_contact_sheet", return_value=review
        ):
            pipeline.validate_and_manifest(state, item, raw)
        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "rejected")
        self.assertFalse(saved["technical_verified"])
        self.assertIn("90–300", saved["review_notes"]["technical"])
        self.assertTrue((self.state_dir / saved["manifest_path"]).is_file())

    @mock.patch.dict(os.environ, {"KESHER_MEDIA_RENDERER": "remotion"})
    def test_technical_validation_accepts_signature_overlay_inside_source_duration(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        item = pipeline.new_item(source)
        item.update({
            "raw_mp4": "raw.mp4",
            "raw_sha256": "0" * 64,
            "content_duration_seconds": 104.0,
            "signature_duration_seconds": 3.0,
        })
        state = {"version": 1, "items": [item], "updated_at": pipeline.utc_now()}
        raw = self.state_dir / "raw.mp4"
        raw.parent.mkdir(parents=True)
        raw.write_bytes(b"raw")
        final = self.state_dir / "final.mp4"
        final.write_bytes(b"final")
        review = self.state_dir / "review.png"
        review.write_bytes(b"review")
        transcript = self.state_dir / "transcript.txt"
        transcript.write_text("תמלול בדיקה", encoding="utf-8")
        frame_dir = self.state_dir / f"{item['id']}-frames"
        frame_dir.mkdir()
        for index in range(1, 9):
            (frame_dir / f"frame-{index}.png").write_bytes(f"frame-{index}".encode())
        with mock.patch.object(pipeline, "render_remotion_video", return_value=final), mock.patch.object(
            pipeline, "ffprobe", return_value={"codec": "h264", "width": 1280, "height": 720, "duration": 104.0, "format": "mp4"}
        ), mock.patch.object(
            pipeline, "create_contact_sheet", return_value=review
        ), mock.patch.object(
            pipeline, "validate_female_voice", return_value=(True, 180.0, "verified")
        ), mock.patch.object(
            pipeline, "transcribe_hebrew", return_value=transcript
        ), mock.patch.object(
            pipeline, "article_body_for_item", return_value="טקסט בדיקה מלא"
        ):
            pipeline.validate_and_manifest(state, item, raw)
        saved = pipeline.load_state()["items"][0]
        self.assertTrue(saved["technical_verified"])
        self.assertEqual(saved["status"], "pending_review")
        self.assertNotIn("סגיר החתימה", saved["review_notes"]["technical"])

    @mock.patch.dict(os.environ, {"KESHER_MEDIA_RENDERER": "remotion"})
    def test_technical_validation_accepts_recovered_natural_overview_duration(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        item = pipeline.new_item(source)
        item.update({
            "raw_mp4": "raw.mp4",
            "raw_sha256": "0" * 64,
            "content_duration_seconds": 254.816,
            "signature_duration_seconds": 3.0,
        })
        state = {"version": 1, "items": [item], "updated_at": pipeline.utc_now()}
        raw = self.state_dir / "raw.mp4"
        raw.parent.mkdir(parents=True)
        raw.write_bytes(b"raw")
        final = self.state_dir / "final.mp4"
        final.write_bytes(b"final")
        review = self.state_dir / "review.png"
        review.write_bytes(b"review")
        transcript = self.state_dir / "transcript.txt"
        transcript.write_text("תמלול בדיקה", encoding="utf-8")
        frame_dir = self.state_dir / f"{item['id']}-frames"
        frame_dir.mkdir()
        for index in range(1, 9):
            (frame_dir / f"frame-{index}.png").write_bytes(f"frame-{index}".encode())
        with mock.patch.object(pipeline, "render_remotion_video", return_value=final), mock.patch.object(
            pipeline, "ffprobe", return_value={"codec": "h264", "width": 1280, "height": 720, "duration": 254.816, "format": "mp4"}
        ), mock.patch.object(
            pipeline, "create_contact_sheet", return_value=review
        ), mock.patch.object(
            pipeline, "validate_female_voice", return_value=(True, 180.0, "verified")
        ), mock.patch.object(
            pipeline, "transcribe_hebrew", return_value=transcript
        ), mock.patch.object(
            pipeline, "article_body_for_item", return_value="טקסט בדיקה מלא"
        ):
            pipeline.validate_and_manifest(state, item, raw)
        saved = pipeline.load_state()["items"][0]
        self.assertTrue(saved["technical_verified"])
        self.assertEqual(saved["status"], "pending_review")
        self.assertNotIn("סגיר החתימה", saved["review_notes"]["technical"])

    def make_pending_item(self) -> tuple[dict, dict]:
        source = pipeline.source_metadata(hebrew_post())
        item = pipeline.new_item(source)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        final = self.state_dir / "final.mp4"
        manifest = self.state_dir / "manifest.json"
        review = self.state_dir / "review.png"
        final.write_bytes(b"real-mp4-evidence")
        manifest.write_text("{}", encoding="utf-8")
        review.write_bytes(b"real-review-evidence")
        item.update(
            {
                "status": "pending_review",
                "technical_verified": True,
                "final_mp4": final.name,
                "final_sha256": pipeline.sha256_file(final),
                "manifest_path": manifest.name,
                "manifest_sha256": pipeline.sha256_file(manifest),
                "visual_review_path": review.name,
                "visual_review_sha256": pipeline.sha256_file(review),
                "transcript_path": "transcript.txt",
                "source_path": "source.txt",
                "frame_paths": [f"frames/frame-{index}.png" for index in range(1, 9)],
            }
        )
        (self.state_dir / "transcript.txt").write_text("תמלול עברי מלא לצורך ביקורת סמנטית", encoding="utf-8")
        (self.state_dir / "source.txt").write_text("תוכן מקור עברי מלא לצורך השוואה", encoding="utf-8")
        item["transcript_sha256"] = pipeline.sha256_file(self.state_dir / "transcript.txt")
        item["source_file_sha256"] = pipeline.sha256_file(self.state_dir / "source.txt")
        item["frame_sha256"] = {}
        for relative in item["frame_paths"]:
            path = self.state_dir / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(relative.encode("utf-8"))
            item["frame_sha256"][relative] = pipeline.sha256_file(path)
        state = {"version": 1, "items": [item], "updated_at": pipeline.utc_now()}
        pipeline.save_state(state)
        return state, item

    def test_review_is_atomic_and_requires_hebrew_notes(self) -> None:
        _, item = self.make_pending_item()
        args = SimpleNamespace(
            review_item=item["id"],
            visual_status="approved",
            semantic_status="approved",
            metadata_status="approved",
            visual_note="ארבעת הפריימים נבדקו ואין טקסט חתוך או פריים שחור",
            semantic_note="הווידאו עוסק בדיוק בהסתגלות הילד המתוארת במקור",
            metadata_note="הכותרת התיאור והתגיות בעברית ונתמכים במאמר",
        )
        pipeline.update_review(args)
        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "approved")
        self.assertEqual(saved["visual_review_status"], "approved")
        self.assertEqual(saved["semantic_review_status"], "approved")
        self.assertEqual(saved["metadata_review_status"], "approved")

    def test_any_rejected_gate_rejects_whole_item(self) -> None:
        _, item = self.make_pending_item()
        args = SimpleNamespace(
            review_item=item["id"],
            visual_status="rejected",
            semantic_status="approved",
            metadata_status="approved",
            visual_note="הפריים השני כולל טקסט חתוך ולכן הסרטון נפסל",
            semantic_note="הנושא תואם למקור",
            metadata_note="המטא־דאטה נתמך במקור",
        )
        pipeline.update_review(args)
        self.assertEqual(pipeline.load_state()["items"][0]["status"], "rejected")

    def test_remotion_cache_rejects_incomplete_legacy_enhancement_evidence(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        output = self.state_dir / "legacy-remotion-final.mp4"
        output.write_bytes(b"legacy-final")
        item = {"enhancement_status": "applied"}
        self.assertFalse(pipeline.remotion_cache_is_reusable(item, output))

        plan = self.state_dir / "motion-plan.json"
        props = self.state_dir / "remotion-props.json"
        plan.write_text("{}", encoding="utf-8")
        props.write_text("{}", encoding="utf-8")
        item.update({
            "motion_plan_path": plan.name,
            "motion_plan_sha256": pipeline.sha256_file(plan),
            "remotion_props_path": props.name,
            "remotion_props_sha256": pipeline.sha256_file(props),
        })
        # #865 requires the exact source/final/signature/renderer provenance;
        # matching plan and props alone cannot certify a cached MP4.
        self.assertFalse(pipeline.remotion_cache_is_reusable(item, output))

    def test_remotion_rebuild_preserves_rejected_evidence_history(self) -> None:
        state, item = self.make_pending_item()
        raw = self.state_dir / "raw-notebooklm.mp4"
        raw.write_bytes(b"original-notebooklm")
        item.update(
            {
                "status": "rejected",
                "visual_review_status": "rejected",
                "semantic_review_status": "approved",
                "metadata_review_status": "approved",
                "raw_mp4": raw.name,
                "raw_sha256": pipeline.sha256_file(raw),
                "source_id": "source",
                "task_id": "artifact",
                "artifact_id": "artifact",
            }
        )
        pipeline.save_state(state)
        with mock.patch.object(pipeline, "validate_and_manifest") as validate:
            pipeline.rebuild_rejected_with_remotion(item["id"])

        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "downloaded")
        self.assertEqual(saved["visual_review_status"], "pending")
        self.assertEqual(len(saved["evidence_history"]), 1)
        self.assertEqual(saved["evidence_history"][0]["status"], "rejected")
        validate.assert_called_once()

    def test_remotion_rebuild_allows_legacy_signature_timing_rejection(self) -> None:
        state, item = self.make_pending_item()
        raw = self.state_dir / "raw-notebooklm.mp4"
        raw.write_bytes(b"original-notebooklm")
        item.update(
            {
                "status": "rejected",
                "technical_verified": False,
                "visual_review_status": "pending",
                "review_notes": {"technical": "נפסל טכנית: סגיר החתימה בן 3 השניות לא נוסף אחרי מלוא תוכן ה-Overview"},
                "raw_mp4": raw.name,
                "raw_sha256": pipeline.sha256_file(raw),
                "source_id": "source",
                "task_id": "artifact",
                "artifact_id": "artifact",
            }
        )
        pipeline.save_state(state)
        with mock.patch.object(pipeline, "validate_and_manifest") as validate:
            pipeline.rebuild_rejected_with_remotion(item["id"])
        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "downloaded")
        validate.assert_called_once()

    def test_remotion_rebuild_resets_enhancement_state_and_unlinks_stale_files(self) -> None:
        state, item = self.make_pending_item()
        raw = self.state_dir / "raw-notebooklm.mp4"
        raw.write_bytes(b"original-notebooklm")
        stale_final = self.state_dir / f"{item['id']}-remotion-final.mp4"
        stale_final.write_bytes(b"stale-mp4")
        stale_plan = self.state_dir / f"{item['id']}-motion-plan.json"
        stale_plan.write_text("{}", encoding="utf-8")
        stale_props = self.state_dir / f"{item['id']}-remotion-props.json"
        stale_props.write_text("{}", encoding="utf-8")
        item.update(
            {
                "status": "rejected",
                "visual_review_status": "rejected",
                "raw_mp4": raw.name,
                "raw_sha256": pipeline.sha256_file(raw),
                "source_id": "source",
                "task_id": "artifact",
                "artifact_id": "artifact",
                "enhancement_status": "enhanced",
                "motion_plan_path": stale_plan.name,
                "remotion_props_path": stale_props.name,
                "final_mp4": stale_final.name,
            }
        )
        pipeline.save_state(state)
        with mock.patch.object(pipeline, "validate_and_manifest") as validate:
            pipeline.rebuild_rejected_with_remotion(item["id"])
        saved = pipeline.load_state()["items"][0]
        self.assertNotIn("enhancement_status", saved)
        self.assertNotIn("motion_plan_path", saved)
        self.assertNotIn("remotion_props_path", saved)
        self.assertNotIn("final_mp4", saved)
        self.assertFalse(stale_final.exists())
        self.assertFalse(stale_plan.exists())
        self.assertFalse(stale_props.exists())
        validate.assert_called_once()

    def test_render_remotion_video_does_not_skip_when_motion_plan_missing(self) -> None:
        _state, item = self.make_pending_item()
        raw = self.state_dir / "raw-notebooklm.mp4"
        raw.write_bytes(b"raw-notebooklm")
        final = self.state_dir / f"{item['id']}-remotion-final.mp4"
        final.write_bytes(b"fake-rendered")
        item["enhancement_status"] = "enhanced"
        remotion = pipeline.PROJECT_DIR / "node_modules" / ".bin" / "remotion"
        sig_asset = self.state_dir / "sig.png"
        sig_asset.write_bytes(b"sig")
        def fake_enhancement(*_args: object, **kwargs: Any) -> dict[str, Any]:
            props_file = self.state_dir / f"{item['id']}-remotion-props.json"
            props_file.write_text("{}", encoding="utf-8")
            output_file = kwargs["output_path"]
            output_file.write_bytes(b"rendered-mp4")
            return {
                "enhancement_status": "enhanced",
                "render_mode": "full",
                "assets_used": [],
                "assets_dropped": [],
                "fallback_reason": None,
                "effective_plan": {"render_mode": "full"},
            }

        def signature_fixture(_core, _final, _item_id, **_kwargs):
            segment = self.state_dir / "signature-segment.mp4"
            segment.write_bytes(b"encoded-signature-fixture")
            return segment, pipeline.sha256_file(segment)

        def audio_copy_fixture(_core, raw_path, final_path):
            return audio_fixture(pipeline.sha256_file(raw_path), pipeline.sha256_file(final_path), item["content_duration_seconds"])

        with mock.patch("scripts.kesher_runtime.render_provenance.preserve_source_audio", side_effect=audio_copy_fixture), mock.patch("scripts.kesher_runtime.render_provenance.extract_signature_segment", side_effect=signature_fixture), mock.patch.object(Path, "is_file", autospec=True, side_effect=lambda p: p in {remotion, sig_asset}), \
             mock.patch.object(pipeline, "ffprobe", return_value={"duration": 100.0, "audio_codec": "aac"}), \
             mock.patch.object(pipeline, "generate_motion_plan", return_value={"render_mode": "full"}), \
             mock.patch.object(pipeline, "prepare_signature_asset", return_value="sig.png"), \
             mock.patch.object(pipeline, "execute_enhancement", side_effect=fake_enhancement):
            pipeline.render_remotion_video(raw, item)
            self.assertEqual(item["motion_plan_path"], f"{item['id']}-motion-plan.json")

    def test_remotion_rebuild_redownloads_raw_if_missing(self) -> None:
        state, item = self.make_pending_item()
        item.update(
            {
                "status": "rejected",
                "visual_review_status": "rejected",
                "semantic_review_status": "approved",
                "metadata_review_status": "approved",
                "raw_mp4": "missing.mp4",
                "raw_sha256": "fake-hash",
                "source_id": "source",
                "task_id": "artifact",
                "artifact_id": "artifact",
            }
        )
        pipeline.save_state(state)

        with mock.patch.object(pipeline, "run_notebooklm") as mock_run:
            def side_effect(args, **kwargs):
                if args[0] == "download":
                    path = Path(args[2])
                    path.write_bytes(b"downloaded-notebooklm" * 100)
                return {}
            mock_run.side_effect = side_effect

            with mock.patch.object(pipeline, "validate_and_manifest") as validate:
                pipeline.rebuild_rejected_with_remotion(item["id"])

        mock_run.assert_called_once()
        self.assertIn("download", mock_run.call_args[0][0])
        self.assertIn("artifact", mock_run.call_args[0][0])

        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "downloaded")
        self.assertEqual(saved["visual_review_status"], "pending")
        raw_path = pipeline.STATE_DIR / saved["raw_mp4"]
        self.assertTrue(raw_path.exists())

    def test_remotion_rebuild_preserves_superseded_youtube_id(self) -> None:
        state, item = self.make_pending_item()
        raw = self.state_dir / "raw-notebooklm.mp4"
        raw.write_bytes(b"original-notebooklm")
        item.update(
            {
                "status": "rejected",
                "visual_review_status": "rejected",
                "semantic_review_status": "approved",
                "metadata_review_status": "approved",
                "raw_mp4": raw.name,
                "raw_sha256": pipeline.sha256_file(raw),
                "source_id": "source",
                "task_id": "artifact",
                "artifact_id": "artifact",
                "uploaded": True,
                "youtube_id": "old-youtube-id",
            }
        )
        pipeline.save_state(state)
        with mock.patch.object(pipeline, "validate_and_manifest") as validate:
            pipeline.rebuild_rejected_with_remotion(item["id"])

        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "downloaded")
        self.assertEqual(saved["visual_review_status"], "pending")
        self.assertFalse(saved["uploaded"])
        self.assertNotIn("youtube_id", saved)
        self.assertEqual(len(saved["superseded_history"]), 1)
        self.assertEqual(saved["superseded_history"][0]["youtube_id"], "old-youtube-id")
        self.assertEqual(saved["superseded_history"][0]["reason"], "superseded_by_rebuild")

    def test_rejected_review_item_does_not_upload(self) -> None:
        state, item = self.make_pending_item()
        item["status"] = "rejected"
        item["visual_review_status"] = "rejected"
        item["semantic_review_status"] = "approved"
        item["metadata_review_status"] = "approved"
        item["youtube_metadata"] = {
            "title": "איך עוזרים לילד להסתגל לשינוי?",
            "description": f"תיאור עברי לקראת העלאה\n{pipeline.SITE_URL}",
            "tags": ["הדרכת הורים"],
        }
        pipeline.save_state(state)

        with mock.patch.object(pipeline, "youtube_access_token", return_value="mock-token"), mock.patch.object(
            pipeline, "verify_authenticated_channel"
        ), mock.patch.object(
            pipeline, "start_resumable_upload", return_value="https://upload.invalid/session"
        ), mock.patch.object(
            pipeline, "upload_bytes", return_value="video123"
        ), mock.patch.object(
            pipeline, "verify_public_upload", return_value={"privacy_status": "public", "processing_status": "succeeded"}
        ):
            self.assertEqual(pipeline.upload_only(item_id=item["id"]), 0)

        saved = pipeline.load_state()["items"][0]
        self.assertFalse(saved.get("uploaded", False))
        self.assertEqual(saved["status"], "rejected")
        self.assertNotIn("youtube_url", saved)

    def test_rejected_item_remains_active_and_prevents_duplicate_generation(self) -> None:
        source = pipeline.source_metadata(hebrew_post())
        item = pipeline.new_item(source)
        item["status"] = "rejected"
        item["technical_verified"] = True
        state = {"version": 1, "items": [item], "updated_at": pipeline.utc_now()}
        pipeline.save_state(state)

        active = pipeline.active_item(state)
        self.assertIsNotNone(active)
        self.assertEqual(active["id"], item["id"])

        with mock.patch.object(pipeline, "auth_preflight"), mock.patch.object(
            pipeline, "select_newest_unused_article"
        ) as select:
            self.assertEqual(pipeline.run_generation(0, None), 0)
        select.assert_not_called()

    def test_authenticated_channel_must_match_exactly(self) -> None:
        with mock.patch.object(pipeline, "youtube_get", return_value={"items": [{"id": "wrong"}]}):
            with self.assertRaisesRegex(pipeline.PipelineError, "does not match"):
                pipeline.verify_authenticated_channel("token")

    def test_youtube_upload_declares_synthetic_media(self) -> None:
        video = self.state_dir / "final.mp4"
        video.parent.mkdir(parents=True, exist_ok=True)
        video.write_bytes(b"video")
        item = pipeline.new_item(pipeline.source_metadata(hebrew_post()))
        item.update(
            id="item",
            status="approved",
            youtube_metadata={
                "title": "כותרת בעברית",
                "description": "תיאור בעברית",
                "tags": ["זוגיות"],
            },
        )
        state = self.claimed_media_state(item)
        item = state.item
        response = SimpleNamespace(status_code=200, headers={"Location": "https://upload.invalid/session"})
        with mock.patch.object(pipeline.requests, "post", return_value=response) as post:
            pipeline.start_resumable_upload(state, item, "token", video)

        self.assertIs(post.call_args.kwargs["json"]["status"]["containsSyntheticMedia"], True)
        durable = state.context.store.load().state
        effect = durable["commands"][state.context.command_id]["effects"]["youtube_session"]
        self.assertIs(effect["request"]["metadata"]["status"]["containsSyntheticMedia"], True)
        self.assertNotIn("https://upload.invalid/session", json.dumps(durable))
        restored = CanonicalMediaState(state.context, item, encryption_key=state.encryption_key)
        self.assertEqual(restored.item["upload_session_uri"], "https://upload.invalid/session")

    def test_start_resumable_upload_surfaces_youtube_error_reason(self) -> None:
        video = self.state_dir / "sample.mp4"
        video.parent.mkdir(parents=True, exist_ok=True)
        video.write_bytes(b"v" * 256)
        item = pipeline.new_item(pipeline.source_metadata(hebrew_post()))
        item.update(
            id="item-yt-err",
            status="approved",
            youtube_metadata={
                "title": "כותרת בעברית",
                "description": "תיאור בעברית",
                "tags": ["זוגיות"],
            },
        )
        state = self.claimed_media_state(item)
        item = state.item
        fake_resp = mock.Mock()
        fake_resp.status_code = 400
        fake_resp.headers = {}
        fake_resp.json.return_value = {
            "error": {
                "code": 400,
                "message": "The user has exceeded the number of videos they may upload.",
                "errors": [{"reason": "uploadLimitExceeded", "domain": "youtube.video"}],
            }
        }
        with mock.patch.object(pipeline.requests, "post", return_value=fake_resp):
            with self.assertRaisesRegex(pipeline.PipelineError, r"HTTP 400.*reason=uploadLimitExceeded"):
                pipeline.start_resumable_upload(state, item, "tok", video)

    def test_expired_resumable_session_fails_closed(self) -> None:
        response = SimpleNamespace(status_code=410, headers={})
        with mock.patch.object(pipeline.requests, "put", return_value=response):
            with self.assertRaisesRegex(pipeline.PipelineError, "refusing a second insert"):
                pipeline.resume_upload_status("https://upload.invalid/session", "token", 100)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg tools unavailable")
    def test_real_ffmpeg_probe_and_eight_frame_evidence(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        raw = self.state_dir / "synthetic.mp4"
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "color=c=blue:s=1280x720:r=25",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
                "-t", "2", "-c:v", "libx264", "-c:a", "aac", str(raw),
            ],
            check=True,
            timeout=60,
        )
        item = {"id": "media-smoke"}
        media = pipeline.ffprobe(raw)
        self.assertEqual(media["codec"], "h264")
        self.assertEqual(media["audio_codec"], "aac")
        self.assertEqual((media["width"], media["height"]), (1280, 720))
        sheet = pipeline.create_contact_sheet(raw, item, media["duration"])
        self.assertTrue(sheet.is_file())
        self.assertEqual(len(list((self.state_dir / "media-smoke-frames").glob("frame-*.png"))), 8)

    def test_remotion_rebuild_preserves_notebooklm_audio_source(self) -> None:
        raw = self.state_dir / "item-notebooklm.mp4"
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_bytes(b"raw-notebooklm-audio")
        output = self.state_dir / "item-remotion-final.mp4"
        item = {
            "id": "item",
            "source": {"title": "כותרת בעברית", "category": "זוגיות"},
        }
        remotion = pipeline.PROJECT_DIR / "node_modules" / ".bin" / "remotion"
        signature_source = pipeline.PROJECT_DIR / pipeline.SIGNATURE_SOURCE
        def signature_fixture(_core, _final, _item_id, **_kwargs):
            segment = self.state_dir / "signature-segment.mp4"
            segment.write_bytes(b"encoded-signature-fixture")
            return segment, pipeline.sha256_file(segment)

        def audio_copy_fixture(_core, raw_path, final_path):
            return audio_fixture(pipeline.sha256_file(raw_path), pipeline.sha256_file(final_path), item["content_duration_seconds"])

        with mock.patch("scripts.kesher_runtime.render_provenance.preserve_source_audio", side_effect=audio_copy_fixture), mock.patch("scripts.kesher_runtime.render_provenance.extract_signature_segment", side_effect=signature_fixture), mock.patch.object(Path, "is_file", autospec=True, side_effect=lambda path: path in {remotion, signature_source}), mock.patch.object(
            pipeline, "ffprobe", return_value={"duration": 104.0, "audio_codec": "aac"}
        ), mock.patch.object(pipeline.subprocess, "run") as run:
            def finish(*_args: object, **_kwargs: object) -> SimpleNamespace:
                output.write_bytes(b"rendered-video" * 100)
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            run.side_effect = finish
            rendered = pipeline.render_remotion_video(raw, item)

        self.assertEqual(rendered, output)
        command = run.call_args.args[0]
        self.assertIn("KesherOverview", command)
        self.assertIn(f"--public-dir={self.state_dir}", command)
        props = json.loads((self.state_dir / "item-remotion-props.json").read_text(encoding="utf-8"))
        self.assertEqual(props["videoSrc"], raw.name)
        self.assertEqual(props["audioSrc"], raw.name)
        self.assertIn("motionPlan", props)
        self.assertEqual(props["durationInFrames"], 3120)
        self.assertEqual(props["url"], "kesher.saharoni.com")
        self.assertEqual(item["visual_pipeline"], "remotion-v1-notebooklm-audio")
        self.assertEqual(item["content_duration_seconds"], 104.0)
        self.assertEqual(item["signature_duration_seconds"], 3.0)
        self.assertTrue(item["signature_fullscreen"])
        self.assertRegex(item["signature_asset_sha256"], r"^[0-9a-f]{64}$")

    def test_motion_plan_tracks_high_contrast_target_region(self) -> None:
        from motion_plan_generator import analyze_frame_saliency, ANALYSIS_W, ANALYSIS_H

        # Construct frame with high contrast detail in TOP-RIGHT quadrant
        top_right_pixels = bytearray(ANALYSIS_W * ANALYSIS_H)
        for y in range(10, 40):
            for x in range(100, 150):
                top_right_pixels[y * ANALYSIS_W + x] = 255 if (x + y) % 2 == 0 else 0

        saliency_top_right = analyze_frame_saliency(bytes(top_right_pixels))
        self.assertGreater(saliency_top_right["originX"], 60.0)
        self.assertLess(saliency_top_right["originY"], 45.0)

        # Construct frame with high contrast detail in BOTTOM-LEFT quadrant
        bottom_left_pixels = bytearray(ANALYSIS_W * ANALYSIS_H)
        for y in range(50, 80):
            for x in range(10, 50):
                bottom_left_pixels[y * ANALYSIS_W + x] = 255 if (x + y) % 2 == 0 else 0

        saliency_bottom_left = analyze_frame_saliency(bytes(bottom_left_pixels))
        self.assertLess(saliency_bottom_left["originX"], 40.0)
        self.assertGreater(saliency_bottom_left["originY"], 55.0)

    def test_motion_plan_generator_data_driven_and_non_semantic(self) -> None:
        video = self.state_dir / "sample-input.mp4"
        video.parent.mkdir(parents=True, exist_ok=True)
        video.write_bytes(b"sample-video-bytes-for-motion-plan")
        plan_path = self.state_dir / "motion-plan.json"

        plan1 = pipeline.generate_motion_plan(video, plan_path)
        plan2 = pipeline.generate_motion_plan(video)

        self.assertEqual(plan1, plan2)
        self.assertTrue(plan_path.is_file())
        self.assertIn("segments", plan1)
        self.assertGreater(len(plan1["segments"]), 0)

        first = plan1["segments"][0]
        for field in ("startFrame", "endFrame", "transformType", "scaleStart", "scaleEnd", "panXStart", "panXEnd", "originX", "originY"):
            self.assertIn(field, first)

        serialized = json.dumps(plan1).lower()
        for forbidden in ("couple", "parent", "child", "card", "zogiot", "horut"):
            self.assertNotIn(forbidden, serialized)

    def test_remotion_props_and_source_video_contract(self) -> None:
        raw = self.state_dir / "test-source-video.mp4"
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_bytes(b"test-source-video-content")
        item = {"id": "test-item-123", "source": {"title": "איך להקשיב לילדים", "category": "הורות"}}
        output = self.state_dir / f"{item['id']}-remotion-final.mp4"

        remotion = pipeline.PROJECT_DIR / "node_modules" / ".bin" / "remotion"
        signature_source = pipeline.PROJECT_DIR / pipeline.SIGNATURE_SOURCE
        def signature_fixture(_core, _final, _item_id, **_kwargs):
            segment = self.state_dir / "signature-segment.mp4"
            segment.write_bytes(b"encoded-signature-fixture")
            return segment, pipeline.sha256_file(segment)

        def audio_copy_fixture(_core, raw_path, final_path):
            return audio_fixture(pipeline.sha256_file(raw_path), pipeline.sha256_file(final_path), item["content_duration_seconds"])

        with mock.patch("scripts.kesher_runtime.render_provenance.preserve_source_audio", side_effect=audio_copy_fixture), mock.patch("scripts.kesher_runtime.render_provenance.extract_signature_segment", side_effect=signature_fixture), mock.patch.object(Path, "is_file", autospec=True, side_effect=lambda p: p in {remotion, signature_source}), mock.patch.object(
            pipeline, "ffprobe", return_value={"duration": 90.0, "audio_codec": "aac"}
        ), mock.patch.object(pipeline.subprocess, "run") as run:
            def finish(*_args: object, **_kwargs: object) -> SimpleNamespace:
                output.write_bytes(b"rendered-mp4" * 100)
                return SimpleNamespace(returncode=0, stdout="", stderr="")

            run.side_effect = finish
            rendered = pipeline.render_remotion_video(raw, item)

        self.assertEqual(rendered, output)
        props = json.loads((self.state_dir / f"{item['id']}-remotion-props.json").read_text(encoding="utf-8"))
        self.assertEqual(props["videoSrc"], raw.name)
        self.assertIn("motionPlan", props)
        self.assertEqual(props["motionPlan"]["durationInFrames"], 2700)
        self.assertEqual(item["motion_plan_path"], f"{item['id']}-motion-plan.json")
        self.assertTrue((self.state_dir / item["motion_plan_path"]).is_file())

    def test_published_short_retains_final_until_exact_archive_receipt(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        final = self.state_dir / "final.mp4"
        final.write_bytes(b"final")
        item = {"id": "short", "type": "article_short", "uploaded": True,
                "youtube_verification": {"privacy_status": "public"},
                "final_mp4": "final.mp4", "final_sha256": pipeline.sha256_file(final)}
        state = {"version": 1, "updated_at": pipeline.utc_now(), "items": [item]}
        for proof in (None, {"artifact_id": "12", "final_sha256": "a" * 64}):
            item["social_reel_archive"] = proof
            pipeline.save_state(state)
            pipeline.prune_uploaded_media()
            self.assertTrue(final.is_file())
        item["social_reel_archive"] = {"artifact_id": "12", "final_sha256": item["final_sha256"]}
        pipeline.save_state(state)
        pipeline.prune_uploaded_media()
        self.assertFalse(final.exists())

    def test_prune_uploaded_media_keeps_small_review_evidence(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        for name in ("raw.mp4", "final.mp4", "props.json", "manifest.json", "review.png"):
            (self.state_dir / name).write_bytes(name.encode())
        state = {
            "version": 1,
            "updated_at": pipeline.utc_now(),
            "items": [{
                "id": "uploaded",
                "uploaded": True,
                "youtube_verification": {"privacy_status": "public"},
                "raw_mp4": "raw.mp4",
                "final_mp4": "final.mp4",
                "remotion_props_path": "props.json",
                "manifest_path": "manifest.json",
                "visual_review_path": "review.png",
            }],
        }
        pipeline.save_state(state)
        pipeline.prune_uploaded_media()
        self.assertFalse((self.state_dir / "raw.mp4").exists())
        self.assertFalse((self.state_dir / "final.mp4").exists())
        self.assertFalse((self.state_dir / "props.json").exists())
        self.assertTrue((self.state_dir / "manifest.json").exists())
        self.assertTrue((self.state_dir / "review.png").exists())

    def test_jules_decision_requires_all_exact_hashes_and_eight_observations(self) -> None:
        hashes = {
            "manifest_sha256": "a" * 64,
            "final_sha256": "b" * 64,
            "transcript_sha256": "c" * 64,
            "source_file_sha256": "d" * 64,
            "visual_review_sha256": "e" * 64,
            "frame_sha256": {f"frames/frame-{i}.png": str(i) * 64 for i in range(1, 9)},
        }
        decision = {
            "item_id": "item-1",
            **hashes,
            "frame_observations": [
                "נראית סצנה ביתית ברורה ללא טקסט חתוך בפריים הזה"
                for _ in range(8)
            ],
            "visual_status": "approved",
            "semantic_status": "approved",
            "metadata_status": "approved",
            "visual_note": "שמונת הפריימים תקינים ללא אנגלית ג׳יבריש או מסכים שחורים",
            "semantic_note": "התמלול והסצנות עוסקים בדיוק בנושא ההסתגלות שבמאמר המקור",
            "metadata_note": "הכותרת התיאור וכל התגיות בעברית ונתמכים ישירות במקור",
        }
        reviewer.validate_decision(decision, {"id": "item-1"}, hashes)
        decision["final_sha256"] = "e" * 64
        with self.assertRaisesRegex(reviewer.ReviewError, "final_sha256"):
            reviewer.validate_decision(decision, {"id": "item-1"}, hashes)

    def test_jules_message_must_end_in_parseable_marked_json(self) -> None:
        payload = {"item_id": "item-1"}
        message = f"בדיקה הושלמה\n{reviewer.FINAL_MARKER}\n{json.dumps(payload)}"
        self.assertEqual(reviewer.parse_decision(message), payload)
        with self.assertRaises(reviewer.ReviewError):
            reviewer.parse_decision(f"{reviewer.FINAL_MARKER}\nnot-json")

    def test_jules_message_accepts_fenced_json_with_trailing_text(self) -> None:
        payload = {"item_id": "item-1", "visual_status": "rejected"}
        message = (
            f"{reviewer.FINAL_MARKER}\n```json\n"
            f"{json.dumps(payload)}\n```\nהביקורת הסתיימה"
        )
        self.assertEqual(reviewer.parse_decision(message), payload)

    @mock.patch.object(reviewer, "request_json")
    @mock.patch.object(reviewer, "list_activities")
    def test_jules_wait_uses_last_parseable_marked_message(
        self,
        activities: mock.Mock,
        request: mock.Mock,
    ) -> None:
        payload = {"item_id": "item-1", "visual_status": "rejected"}
        valid = f"{reviewer.FINAL_MARKER}\n{json.dumps(payload)}"
        trailing_prose = (
            "The review is complete and the KESHER_REVIEW_JSON was already provided."
        )
        request.return_value = {"state": "COMPLETED"}
        activities.return_value = [
            {"agentMessaged": {"agentMessage": valid}},
            {"agentMessaged": {"agentMessage": trailing_prose}},
        ]

        selected = reviewer.wait_for_message("key", "sessions/1", 1)

        self.assertEqual(selected, valid)
        self.assertEqual(reviewer.parse_decision(selected), payload)

    @mock.patch.object(reviewer.time, "sleep")
    @mock.patch.object(reviewer, "request_json")
    @mock.patch.object(reviewer, "list_activities")
    def test_jules_wait_repairs_missing_structured_output_autonomously(
        self,
        activities: mock.Mock,
        request: mock.Mock,
        sleep: mock.Mock,
    ) -> None:
        payload = {"item_id": "item-1", "visual_status": "rejected"}
        valid = f"{reviewer.FINAL_MARKER}\n{json.dumps(payload)}"
        request.side_effect = [
            {"state": "COMPLETED"},
            {},
            {"state": "COMPLETED"},
        ]
        activities.side_effect = [
            [{"agentMessaged": {"agentMessage": "Review complete."}}],
            [{"agentMessaged": {"agentMessage": valid}}],
        ]
        previous_grace = reviewer.STRUCTURED_OUTPUT_REPAIR_GRACE_SECONDS
        reviewer.STRUCTURED_OUTPUT_REPAIR_GRACE_SECONDS = 0
        try:
            selected = reviewer.wait_for_message("key", "sessions/1", 30)
        finally:
            reviewer.STRUCTURED_OUTPUT_REPAIR_GRACE_SECONDS = previous_grace

        self.assertEqual(selected, valid)
        request.assert_any_call(
            "POST",
            "/sessions/1:sendMessage",
            "key",
            mock.ANY,
        )

    @mock.patch.object(reviewer, "MAX_REVIEW_SESSION_ATTEMPTS", 2)
    @mock.patch.object(reviewer, "validate_decision")
    @mock.patch.object(reviewer, "wait_for_message")
    @mock.patch.object(reviewer, "create_session")
    def test_jules_review_replaces_timed_out_session_autonomously(
        self,
        create: mock.Mock,
        wait: mock.Mock,
        validate: mock.Mock,
    ) -> None:
        decision = {"item_id": "item-1"}
        create.side_effect = ["sessions/first", "sessions/replacement"]
        wait.side_effect = [
            reviewer.ReviewError("Jules review timed out"),
            f"{reviewer.FINAL_MARKER}\n{json.dumps(decision)}",
        ]

        selected, session = reviewer.obtain_validated_decision(
            "key",
            "prompt",
            {"id": "item-1"},
            {"manifest_sha256": "a" * 64},
            "review-branch",
            3600,
        )

        self.assertEqual(selected, decision)
        self.assertEqual(session, "sessions/replacement")
        self.assertEqual(create.call_count, 2)
        validate.assert_called_once()

    def test_jules_evidence_tree_excludes_video_and_verifies_hashes(self) -> None:
        _, item = self.make_pending_item()
        raw = self.state_dir / "raw.mp4"
        raw.write_bytes(b"raw-video-must-not-be-published")
        item["raw_mp4"] = raw.name
        pipeline.save_state({"version": 1, "items": [item], "updated_at": pipeline.utc_now()})
        output = self.root / "evidence"
        prepared = evidence.prepare(self.state_dir, output, item["id"])
        self.assertEqual(prepared["id"], item["id"])
        self.assertFalse((output / raw.name).exists())
        self.assertFalse((output / item["final_mp4"]).exists())
        self.assertTrue((output / item["manifest_path"]).is_file())
        self.assertEqual(len(list(output.glob("**/frame-*.png"))), 8)
        published_state = json.loads((output / "state.json").read_text(encoding="utf-8"))
        self.assertNotIn("raw_mp4", published_state["items"][0])
        self.assertNotIn("final_mp4", published_state["items"][0])

    def test_jules_review_parse_failure_remains_blocked_from_upload(self) -> None:
        _, item = self.make_pending_item()
        error_msg = "Jules completed without parseable structured review JSON"
        with mock.patch.dict(os.environ, {"TARGET_ITEM_ID": item["id"]}, clear=False):
            handled = reviewer.handle_non_fatal_review_error(self.state_dir, error_msg)
        self.assertTrue(handled)

        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["visual_review_status"], "unavailable")
        self.assertIn("סקירת ג׳ולס לא הושלמה", saved["review_notes"]["visual"])

        with mock.patch.object(pipeline, "youtube_access_token", return_value="mock-token"), mock.patch.object(
            pipeline, "verify_authenticated_channel"
        ), mock.patch.object(
            pipeline, "start_resumable_upload", return_value="https://upload.invalid/session"
        ), mock.patch.object(
            pipeline, "upload_bytes", return_value="video-parse-fail"
        ), mock.patch.object(
            pipeline, "verify_public_upload", return_value={"privacy_status": "public", "processing_status": "succeeded"}
        ):
            self.assertEqual(pipeline.upload_only(item_id=item["id"]), 0)

        blocked = pipeline.load_state()["items"][0]
        self.assertFalse(blocked.get("uploaded", False))
        self.assertNotIn("youtube_url", blocked)

    def test_jules_review_api_timeout_remains_blocked_from_upload(self) -> None:
        _, item = self.make_pending_item()
        error_msg = "Jules review timed out"
        with mock.patch.dict(os.environ, {"TARGET_ITEM_ID": item["id"]}, clear=False):
            handled = reviewer.handle_non_fatal_review_error(self.state_dir, error_msg)
        self.assertTrue(handled)

        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["visual_review_status"], "unavailable")

        with mock.patch.object(pipeline, "youtube_access_token", return_value="mock-token"), mock.patch.object(
            pipeline, "verify_authenticated_channel"
        ), mock.patch.object(
            pipeline, "start_resumable_upload", return_value="https://upload.invalid/session"
        ), mock.patch.object(
            pipeline, "upload_bytes", return_value="video-timeout"
        ), mock.patch.object(
            pipeline, "verify_public_upload", return_value={"privacy_status": "public", "processing_status": "succeeded"}
        ):
            self.assertEqual(pipeline.upload_only(item_id=item["id"]), 0)

        blocked = pipeline.load_state()["items"][0]
        self.assertFalse(blocked.get("uploaded", False))
        self.assertNotIn("youtube_url", blocked)

    def test_jules_valid_rejected_review_preserves_review_and_blocks_upload(self) -> None:
        _, item = self.make_pending_item()
        args = SimpleNamespace(
            review_item=item["id"],
            visual_status="rejected",
            semantic_status="approved",
            metadata_status="approved",
            visual_note="הפריים השני אינו קריא בסלולר ולכן נפסל",
            semantic_note="תומך במאמר المקור",
            metadata_note="המטא־דאטה תקין",
        )
        pipeline.update_review(args)
        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "rejected")
        self.assertEqual(saved["visual_review_status"], "rejected")

        with mock.patch.object(pipeline, "youtube_access_token", return_value="mock-token"), mock.patch.object(
            pipeline, "verify_authenticated_channel"
        ), mock.patch.object(
            pipeline, "start_resumable_upload", return_value="https://upload.invalid/session"
        ), mock.patch.object(
            pipeline, "upload_bytes", return_value="video-rejected"
        ), mock.patch.object(
            pipeline, "verify_public_upload", return_value={"privacy_status": "public", "processing_status": "succeeded"}
        ):
            self.assertEqual(pipeline.upload_only(item_id=item["id"]), 0)

        blocked = pipeline.load_state()["items"][0]
        self.assertFalse(blocked.get("uploaded", False))
        self.assertEqual(blocked["status"], "rejected")
        self.assertNotIn("youtube_url", blocked)

    def test_advisory_review_alone_cannot_authorize_upload(self) -> None:
        _, item = self.make_pending_item()
        args = SimpleNamespace(
            review_item=item["id"],
            visual_status="approved",
            semantic_status="approved",
            metadata_status="approved",
            visual_note="כל הפריימים נבדקו ואושר למאמר",
            semantic_note="תואם למקור",
            metadata_note="המטא־דאטה בעברית",
        )
        pipeline.update_review(args)
        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "approved")

        with mock.patch.object(pipeline, "youtube_access_token", return_value="mock-token"), mock.patch.object(
            pipeline, "verify_authenticated_channel"
        ), mock.patch.object(
            pipeline, "start_resumable_upload", return_value="https://upload.invalid/session"
        ), mock.patch.object(
            pipeline, "upload_bytes", return_value="video-approved"
        ), mock.patch.object(
            pipeline, "verify_public_upload", return_value={"privacy_status": "public", "processing_status": "succeeded"}
        ):
            with self.assertRaisesRegex(pipeline.PipelineError, "FEMALE_NARRATION_QA_PENDING"):
                pipeline.upload_only(item_id=item["id"])
            pipeline.start_resumable_upload.assert_not_called()
            pipeline.upload_bytes.assert_not_called()

        uploaded = pipeline.load_state()["items"][0]
        self.assertFalse(uploaded["uploaded"])

    def test_technical_verification_failure_fatal_and_blocks_upload(self) -> None:
        state, item = self.make_pending_item()
        item["technical_verified"] = False
        pipeline.save_state(state)

        handled = reviewer.handle_non_fatal_review_error(self.state_dir, "technical error")
        self.assertFalse(handled)

        with mock.patch.object(pipeline, "youtube_access_token", return_value="mock-token"):
            self.assertEqual(pipeline.upload_only(item_id=item["id"]), 0)

        saved = pipeline.load_state()["items"][0]
        self.assertFalse(saved.get("uploaded", False))

    def test_durable_remotion_policy_file_exists_and_contains_required_rules(self) -> None:
        policy_path = pipeline.PROJECT_DIR / ".github" / "prompts" / "jules-remotion-video-upgrade.md"
        self.assertTrue(policy_path.is_file())
        text = policy_path.read_text(encoding="utf-8")

        # Core product rule
        self.assertIn("existing authoritative NotebookLM MP4", text)
        self.assertIn("100% of the timeline", text)

        # Captions restriction
        self.assertIn("DO NOT use `remotion-captions`", text)

        # Official Agent Skills routing
        for skill in (
            "remotion-best-practices",
            "remotion-markup",
            "remotion-docs",
            "remotion-render",
            "remotion-multimedia",
            "remotion-studio",
        ):
            self.assertIn(skill, text)

        # CSS transitions/animations restriction
        self.assertIn("CSS transitions", text)

        # Female voice requirement
        self.assertIn("השתמש בקול של אישה ישראלית", text)

        # Mandatory review and policy gates
        self.assertIn("Technical publication authority", text)
        self.assertIn("slide/card-like", text)

    def test_reviewer_prompt_evaluates_source_video_first_and_no_invented_objects(self) -> None:
        hashes = {
            "manifest_sha256": "a" * 64,
            "final_sha256": "b" * 64,
            "transcript_sha256": "c" * 64,
            "source_file_sha256": "d" * 64,
            "visual_review_sha256": "e" * 64,
            "frame_sha256": {
                f"frames/frame-{i}.png": str(i) * 64
                for i in range(1, pipeline.REVIEW_FRAME_COUNT + 1)
            },
        }
        item = {"id": "item-prompt-test"}
        prompt = reviewer.build_prompt("evidence-root", item, hashes)

        # Frame count wording and JSON shape must derive from the shared constant.
        self.assertIn(
            f"inspect EACH of its {pipeline.REVIEW_FRAME_COUNT} `frame_paths`",
            prompt,
        )
        self.assertEqual(reviewer.REVIEW_FRAME_COUNT, pipeline.REVIEW_FRAME_COUNT)

        # Durable policy is injected into the actual reviewer prompt.
        self.assertIn("existing authoritative NotebookLM MP4", prompt)
        self.assertIn("DO NOT use `remotion-captions`", prompt)
        self.assertIn("already exists inside the pixels of the NotebookLM source MP4", prompt)
        self.assertIn("`remotion-upgrade`", prompt)

        # Female voice requirement is preserved.
        self.assertIn("השתמש בקול של אישה ישראלית", prompt)

        # Old invented-object guidance is not reintroduced outside the policy prohibition.
        for removed in ("phone, bill, table", "parenting object, calendar"):
            self.assertNotIn(removed, prompt)



    def test_workflow_restore_skips_invalid_state_and_restores_valid_older(self) -> None:
        import subprocess
        import tempfile
        import json
        import os
        from pathlib import Path

        workflow_path = Path(".github/workflows/kesher-daily-video.yml")
        workflow = workflow_path.read_text(encoding="utf-8")

        start_idx = workflow.find("- name: Restore newest valid durable pipeline state")
        self.assertNotEqual(start_idx, -1)
        run_idx = workflow.find("run: |", start_idx)
        self.assertNotEqual(run_idx, -1)
        end_idx = workflow.find("- name: Seed an exact orphaned-task recovery state", run_idx)

        script = workflow[run_idx + 6:end_idx].strip()
        lines = script.split("\n")
        indent = len(lines[0]) - len(lines[0].lstrip())
        script = "\n".join(line[indent:] if line.startswith(" " * indent) else line for line in lines)

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)

            mock_bin = td_path / "bin"
            mock_bin.mkdir()

            gh_mock = mock_bin / "gh"
            gh_mock.write_text('''#!/usr/bin/env bash
if [[ "$*" == *"actions/artifacts?name=kesher-video-state"* ]]; then
    echo '[{"id": 3, "created_at": "2023-10-03"}, {"id": 2, "created_at": "2023-10-02"}, {"id": 1, "created_at": "2023-10-01"}]' | jq '[.[] | select(.expired != true)] | sort_by(.created_at) | reverse | .[].id'
    exit_cmd=exit
    $exit_cmd 0
fi

if [[ "$*" == *"actions/artifacts/3/zip"* ]]; then
    echo "bad zip data"
    exit_cmd=exit
    $exit_cmd 0
fi

if [[ "$*" == *"actions/artifacts/2/zip"* ]]; then
    mkdir -p "$KESHER_STATE_DIR"
    echo '{"bad_json": }' > "$KESHER_STATE_DIR/temp2.json"
    cd "$KESHER_STATE_DIR" && zip -q -0 zip2.zip temp2.json && mv zip2.zip "$KESHER_STATE_DIR/out2.zip"
    cat "$KESHER_STATE_DIR/out2.zip"
    exit_cmd=exit
    $exit_cmd 0
fi

if [[ "$*" == *"actions/artifacts/1/zip"* ]]; then
    mkdir -p "$KESHER_STATE_DIR"
    echo '{"version": 1, "items": [], "valid": true}' > "$KESHER_STATE_DIR/state.json"
    cd "$KESHER_STATE_DIR" && zip -q -0 zip1.zip state.json && mv zip1.zip "$KESHER_STATE_DIR/out1.zip"
    cat "$KESHER_STATE_DIR/out1.zip"
    exit_cmd=exit
    $exit_cmd 0
fi

echo "Unexpected gh call: $*" >&2
exit_cmd=exit
$exit_cmd 1
''')
            gh_mock.chmod(0o755)

            python_mock = mock_bin / "python"
            python_mock.write_text('''#!/usr/bin/env bash
if [[ "$*" == *"--report-json"* ]]; then
    echo "mocked report"
    exit_cmd=exit
    $exit_cmd 0
fi
exec /usr/bin/python3 "$@"
''')
            python_mock.chmod(0o755)

            env = os.environ.copy()
            env["PATH"] = f"{mock_bin}:{env.get('PATH', '')}"
            env["GITHUB_REPOSITORY"] = "test/repo"
            env["KESHER_STATE_DIR"] = str(td_path / "state")

            result = subprocess.run(
                ["bash", "-c", script],
                env=env,
                capture_output=True,
                text=True
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Attempting to restore state artifact 3", result.stdout)
            self.assertIn("Attempting to restore state artifact 2", result.stdout)
            self.assertIn("Attempting to restore state artifact 1", result.stdout)
            self.assertIn("Restored valid state artifact 1", result.stdout)

            state_json = td_path / "state" / "state.json"
            self.assertTrue(state_json.exists())
            self.assertEqual(json.loads(state_json.read_text())["valid"], True)

    def test_workflow_restore_starts_fresh_if_no_valid_artifact(self) -> None:
        import subprocess
        import tempfile
        import json
        import os
        from pathlib import Path

        workflow_path = Path(".github/workflows/kesher-daily-video.yml")
        workflow = workflow_path.read_text(encoding="utf-8")

        start_idx = workflow.find("- name: Restore newest valid durable pipeline state")
        self.assertNotEqual(start_idx, -1)
        run_idx = workflow.find("run: |", start_idx)
        end_idx = workflow.find("- name: Seed an exact orphaned-task recovery state", run_idx)
        script = workflow[run_idx + 6:end_idx].strip()
        lines = script.split("\n")
        indent = len(lines[0]) - len(lines[0].lstrip())
        script = "\n".join(line[indent:] if line.startswith(" " * indent) else line for line in lines)

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)

            mock_bin = td_path / "bin"
            mock_bin.mkdir()

            gh_mock = mock_bin / "gh"
            gh_mock.write_text('''#!/usr/bin/env bash
if [[ "$*" == *"actions/artifacts?name=kesher-video-state"* ]]; then
    echo '[{"id": 1, "created_at": "2023-10-01"}]' | jq '[.[] | select(.expired != true)] | sort_by(.created_at) | reverse | .[].id'
    exit_cmd=exit
    $exit_cmd 0
fi

if [[ "$*" == *"actions/artifacts/1/zip"* ]]; then
    mkdir -p "$KESHER_STATE_DIR"
    echo '{"bad_json": }' > "$KESHER_STATE_DIR/temp1.json"
    cd "$KESHER_STATE_DIR" && zip -q -0 zip1.zip temp1.json && mv zip1.zip "$KESHER_STATE_DIR/out1.zip"
    cat "$KESHER_STATE_DIR/out1.zip"
    exit_cmd=exit
    $exit_cmd 0
fi

echo "Unexpected gh call: $*" >&2
exit_cmd=exit
$exit_cmd 1
''')
            gh_mock.chmod(0o755)

            python_mock = mock_bin / "python"
            python_mock.write_text('''#!/usr/bin/env bash
exec /usr/bin/python3 "$@"
''')
            python_mock.chmod(0o755)

            env = os.environ.copy()
            env["PATH"] = f"{mock_bin}:{env.get('PATH', '')}"
            env["GITHUB_REPOSITORY"] = "test/repo"
            env["KESHER_STATE_DIR"] = str(td_path / "state")

            result = subprocess.run(
                ["bash", "-c", script],
                env=env,
                capture_output=True,
                text=True
            )

            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("Attempting to restore state artifact 1", result.stdout)
            self.assertIn("Artifact 1 is missing or invalid; skipping", result.stdout)
            self.assertIn("Durable video-state artifacts exist but none is trustworthy", result.stderr)


class YoutubeMetadataRecoveryTest(unittest.TestCase):
    def _item(self) -> dict:
        source = {
            "date": "2026-10-15",
            "slug": "returning-to-israel-relationship-struggles",
            "content_sha256": "f" * 64,
            "title": "חוזרים לארץ אחרי רילוקיישן?",
            "excerpt": "חזרה לישראל יכולה לטלטל את הזוגיות.",
            "canonical_url": "https://kesher.saharoni.com/blog/returning-to-israel-relationship-struggles",
            "category": "זוגיות",
            "subcategory": "זוגיות בעלייה ורילוקיישן",
        }
        expected = pipeline.publication_metadata(source, "short")
        return {
            "id": "video-20261015-short",
            "type": "article_short",
            "source": source,
            "youtube_id": "OVWw2wu0LOo",
            "youtube_metadata": expected,
            "enhancement_assets_used": [],
        }

    def test_repairs_same_persisted_video_metadata_without_new_insert(self) -> None:
        item = self._item()
        expected = item["youtube_metadata"]
        wrong = {
            "id": item["youtube_id"],
            "snippet": {
                "channelId": pipeline.YOUTUBE_CHANNEL_ID,
                "title": expected["title"],
                "description": expected["description"],
                "tags": ["שגוי"],
                "categoryId": "22",
                "defaultLanguage": "he",
                "defaultAudioLanguage": "he",
            },
        }
        corrected = {
            "id": item["youtube_id"],
            "snippet": {**wrong["snippet"], "tags": expected["tags"]},
        }
        response = mock.Mock(status_code=200)
        with mock.patch.object(
            pipeline, "youtube_get", side_effect=[{"items": [wrong]}, {"items": [corrected]}]
        ), mock.patch.object(pipeline.requests, "put", return_value=response) as put:
            row = pipeline.repair_persisted_youtube_metadata(item, "token")

        self.assertEqual(row["id"], item["youtube_id"])
        put.assert_called_once()
        args, kwargs = put.call_args
        self.assertEqual(args[0], "https://www.googleapis.com/youtube/v3/videos")
        self.assertEqual(kwargs["params"], {"part": "snippet"})
        self.assertEqual(kwargs["json"]["id"], item["youtube_id"])
        self.assertEqual(kwargs["json"]["snippet"]["tags"], expected["tags"])
        self.assertEqual(kwargs["json"]["snippet"]["title"], expected["title"])
        self.assertEqual(kwargs["json"]["snippet"]["description"], expected["description"])

    def test_refuses_metadata_repair_for_wrong_channel(self) -> None:
        item = self._item()
        wrong_channel = {
            "id": item["youtube_id"],
            "snippet": {
                "channelId": "other-channel",
                "title": item["youtube_metadata"]["title"],
                "description": item["youtube_metadata"]["description"],
                "tags": ["שגוי"],
                "categoryId": "22",
            },
        }
        with mock.patch.object(pipeline, "youtube_get", return_value={"items": [wrong_channel]}), mock.patch.object(
            pipeline.requests, "put"
        ) as put:
            with self.assertRaisesRegex(pipeline.PipelineError, "wrong YouTube channel"):
                pipeline.repair_persisted_youtube_metadata(item, "token")
        put.assert_not_called()

    def test_upload_only_repairs_metadata_drift_on_initial_upload(self) -> None:
        item = self._item()
        item["type"] = "video_overview"
        item["youtube_metadata"] = pipeline.publication_metadata(item["source"], "overview")
        item["youtube_id"] = None
        item["status"] = "approved"
        item["technical_verified"] = True
        item["final_mp4"] = "video.mp4"
        item["manifest_path"] = "manifest.json"
        video_file = pipeline.STATE_DIR / "video.mp4"
        manifest_file = pipeline.STATE_DIR / "manifest.json"
        video_file.parent.mkdir(parents=True, exist_ok=True)
        video_file.write_bytes(b"dummy mp4")
        manifest_file.write_text("{}", encoding="utf-8")
        state = {"version": 1, "items": [item]}

        mock_repair = mock.Mock()
        with mock.patch.object(pipeline, "load_state", return_value=state), \
             mock.patch.object(pipeline, "save_state"), \
             mock.patch.object(pipeline, "youtube_access_token", return_value="token"), \
             mock.patch.object(pipeline, "verify_authenticated_channel"), \
             mock.patch.object(pipeline, "start_resumable_upload", return_value="https://upload.session"), \
             mock.patch.object(pipeline, "legacy_external_effect", return_value={"video_id": "new-yt-id"}), \
             mock.patch.object(pipeline, "verify_public_upload", side_effect=[
                 pipeline.PipelineError("PUBLIC_METADATA_INVALID: remote tags differ from source-derived tags"),
                 {"channel_id": pipeline.YOUTUBE_CHANNEL_ID, "privacy_status": "public", "processing_status": "succeeded"},
             ]), \
             mock.patch.object(pipeline, "repair_persisted_youtube_metadata", mock_repair), \
             mock.patch.object(pipeline, "require_verified_female_narration") as narration_gate:
            res = pipeline.upload_only(item_id=item["id"], state=state)

        narration_gate.assert_called_once_with(item, video_file)
        self.assertEqual(res, 0)
        self.assertEqual(item["youtube_id"], "new-yt-id")
        self.assertTrue(item["uploaded"])
        self.assertEqual(item["status"], "uploaded")
        mock_repair.assert_called_once_with(item, "token")

    def test_verify_public_upload_retries_transient_remote_metadata_mismatch_until_match(self) -> None:
        item = self._item()
        expected = item["youtube_metadata"]
        transient_row = {
            "id": item["youtube_id"],
            "snippet": {
                "channelId": pipeline.YOUTUBE_CHANNEL_ID,
                "title": expected["title"],
                "description": expected["description"],
                "tags": [],
                "categoryId": "22",
                "defaultLanguage": "he",
                "defaultAudioLanguage": "he",
            },
            "status": {"privacyStatus": "public"},
            "processingDetails": {"processingStatus": "processing"},
        }
        settled_row = {
            "id": item["youtube_id"],
            "snippet": {
                **transient_row["snippet"],
                "tags": expected["tags"],
            },
            "status": {"privacyStatus": "public"},
            "processingDetails": {"processingStatus": "succeeded"},
        }
        with mock.patch.object(
            pipeline, "youtube_get", side_effect=[{"items": [transient_row]}, {"items": [settled_row]}]
        ), mock.patch.object(pipeline.time, "sleep"):
            proof = pipeline.verify_public_upload(item, "token", timeout_seconds=60)
        self.assertEqual(proof["video_id"], item["youtube_id"])
        self.assertEqual(proof["processing_status"], "succeeded")

    def test_verify_public_upload_raises_when_deadline_exceeded_with_metadata_mismatch(self) -> None:
        item = self._item()
        expected = item["youtube_metadata"]
        wrong_row = {
            "id": item["youtube_id"],
            "snippet": {
                "channelId": pipeline.YOUTUBE_CHANNEL_ID,
                "title": expected["title"],
                "description": expected["description"],
                "tags": ["wrong"],
                "categoryId": "22",
                "defaultLanguage": "he",
                "defaultAudioLanguage": "he",
            },
            "status": {"privacyStatus": "public"},
            "processingDetails": {"processingStatus": "succeeded"},
        }
        with mock.patch.object(pipeline, "youtube_get", return_value={"items": [wrong_row]}):
            with self.assertRaisesRegex(pipeline.PipelineError, "PUBLIC_METADATA_INVALID: remote tags differ"):
                pipeline.verify_public_upload(item, "token", timeout_seconds=0)

    def test_repair_persisted_youtube_metadata_handles_403_and_rechecks(self) -> None:
        item = self._item()
        expected = item["youtube_metadata"]
        wrong = {
            "id": item["youtube_id"],
            "snippet": {
                "channelId": pipeline.YOUTUBE_CHANNEL_ID,
                "title": expected["title"],
                "description": expected["description"],
                "tags": ["שגוי"],
                "categoryId": "22",
                "defaultLanguage": "he",
                "defaultAudioLanguage": "he",
            },
        }
        settled = {
            "id": item["youtube_id"],
            "snippet": {**wrong["snippet"], "tags": expected["tags"]},
        }
        response_403 = mock.Mock(status_code=403)
        with mock.patch.object(
            pipeline, "youtube_get", side_effect=[{"items": [wrong]}, {"items": [settled]}]
        ), mock.patch.object(pipeline.requests, "put", return_value=response_403):
            row = pipeline.repair_persisted_youtube_metadata(item, "token")
        self.assertEqual(row["id"], item["youtube_id"])

    def test_upload_only_handles_403_repair_when_public_verification_succeeds(self) -> None:
        item = self._item()
        item["type"] = "video_overview"
        item["youtube_metadata"] = pipeline.publication_metadata(item["source"], "overview")
        item["youtube_id"] = "existing-id"
        item["status"] = "uploading"
        item["technical_verified"] = True
        state = {"version": 1, "items": [item]}

        with mock.patch.object(pipeline, "load_state", return_value=state), \
             mock.patch.object(pipeline, "save_state"), \
             mock.patch.object(pipeline, "youtube_access_token", return_value="token"), \
             mock.patch.object(pipeline, "verify_authenticated_channel"), \
             mock.patch.object(pipeline, "verify_public_upload", side_effect=[
                 pipeline.PipelineError("PUBLIC_METADATA_INVALID: remote tags differ from source-derived tags"),
                 {"channel_id": pipeline.YOUTUBE_CHANNEL_ID, "privacy_status": "public", "processing_status": "succeeded"},
             ]), \
             mock.patch.object(pipeline, "repair_persisted_youtube_metadata", side_effect=pipeline.PipelineError("YouTube metadata repair failed with HTTP 403")):
            res = pipeline.upload_only(item_id=item["id"], state=state)

        self.assertEqual(res, 0)
        self.assertTrue(item["uploaded"])
        self.assertEqual(item["status"], "uploaded")

    def test_prune_notebooklm_sources_deletes_excess_sources(self) -> None:
        sources = [{"id": f"src-{i}", "title": f"Title {i}"} for i in range(50)]
        deleted = []
        def fake_run(args, timeout=120):
            if args[0] == "source" and args[1] == "list":
                return {"sources": sources, "count": 50}
            if args[0] == "source" and args[1] == "delete":
                deleted.append(args[2])
                return {"status": "ok"}
            return {}

        with mock.patch.object(pipeline, "run_notebooklm", side_effect=fake_run):
            pipeline.prune_notebooklm_sources("test-nb", keep_count=35)

        self.assertEqual(len(deleted), 15)
        self.assertEqual(deleted, [f"src-{i}" for i in range(15)])

    def test_prune_notebooklm_sources_no_action_when_within_limit(self) -> None:
        sources = [{"id": f"src-{i}", "title": f"Title {i}"} for i in range(10)]
        with mock.patch.object(pipeline, "run_notebooklm", return_value={"sources": sources, "count": 10}) as run_mock:
            pipeline.prune_notebooklm_sources("test-nb", keep_count=35)
        self.assertEqual(run_mock.call_count, 1)


if __name__ == "__main__":
    unittest.main()

