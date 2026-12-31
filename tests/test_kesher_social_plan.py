import unittest
from copy import deepcopy
from scripts.kesher_social_plan import article_post_receipt, build_hebrew_caption, plan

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


    def test_article_post_only_authorized_without_full_triad(self):
        article_only = {
            "contract_complete": False,
            "article_verified": True,
            "hero_verified": True,
            "status": "article_verified",
            "action": "daily",
            "stage_only": False,
            "dry_run": False,
            "slug": "test-article",
            "source_sha256": "a" * 64,
            "article_url": "https://kesher.saharoni.com/blog/test-article",
            "long_video_url": "",
            "short_video_url": "",
        }
        self.assertTrue(article_post_receipt(article_only))
        # Default (full triad) and reel remain strictly blocked
        self.assertEqual(plan(article_only)["status"], "blocked")
        self.assertEqual(plan(article_only, slot_kind_filter="reel")["status"], "blocked")
        # article_post authorizes only the 2 article_post slots, never reels
        out = plan(article_only, slot_kind_filter="article_post")
        self.assertEqual(out["status"], "qa_pending")
        self.assertEqual(out["authorization_scope"], "article_post_only")
        self.assertEqual(len(out["items"]), 2)
        self.assertTrue(all(i["kind"] == "article_post" for i in out["items"]))
        fb = next(i for i in out["items"] if i["platform"] == "facebook")
        self.assertIn("utm_source=facebook", fb["utm_url"])
        self.assertIn("utm_medium=organic_social", fb["utm_url"])
        self.assertIn("utm_campaign=article_post", fb["utm_url"])
        self.assertIn("utm_content=test-article", fb["utm_url"])
        self.assertEqual(fb["source_url"], article_only["article_url"])

    def test_article_post_receipt_rejects_unverified_hero_or_article(self):
        base = {
            "contract_complete": False,
            "article_verified": True,
            "hero_verified": True,
            "status": "article_verified",
            "action": "daily",
            "stage_only": False,
            "dry_run": False,
            "slug": "test-article",
            "source_sha256": "a" * 64,
            "article_url": "https://kesher.saharoni.com/blog/test-article",
        }
        for patch in (
            {"article_verified": False},
            {"hero_verified": False},
            {"dry_run": True},
            {"stage_only": True},
            {"status": "incomplete"},
            {"article_url": "https://example.org/blog/test-article"},
        ):
            with self.subTest(patch=patch):
                bad = {**base, **patch}
                self.assertFalse(article_post_receipt(bad))
                self.assertEqual(plan(bad, slot_kind_filter="article_post")["status"], "blocked")

    def test_facebook_caption_has_utm_and_instagram_uses_bio_link(self):
        post = {
            "slug": "test-article",
            "title": "איך לשמור על תקשורת זוגית פתוחה",
            "excerpt": "כלים מעשיים לשיחה רגועה בבית",
            "category": "ייעוץ זוגי",
        }
        fb_cap = build_hebrew_caption(post, platform="facebook", kind="article_post")
        ig_cap = build_hebrew_caption(post, platform="instagram", kind="article_post")
        self.assertIn("https://kesher.saharoni.com/blog/test-article?utm_source=facebook", fb_cap)
        self.assertIn("קישור בביו", ig_cap)
        self.assertNotIn("https://kesher.saharoni.com/blog/test-article", ig_cap)

if __name__ == "__main__":
    unittest.main()
