"""Editorial SEO floor: real first paragraph and independent historical identities."""
import unittest
from scripts import kesher_editorial_quality as q

def post(slug="child-homework-support", keyword="שיעורי בית", title="שיעורי בית: איך מתחילים?"):
    return dict(id=slug, slug=slug, title=title, primaryKeyword=keyword,
                excerpt="מענה קצר ומעשי למשפחה.", directAnswer="מומלץ להתחיל בצעד קטן.",
                content="<h3>כותרת</h3><p>שיעורי בית מתחילים בבחירה קטנה.</p>")

class EditorialQualityTests(unittest.TestCase):
    def test_valid_and_canonical(self):
        p=post()
        self.assertEqual(q.metadata_errors(p), [])
        p["canonicalUrl"]="https://other.example/blog/child-homework-support"
        self.assertIn("canonical_url_mismatch",q.metadata_errors(p))

    def test_keyword_in_heading_is_not_opening(self):
        p=post()
        p["content"]="<h3>שיעורי בית</h3><p>כאן מתחיל הסיפור על מצב אחר.</p><p>שיעורי בית</p>"
        self.assertIn("keyword_missing_opening",q.metadata_errors(p))

    def test_title_and_slug_and_extra_h1(self):
        p=post("guidance-75a5ccf5-190",title="איך להתמודד? מדריך מעשי לחיזוק הקשר")
        p["content"]+="<h1>עוד כותרת</h1>"
        self.assertTrue({"slug_shape_or_opaque","generic_or_missing_title","keyword_missing_h1","extra_h1_in_body"} <= set(q.metadata_errors(p)))

    def test_named_number_is_allowed_inside_slug(self):
        p=post("gta-6-parental-boundaries", "GTA 6 לילדים", "GTA 6 לילדים: איך מדברים?")
        p["content"]="<p>GTA 6 לילדים הוא נושא לשיחה.</p>"
        self.assertNotIn("slug_shape_or_opaque",q.metadata_errors(p))

    def test_repeat_body_with_different_title_keyword(self):
        a=post()
        a["content"]="<p>שיעורי בית " + " ".join("מילה"+str(i) for i in range(300))+"</p>"
        b=dict(a, id="different-topic-title", slug="different-topic-title",title="הכנת משימות",primaryKeyword="הכנת משימות")
        b["content"]=a["content"].replace("שיעורי בית","הכנת משימות")
        self.assertEqual(q.pair_reason(a,b)[0],"body_near_duplicate")
        self.assertTrue(any(x.startswith("body_near_duplicate:") for x in q.candidate_errors(b,[a])))

    def test_opening_duplicate_and_same_identity(self):
        a=post()
        a["content"]="<p>"+" ".join("מילה"+str(i) for i in range(20))+"</p>"
        b=dict(a,id="other-parenting-topic",slug="other-parenting-topic",title="כותרת אחרת",primaryKeyword="אחרת")
        self.assertEqual(q.pair_reason(a,b)[0],"opening_duplicate")
        self.assertIsNone(q.pair_reason(a,a))
        self.assertIn("slug_collision",q.candidate_errors(a,[a]))

    def test_historical_is_read_only(self):
        a=post("guidance-75a5ccf5-190")
        prior=dict(a)
        result=q.audit([a])
        self.assertEqual(result["articles"],1)
        self.assertEqual(result["flagged"][0]["slug"],a["slug"])
        self.assertEqual(a,prior)

if __name__=="__main__":
    unittest.main()
