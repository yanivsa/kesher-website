"""Unit tests for the Kesher Cloud Article & Hero Image Generator."""

import json
import tempfile
import unittest
from pathlib import Path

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

    def test_retired_hero_generator_never_writes_shared_photo(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "new.jpg"
            with self.assertRaisesRegex(RuntimeError, "PROTECTED_ARTICLE_IMAGE_WORKER_REQUIRED"):
                generator.generate_hero_image("candidate", "כותרת", "הדרכת הורים", output)
            self.assertFalse(output.exists())

    def test_new_candidate_is_text_only_and_source_identity_unchanged(self):
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with (
                patch.object(generator, "ROOT", root),
                patch.object(generator, "load_all_posts", return_value=[]),
                patch.object(generator, "generate_hero_image") as hero,
                patch.object(generator, "select_original_topic", return_value=reviewed_fixture()),
            ):
                article = generator.generate_article("2026-11-22", dry_run=False)
                original = dict(article["post"], image="/images/generated/blog/old.jpg",
                                imageAlt="צילום", imageProvider="CuratedEditorial",
                                imageSourceUrl="curated://shared", imageIsFallback=False)
                ingested = generator.generate_article("2026-11-22", article_json=original)
            hero.assert_not_called()
            self.assertEqual(article["hero_status"], "pending_protected_image")
            self.assertIsNone(article["hero_image"])
            self.assertEqual(article["post"], ingested["post"])
            self.assertEqual(article["source_sha256"], ingested["source_sha256"])
            self.assertIn("image", original)
            self.assertFalse(any(root.rglob("*")))
            self.assertFalse(any(k.startswith("image") for k in article["post"]))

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
        self.assertNotIn("image", post)
        self.assertNotIn("imageProvider", post)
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


class FreeRouterAutonomousWriterTests(unittest.TestCase):
    def test_missing_scoped_token_never_calls_provider_or_pubmed(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        with patch.dict(w.os.environ, {"GEMINI_API_KEY": "test-legacy", "OPENAI_API_KEY": "test-legacy"}, clear=True), \
             patch.object(w, "_call_llm_json") as llm, patch.object(w, "_fetch_pubmed_citations") as research:
            with self.assertRaisesRegex(w.RouterAuthBlocked,"KESHER_ROUTER_AUTH_BLOCKED"):
                w.generate_autonomous_article("2026-12-22", topic_brief="נושא")
        llm.assert_not_called()
        research.assert_not_called()

    def test_router_503_is_fail_closed_and_sanitized(self):
        import urllib.error
        from unittest.mock import patch, Mock
        from scripts import kesher_autonomous_writer as w
        opener = Mock()
        opener.open.side_effect = urllib.error.HTTPError(w.ROUTER_URL, 503, "secret upstream body", {}, None)
        with patch.dict(w.os.environ, {"KESHER_ROUTER_TOKEN": "test-scoped", "OPENAI_API_KEY": "test-legacy"}, clear=True), \
             patch.object(w.urllib.request, "build_opener", return_value=opener):
            with self.assertRaisesRegex(w.RouterUnavailable, "KESHER_ROUTER_HTTP_503"):
                w._call_llm_json("test")
        req = opener.open.call_args.args[0]
        self.assertEqual(req.full_url, w.ROUTER_URL)
        self.assertEqual(req.get_header("X-kesher-service-token"), "test-scoped")
        self.assertIsNone(req.get_header("Authorization"))
        self.assertEqual(json.loads(req.data)["model"], "auto")
        self.assertEqual(opener.open.call_count, 1)

    def test_pubmed_abstracts_and_retractions(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        search = json.dumps({"esearchresult":{"idlist":["123","456"]}}).encode()
        abstract = "Evidence from a genuine research abstract. " * 8
        xml = f'''<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article><ArticleTitle>First <i>verified</i> study</ArticleTitle><Abstract><AbstractText>{abstract}</AbstractText></Abstract></Article></MedlineCitation></PubmedArticle><PubmedArticle><MedlineCitation><PMID>456</PMID><Article><ArticleTitle>Retracted study</ArticleTitle><Abstract><AbstractText>{abstract}</AbstractText></Abstract><PublicationTypeList><PublicationType>Retracted Publication</PublicationType></PublicationTypeList></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>'''.encode()
        with patch.object(w,"_pubmed_bytes",side_effect=[search,xml]):
            evidence = w._fetch_pubmed_citations("parenting")
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["title"], "First verified study")
        self.assertEqual(evidence[0]["url"], "https://pubmed.ncbi.nlm.nih.gov/123/")
        self.assertIn("research abstract", evidence[0]["abstract"])

    def test_fabricated_source_and_wrong_category_are_rejected(self):
        from scripts import kesher_autonomous_writer as w
        plan = {"slug":"parenting-small-test-topic", "category":"הדרכת הורים", "keyword":"הדרכת הורים"}
        article = {"slug":plan["slug"],"category":plan["category"],"primaryKeyword":plan["keyword"], "serviceUrl":"/services/parenting","serviceLabel":"הדרכת הורים"}
        from scripts.kesher_daily_trend import ARTICLE_FIELDS
        for k in ARTICLE_FIELDS - {"tags","evidence"}:
            article.setdefault(k,"תוכן")
        article.update(title="הדרכת הורים בבית", content="<p>הדרכת הורים בבית</p>", tags=["א","ב","ג"],evidence=[{"url":"https://pubmed.ncbi.nlm.nih.gov/999/"}])
        with self.assertRaisesRegex(ValueError,"UNVERIFIED_SOURCE"):
            w._validate_generated(article,plan,[{"url":"https://pubmed.ncbi.nlm.nih.gov/123/","title":"study"}],[],[])
        article["category"]="ייעוץ זוגי"
        with self.assertRaisesRegex(ValueError,"TOPIC_MISMATCH"):
            w._validate_generated(article,plan,[],[],[])

    def test_backlog_entries_shape_used_and_excluded_ids(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        rows = [{"id":"KB-281","title":"נושא ישן","status":"candidate_requires_research","core_category":"הדרכת הורים"},
                {"id":"KB-999","title":"נושא חדש","status":"candidate_requires_research","core_category":"הדרכת הורים"},
                {"id":"KB-998","title":"נושא אחר","status":"candidate_requires_research","core_category":"הדרכת הורים"}]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"backlog.json"; path.write_text(json.dumps({"entries":rows}))
            with patch.object(w,"BACKLOG_FILE",path):
                self.assertEqual(w._backlog_topic([])["id"],"KB-999")
                self.assertEqual(w._backlog_topic([{"editorialBacklogId":"KB-999"}])["id"],"KB-998")

    def test_old_snapshot_is_not_redated(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"old.json"
            old={"slug":"old-existing-article","date":"2026-12-01","updatedAt":"2026-12-01"}
            path.write_text(json.dumps({"candidate_post":old}))
            with patch.object(w,"BACKUP_DIR",Path(tmp)):
                self.assertIsNone(w.next_backed_up_snapshot(set(),"2026-12-22"))
                self.assertEqual(w.next_backed_up_snapshot(set(),"2026-12-01"),old)

    def test_topic_plan_duplicate_stops_before_research(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        with patch.dict(w.os.environ,{"KESHER_ROUTER_TOKEN":"test-scoped"},clear=True), \
             patch.object(w,"_call_llm_json",return_value={"duplicate":True}) as llm, \
             patch.object(w,"_fetch_pubmed_citations") as research:
            self.assertIsNone(w.generate_autonomous_article("2026-12-22",topic_brief="נושא קיים"))
        self.assertEqual(llm.call_count,1)
        research.assert_not_called()

    def test_daily_and_custom_research_to_candidate_with_retry(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        slot, posts, packet, _ = DailyTrendInputTests().fixture()
        article = packet["article"]
        urls = ["https://pubmed.ncbi.nlm.nih.gov/123/", "https://pubmed.ncbi.nlm.nih.gov/456/"]
        for old, new in zip(["https://example.org/news", "https://example.net/report"], urls):
            article["content"] = article["content"].replace(old, new)
        article.update(tags=["הורות", "הקשבה", "משפחה"], evidence=[{"url": u} for u in urls])
        plan = dict(slug=article["slug"], keyword=article["primaryKeyword"], category=article["category"], query="parenting communication", links=[p["slug"] for p in posts], duplicate=False)
        citations = [{"url":u, "title":"Verified fixture", "abstract":"Mock evidence for test only"} for u in urls]
        backlog = dict(id="KB-999", title=article["title"], keyword_seed=article["primaryKeyword"], core_category=article["category"])
        for kwargs in ({"topic_brief":article["title"], "idea_id":article["slug"], "primary_keyword":article["primaryKeyword"]}, {}):
            with self.subTest(kwargs=kwargs), patch.dict(w.os.environ,{"KESHER_ROUTER_TOKEN":"test-scoped"},clear=True), patch.object(w,"_backlog_topic",return_value=backlog), patch.object(w.time,"sleep"), patch.object(w,"_fetch_pubmed_citations",return_value=citations), patch.object(w,"_call_llm_json",side_effect=[plan,article,{"pass":False,"issues":["test hold"]},article,{"pass":True,"issues":[]}]) as llm:
                result=w.generate_autonomous_article(slot,existing_posts=posts,**kwargs)
                self.assertIsNotNone(result)
                self.assertEqual(result["slug"],plan["slug"])
                self.assertEqual(result["date"],slot)
                self.assertEqual(result["evidence"],[{"title":"Verified fixture","url":u} for u in urls])
                self.assertEqual(llm.call_count,5)
                self.assertIn("previous draft failed", llm.call_args_list[3].args[0])
                if not kwargs: self.assertEqual(result["editorialBacklogId"],"KB-999")

    def test_explicit_quota_and_auth_are_not_transient_failures(self):
        import io
        import urllib.error
        from scripts import kesher_autonomous_writer as w
        for code in (401, 403):
            exc=urllib.error.HTTPError(w.ROUTER_URL,code,"",{},None)
            self.assertIsInstance(w._router_error(exc),w.RouterAuthBlocked)
        exc=urllib.error.HTTPError(w.ROUTER_URL,429,"",{"Retry-After":"600"},None)
        self.assertIsInstance(w._router_error(exc),w.RouterQuotaWait)
        body={"error":{"code":"no_free_model"},"router":{"attempts":[{"type":"quota"}]}}
        exc=urllib.error.HTTPError(w.ROUTER_URL,503,"",{},io.BytesIO(json.dumps(body).encode()))
        self.assertIsInstance(w._router_error(exc),w.RouterQuotaWait)
        body["router"]["attempts"].append({"type":"upstream"})
        exc=urllib.error.HTTPError(w.ROUTER_URL,503,"",{},io.BytesIO(json.dumps(body).encode()))
        self.assertNotIsInstance(w._router_error(exc),w.RouterQuotaWait)

    def test_planning_retries_five_times_without_starting_research(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        with patch.dict(w.os.environ,{"KESHER_ROUTER_TOKEN":"test"},clear=True), patch.object(w.time,"sleep") as pause, patch.object(w,"_call_llm_json",side_effect=w.RouterUnavailable("KESHER_ROUTER_HTTP_503")) as llm, patch.object(w,"_fetch_pubmed_citations") as research:
            self.assertIsNone(w.generate_autonomous_article("2026-12-22",topic_brief="נושא לבדיקה"))
        self.assertEqual(llm.call_count,5)
        self.assertEqual([x.args[0] for x in pause.call_args_list],[5,15,30,60])
        research.assert_not_called()

    def test_transient_review_failure_reuses_verified_draft(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        slot, posts, packet, _ = DailyTrendInputTests().fixture()
        article = packet["article"]
        urls = ["https://pubmed.ncbi.nlm.nih.gov/123/", "https://pubmed.ncbi.nlm.nih.gov/456/"]
        for old,new in zip(["https://example.org/news","https://example.net/report"],urls):
            article["content"]=article["content"].replace(old,new)
        article.update(tags=["הורות","הקשבה","משפחה"],evidence=[{"url":u} for u in urls])
        plan=dict(slug=article["slug"],keyword=article["primaryKeyword"],category=article["category"],query="parenting communication",links=[p["slug"] for p in posts],duplicate=False)
        citations=[{"url":u,"title":"Verified fixture","abstract":"Mock evidence for test only"} for u in urls]
        with patch.dict(w.os.environ,{"KESHER_ROUTER_TOKEN":"test"},clear=True),patch.object(w.time,"sleep"),patch.object(w,"_fetch_pubmed_citations",return_value=citations),patch.object(w,"_call_llm_json",side_effect=[plan,article,w.RouterUnavailable("KESHER_ROUTER_HTTP_503"),{"pass":True,"issues":[]}]) as llm:
            result=w.generate_autonomous_article(slot,topic_brief=article["title"],idea_id=article["slug"],primary_keyword=article["primaryKeyword"],existing_posts=posts)
        self.assertIsNotNone(result)
        self.assertEqual(llm.call_count,4)
        self.assertEqual(llm.call_args_list[2],llm.call_args_list[3])

    def test_segmented_writer_keeps_verified_sections_after_transient_failure(self):
        from unittest.mock import patch
        from scripts import kesher_autonomous_writer as w
        plan={"slug":"children-reading-emotion-skills","keyword":"קריאה משותפת","category":"הדרכת הורים"}
        links=["/blog/one","/blog/two","/blog/three"]
        citations=[{"url":f"https://pubmed.ncbi.nlm.nih.gov/{i}/","title":"Fixture","abstract":"Test fixture"} for i in (123,456)]
        service="/services/parenting"
        meta={"title":"קריאה משותפת עם ילדים","subcategory":"משפחה","tags":["א","ב","ג"],"excerpt":"תקציר","directAnswer":"תשובה","imageAlt":"תמונה"}
        def section(index):
            hrefs=[links[0]] if index==0 else ([links[1]]+[c["url"] for c in citations] if index==1 else [links[2]] if index==2 else [service])
            return {"content":"<p>קריאה משותפת "+("הקשבה "*240)+"</p><h3>כותרת ראשונה</h3><h3>כותרת שנייה</h3><p>"+" ".join(f'<a href="{url}">מידע נוסף</a>' for url in hrefs)+" "+("משפחה "*5)+"</p>"}
        args=(plan,"קריאה",citations,links,service,"הדרכת הורים")
        completed={}
        with patch.object(w,"_call_llm_json",side_effect=[meta,section(0),w.RouterUnavailable("KESHER_ROUTER_HTTP_503")]) as call:
            with self.assertRaises(w.RouterUnavailable):w._segmented_draft(*args,completed,"")
        self.assertEqual(set(completed),{"metadata","0"})
        first=completed["0"]
        with patch.object(w,"_call_llm_json",side_effect=[section(1),section(2),section(3)]) as call:
            result=w._segmented_draft(*args,completed,"")
            self.assertEqual(call.call_count,3)
        self.assertTrue(result["content"].startswith(first))
        self.assertEqual(result["slug"],plan["slug"])
        self.assertEqual(result["evidence"],[{"url":c["url"]} for c in citations])



if __name__ == "__main__":
    unittest.main()
