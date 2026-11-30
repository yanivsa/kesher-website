"""Unit tests for the Kesher Cloud Article & Hero Image Generator."""

import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image

import scripts.kesher_cloud_article_generator as generator
from tests.test_kesher_editorial_quality import EditorialQualityTests


def reviewed_fixture():
    # Isolated test fixture, not a production article. Keep the original
    # full-length curated HTML to exercise the actual validation path.
    import copy
    topic = copy.deepcopy(generator.TOPIC_RESERVOIR[0])
    keyword = topic["primaryKeyword"]
    topic["title"] = keyword + ": איך משפרים את שגרת הערב?"
    heading, body = topic["content_sections"][0]
    body = body.replace("<p>", "<p>" + keyword + " היא שאלה שמעסיקה הורים רבים. ", 1)
    topic["content_sections"][0] = (heading, body)
    return topic


class CloudArticleGeneratorTests(unittest.TestCase):
    def test_topic_selection_anti_cannibalization(self):
        posts = [dict(generator.TOPIC_RESERVOIR[0])]
        slugs, titles, keywords = generator.existing_slugs_and_titles(posts)
        topic = generator.select_original_topic(posts)
        self.assertNotIn(topic["slug"].lower(), slugs)
        self.assertNotIn(topic["title"].lower(), titles)
        self.assertNotIn(topic["primaryKeyword"].lower(), keywords)
        self.assertTrue(len(topic["title"]) > 10)
        self.assertTrue(topic["slug"])

    def test_exhausted_reservoir_never_creates_numbered_daily_template(self):
        from unittest.mock import patch

        posts = [dict(topic) for topic in generator.TOPIC_RESERVOIR]
        posts.append({
            "slug": "guidance-75a5ccf5-190",
            "title": "איך להתמודד עם שיתוף פעולה ותקשורת? מדריך מעשי לחיזוק הקשר (חלק 5)",
            "primaryKeyword": "שיתוף פעולה ותקשורת",
        })
        with patch.object(generator, "synthesize_article_from_brief") as synth:
            with self.assertRaisesRegex(ValueError, "DAILY_EDITORIAL_INPUT_REQUIRED"):
                generator.select_original_topic(posts)
            synth.assert_not_called()

    def test_current_catalog_daily_selection_never_falls_back_to_generic(self):
        from unittest.mock import patch

        posts = generator.load_all_posts()
        slugs, titles, keywords = generator.existing_slugs_and_titles(posts)
        fresh = [topic for topic in generator.TOPIC_RESERVOIR
                 if topic["slug"].lower() not in slugs
                 and topic["title"].lower() not in titles
                 and topic["primaryKeyword"].lower() not in keywords]
        with patch.object(generator, "synthesize_article_from_brief") as synth:
            if fresh:
                self.assertIn(generator.select_original_topic(posts)["slug"], {t["slug"] for t in fresh})
            else:
                with self.assertRaisesRegex(ValueError, "DAILY_EDITORIAL_INPUT_REQUIRED"):
                    generator.select_original_topic(posts)
            synth.assert_not_called()

    def test_daily_selection_prefers_underrepresented_domain(self):
        from unittest.mock import patch

        def topic(slug, category):
            return {"slug": slug, "title": slug, "primaryKeyword": slug, "category": category}
        parenting = topic("fresh-parenting-topic", "הדרכת הורים")
        couples = topic("fresh-couples-topic", "ייעוץ זוגי")
        recent = [dict(topic(f"prior-parenting-{i}", "הדרכת הורים"), date=f"2026-11-{20+i}")
                  for i in range(5)]
        with patch.object(generator, "TOPIC_RESERVOIR", [parenting, couples]):
            self.assertEqual(generator.select_original_topic(recent), couples)

    def test_near_duplicate_prose_rejected_even_with_new_slug(self):
        words = ["משפחה", "ילדים", "הקשבה", "הורים", "שיחה", "קשר", "אמון"]
        content = "<p>" + " ".join(words * 60) + "</p>"
        old = {"slug": "prior-article", "content": content}
        with self.assertRaisesRegex(ValueError, "ARTICLE_NEAR_DUPLICATE_CONTENT"):
            generator.reject_near_duplicate_content(
                {"slug": "new-numbered-article", "content": content.replace("משפחה", "זוגיות", 1)}, [old])
        generator.reject_near_duplicate_content(
            {"slug": "different-article", "content": "<p>" + "התפתחות רגשית ויסות תרגול " * 100 + "</p>"}, [old])

    def test_hero_image_generation_dimensions_and_size(self):
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            size_bytes = generator.generate_hero_image(
                "test-cloud-hero-spec",
                "איך להתמודד עם מריחות זמן בהשכבה",
                "הדרכת הורים",
                tmp_path,
            )
            self.assertTrue(tmp_path.is_file())
            self.assertGreaterEqual(size_bytes, 15000)

            with Image.open(tmp_path) as img:
                self.assertEqual(img.width, 1200)
                self.assertEqual(img.height, 675)
                ratio = round(img.width / img.height, 2)
                self.assertEqual(ratio, 1.78)
        finally:
            if tmp_path.is_file():
                tmp_path.unlink()

    def test_production_hero_is_written_to_git_staging_public_path(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generated = []

            def save_hero(slug, title, category, output_path):
                generated.append(output_path)
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_bytes(b"verified hero path test fixture")
                return output_path.stat().st_size

            with (
                patch.object(generator, "ROOT", root),
                patch.object(generator, "load_all_posts", return_value=[]),
                patch.object(generator, "generate_hero_image", side_effect=save_hero),
                patch.object(generator, "select_original_topic", return_value=reviewed_fixture()),
            ):
                article = generator.generate_article("2026-11-22", dry_run=False)

            expected = root / "public" / article["hero_image"].lstrip("/")
            self.assertEqual(generated, [expected])
            self.assertTrue(expected.is_file())
            self.assertFalse((root / article["hero_image"].lstrip("/")).is_file())

    def test_dry_run_does_not_mutate_files(self):
        recent_text_before = generator.RECENT_POSTS_FILE.read_text(encoding="utf-8")
        from unittest.mock import patch
        with patch.object(generator, "load_all_posts", return_value=[]), patch.object(generator, "select_original_topic", return_value=reviewed_fixture()):
            result = generator.generate_article("2026-11-21", dry_run=True)
        self.assertEqual(result["status"], "dry_run_success")
        self.assertTrue(result["slug"])
        self.assertTrue(result["source_sha256"])
        recent_text_after = generator.RECENT_POSTS_FILE.read_text(encoding="utf-8")
        self.assertEqual(recent_text_before, recent_text_after)

    def test_custom_brief_cannot_synthesize_generic_production_article(self):
        from unittest.mock import patch
        with patch.object(generator, "load_all_posts", return_value=[]), patch.object(generator, "generate_hero_image") as hero:
            with self.assertRaisesRegex(ValueError, "EDITORIAL_ARTICLE_JSON_REQUIRED"):
                generator.generate_article("2026-11-29", topic_brief="נושא מותאם", dry_run=True)
            hero.assert_not_called()

    def test_article_structure_and_no_latin_characters_in_prose(self):
        topic = generator.select_original_topic([])
        html = generator.build_article_html(topic["content_sections"])

        # Strip html tags to inspect visible text
        import re
        visible_text = re.sub(r"<[^>]+>", " ", html)
        latin_matches = re.findall(r"[A-Za-z]+", visible_text)
        self.assertEqual(
            latin_matches,
            [],
            f"Found forbidden Latin characters in visible prose: {latin_matches}"
        )

        # Check required structure
        self.assertIn("<h3>", html)
        self.assertIn("<p>", html)
        self.assertIn("<ul>", html)
        self.assertIn("שירה סהרוני", html)

    def test_custom_topic_brief_synthesis(self):
        posts = generator.load_all_posts()
        topic = generator.select_original_topic(
            posts,
            requested_brief="איך לעזור לילד שמתקשה להיפרד בבוקר בכניסה לגן?",
            requested_keyword="פרידה בבוקר בגן",
            requested_id="morning-separation-daycare-tears",
        )
        self.assertEqual(topic["slug"], "morning-separation-daycare-tears")
        self.assertIn("פרידה בבוקר בגן", topic["title"])
        self.assertEqual(topic["primaryKeyword"], "פרידה בבוקר בגן")
        self.assertEqual(len(topic["content_sections"]), 5)
        self.assertTrue(len(topic["evidence"]) >= 1)
        for ev in topic["evidence"]:
            self.assertTrue(ev["url"].startswith("https://pubmed.ncbi.nlm.nih.gov/"))

    def test_publishable_word_and_section_count(self):
        topic = generator.select_original_topic([])
        html = generator.build_article_html(topic["content_sections"])
        import re
        words = len(re.sub(r"<[^>]+>", " ", html).split())
        h3_count = len(re.findall(r"<h3", html))
        self.assertGreaterEqual(words, 450)
        self.assertGreaterEqual(h3_count, 4)

    def test_source_hash_matches_notebooklm(self):
        """Regression: no JSON-record hash can be substituted for media identity."""
        from scripts.kesher_daily_pipeline import source_metadata

        topic = generator.select_original_topic([])
        post = {
            "id": topic["slug"],
            "slug": topic["slug"],
            "title": topic["title"],
            "date": "2026-11-22",
            "category": topic["category"],
            "subcategory": topic.get("subcategory", ""),
            "excerpt": topic["excerpt"],
            "content": generator.build_article_html(topic["content_sections"]),
        }
        expected = source_metadata(post)["content_sha256"]
        self.assertEqual(generator.compute_article_sha256(post), expected)

        # Previously the publisher hashed a JSON subset rather than the
        # exact published NotebookLM source body. This must not regress.
        import hashlib
        legacy_subset = {
            "id": post["id"],
            "title": post["title"],
            "excerpt": post["excerpt"],
            "content": post["content"],
            "directAnswer": "",
            "primaryKeyword": "",
        }
        legacy = hashlib.sha256(
            json.dumps(legacy_subset, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        self.assertNotEqual(expected, legacy)

    def test_duplicate_slug_injection_rejected(self):
        posts = generator.load_all_posts()
        if not posts:
            return
        existing = posts[0]
        existing_slug = existing.get("slug") or existing.get("id")
        with self.assertRaises(ValueError):
            generator.generate_article(
                "2026-11-21",
                article_json={"id": existing_slug, "slug": existing_slug, "title": "Test"},
                dry_run=True,
            )



class DailyTrendInputTests(unittest.TestCase):
    def fixture(self):
        from datetime import datetime, timezone
        from scripts.kesher_daily_trend import SCHEMA
        slot = "2026-11-27"
        posts = [{"slug": s, "category": "הדרכת הורים", "serviceUrl": "/services/parenting"}
                 for s in ("first-link", "second-link", "third-link")]
        urls = ["https://example.org/news", "https://example.net/report"]
        content = "<p>הורות קשובה " + " ".join(["דוגמה"] * 1000) + "</p>"
        content += "<h3>כותרת</h3>" * 5
        content += "".join(f'<a href="/blog/{p["slug"]}">קריאה</a>' for p in posts)
        content += '<a href="/services/parenting">הדרכה</a>'
        content += "".join(f'<a href="{u}">מקור</a>' for u in urls)
        article = dict(slug="daily-parenting-trend", title="הורות קשובה בבית", category="הדרכת הורים",
                       subcategory="קשר", tags=["הורות"], serviceUrl="/services/parenting",
                       serviceLabel="הדרכת הורים", excerpt="תקציר", directAnswer="תשובה",
                       evidence=[{"url":"https://pubmed.ncbi.nlm.nih.gov/12345/"}],
                       content=content, primaryKeyword="הורות קשובה", imageAlt="צילום משפחתי")
        packet = dict(schema=SCHEMA, slot=slot, article=article,
                      research=dict(relevance="קשר להורות", trend_signal=dict(url=urls[0], description="סיקור"),
                                    news=[dict(url=u, title="דיווח", published_date="2026-11-26") for u in urls]))
        issue = dict(number=1, title=f"[TrendBrief] {slot}", state="open", author_association="OWNER",
                     user=dict(login="yanivsa"), created_at="2026-11-26T21:00:00Z")
        return slot, posts, packet, issue

    def test_valid_owner_packet_and_safe_image_identity(self):
        from unittest.mock import patch
        from scripts.kesher_daily_trend import select_from_issues
        slot, posts, packet, issue = self.fixture()
        issue["body"] = json.dumps(packet, ensure_ascii=False)
        with patch.object(generator, "validate_article_candidate"):
            number, post = select_from_issues([issue], slot, posts)
        self.assertEqual(number, 1)
        self.assertEqual(post["image"], "/images/generated/blog/daily-parenting-trend.jpg")
        self.assertEqual(post["date"], slot)
        self.assertEqual(post["content"], packet["article"]["content"])

    def test_missing_packet_is_regular_fallback(self):
        from scripts.kesher_daily_trend import select_from_issues
        slot, posts, _, _ = self.fixture()
        self.assertIsNone(select_from_issues([], slot, posts))

    def test_duplicate_packet_rejected(self):
        from scripts.kesher_daily_trend import select_from_issues
        slot, posts, packet, issue = self.fixture()
        issue["body"] = json.dumps(packet)
        with self.assertRaisesRegex(ValueError, "AMBIGUOUS"):
            select_from_issues([issue, dict(issue, number=2)], slot, posts)

    def test_paginated_intake_finds_second_page_and_rejects_ambiguity(self):
        from unittest.mock import Mock, patch
        from scripts import kesher_daily_trend as trend
        slot, posts, packet, issue = self.fixture()
        issue["body"] = json.dumps(packet)
        noise = [dict(number=n, title="unrelated", state="open") for n in range(2,102)]
        def page(rows, link=""):
            response = Mock(); response.__enter__ = Mock(return_value=response)
            response.__exit__ = Mock(return_value=False)
            from email.message import Message
            response.status = 200; response.headers = Message()
            if link:
                response.headers["Link"] = link
            response.read.return_value = json.dumps(rows).encode()
            return response
        client = Mock(base_url="https://api.github.com/repos/yanivsa/kesher-website")
        client._headers.return_value = {}
        with patch.object(trend,"_open_issue_page",side_effect=[page(noise),page([issue]),page(noise),page([issue])]) as read, patch.object(generator,"validate_article_candidate"):
            number, post = trend.load_daily_trend(client,slot,posts)
        self.assertEqual(number,1); self.assertEqual(post["slug"],packet["article"]["slug"])
        self.assertEqual([c.args[0].full_url.split("&page=")[-1] for c in read.call_args_list],["1","2","1","2"])
        duplicate = dict(issue,number=102)
        with patch.object(trend,"_open_issue_page",side_effect=[page(noise),page([issue,duplicate]),page(noise),page([issue,duplicate])]):
            with self.assertRaisesRegex(ValueError,"AMBIGUOUS"):
                trend.load_daily_trend(client,slot,posts)
        with patch.object(trend,"_open_issue_page",side_effect=[page(noise),page([issue]),page(noise),page([duplicate])]):
            with self.assertRaisesRegex(ValueError,"INVENTORY_CHANGED"):
                trend.load_daily_trend(client,slot,posts)
        with patch.object(trend,"_open_issue_page",side_effect=[page(noise),page([noise[0]])]):
            with self.assertRaisesRegex(ValueError,"INVENTORY_CHANGED"):
                trend.load_daily_trend(client,slot,posts)
        with patch.object(trend,"_open_issue_page",side_effect=[page([issue],'<https://example.invalid>; rel="next"')]):
            with self.assertRaisesRegex(ValueError,"INVENTORY_INCOMPLETE"):
                trend.load_daily_trend(client,slot,posts)
        with patch.object(trend,"MAX_ISSUE_PAGES",1), patch.object(trend,"_open_issue_page",return_value=page(noise)):
            with self.assertRaisesRegex(ValueError,"INVENTORY_LIMIT"):
                trend.load_daily_trend(client,slot,posts)
        with patch.object(trend,"_open_issue_page",side_effect=[page([issue]),page([dict(issue,body="changed")])]):
            with self.assertRaisesRegex(ValueError,"PACKET_CHANGED"):
                trend.load_daily_trend(client,slot,posts)

    def test_issue_intake_rejects_redirects_ambiguous_json_and_link_headers(self):
        from email.message import Message
        from unittest.mock import Mock, patch
        from scripts import kesher_daily_trend as trend
        slot, posts, packet, issue = self.fixture()
        issue["body"] = json.dumps(packet)
        client = Mock(base_url=trend.ISSUE_REPOSITORY_URL)
        client._headers.return_value = {"Authorization":"test-only"}
        def response(raw, links=(), status=200):
            reply = Mock()
            reply.__enter__ = Mock(return_value=reply)
            reply.__exit__ = Mock(return_value=False)
            reply.status = status
            reply.headers = Message()
            for link in links:
                reply.headers["Link"] = link
            reply.read.return_value = raw
            return reply
        good = json.dumps([issue]).encode()
        for link in ('<https://example.invalid>; rel=next',
                     '<https://example.invalid>; rel="next last"'):
            with patch.object(trend, "_open_issue_page", return_value=response(good, (link,))):
                with self.assertRaisesRegex(ValueError, "INVENTORY_INCOMPLETE"):
                    trend.load_daily_trend(client, slot, posts)
        for link in ('<https://example.invalid>; foo="next"',
                     '<https://example.invalid>; rel="next",',
                     '<https://example.invalid>; rel="last", broken'):
            with patch.object(trend, "_open_issue_page", return_value=response(good, (link,))):
                with self.assertRaisesRegex(ValueError, "LINK_INVALID"):
                    trend.load_daily_trend(client, slot, posts)
        with patch.object(trend, "_open_issue_page", return_value=response(good, (
                '<https://example.invalid>; rel="last"', '<https://example.invalid>; rel=next'))):
            with self.assertRaisesRegex(ValueError, "INVENTORY_INCOMPLETE"):
                trend.load_daily_trend(client, slot, posts)
        with patch.object(trend, "_open_issue_page", return_value=response(b'[{"number":1,"number":2}]')):
            with self.assertRaisesRegex(ValueError, "DUPLICATE_JSON_KEY"):
                trend.load_daily_trend(client, slot, posts)
        with self.assertRaisesRegex(ValueError, "DUPLICATE_JSON_KEY"):
            trend.parse_issue(dict(issue, body='{"schema":"wrong",' + issue["body"][1:]), slot, posts)
        with self.assertRaisesRegex(ValueError, "INVALID_JSON_CONSTANT"):
            trend._strict_json('{"x": NaN}')
        with patch.object(trend, "_open_issue_page", return_value=response(good, status=206)):
            with self.assertRaisesRegex(ValueError, "HTTP_STATUS"):
                trend.load_daily_trend(client, slot, posts)
        with patch.object(trend, "_open_issue_page") as opened:
            with self.assertRaisesRegex(ValueError, "REPOSITORY"):
                trend.load_daily_trend(Mock(base_url="https://example.invalid"), slot, posts)
            opened.assert_not_called()
        handler = trend._RejectIssueRedirect()
        for code in (301, 302, 303, 307, 308):
            with self.assertRaisesRegex(ValueError, "REDIRECT"):
                handler.redirect_request(None, None, code, "", {}, "https://example.invalid")

    def test_unsafe_html_and_stale_news_are_rejected(self):
        from scripts.kesher_daily_trend import parse_issue
        slot, posts, packet, issue = self.fixture()
        packet["article"]["content"] += "<script>bad()</script>"
        issue["body"] = json.dumps(packet)
        with self.assertRaisesRegex(ValueError, "HTML_TAG"):
            parse_issue(issue, slot, posts)
        packet["research"]["news"][0]["published_date"] = "2026-10-01"
        issue["body"] = json.dumps(packet)
        with self.assertRaisesRegex(ValueError, "NEWS_STALE"):
            parse_issue(issue, slot, posts)

    def test_other_owner_or_reused_keyword_rejected(self):
        from scripts.kesher_daily_trend import parse_issue
        slot, posts, packet, issue = self.fixture()
        issue["body"] = json.dumps(packet)
        with self.assertRaisesRegex(ValueError, "ISSUE_OWNER"):
            parse_issue(dict(issue, user={"login":"other"}), slot, posts)
        posts[0]["primaryKeyword"] = packet["article"]["primaryKeyword"]
        with self.assertRaisesRegex(ValueError, "DUPLICATE"):
            parse_issue(issue, slot, posts)


if __name__ == "__main__":
    unittest.main()
