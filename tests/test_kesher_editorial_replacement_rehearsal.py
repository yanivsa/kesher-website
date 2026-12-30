import copy
import json
from pathlib import Path
import tempfile
import unittest

from scripts.kesher_editorial_replacement_rehearsal import rehearse, release_quality_review
from scripts.kesher_runtime.identity import digest


class ReplacementRehearsalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.slug = "exam-anxiety-children-coping-tools"
        self.old = dict(id=self.slug, slug=self.slug, date="2026-11-23",
                        category="הדרכת הורים", title="חרדת מבחנים אצל ילדים",
                        excerpt="מדריך קצר", directAnswer="אפשר להקשיב.",
                        primaryKeyword="חרדת מבחנים אצל ילדים",
                        content="<p>חרדת מבחנים אצל ילדים עלולה להקשות.</p>",
                        youtubeVideoId="T7eI5enaIOA", youtubeShortId="nXlAVpZhfXA")
        self.new = dict(self.old, title="חרדת מבחנים אצל ילדים: איך עוזרים?",
                        content="<p>חרדת מבחנים אצל ילדים דורשת בירור.</p>")
        self.other = dict(self.old, id="different-parenting-topic", slug="different-parenting-topic",
                          title="עזרה בהכנת שיעורי בית", primaryKeyword="שיעורי בית",
                          content="<p>שיעורי בית הם הזדמנות לשיחה.</p>")
        self.rows = [self.old, self.other]
        self.bindings = {self.slug: {"youtubeId":"T7eI5enaIOA",
                                   "youtubeShortId":"nXlAVpZhfXA",
                                   "shortYoutubeId":"nXlAVpZhfXA"},
                         "different-parenting-topic":{"youtubeId":"abcdefghijk"}}
        self.binding_sha = digest(self.bindings)

    def run_plan(self, **kwargs):
        args = dict(catalog=self.rows, historical=self.rows, bindings=self.bindings,
                    predecessor=self.old, candidate=self.new, main_sha="a"*40,
                    expected_bindings_sha256=self.binding_sha, root=self.root)
        args.update(kwargs)
        return rehearse(**args)

    def test_exact_replace_detach_and_rollback(self):
        before = copy.deepcopy((self.rows, self.bindings))
        r = self.run_plan()
        self.assertEqual((self.rows,self.bindings),before)
        self.assertEqual(r["historical_count"],2)
        self.assertTrue(r["rollback_verified_in_memory"])
        self.assertNotEqual(r["old_source"],r["new_source"])
        self.assertEqual(r["prior_media_binding"],self.bindings[self.slug])
        self.assertEqual({x["kind"] for x in r["replacement_media_review_targets"]},
                         {"overview","short"})
        self.assertFalse(r["publication_authorized"])
        self.assertFalse(r["contract_complete"])

    def test_stale_binding_digest(self):
        with self.assertRaisesRegex(ValueError,"STALE_MEDIA"):
            self.run_plan(expected_bindings_sha256="b"*64)

    def test_conflicting_media_alias(self):
        b=copy.deepcopy(self.bindings)
        b[self.slug]["shortYoutubeId"]="abcdefghijk"
        with self.assertRaisesRegex(ValueError,"BINDING_MISMATCH"):
            self.run_plan(bindings=b, expected_bindings_sha256=digest(b))

    def test_duplicate_catalog(self):
        with self.assertRaisesRegex(ValueError,"DUPLICATE_ID"):
            self.run_plan(historical=self.rows+[self.old])

    def test_stale_or_shadowed_predecessor(self):
        c=[dict(self.old,excerpt="תקציר אחר"),self.other]
        with self.assertRaisesRegex(ValueError,"STALE_OR_SHADOWED"):
            self.run_plan(catalog=c)

    def test_same_source_is_not_replacement(self):
        with self.assertRaisesRegex(ValueError,"DISTINCT_EDITORIALLY_CLEAN"):
            self.run_plan(candidate=dict(self.old,directAnswer="תשובה אחרת"))

    def test_different_article_duplicate_title(self):
        other=dict(self.other,title=self.new["title"])
        with self.assertRaisesRegex(ValueError,"DISTINCT_EDITORIALLY_CLEAN"):
            self.run_plan(catalog=[self.old,other],historical=[self.old,other])

    def test_candidate_cannot_claim_new_media(self):
        with self.assertRaisesRegex(ValueError,"FORBIDDEN_FIELDS"):
            self.run_plan(candidate=dict(self.new,youtubeVideoId="abcdefghijk"))

    def test_real_frozen_pilots(self):
        folder=Path(__file__).resolve().parents[1]/"docs/editorial-revisions"
        for slug in ("exam-anxiety-children-coping-tools","child-not-listening-without-yelling"):
            with self.subTest(slug=slug):
                old=json.loads((folder/(slug+".predecessor.json")).read_text())
                new=json.loads((folder/(slug+".json")).read_text())
                b={slug:{"youtubeId":old["youtubeVideoId"],
                         "youtubeShortId":old["youtubeShortId"],
                         "shortYoutubeId":old["youtubeShortId"]}}
                r=self.run_plan(catalog=[old],historical=[old],bindings=b,
                                expected_bindings_sha256=digest(b),predecessor=old,candidate=new)
                self.assertEqual(r["slug"],slug)
                self.assertTrue(r["rollback_verified_in_memory"])

    def test_full_historical_quality_reports_missing_links_and_generic_hero(self):
        new=dict(self.new, controllerManaged=True, imageSourceUrl="curated://public/images/fallback/parenting.jpg")
        r=release_quality_review(self.rows,new)
        self.assertIn("three_distinct_internal_links_required",r["editorial_errors"])
        self.assertTrue(r["generic_or_unknown_hero_provenance"])
        self.assertFalse(r["hero_approved"])
        self.assertFalse(r["publication_authorized"])

    def test_revised_exam_pilot_passes_editorial_checks_but_not_hero_approval(self):
        folder=Path(__file__).resolve().parents[1]/"docs/editorial-revisions"
        p=json.loads((folder/"exam-anxiety-children-coping-tools.json").read_text())
        ids=["child-refuses-homework","gifted-children-perfectionism-tears",
             "gifted-adhd-executive-functions-struggle"]
        r=release_quality_review([p]+[{"id":i} for i in ids],p)
        self.assertEqual(r["editorial_errors"],[])
        self.assertEqual(len(r["internal_blog_targets"]),3)
        self.assertTrue(r["generic_or_unknown_hero_provenance"])
        self.assertFalse(r["hero_approved"])
        self.assertIn("missing_internal_target:/blog/child-refuses-homework",
                      release_quality_review([p],p)["editorial_errors"])


if __name__=="__main__":
    unittest.main()
