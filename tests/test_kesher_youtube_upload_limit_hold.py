import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from scripts import kesher_issue_and_media_reconciler as r

QUOTA = "2026-12-21T09:22:31Z PIPELINE_BLOCKED YouTube resumable session creation failed with HTTP 400 (reason=uploadLimitExceeded; message=The user has exceeded the number of videos they may upload.)"
SHORT_QUOTA = QUOTA.replace("PIPELINE_BLOCKED", "SHORT_PIPELINE_V4_BLOCKED")

class UploadLimitHoldTests(unittest.TestCase):
    def run_row(self, minutes, number=123):
        return {"databaseId": number, "status": "completed", "conclusion": "failure",
                "updatedAt": (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()}

    def test_exact_shared_limit_reason_holds_both_media(self):
        for log in [QUOTA, SHORT_QUOTA]:
            with self.subTest(log=log), mock.patch.object(r, "_gh_json", side_effect=[[], [self.run_row(24)]]), mock.patch.object(r.subprocess, "check_output", return_value=log):
                self.assertTrue(r._youtube_upload_limit_hold())

    def test_unrelated_failure_does_not_get_quota_hold(self):
        with mock.patch.object(r, "_gh_json", side_effect=[[self.run_row(24)], []]), mock.patch.object(r.subprocess, "check_output", return_value="PIPELINE_BLOCKED HTTP 400 (reason=invalidTitle; message=bad title)\nprint('reason=uploadLimitExceeded')"):
            self.assertFalse(r._youtube_upload_limit_hold())

    def test_stale_limit_does_not_block_eligible_retry(self):
        with mock.patch.object(r, "_gh_json", side_effect=[[self.run_row(121)], []]), mock.patch.object(r.subprocess, "check_output", return_value=QUOTA) as logs:
            self.assertFalse(r._youtube_upload_limit_hold())
            logs.assert_not_called()

    def test_hold_stops_media_dispatch_but_keeps_article_reconciliation(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            posts=root/"posts.json"; posts.write_text(json.dumps([{"slug":"missing-media","date":"2026-12-21"}]))
            videos=root/"videos.json"; videos.write_text("{}")
            with mock.patch.object(r,"POSTS_FILE",posts), mock.patch.object(r,"RECENT_POSTS_FILE",root/"none.json"), mock.patch.object(r,"VIDEOS_FILE",videos), mock.patch.object(r,"_workflow_active",return_value=False), mock.patch.object(r,"_recent_run_cooldown",return_value=False), mock.patch.object(r,"_controller_media_status",return_value=({},set())), mock.patch.object(r,"_gh_json",side_effect=[[self.run_row(24)], [], []]), mock.patch.object(r,"_http_200",return_value=True), mock.patch.object(r,"_social_auto_publish_enabled",return_value=False), mock.patch.object(r.subprocess,"check_output",return_value=QUOTA), mock.patch.object(r.subprocess,"run") as dispatch:
                self.assertEqual(r.main(),0)
                dispatch.assert_not_called()

if __name__=="__main__":
    unittest.main()
