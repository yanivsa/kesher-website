from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import kesher_daily_pipeline as pipeline
from scripts import kesher_video_evidence_repair as repair


class PendingEvidenceRepairTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.state_dir = self.root / "state"
        self.patches = [
            mock.patch.object(pipeline, "STATE_DIR", self.state_dir),
            mock.patch.object(pipeline, "STATE_FILE", self.state_dir / "state.json"),
        ]
        for patcher in self.patches:
            patcher.start()

    def tearDown(self) -> None:
        for patcher in reversed(self.patches):
            patcher.stop()
        self.temporary.cleanup()

    def test_pending_review_with_missing_immutable_evidence_can_be_revalidated(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        raw = self.state_dir / "item-notebooklm.mp4"
        raw.write_bytes(b"authoritative-notebooklm-video")
        item = {
            "id": "video-pending-evidence",
            "status": "pending_review",
            "technical_verified": True,
            "visual_review_status": "approved",
            "semantic_review_status": "approved",
            "metadata_review_status": "approved",
            "review_notes": {"technical": "אומת טכנית", "visual": "אושר", "semantic": "אושר", "metadata": "אושר"},
            "raw_mp4": raw.name,
            "raw_sha256": pipeline.sha256_file(raw),
            "notebook_id": pipeline.NOTEBOOK_ID,
            "source_id": "source-1",
            "task_id": "artifact-1",
            "artifact_id": "artifact-1",
            "source": {"slug": "article", "content_sha256": "a" * 64, "title": "כותרת", "category": "זוגיות"},
            "youtube_metadata": {"title": "כותרת", "description": "תיאור https://kesher.saharoni.com", "tags": ["זוגיות"]},
            "uploaded": False,
        }
        pipeline.save_state({"version": 1, "items": [item], "updated_at": pipeline.utc_now()})

        with mock.patch.object(pipeline, "validate_and_manifest") as validate:
            repair.repair_pending_evidence(item["id"])

        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "downloaded")
        self.assertFalse(saved["technical_verified"])
        self.assertEqual(saved["evidence_history"][0]["status"], "pending_review")
        self.assertEqual(saved["evidence_history"][0]["reason"], "immutable_evidence_repair")
        validate.assert_called_once()

    def test_repair_refuses_complete_evidence(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        item = {
            "id": "complete",
            "status": "pending_review",
            "technical_verified": True,
            "uploaded": False,
            **{field: "present" for field in repair.IMMUTABLE_EVIDENCE_FIELDS},
        }
        pipeline.save_state({"version": 1, "items": [item], "updated_at": pipeline.utc_now()})
        with self.assertRaisesRegex(pipeline.PipelineError, "already complete"):
            repair.repair_pending_evidence("complete")


    def _approved_missing_item(self):
        self.state_dir.mkdir(parents=True, exist_ok=True)
        item_id = "video-original"
        raw_bytes = b"exact original provider video" * 100
        import hashlib
        item = {
            "id": item_id, "type": "video_overview", "status": "approved",
            "technical_verified": True, "upload_eligible": True, "uploaded": False,
            "visual_pipeline": "notebooklm-native-signature-v1",
            "raw_mp4": item_id + "-notebooklm.mp4",
            "raw_sha256": hashlib.sha256(raw_bytes).hexdigest(),
            "final_mp4": item_id + "-native-final.mp4", "final_sha256": "b" * 64,
            "manifest_path": item_id + "-remotion-manifest.json", "manifest_sha256": "c" * 64,
            "notebook_id": "notebook-1", "source_id": "source-1",
            "task_id": "task-1", "artifact_id": "artifact-1",
            "source": {"slug": "article", "content_sha256": "a" * 64},
            "fresh_generation_attempt": 2,
            "automated_qa": {"old": True}, "narration_qa_status": "PASS",
        }
        pipeline.save_state({"version": 1, "items": [item], "updated_at": pipeline.utc_now()})
        return item, raw_bytes

    def test_approved_missing_media_redownloads_same_artifact_and_revalidates(self):
        from scripts import kesher_video_reconcile as reconcile
        item, raw_bytes = self._approved_missing_item()
        def download(args, timeout):
            self.assertEqual(args[:2], ["download", "video"])
            self.assertEqual(args[3:], ["--notebook", "notebook-1", "--artifact", "artifact-1", "--force"])
            Path(args[2]).write_bytes(raw_bytes)
        with mock.patch.object(reconcile, "current_source_snapshot", return_value=item["source"]), \
                mock.patch.object(pipeline, "run_notebooklm", side_effect=download) as fetch, \
                mock.patch.object(pipeline, "validate_and_manifest") as validate:
            repair.recover_missing_approved_media(item["id"], "article", "a" * 64)
        fetch.assert_called_once()
        validate.assert_called_once()
        saved = pipeline.load_state()["items"][0]
        self.assertEqual(saved["status"], "downloaded")
        self.assertFalse(saved["technical_verified"])
        self.assertEqual(saved["fresh_generation_attempt"], 2)
        self.assertEqual(saved["task_id"], "task-1")
        self.assertNotIn("automated_qa", saved)
        self.assertEqual(saved["evidence_history"][-1]["automated_qa"], {"old": True})
        self.assertEqual(saved["evidence_history"][-1]["final_sha256"], "b" * 64)
        self.assertEqual((self.state_dir / item["raw_mp4"]).read_bytes(), raw_bytes)

    def test_redownload_hash_mismatch_preserves_approved_state_and_refuses_validation(self):
        from scripts import kesher_video_reconcile as reconcile
        item, _ = self._approved_missing_item()
        def download(args, timeout):
            Path(args[2]).write_bytes(b"wrong video" * 200)
        with mock.patch.object(reconcile, "current_source_snapshot", return_value=item["source"]), \
                mock.patch.object(pipeline, "run_notebooklm", side_effect=download), \
                mock.patch.object(pipeline, "validate_and_manifest") as validate:
            with self.assertRaisesRegex(pipeline.PipelineError, "RAW_HASH_MISMATCH"):
                repair.recover_missing_approved_media(item["id"], "article", "a" * 64)
        validate.assert_not_called()
        self.assertEqual(pipeline.load_state()["items"][0]["status"], "approved")
        self.assertFalse((self.state_dir / item["raw_mp4"]).exists())

    def test_existing_upload_session_refuses_redownload(self):
        item, _ = self._approved_missing_item()
        state = pipeline.load_state()
        state["items"][0]["upload_session_uri"] = "existing-session"
        pipeline.save_state(state)
        with mock.patch.object(pipeline, "run_notebooklm") as fetch:
            with self.assertRaisesRegex(pipeline.PipelineError, "NOT_AUTHORIZED"):
                repair.recover_missing_approved_media(item["id"], "article", "a" * 64)
        fetch.assert_not_called()

    def test_complete_media_needs_no_redownload(self):
        item, _ = self._approved_missing_item()
        (self.state_dir / item["final_mp4"]).write_bytes(b"already present")
        (self.state_dir / item["manifest_path"]).write_bytes(b"already present")
        with mock.patch.object(pipeline, "run_notebooklm") as fetch:
            repair.recover_missing_approved_media(item["id"], "article", "a" * 64)
        fetch.assert_not_called()

if __name__ == "__main__":
    unittest.main()
