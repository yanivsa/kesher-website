import json
from pathlib import Path
import unittest


class EditorialRevisionReviewTests(unittest.TestCase):
    def setUp(self):
        from copy import deepcopy
        from tempfile import TemporaryDirectory
        from scripts import kesher_editorial_revision_review as review
        from scripts.kesher_runtime.identity import digest
        self.review, self.digest = review, digest
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.slug = "child-homework-support"
        self.old = dict(id=self.slug, slug=self.slug, date="2026-09-17",
                        category="הדרכת הורים", title="שיעורי בית: איך מתחילים?",
                        primaryKeyword="שיעורי בית", excerpt="מענה קצר ומעשי למשפחה.",
                        directAnswer="מומלץ להתחיל בצעד קטן.",
                        content="<h3>הכנה</h3><p>שיעורי בית מתחילים בבחירה קטנה.</p>",
                        youtubeVideoId="LongX12345a", youtubeShortId="ShortX1234b",
                        image="/images/generated/blog/exact.jpg")
        self.before = deepcopy(self.old)
        self.sha = digest(self.old)

    def plan(self, candidate, catalog=None, sha=None):
        return self.review.review_revision(
            [self.old] if catalog is None else catalog, self.slug, candidate,
            expected_post_sha256=sha or self.sha, root=self.root)

    def test_reference_only_preserves_both_sources(self):
        p = dict(self.old, evidence=[dict(title="Reference", source="Publisher",
                 url="https://example.org/paper", note="מקור רקע לבדיקה.")])
        r = self.plan(p)
        self.assertEqual(r["status"], "REFERENCE_ONLY_REVIEW")
        self.assertEqual(r["old_source"], r["new_source"])
        self.assertEqual(r["old_rendered_source"], r["new_rendered_source"])
        self.assertEqual(r["replacement_media_review_targets"], [])
        self.assertFalse(r["publication_authorized"])
        self.assertEqual(self.old, self.before)

    def test_body_revision_needs_two_distinct_native_media(self):
        p = dict(self.old, content=self.old["content"] + "<p>היום בוחרים תרגיל אחד.</p>")
        r = self.plan(p)
        self.assertEqual(r["status"], "SOURCE_REVISION_PROTECTED_HOLD")
        self.assertTrue(r["source_changed"])
        self.assertEqual(r["old_source"]["slug"], r["new_source"]["slug"])
        self.assertNotEqual(r["old_source"]["content_sha256"], r["new_source"]["content_sha256"])
        self.assertEqual({m["kind"] for m in r["replacement_media_review_targets"]},
                         {"overview", "short"})
        self.assertFalse(r["contract_complete"])

    def test_rejects_stale_and_duplicate_baselines(self):
        with self.assertRaisesRegex(ValueError, "STALE_BASELINE"):
            self.plan(dict(self.old, excerpt="תקציר חדש"), sha="a"*64)
        with self.assertRaisesRegex(ValueError, "ONE_EXACT"):
            self.plan(dict(self.old, excerpt="תקציר חדש"), catalog=[self.old,self.old])

    def test_cannot_change_slug_date_or_claim_media(self):
        for key, value in (("slug","other-article-slug"), ("id","other-article-slug"),
                           ("date","2026-12-28"), ("youtubeVideoId","OtherVideoX"),
                           ("youtubeShortId",None), ("image","/other.jpg"),
                           ("publication_authorized",True)):
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, "FORBIDDEN_FIELDS"):
                    self.plan(dict(self.old, **{key:value}))

    def test_rejects_unstructured_or_empty_evidence(self):
        for value in ([], [{"url":"http://example.org"}], None):
            with self.assertRaisesRegex(ValueError, "INVALID_EVIDENCE"):
                self.plan(dict(self.old, evidence=value))

    def test_checks_against_other_articles_but_not_self(self):
        other = dict(self.old, id="other-homework-guide", slug="other-homework-guide",
                     title="שיעורי בית: הצעה אחרת")
        r = self.plan(dict(self.old, title=other["title"]), catalog=[self.old, other])
        self.assertIn("title_duplicate:other-homework-guide", r["new_editorial_flags"])
        self.assertNotIn("slug_collision", r["new_editorial_flags"])

    def test_existing_backfill_is_included_in_source_review(self):
        data = self.root / "src" / "data"
        data.mkdir(parents=True)
        (data / "internalLinkBackfill.json").write_text(json.dumps([{
            "source": self.slug, "afterHeadingIncludes": "הכנה",
            "items": [{"target":"another-valid-post", "anchor":"מאמר נוסף",
                       "before":"קראו ", "after":"."}]
        }]), encoding="utf-8")
        p = dict(self.old, content=self.old["content"].replace("הכנה","תרגול"))
        r = self.plan(p)
        self.assertNotEqual(r["old_source"], r["old_rendered_source"])
        self.assertEqual(r["new_source"], r["new_rendered_source"])
        self.assertTrue(r["requires_protected_revision_release"])

    def test_pilot_rewrite_is_not_a_publication(self):
        root = Path(__file__).resolve().parents[1]
        folder = root / "docs/editorial-revisions"
        candidate = json.loads((folder / "exam-anxiety-children-coping-tools.json").read_text(encoding="utf-8"))
        old = json.loads((folder / "exam-anxiety-children-coping-tools.predecessor.json").read_text(encoding="utf-8"))
        r = self.review.review_revision([old], candidate["id"], candidate,
                                         expected_post_sha256=self.digest(old), root=self.root)
        self.assertEqual(r["status"], "SOURCE_REVISION_PROTECTED_HOLD")
        self.assertEqual(r["new_source"]["slug"], "exam-anxiety-children-coping-tools")
        self.assertFalse(r["publication_authorized"])


if __name__ == "__main__":
    unittest.main()
