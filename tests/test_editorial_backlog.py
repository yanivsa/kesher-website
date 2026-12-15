"""Editorial backlog is a researched fallback, never fabricated trend data."""
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import kesher_daily_trend as t

class EditorialBacklogTests(unittest.TestCase):
    def test_catalog_preserves_original_and_mediation_candidates(self):
        rows = json.loads((Path(__file__).resolve().parents[1] / "docs/kesher-editorial-backlog.json").read_text())["entries"]
        self.assertEqual(len(rows), 281)
        self.assertEqual(len({r["id"] for r in rows}), 281)
        self.assertEqual(len({r["title"] for r in rows}), 281)
        self.assertTrue(all(r["core_category"] in t.CATEGORIES and r["core_focus"] and r["partner_types"] for r in rows))

    def test_retired_divorce_topics_are_not_active_candidates(self):
        rows = json.loads((Path(__file__).resolve().parents[1] / "docs/kesher-editorial-backlog.json").read_text())["entries"]
        self.assertFalse({"KB-281", "KB-282"} & {r["id"] for r in rows})
        self.assertIn("KB-283", {r["id"] for r in rows})

    def fixture(self):
        posts = [{"slug": "existing-article-" + str(i), "serviceUrl": "/services/parenting", "category": "הדרכת הורים"} for i in range(3)]
        urls = ["https://pubmed.ncbi.nlm.nih.gov/12345678/", "https://academic.example/research"]
        links = "".join('<a href="' + x + '">מקור מחקר</a>' for x in urls + ["/blog/" + p["slug"] for p in posts] + ["/services/parenting"])
        content = "<p>חינוך כלכלי " + ("משפחה " * 1010) + "</p>" + "<h3>כותרת משנה</h3>" * 5 + "<p>" + links + "</p>"
        article = {k: "תוכן" for k in t.ARTICLE_FIELDS}
        article.update(slug="financial-learning-family", title="חינוך כלכלי לילדים", category="הדרכת הורים", primaryKeyword="חינוך כלכלי", tags=["חינוך"], serviceUrl="/services/parenting", evidence=[{"url":u} for u in urls], content=content)
        packet = {"schema":t.SCHEMA,"slot":"2026-11-29","research":{"relevance":"מתאים למשפחות","selection_mode":"editorial_backlog","backlog_id":"KB-097","core_connection":"הורים מלמדים את הילדים קבלת החלטות על חיסכון תוך שיחה רגועה","trend_check":{"outcome":"no_relevant_verified_trend","sources":["https://www.reddit.com/r/Parenting/top/?t=week","https://trends.google.com/trends/"]},"news":[]},"article":article}
        issue = {"title":"[TrendBrief] 2026-11-29","state":"open","author_association":"OWNER","user":{"login":"yanivsa"},"created_at":"2026-11-28T22:30:00Z"}
        return issue, packet, posts

    def parse(self, issue, packet, posts):
        issue["body"] = json.dumps(packet, ensure_ascii=False)
        with patch("scripts.kesher_cloud_article_generator.validate_article_candidate"):
            return t.parse_issue(issue, packet["slot"], posts)

    def test_backlog_packet_preserves_identity_without_fake_news(self):
        i,p,posts=self.fixture()
        self.assertEqual(self.parse(i,p,posts)["editorialBacklogId"],"KB-097")
        with self.assertRaisesRegex(ValueError,"EDITORIAL_BACKLOG_USED"):
            self.parse(i,p,posts+[{"editorialBacklogId":"KB-097"}])

    def test_requires_valid_check_and_id_and_no_trend_claim(self):
        i,p,posts=self.fixture()
        p["research"]["backlog_id"]="KB-999"
        with self.assertRaisesRegex(ValueError,"EDITORIAL_BACKLOG_ID"):
            self.parse(i,p,posts)
        p["research"]["backlog_id"]="KB-097"
        p["research"]["trend_check"]["sources"]=[]
        with self.assertRaisesRegex(ValueError,"EDITORIAL_TREND_CHECK"):
            self.parse(i,p,posts)
        p["research"]["trend_check"]["sources"]=["https://www.reddit.com/r/Parenting/","https://trends.google.com/trends/"]
        p["research"]["trend_signal"]={"url":"https://example.org","description":"fake"}
        with self.assertRaisesRegex(ValueError,"EDITORIAL_BACKLOG_MUST_NOT_CLAIM_TREND"):
            self.parse(i,p,posts)

    def test_backlog_requires_family_connection_and_matching_core_category(self):
        i,p,posts=self.fixture()
        p["research"]["core_connection"]=""
        with self.assertRaisesRegex(ValueError,"EDITORIAL_CORE_CONNECTION"):
            self.parse(i,p,posts)
        p["research"]["core_connection"]="הורים מלמדים את הילדים קבלת החלטות על חיסכון תוך שיחה רגועה"
        p["article"]["category"]="ייעוץ זוגי"
        with self.assertRaisesRegex(ValueError,"EDITORIAL_CORE_CATEGORY"):
            self.parse(i,p,posts)

    def test_first_mediation_article_uses_reviewed_service_without_existing_category(self):
        i,p,posts=self.fixture()
        p["research"]["backlog_id"]="KB-283"
        p["article"].update(category="גישור", serviceUrl="/services/mediation")
        p["article"]["content"]=p["article"]["content"].replace("/services/parenting","/services/mediation")
        self.assertEqual(self.parse(i,p,posts)["serviceUrl"],"/services/mediation")
        for wrong in ("/services/parenting","/services/not-a-real-service"):
            p["article"]["serviceUrl"]=wrong
            with self.assertRaisesRegex(ValueError,"TREND_SERVICE"):
                self.parse(i,p,posts)

    def test_mediation_seed_topics_not_articles_or_trend_claims(self):
        rows=json.loads((Path(__file__).resolve().parents[1]/"docs/kesher-editorial-backlog.json").read_text())["entries"]
        med=[r for r in rows if r["core_category"]=="גישור"]
        self.assertEqual(len(med),1)
        for r in med:
            self.assertEqual(r["status"],"candidate_requires_research")
            self.assertEqual(len(set(r["research_seed_urls"])),2)
            self.assertTrue(all(t.PUBMED_RE.fullmatch(u) for u in r["research_seed_urls"]))
            self.assertNotIn("content",r)

    def test_trend_still_requires_news(self):
        i,p,posts=self.fixture()
        p["research"]["selection_mode"]="trend"
        p["research"]["trend_signal"]={"url":"https://trends.google.com/trends/","description":"signal"}
        with self.assertRaisesRegex(ValueError,"TREND_NEWS_COUNT"):
            self.parse(i,p,posts)

if __name__ == "__main__":
    unittest.main()
