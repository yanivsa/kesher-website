import base64
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from scripts import kesher_embed_video, kesher_issue_and_media_reconciler as reconciler


class KesherReconcilerAndEmbedTests(unittest.TestCase):
    def test_recent_run_cooldown_blocks_tight_loop_after_success(self):
        now_iso = (datetime.now(timezone.utc) - timedelta(seconds=45)).isoformat()
        with mock.patch.object(
            reconciler,
            "_gh_json",
            return_value=[{"status": "completed", "conclusion": "success", "updatedAt": now_iso}],
        ):
            self.assertTrue(reconciler._recent_run_cooldown("kesher-daily-video.yml", minutes=20))

    def test_recent_run_cooldown_allows_after_window(self):
        old_iso = (datetime.now(timezone.utc) - timedelta(minutes=25)).isoformat()
        with mock.patch.object(
            reconciler,
            "_gh_json",
            return_value=[{"status": "completed", "conclusion": "success", "updatedAt": old_iso}],
        ):
            self.assertFalse(reconciler._recent_run_cooldown("kesher-daily-video.yml", minutes=20))

    def test_reconciler_skips_dispatch_when_already_uploaded_in_controller_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src/data").mkdir(parents=True)
            (root / "src/data/posts.json").write_text(
                json.dumps([{"slug": "picky-eating-children-calm-mealtimes", "title": "Test"}]),
                encoding="utf-8",
            )
            (root / "src/data/articleVideos.json").write_text("{}", encoding="utf-8")
            with (
                mock.patch.object(reconciler, "POSTS_FILE", root / "src/data/posts.json"),
                mock.patch.object(reconciler, "RECENT_POSTS_FILE", root / "src/data/none.json"),
                mock.patch.object(reconciler, "VIDEOS_FILE", root / "src/data/articleVideos.json"),
                mock.patch.object(reconciler, "_youtube_upload_limit_hold", return_value=False),
                mock.patch.object(reconciler, "_workflow_active", return_value=False),
                mock.patch.object(reconciler, "_recent_run_cooldown", return_value=False),
                mock.patch.object(
                    reconciler,
                    "_controller_media_status",
                    side_effect=[
                        ({"picky-eating-children-calm-mealtimes": "JalUTSsWJAo"}, set()),
                        ({"picky-eating-children-calm-mealtimes": "ox2TwcO6osc"}, set()),
                    ],
                ),
                mock.patch.object(reconciler, "_gh_json", return_value=[]),
                mock.patch.object(reconciler, "_http_200", return_value=True),
                mock.patch.object(reconciler.subprocess, "run") as run_mock,
            ):
                rc = reconciler.main()
                self.assertEqual(rc, 0)
                run_mock.assert_not_called()

    def test_reconciler_holds_social_auto_publish_without_owner_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src/data").mkdir(parents=True)
            (root / "src/data/posts.json").write_text(
                json.dumps([{"slug": "couples-rough-patch-or-real-crisis", "title": "Test", "date": "2026-12-20"}]),
                encoding="utf-8",
            )
            (root / "src/data/postsRecent.json").write_text("[]", encoding="utf-8")
            (root / "src/data/articleVideos.json").write_text(
                json.dumps({"couples-rough-patch-or-real-crisis": {"youtubeId": "HXXalSEebqQ", "youtubeShortId": "6JrupQqHTPg"}}),
                encoding="utf-8",
            )
            with (
                mock.patch.dict(os.environ, {"META_SOCIAL_AUTO_PUBLISH_ENABLED": "false"}, clear=False),
                mock.patch.object(reconciler, "POSTS_FILE", root / "src/data/posts.json"),
                mock.patch.object(reconciler, "RECENT_POSTS_FILE", root / "src/data/postsRecent.json"),
                mock.patch.object(reconciler, "VIDEOS_FILE", root / "src/data/articleVideos.json"),
                mock.patch.object(reconciler, "_youtube_upload_limit_hold", return_value=False),
                mock.patch.object(reconciler, "_workflow_active", return_value=False),
                mock.patch.object(reconciler, "_recent_run_cooldown", return_value=False),
                mock.patch.object(reconciler, "_controller_media_status", return_value=({}, set())),
                mock.patch.object(reconciler, "_gh_json", return_value=[]),
                mock.patch.object(reconciler, "_http_200", return_value=True),
                mock.patch.object(reconciler.subprocess, "run") as run_mock,
            ):
                self.assertFalse(reconciler._social_auto_publish_enabled())
                rc = reconciler.main()
                self.assertEqual(rc, 0)
                run_mock.assert_not_called()

            with (
                mock.patch.dict(os.environ, {"META_SOCIAL_AUTO_PUBLISH_ENABLED": "true"}, clear=False),
                mock.patch.object(reconciler, "POSTS_FILE", root / "src/data/posts.json"),
                mock.patch.object(reconciler, "RECENT_POSTS_FILE", root / "src/data/postsRecent.json"),
                mock.patch.object(reconciler, "VIDEOS_FILE", root / "src/data/articleVideos.json"),
                mock.patch.object(reconciler, "_youtube_upload_limit_hold", return_value=False),
                mock.patch.object(reconciler, "_workflow_active", return_value=False),
                mock.patch.object(reconciler, "_recent_run_cooldown", return_value=False),
                mock.patch.object(reconciler, "_controller_media_status", return_value=({}, set())),
                mock.patch.object(reconciler, "_gh_json", side_effect=[[], {"artifacts": []}]),
                mock.patch.object(reconciler, "_http_200", return_value=True),
                mock.patch.object(reconciler.subprocess, "run") as run_mock,
            ):
                self.assertTrue(reconciler._social_auto_publish_enabled())
                rc = reconciler.main()
                self.assertEqual(rc, 0)
                run_mock.assert_called_once()
                self.assertIn("action=social_publish", run_mock.call_args.args[0])

    def test_embed_video_syncs_catalog_cross_links_without_changing_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            videos_path = root / "articleVideos.json"
            posts_path = root / "posts.json"
            recent_path = root / "postsRecent.json"
            videos_path.write_text("{}", encoding="utf-8")
            sample = [{"id": "child-first-smartphone-age-readiness", "title": "טלפון ראשון", "content": "<p>תוכן מקורי</p>"}]
            posts_path.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
            recent_path.write_text(json.dumps(sample, ensure_ascii=False), encoding="utf-8")
            with (
                mock.patch.object(kesher_embed_video, "VIDEOS_FILE", videos_path),
                mock.patch.object(kesher_embed_video, "POSTS_FILE", posts_path),
                mock.patch.object(kesher_embed_video, "RECENT_POSTS_FILE", recent_path),
            ):
                changed = kesher_embed_video.embed_video(
                    "child-first-smartphone-age-readiness",
                    youtube_id="aAHah2XmrjY",
                    short_id="BBgQH_miel8",
                )
            self.assertTrue(changed)
            for p in (posts_path, recent_path):
                row = json.loads(p.read_text(encoding="utf-8"))[0]
                self.assertEqual(row["youtubeVideoId"], "aAHah2XmrjY")
                self.assertEqual(row["youtubeShortId"], "BBgQH_miel8")
                self.assertEqual(row["content"], "<p>תוכן מקורי</p>")

    def test_git_auth_args_uses_token_when_no_extraheader(self):
        with (
            mock.patch.dict(os.environ, {"GH_TOKEN": "tok-test-123"}, clear=False),
            mock.patch.object(
                kesher_embed_video.subprocess,
                "run",
                return_value=mock.Mock(returncode=1, stdout=""),
            ),
        ):
            args = kesher_embed_video._git_auth_args()
            expected = base64.b64encode(b"x-access-token:tok-test-123").decode("ascii")
            self.assertEqual(
                args,
                ["-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {expected}"],
            )


if __name__ == "__main__":
    unittest.main()

