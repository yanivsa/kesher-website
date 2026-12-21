import unittest
from copy import deepcopy
from scripts.kesher_social_plan import plan

RECEIPT = {
    "contract_complete": True, "status": "success", "action": "daily",
    "stage_only": False, "dry_run": False, "slug": "test-article",
    "source_sha256": "a" * 64,
    "article_url": "https://kesher.saharoni.com/blog/test-article",
    "long_video_url": "https://www.youtube.com/watch?v=abcdefghijk",
    "short_video_url": "https://www.youtube.com/shorts/ABCDEFGHIJK",
}

class SocialPlanTests(unittest.TestCase):
    def test_four_distinct_draft_slots_only(self):
        output = plan(RECEIPT)
        self.assertEqual(output["status"], "qa_pending")
        self.assertFalse(output["publication_enabled"])
        self.assertEqual(len({i["key"] for i in output["items"]}), 4)
        self.assertTrue(all(i["publish"] is False for i in output["items"]))

    def test_reels_only_use_short_and_original_audio(self):
        for item in plan(RECEIPT)["items"]:
            if item["kind"] == "reel":
                self.assertEqual(item["source_url"], RECEIPT["short_video_url"])
                self.assertEqual(item["target_aspect_ratio"], "9:16")
                self.assertEqual(item["audio"], "original_hebrew_notebooklm_only")
                self.assertIn("no_landscape_crop", item["qa_required"])

    def test_instagram_article_is_native_visual(self):
        item = next(i for i in plan(RECEIPT)["items"] if i["platform"] == "instagram" and i["kind"] == "article_post")
        self.assertEqual(item["target_aspect_ratio"], "4:5")

    def test_reject_bad_receipts(self):
        for patch in ({"contract_complete": False}, {"dry_run": True}, {"stage_only": True},
                      {"action": "audit"}, {"source_sha256": "not-a-hash"},
                      {"article_url": "https://example.org/"}, {"short_video_url": None},
                      {"short_video_url": "https://www.youtube.com/shorts/abcdefghijk"}):
            with self.subTest(patch=patch):
                self.assertEqual(plan({**RECEIPT, **patch})["status"], "blocked")
                self.assertFalse(plan({**RECEIPT, **patch})["items"])

    def test_partial_recovery_only_missing_slots(self):
        first = plan(RECEIPT)["items"][0]
        ledger = {first["key"]: {"source_sha256": first["source_sha256"],
                                 "source_url": first["source_url"],
                                 "post_id": "test", "state": "public_verified"}}
        self.assertEqual(len(plan(RECEIPT, ledger)["items"]), 3)

    def test_unknown_submission_or_revision_requires_review(self):
        first = plan(RECEIPT)["items"][0]
        for prior in ({"state": "submission_unknown"}, {"state": "public_verified",
                     "post_id": "test", "source_sha256": "b" * 64,
                     "source_url": first["source_url"]}):
            result = plan(RECEIPT, {first["key"]: prior})
            self.assertEqual(result["status"], "review_required")
            self.assertEqual(result["review"][0]["key"], first["key"])
            self.assertEqual(len(result["items"]), 3)

    def test_all_existing_skips(self):
        ledger = {i["key"]: dict(i, post_id="test", state="public_verified")
                  for i in plan(RECEIPT)["items"]}
        self.assertEqual(plan(RECEIPT, ledger)["status"], "already_verified")

    def test_receipt_and_ledger_are_not_modified(self):
        original = deepcopy(RECEIPT)
        plan(RECEIPT)
        self.assertEqual(RECEIPT, original)

if __name__ == "__main__":
    unittest.main()
