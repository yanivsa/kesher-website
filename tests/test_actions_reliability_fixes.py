"""Regression tests for GitHub Actions autonomous reliability fixes."""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path
import unittest
from unittest import mock
import zipfile

from scripts import kesher_content_controller as controller
from scripts import kesher_issue_and_media_reconciler as reconciler
from scripts.kesher_runtime import verification


ROOT = Path(__file__).resolve().parents[1]


class ActionsReliabilityTests(unittest.TestCase):
    def test_youtube_tags_sanitize_commas_and_match_legacy_comma_split(self) -> None:
        source = {
            "date": "2026-12-14",
            "slug": "adhd-peer-rejection-emotional-regulation",
            "canonical_url": "https://kesher.saharoni.com/blog/adhd-peer-rejection-emotional-regulation",
            "content_sha256": "a" * 64,
            "title": "דחייה חברתית אצל ילדים עם הפרעת קשב",
            "excerpt": "תקציר עברי קצר על דחייה חברתית והפרעת קשב.",
            "category": "הדרכת הורים",
            "subcategory": "קשב, ויסות רגשי וכישורים חברתיים",
            "short_youtube_metadata": {
                "title": "הילד מתפרץ בבית? אולי משהו קרה בהפסקה",
                "tags": [
                    "הדרכת הורים",
                    "קשב, ויסות רגשי וכישורים חברתיים",
                    "הפרעת קשב",
                    "דחייה חברתית",
                ],
            },
        }
        expected = verification.publication_metadata(source, "short")
        self.assertEqual(
            expected["tags"],
            [
                "הדרכת הורים",
                "קשב",
                "ויסות רגשי וכישורים חברתיים",
                "הפרעת קשב",
                "דחייה חברתית",
            ],
        )
        self.assertTrue(all("," not in t for t in expected["tags"]))

        item = {
            "id": "video-20261214-213244-3d6319c135",
            "type": "article_short",
            "youtube_id": "ZW7pFV9IU2k",
            "source": source,
            "youtube_metadata": {
                "title": expected["title"],
                "description": expected["description"],
                "tags": source["short_youtube_metadata"]["tags"],
            },
        }
        # Exact tags returned by YouTube for ZW7pFV9IU2k after server-side comma parsing
        remote_row = {
            "id": "ZW7pFV9IU2k",
            "snippet": {
                "channelId": verification.YOUTUBE_CHANNEL_ID,
                "title": expected["title"],
                "description": expected["description"],
                "defaultLanguage": "he",
                "defaultAudioLanguage": "he",
                "tags": [
                    "הדרכת הורים קשב",
                    "ויסות רגשי וכישורים חברתיים הפרעת קשב דחייה חברתית",
                ],
            },
        }
        evidence = verification.match_youtube_metadata(item, remote_row)
        self.assertEqual(evidence["slug"], source["slug"])

        # Genuine mismatch must still fail closed
        bad_row = {
            "id": "ZW7pFV9IU2k",
            "snippet": {
                **remote_row["snippet"],
                "tags": ["תגית לא קשורה"],
            },
        }
        with self.assertRaisesRegex(verification.VerificationError, "remote tags differ"):
            verification.match_youtube_metadata(item, bad_row)

    def test_load_controller_state_ignores_stale_read_after_own_write(self) -> None:
        client = controller.GitHubClient("yanivsa/kesher-website", "tok")
        state_v1 = {"schema_version": 5, "cycle": "2026-12-15", "status": "idle"}
        state_v2 = {"schema_version": 5, "cycle": "2026-12-15", "status": "running"}

        def encode(doc: dict, sha: str) -> dict:
            raw = (json.dumps(doc) + "\n").encode("utf-8")
            return {"encoding": "base64", "sha": sha, "content": base64.b64encode(raw).decode("ascii")}

        responses = [
            encode(state_v1, "sha-v1"),  # initial load
            {"content": {"sha": "sha-v2"}},  # PUT save_controller_state
            encode(state_v1, "sha-v1"),  # stale read-after-write cache #1
            encode(state_v1, "sha-v1"),  # still stale on retry -> fall back to written doc/sha
        ]
        with mock.patch.object(client, "ensure_state_ref"), \
             mock.patch.object(client, "request", side_effect=responses), \
             mock.patch("scripts.kesher_content_controller.time.sleep"):
            loaded1 = client.load_controller_state()
            self.assertEqual(loaded1["status"], "idle")
            self.assertEqual(client._controller_state_sha, "sha-v1")

            client.save_controller_state(state_v2)
            self.assertEqual(client._controller_state_sha, "sha-v2")

            loaded2 = client.load_controller_state()
            self.assertEqual(loaded2["status"], "running")
            self.assertEqual(client._controller_state_sha, "sha-v2")

    def test_reconciler_detects_exhausted_slugs_from_controller_state(self) -> None:
        buf = io.BytesIO()
        state = {
            "items": [
                {
                    "id": "item-1",
                    "status": "released_without_short",
                    "uploaded": False,
                    "fresh_generation_attempt": 3,
                    "source": {"slug": "teen-parental-authority-psychological-reactance"},
                },
                {
                    "id": "item-2",
                    "status": "uploaded",
                    "uploaded": True,
                    "youtube_id": "FuFceC3y4AI",
                    "source": {"slug": "family-mediation-clear-agreements"},
                },
            ]
        }
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("state.json", json.dumps(state))
        zip_bytes = buf.getvalue()

        with mock.patch.object(
            reconciler,
            "_gh_json",
            return_value={"artifacts": [{"id": 123, "expired": False, "created_at": "2026-12-15T12:00:00Z"}]},
        ), mock.patch.object(reconciler.subprocess, "check_output", return_value=zip_bytes):
            uploaded, exhausted = reconciler._controller_media_status("kesher-video-controller-state")

        self.assertEqual(uploaded, {"family-mediation-clear-agreements": "FuFceC3y4AI"})
        self.assertIn("teen-parental-authority-psychological-reactance", exhausted)
        self.assertNotIn("family-mediation-clear-agreements", exhausted)

    def test_reconciler_respects_technical_and_voice_attempt_budgets(self) -> None:
        for attempt in range(1, 9):
            with self.subTest(attempt=attempt):
                item = {"status": "rejected", "technical_verified": False,
                        "fresh_generation_attempt": attempt}
                self.assertEqual(reconciler._generation_budget_exhausted(item), attempt >= 5)
                item["failure_signature"] = "wrong_narrator_gender"
                self.assertEqual(reconciler._generation_budget_exhausted(item), attempt >= 7)
        self.assertTrue(reconciler._generation_budget_exhausted({"status": "released_without_short", "fresh_generation_attempt": 3}))
        self.assertFalse(reconciler._generation_budget_exhausted({"status": "generating", "fresh_generation_attempt": 7}))
        self.assertFalse(reconciler._generation_budget_exhausted({"status": "superseded", "fresh_generation_attempt": 7}))

    def test_workflows_have_budget_consumed_guard_and_short_prune(self) -> None:
        daily_video = (ROOT / ".github/workflows/kesher-daily-video.yml").read_text(encoding="utf-8")
        self.assertIn("steps.prepare_generation.outputs.budget_consumed == 'true'", daily_video)

        short_v4 = (ROOT / ".github/workflows/kesher-short-v4.yml").read_text(encoding="utf-8")
        self.assertIn("Prune terminal Short V4 media blobs before state persistence", short_v4)
        self.assertLess(
            short_v4.index("Prune terminal Short V4 media blobs before state persistence"),
            short_v4.index("Persist latest Short V4 state and exact recovery evidence"),
        )


if __name__ == "__main__":
    unittest.main()
