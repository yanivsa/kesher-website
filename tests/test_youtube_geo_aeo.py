"""Unit tests for YouTube GEO/AEO validation, generation, pipeline integration, and backfill."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from scripts.kesher_runtime.verification import (
    YOUTUBE_CHANNEL_ID,
    VerificationError,
    match_youtube_metadata,
    publication_metadata,
)
from scripts.update_youtube_video import (
    YouTubeUpdateError,
    build_updated_snippet,
    run_manifest,
    update_video,
)
from scripts.youtube_description_validator import (
    SITE_URL,
    assert_valid_youtube_geo_aeo_description,
    inspect_description_metrics,
    sanitize_geo_aeo_text,
    validate_youtube_geo_aeo_description,
)
from scripts.youtube_geo_description import (
    build_canonical_links_block,
    build_description_prompt,
    build_title_prompt,
    compose_youtube_geo_description,
    format_timestamp_mmss,
    format_transcript_with_timestamps,
)


def _sample_overview_body() -> str:
    return (
        "למה זוגות חוזרים שוב ושוב לאותם ויכוחים יומיומיים על חלוקת האחריות בבית, מקלחות הילדים ותכנון סוף השבוע? "
        "בסרטון הזה מאת שירה סהרוני אנחנו מפרקים את המכניקה הנסתרת של קונפליקטים זוגיים ומציגים כלים מעשיים לבניית שותפות רגועה.\n\n"
        "מה תמצאו בסרטון:\n"
        "- למה פנקסנות של חמישים חמישים יוצרת שחיקה רגשית ותחושת חוסר הערכה הדדית בין בני הזוג בשגרה העמוסה של עבודה והורות.\n"
        "- איך מודל אפר\"ת (אירוע, פרשנות, רגש, תגובה) מסביר מדוע אירוע יומיומי קטן כמו עיכוב בהודעה או ערימת כלים הופך במהירות לפרשנות כואבת ולתגובה מתגוננת.\n"
        "- זיהוי הצרכים הרגשיים שמתחת לפני השטח: הצורך בביטחון, בהכרה, בשייכות, בהערכה ובמרחב אישי מאוזן בתוך מערכת היחסים.\n"
        "- ההבדל בין פסק זמן קצר שרק מרגיע את המריבה זמנית לבין שיחה רגועה שמאפשרת להבין מה באמת הפעיל את הקונפליקט.\n"
        "- איך עוברים מתגובה אוטומטית של האשמה וביקורת לשיח מקרב שמתחיל בהאטה יזומה של עשר שניות ונשימה רגועה לפני שעונים.\n"
        "- איך בונים תיאום ציפיות שבועי גמיש ומודל איזון דינמי (20/80) שמחליף חישובים מתמטיים בשותפות אמיתית ובתיקון מהיר אחרי חיכוכים.\n"
        "- דוגמאות מעשיות למשפטי פתיחה שממיסים התנגדות ומאפשרים לשני הצדדים להרגיש שנשמעו בלי להיגרר למאבק כוחות.\n"
        "- סיכום הכלים המעשיים שאפשר ליישם כבר הערב בבית כדי להפוך חיכוכים שגרתיים להזדמנות לחיזוק הקרבה והחוסן הזוגי."
    )


def _sample_short_body() -> str:
    return (
        "כשהילד מסרב להיכנס למקלחת בערב, קל מאוד להיסחף לצעקות. "
        "בסרטון הקצר הזה מאת שירה סהרוני נבין מה עומד מאחורי הסירוב ואיך לעצור הסלמה.\n\n"
        "עיקרי הדברים בסרטון:\n"
        "- סירוב בערב נובע לרוב מעייפות והצפה רגשית ולא מהתרסה מכוונת נגד ההורה.\n"
        "- עצירה יזומה של חמש עד עשר שניות לפני התגובה מורידה מתח ומחזירה לילד תחושת מוגנות.\n"
        "- גבול ברור ורגוע בלי הרמת קול מאפשר לילד לשתף פעולה ולשמור על הקשר."
    )


class _FakeYouTubeBackend:
    def __init__(self, video_id: str, channel_id: str = YOUTUBE_CHANNEL_ID, desc: str = "תיאור ישן קצר"):
        self.video_id = video_id
        self.video = {
            "id": video_id,
            "snippet": {
                "channelId": channel_id,
                "title": "כותרת קיימת בערוץ",
                "description": desc,
                "tags": ["ייעוץ זוגי", "שירה סהרוני"],
                "categoryId": "22",
                "defaultLanguage": "he",
                "defaultAudioLanguage": "he",
            },
            "status": {"privacyStatus": "public"},
            "statistics": {"viewCount": "1420", "likeCount": "85"},
        }
        self.update_calls: list[dict] = []

    def get_video(self, video_id: str) -> dict:
        if video_id != self.video_id:
            raise YouTubeUpdateError("not found")
        return json.loads(json.dumps(self.video))

    def update_snippet(self, video_id: str, snippet: dict) -> dict:
        self.update_calls.append({"video_id": video_id, "snippet": snippet})
        self.video["snippet"].update(snippet)
        return {"id": video_id, "snippet": self.video["snippet"]}


class YouTubeGeoAeoTests(unittest.TestCase):
    def test_validator_enforces_utf8_byte_limit_for_hebrew(self) -> None:
        # 2,800 Hebrew chars is < 5,000 chars, yet > 5,000 UTF-8 bytes (~5,600 bytes)
        hebrew_heavy = "א" * 2800
        errors = validate_youtube_geo_aeo_description(
            hebrew_heavy, kind="legacy", require_geo_structure=False
        )
        self.assertTrue(any("UTF-8 byte limit" in e for e in errors), errors)

    def test_validator_blocks_emoji_em_dash_angle_brackets_and_buzzwords(self) -> None:
        bad = (
            _sample_overview_body()
            + " \u2014 חובה לצפות 😊 <script>\n\n"
            + "חותמות זמן:\n00:00 פתיחה\n01:00 סיום\n\n"
            + SITE_URL
        )
        errors = validate_youtube_geo_aeo_description(bad, kind="overview")
        joined = "\n".join(errors)
        self.assertIn("em dash", joined)
        self.assertIn("emoji", joined)
        self.assertIn("angle brackets", joined)
        self.assertIn("buzzwords", joined)

    def test_validator_distinguishes_overview_and_short_profiles(self) -> None:
        short_desc = compose_youtube_geo_description(
            _sample_short_body(),
            kind="short",
            canonical_url=f"{SITE_URL}/blog/child-not-listening",
            category="הדרכת הורים",
        )
        self.assertEqual(
            validate_youtube_geo_aeo_description(short_desc, kind="short"),
            [],
        )
        # Same Short description fails overview profile (too short + missing timestamps)
        overview_errors = validate_youtube_geo_aeo_description(short_desc, kind="overview")
        self.assertTrue(any("shorter than GEO/AEO minimum" in e for e in overview_errors))
        self.assertTrue(any("timestamps" in e for e in overview_errors))

    def test_sanitize_and_prompt_helpers(self) -> None:
        cleaned = sanitize_geo_aeo_text("שלום — עולם 😊 <tag>")
        self.assertNotIn("\u2014", cleaned)
        self.assertNotIn("😊", cleaned)
        self.assertNotIn("<", cleaned)
        self.assertEqual(format_timestamp_mmss(0), "00:00")
        self.assertEqual(format_timestamp_mmss(125.4), "02:05")
        self.assertEqual(format_timestamp_mmss(3661), "1:01:01")
        ts_text = format_transcript_with_timestamps(
            [{"start": 0.0, "text": "פתיחה"}, {"start": 75.0, "text": "פרק ראשון"}]
        )
        self.assertIn("[00:00] פתיחה", ts_text)
        self.assertIn("[01:15] פרק ראשון", ts_text)
        self.assertIn("שירה סהרוני", build_title_prompt("תמליל", kind="short"))
        self.assertIn("ללא מקפים ארוכים", build_description_prompt("כותרת", ts_text, kind="overview", has_timestamps=True))

    def test_parenting_coordination_cta_preserved(self) -> None:
        links = build_canonical_links_block(
            canonical_url=f"{SITE_URL}/blog/co-parenting-plan",
            category="תיאום הורי",
        )
        self.assertIn("/contact?service=parenting_coordination", links)
        self.assertNotIn("/appointment", links)

    def test_publication_metadata_supports_geo_overview_and_short_and_backward_compat(self) -> None:
        base_source = {
            "date": "2026-12-08",
            "slug": "couples-communication-guide",
            "title": "איך לשפר תקשורת בזוגיות?",
            "excerpt": "מדריך קצר ותקין לתקשורת בזוגיות.",
            "canonical_url": f"{SITE_URL}/blog/couples-communication-guide",
            "category": "ייעוץ זוגי",
            "content_sha256": "a" * 64,
        }
        # Legacy compatibility when no GEO fields are present
        legacy_meta = publication_metadata(base_source, "overview")
        self.assertIn("מדריך קצר ותקין", legacy_meta["description"])
        self.assertIn(f"{SITE_URL}/appointment", legacy_meta["description"])

        # GEO/AEO mode for both overview and short
        geo_source = {
            **base_source,
            "video_geo_description": _sample_overview_body()
            + "\n\nחותמות זמן:\n00:00 מבוא\n02:15 כלים מעשיים",
            "short_geo_description": _sample_short_body(),
        }
        overview_meta = publication_metadata(geo_source, "overview")
        short_meta = publication_metadata(geo_source, "short")
        self.assertEqual(validate_youtube_geo_aeo_description(overview_meta["description"], kind="overview"), [])
        self.assertEqual(validate_youtube_geo_aeo_description(short_meta["description"], kind="short"), [])

        # Reject invalid GEO description (e.g. contains em dash)
        bad_source = {**base_source, "video_geo_description": _sample_overview_body() + " — בדיקה"}
        with self.assertRaises(VerificationError):
            publication_metadata(bad_source, "overview")

        # Verify match_youtube_metadata matches GEO description cleanly
        item = {
            "type": "video_overview",
            "youtube_id": "abc123XYZ00",
            "source": geo_source,
            "youtube_metadata": overview_meta,
        }
        row = {
            "id": "abc123XYZ00",
            "snippet": {
                "channelId": YOUTUBE_CHANNEL_ID,
                "title": overview_meta["title"],
                "description": overview_meta["description"],
                "tags": overview_meta["tags"],
                "defaultLanguage": "he",
                "defaultAudioLanguage": "he",
            },
        }
        proof = match_youtube_metadata(item, row)
        self.assertEqual(proof["remote_description"], overview_meta["description"])

    def test_update_video_backs_up_preserves_fields_and_verifies_readback(self) -> None:
        desc = compose_youtube_geo_description(
            _sample_overview_body(),
            kind="overview",
            canonical_url=f"{SITE_URL}/blog/test-article",
            timestamps=[("00:00", "מבוא"), ("01:30", "כלים מעשיים")],
        )
        fake = _FakeYouTubeBackend("xxpHY3DXOr0")
        with tempfile.TemporaryDirectory() as tmp:
            result = update_video(
                video_id="xxpHY3DXOr0",
                description=desc,
                profile="overview",
                backup_dir=Path(tmp),
                backend_override=fake,
            )
            self.assertEqual(result["status"], "updated_and_verified")
            self.assertEqual(len(fake.update_calls), 1)
            # Preserved existing title & tags when not overridden
            self.assertEqual(fake.video["snippet"]["title"], "כותרת קיימת בערוץ")
            self.assertEqual(fake.video["snippet"]["tags"], ["ייעוץ זוגי", "שירה סהרוני"])
            backup_file = Path(result["backup_path"])
            self.assertTrue(backup_file.exists())
            backup_data = json.loads(backup_file.read_text(encoding="utf-8"))
            self.assertEqual(backup_data["snippet"]["description"], "תיאור ישן קצר")

    def test_channel_guard_blocks_foreign_channel(self) -> None:
        foreign = {
            "id": "xxpHY3DXOr0",
            "snippet": {"channelId": "UC_WRONG_CHANNEL", "title": "Other"},
        }
        with self.assertRaises(YouTubeUpdateError):
            build_updated_snippet(foreign, description="test")

    def test_pilot_manifest_validates_all_five_videos(self) -> None:
        manifest_path = Path("scripts/data/youtube_geo_pilot_20261208.json")
        self.assertTrue(manifest_path.exists())
        report = run_manifest(manifest_path, dry_run=True)
        self.assertEqual(report["processed_count"], 5)
        for item in report["results"]:
            self.assertEqual(item["status"], "dry_run_valid")
            self.assertLessEqual(item["metrics"]["total_utf8_bytes"], 5000)
            self.assertFalse(item["metrics"]["has_emoji"])
            self.assertFalse(item["metrics"]["has_em_dash"])
            self.assertTrue(item["metrics"]["has_site_link"])


if __name__ == "__main__":
    unittest.main()
