"""Comprehensive hermetic QA & integration tests for KESHER Meta Graph API organic social distribution."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from PIL import Image

from scripts import kesher_social_media_assets as assets
from scripts import kesher_social_meta as meta
from scripts import kesher_social_plan as social_plan

VALID_RECEIPT = {
    "contract_complete": True,
    "status": "success",
    "action": "daily",
    "stage_only": False,
    "dry_run": False,
    "slug": "couples-rough-patch-or-real-crisis",
    "source_sha256": "a" * 64,
    "article_url": "https://kesher.saharoni.com/blog/couples-rough-patch-or-real-crisis",
    "long_video_url": "https://www.youtube.com/watch?v=HXXalSEebqQ",
    "short_video_url": "https://www.youtube.com/shorts/6JrupQqHTPg",
}

SAMPLE_POST = {
    "slug": "couples-rough-patch-or-real-crisis",
    "title": "תקופה קשה בזוגיות או משבר עמוק: איך מבדילים בין עומס חולף לבעיה בקשר?",
    "excerpt": "המריבות התרבו והקרבה ירדה, וקשה לדעת אם זו רק תקופה קשה בזוגיות או משבר עמוק? ארבעה סימנים מבחינים ומה עושים עכשיו.",
    "shortHook": "כשלחץ חיצוני שוחק את הסבלנות, קל להתבלבל בין עייפות זמנית לבין שבר עמוק בקשר.",
    "category": "ייעוץ זוגי",
}


class FakeMetaClient:
    def __init__(self, *, me_payload=None, ig_publish_error=None, feed_post_error=None, existing_feed=None):
        self._token = "EAAG_FAKE_SECRET_TOKEN_1234567890"
        self.me_payload = me_payload if me_payload is not None else {
            "id": "1436293349576707",
            "name": "קשר שירה סהרוני ייעוץ זוגי והדרכת הורים",
            "category": "Counselor",
            "link": "https://www.facebook.com/profile.php?id=61597872869915",
            "tasks": ["CREATE_CONTENT", "MANAGE"],
            "instagram_business_account": {
                "id": "17841480920457824",
                "username": "kesher.saharoni",
                "name": "שירה סהרוני יועצת זוגית",
            },
        }
        self.ig_publish_error = ig_publish_error
        self.feed_post_error = feed_post_error
        self.existing_feed = existing_feed or []
        self.calls: list[tuple[str, str, dict]] = []

    def get(self, path, *, params=None, timeout=30):
        meta.assert_organic_endpoint(path)
        self.calls.append(("GET", path, dict(params or {})))
        if path == "debug_token":
            return {"data": {"is_valid": True, "scopes": ["pages_show_list", "pages_read_engagement", "pages_manage_posts", "instagram_basic", "instagram_content_publish"]}}
        if path == "me":
            return {k: v for k, v in self.me_payload.items() if k != "instagram_business_account"}
        if path == str(self.me_payload.get("id") or "") and "instagram_business_account" in str((params or {}).get("fields") or ""):
            ig = self.me_payload.get("instagram_business_account")
            return {"id": path, **({"instagram_business_account": ig} if ig else {})}
        if path.endswith("/published_posts"):
            return {"data": self.existing_feed}
        if path.endswith("/feed"):
            raise AssertionError(f"Must not read broad visitor /feed edge: {path}")
        if path.endswith("/video_reels"):
            return {"data": []}
        if path == "17841480920457824":
            return {"id": "17841480920457824", "username": "kesher.saharoni", "media_count": 3}
        if path.endswith("/content_publishing_limit"):
            if self.ig_publish_error:
                raise self.ig_publish_error
            return {"data": [{"config": {"quota_total": 50}, "quota_usage": 1}]}
        if path.startswith("fb_post_"):
            return {"id": path, "permalink_url": f"https://www.facebook.com/{path}", "is_published": True}
        if path.startswith("fb_reel_"):
            return {"id": path, "permalink_url": f"https://www.facebook.com/reel/{path}", "status": {"video_status": "ready"}}
        if path.startswith("ig_container_"):
            return {"id": path, "status_code": "FINISHED"}
        if path.startswith("ig_media_"):
            return {"id": path, "permalink": f"https://www.instagram.com/p/{path}/", "media_type": "IMAGE"}
        if path.endswith("/media"):
            return {"data": []}
        return {}

    def post(self, path, *, form=None, timeout=45):
        meta.assert_organic_endpoint(path)
        self.calls.append(("POST", path, dict(form or {})))
        if path.endswith("/feed"):
            if self.feed_post_error:
                raise self.feed_post_error
            return {"id": "fb_post_123"}
        if path.endswith("/video_reels"):
            if (form or {}).get("upload_phase") == "start":
                return {"video_id": "fb_reel_456", "upload_url": "https://rupload.facebook.com/video-upload/v22.0/fb_reel_456"}
            return {"success": True}
        if path.endswith("/media"):
            if (form or {}).get("media_type") == "REELS":
                return {"id": "ig_container_reel_789", "uri": "https://rupload.facebook.com/ig-api-upload/v22.0/ig_container_reel_789"}
            return {"id": "ig_container_img_111"}
        if path.endswith("/media_publish"):
            cid = (form or {}).get("creation_id", "")
            return {"id": f"ig_media_{cid}"}
        return {}

    def upload_binary(self, upload_url, mp4_path, *, timeout=180):
        meta.assert_organic_endpoint(upload_url)
        self.calls.append(("UPLOAD", upload_url, {"bytes": mp4_path.stat().st_size}))
        return {"success": True}


class KesherSocialMetaTests(unittest.TestCase):
    def test_rejects_paid_ad_endpoints(self):
        for forbidden in ("act_123/campaigns", "123/adaccounts", "123/ads", "123/boost", "123/promotions"):
            with self.assertRaisesRegex(ValueError, "FORBIDDEN_PAID_API_ENDPOINT"):
                meta.assert_organic_endpoint(forbidden)
        source = Path("scripts/kesher_social_meta.py").read_text(encoding="utf-8")
        self.assertNotIn("graph.facebook.com/v22.0/act_", source)

    def test_sanitizer_never_leaks_secret_token(self):
        secret = "EAAG_SUPER_SECRET_TOKEN_XYZ987654321"
        cleaned = meta.sanitize_text(f"Error with {secret} and access_token={secret}&x=1", secret)
        self.assertNotIn(secret, cleaned)
        self.assertIn("[REDACTED]", cleaned)

    def test_verify_connection_accepts_official_page_and_kesher_instagram(self):
        client = FakeMetaClient()
        res = meta.verify_meta_connection(client, env={"META_FB_PAGE_ACCESS_TOKEN": "present"})
        self.assertTrue(res["ok"])
        self.assertTrue(res["facebook_ready"])
        self.assertTrue(res["instagram_ready"])
        self.assertEqual(res["facebook_page"]["id"], "1436293349576707")
        self.assertEqual(res["instagram_business"]["id"], "17841480920457824")
        self.assertEqual(res["instagram_business"]["username"], "kesher.saharoni")
        self.assertTrue(res["permissions"]["fb_published_posts_read"])
        self.assertTrue(any(m == "GET" and p == "1436293349576707/published_posts" for m, p, _ in client.calls))
        self.assertFalse(any(m == "GET" and p.endswith("/feed") for m, p, _ in client.calls))
        self.assertNotIn(client._token, json.dumps(res))

    def test_verify_connection_rejects_unrelated_same_name_page_and_unproven_public_id(self):
        # Unrelated Page that happens to contain 'קשר' / 'Saharoni' must be rejected!
        impostor = FakeMetaClient(
            me_payload={
                "id": "999888777666",
                "name": "קשר שירה סהרוני - Saharoni",
                "category": "Counselor",
                "link": "https://www.facebook.com/999888777666",
            }
        )
        res = meta.verify_meta_connection(impostor, env={"META_FB_PAGE_ACCESS_TOKEN": "present"})
        self.assertFalse(res["ok"])
        self.assertFalse(res["facebook_ready"])
        self.assertFalse(res["facebook_page"]["verified"])
        self.assertTrue(any("unauthorized_page_id" in e for e in res["errors"]))

        # Public ID 61597872869915 without official equivalence to 1436293349576707 must be rejected!
        unproven = FakeMetaClient(
            me_payload={
                "id": "61597872869915",
                "name": "קשר שירה סהרוני",
                "category": "Counselor",
                "link": "https://www.facebook.com/profile.php?id=61597872869915",
            }
        )
        res2 = meta.verify_meta_connection(unproven, env={"META_FB_PAGE_ACCESS_TOKEN": "present"})
        self.assertFalse(res2["facebook_ready"])
        self.assertTrue(any("public_page_id_without_official_equivalence" in e for e in res2["errors"]))

        # Public ID 61597872869915 WITH official equivalence link to 1436293349576707 is accepted
        proven = FakeMetaClient(
            me_payload={
                "id": "61597872869915",
                "name": "קשר שירה סהרוני",
                "category": "Counselor",
                "link": "https://www.facebook.com/1436293349576707",
            }
        )
        res3 = meta.verify_meta_connection(proven, env={"META_FB_PAGE_ACCESS_TOKEN": "present"})
        self.assertTrue(res3["facebook_ready"])
        self.assertFalse(res3["instagram_ready"])
        self.assertFalse(res3["ok"])

    def test_verify_connection_rejects_personal_facebook_profile(self):
        personal = FakeMetaClient(me_payload={"id": "10000123456", "name": "קשר שירה סהרוני Personal"})
        res = meta.verify_meta_connection(personal, env={"META_FB_PAGE_ACCESS_TOKEN": "present"})
        self.assertFalse(res["ok"])
        self.assertFalse(res["facebook_ready"])
        self.assertTrue(any("personal_account_or_non_page_token_rejected" in e for e in res["errors"]))

    def test_verify_connection_rejects_wrong_instagram_id_or_handle_while_reporting_fb_ready(self):
        bad_ig_handle = FakeMetaClient(
            me_payload={
                "id": "1436293349576707",
                "name": "קשר שירה סהרוני",
                "category": "Counselor",
                "instagram_business_account": {"id": "17841480920457824", "username": "personal_user"},
            }
        )
        res = meta.verify_meta_connection(bad_ig_handle, env={"META_FB_PAGE_ACCESS_TOKEN": "present"})
        self.assertFalse(res["ok"])
        self.assertTrue(res["facebook_ready"])
        self.assertFalse(res["instagram_ready"])
        self.assertTrue(any("instagram_username_mismatch" in e for e in res["errors"]))

        bad_ig_id = FakeMetaClient(
            me_payload={
                "id": "1436293349576707",
                "name": "קשר שירה סהרוני",
                "category": "Counselor",
                "instagram_business_account": {"id": "17841400000000001", "username": "kesher.saharoni"},
            }
        )
        res_id = meta.verify_meta_connection(bad_ig_id, env={"META_FB_PAGE_ACCESS_TOKEN": "present"})
        self.assertFalse(res_id["ok"])
        self.assertTrue(res_id["facebook_ready"])
        self.assertFalse(res_id["instagram_ready"])
        self.assertTrue(any("instagram_account_id_mismatch" in e for e in res_id["errors"]))

        missing_perm = FakeMetaClient(
            ig_publish_error=meta.MetaGraphError(403, "Missing instagram_content_publish", code=10)
        )
        res2 = meta.verify_meta_connection(missing_perm, env={"META_FB_PAGE_ACCESS_TOKEN": "present"})
        self.assertFalse(res2["ok"])
        self.assertTrue(res2["facebook_ready"])
        self.assertIn("instagram_content_publish", res2["missing_permissions"])

    def test_instagram_4x5_image_builder_and_qa(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "hero.jpg"
            dst = Path(tmp) / "ig-4x5.jpg"
            # Generate a realistic textured 1200x675 JPEG >12KB
            img = Image.effect_noise((1200, 675), 60).convert("RGB")
            img.save(src, "JPEG", quality=92)
            qa = assets.build_instagram_4x5_image(src, dst)
            self.assertTrue(qa["ok"], qa)
            self.assertEqual((qa["width"], qa["height"]), (1080, 1350))
            self.assertEqual(qa["aspect_ratio"], "4:5")

            # Reject wrong 16:9 image
            bad_qa = assets.verify_instagram_4x5_image(src)
            self.assertFalse(bad_qa["ok"])
            self.assertTrue(any("unexpected_dimensions" in e for e in bad_qa["errors"]))

    def test_reel_mp4_qa_enforces_original_notebooklm_audio_and_9_16(self):
        with tempfile.TemporaryDirectory() as tmp:
            mp4 = Path(tmp) / "short.mp4"
            mp4.write_bytes(b"FAKE_MP4_DATA" * 1000)
            sha = assets.sha256_file(mp4)
            manifest = {
                "slug": VALID_RECEIPT["slug"],
                "source_sha256": VALID_RECEIPT["source_sha256"],
                "mp4_sha256": sha,
                "audio": "original_hebrew_notebooklm_only",
                "no_landscape_crop": True,
                "readable_rtl_verified": True,
            }
            good_probe = lambda _p: {"width": 1080, "height": 1920, "duration_sec": 42.0, "video_streams": 1, "audio_streams": 1}
            ok = assets.verify_reel_mp4_qa(
                mp4, manifest, expected_slug=VALID_RECEIPT["slug"], expected_source_sha256=VALID_RECEIPT["source_sha256"], probe_fn=good_probe
            )
            self.assertTrue(ok["ok"], ok)

            # Reject synthesized/new voiceover
            bad_audio = assets.verify_reel_mp4_qa(
                mp4, {**manifest, "audio": "tts_generated"}, expected_slug=VALID_RECEIPT["slug"], expected_source_sha256=VALID_RECEIPT["source_sha256"], probe_fn=good_probe
            )
            self.assertFalse(bad_audio["ok"])

            # Reject 16:9 landscape video
            bad_probe = lambda _p: {"width": 1920, "height": 1080, "duration_sec": 42.0, "video_streams": 1, "audio_streams": 1}
            bad_dim = assets.verify_reel_mp4_qa(
                mp4, manifest, expected_slug=VALID_RECEIPT["slug"], expected_source_sha256=VALID_RECEIPT["source_sha256"], probe_fn=bad_probe
            )
            self.assertFalse(bad_dim["ok"])

    def test_dry_run_makes_zero_post_calls(self):
        client = FakeMetaClient()
        ledger = {"schema": "kesher-social-ledger-v1", "slots": {}}
        res = meta.execute_social_distribution(
            receipt=VALID_RECEIPT,
            post=SAMPLE_POST,
            ledger=ledger,
            client=client,
            dry_run=True,
            ignore_schedule=True,
            fetch_ig_image_fn=lambda _u: {"ok": True, "width": 1080, "height": 1350},
        )
        self.assertEqual(res["status"], "dry_run_ok")
        self.assertFalse(any(m == "POST" for m, _, _ in client.calls))
        self.assertEqual(res["published"], [])

    def test_full_publish_all_four_slots_and_idempotent_second_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "ledger.json"
            mp4 = Path(tmp) / "short.mp4"
            mp4.write_bytes(b"SHORT_REEL_MP4" * 1000)
            manifest = {
                "slug": VALID_RECEIPT["slug"],
                "source_sha256": VALID_RECEIPT["source_sha256"],
                "mp4_sha256": assets.sha256_file(mp4),
                "audio": "original_hebrew_notebooklm_only",
                "no_landscape_crop": True,
                "readable_rtl_verified": True,
            }
            client = FakeMetaClient()
            ledger = meta.load_ledger(ledger_path)
            with mock.patch.object(meta.time, "sleep", return_value=None):
                res = meta.execute_social_distribution(
                    receipt=VALID_RECEIPT,
                    post=SAMPLE_POST,
                    ledger=ledger,
                    ledger_path=ledger_path,
                    client=client,
                    reel_mp4_path=mp4,
                    reel_manifest=manifest,
                    ignore_schedule=True,
                    fetch_ig_image_fn=lambda _u: {"ok": True, "width": 1080, "height": 1350},
                    verify_public_url_fn=lambda _u: True,
                    probe_video_fn=lambda _p: {"width": 1080, "height": 1920, "duration_sec": 35.0, "video_streams": 1, "audio_streams": 1},
                )
            self.assertEqual(res["status"], "published_verified")
            self.assertEqual(len(res["published"]), 4)

            # Second run must skip all 4 verified slots (zero duplicate POSTs!)
            client2 = FakeMetaClient()
            ledger2 = meta.load_ledger(ledger_path)
            res2 = meta.execute_social_distribution(
                receipt=VALID_RECEIPT,
                post=SAMPLE_POST,
                ledger=ledger2,
                ledger_path=ledger_path,
                client=client2,
                reel_mp4_path=mp4,
                reel_manifest=manifest,
                ignore_schedule=True,
                fetch_ig_image_fn=lambda _u: {"ok": True, "width": 1080, "height": 1350},
                verify_public_url_fn=lambda _u: True,
                probe_video_fn=lambda _p: {"width": 1080, "height": 1920, "duration_sec": 35.0, "video_streams": 1, "audio_streams": 1},
            )
            self.assertEqual(res2["published"], [])
            self.assertFalse(any(m == "POST" for m, _, _ in client2.calls))

    def test_partial_failure_recovery_and_unknown_submission_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "ledger.json"
            # Run 1: FB article_post fails with HTTP 429/400, IG article_post succeeds
            client1 = FakeMetaClient(feed_post_error=meta.MetaGraphError(400, "Temp rate limit", code=4))
            ledger = meta.load_ledger(ledger_path)
            with mock.patch.object(meta.time, "sleep", return_value=None):
                res1 = meta.execute_social_distribution(
                    receipt=VALID_RECEIPT,
                    post=SAMPLE_POST,
                    ledger=ledger,
                    ledger_path=ledger_path,
                    client=client1,
                    slot_kind_filter="article_post",
                    ignore_schedule=True,
                    fetch_ig_image_fn=lambda _u: {"ok": True, "width": 1080, "height": 1350},
                    verify_public_url_fn=lambda _u: True,
                )
            self.assertEqual(res1["status"], "partial_failure")
            self.assertEqual(len(res1["published"]), 1)
            self.assertEqual(len(res1["failed"]), 1)

            # Run 2: FB succeeds, IG is skipped as already public_verified!
            client2 = FakeMetaClient()
            ledger2 = meta.load_ledger(ledger_path)
            res2 = meta.execute_social_distribution(
                receipt=VALID_RECEIPT,
                post=SAMPLE_POST,
                ledger=ledger2,
                ledger_path=ledger_path,
                client=client2,
                slot_kind_filter="article_post",
                ignore_schedule=True,
                fetch_ig_image_fn=lambda _u: {"ok": True, "width": 1080, "height": 1350},
                verify_public_url_fn=lambda _u: True,
            )
            self.assertEqual(res2["status"], "published_verified")
            self.assertEqual(len(res2["published"]), 1)
            self.assertEqual(res2["published"][0]["platform"], "facebook")

            # Test submission_unknown reconciliation adopts existing post without double-posting
            fb_key = f"facebook:1436293349576707:{VALID_RECEIPT['slug']}:article_post"
            ledger2["slots"][fb_key]["state"] = "submission_unknown"
            meta.save_ledger(ledger_path, ledger2)
            client3 = FakeMetaClient(existing_feed=[{"id": "fb_existing_99", "link": VALID_RECEIPT["article_url"], "permalink_url": "https://www.facebook.com/fb_existing_99"}])
            res3 = meta.execute_social_distribution(
                receipt=VALID_RECEIPT,
                post=SAMPLE_POST,
                ledger=meta.load_ledger(ledger_path),
                ledger_path=ledger_path,
                client=client3,
                slot_kind_filter="article_post",
                ignore_schedule=True,
                verify_public_url_fn=lambda _u: True,
            )
            self.assertEqual(len(res3["reconciled"]), 1)
            self.assertEqual(res3["reconciled"][0]["post_id"], "fb_existing_99")
            self.assertFalse(any(m == "POST" for m, _, _ in client3.calls))

    def test_scheduling_respects_israel_daytime_stagger(self):
        night_utc = datetime(2026, 12, 21, 0, 30, tzinfo=timezone.utc)  # 02:30 Asia/Jerusalem
        sched = social_plan.compute_schedule_slots(night_utc)
        fb_due = datetime.fromisoformat(sched[("facebook", "article_post")].replace("Z", "+00:00"))
        ig_due = datetime.fromisoformat(sched[("instagram", "article_post")].replace("Z", "+00:00"))
        self.assertEqual(fb_due.astimezone(social_plan.ISRAEL_TZ).hour, 8)
        self.assertEqual(fb_due.astimezone(social_plan.ISRAEL_TZ).minute, 30)
        self.assertEqual((ig_due - fb_due), timedelta(hours=2))

        due_before, reason = social_plan.is_slot_due({"state": "qa_pending", "scheduled_for_utc": sched[("instagram", "article_post")]}, now_utc=fb_due)
        self.assertFalse(due_before)
        self.assertIn("scheduled_for", reason)


    def test_cli_publish_slug_dry_run_uses_audit_delivery(self):
        from scripts import kesher_cloud_supervisor as sup_mod
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "report.json"
            with (
                mock.patch.object(sup_mod, "audit_delivery", return_value={"complete": True}) as audit_mock,
                mock.patch.object(meta, "MetaGraphClient", return_value=FakeMetaClient()),
                mock.patch.dict("os.environ", {"META_FB_PAGE_ACCESS_TOKEN": "EAAG_TEST_TOKEN_12345678"}),
                mock.patch.object(meta, "_fetch_live_ig_image", return_value={"ok": True, "width": 1080, "height": 1350}),
                mock.patch("sys.argv", ["kesher_social_meta.py", "publish", "--slug", "couples-rough-patch-or-real-crisis", "--dry-run", "--ignore-schedule", "--output", str(out_path)]),
            ):
                rc = meta.main()
            self.assertEqual(rc, 0)
            audit_mock.assert_called_once_with(target_slug="couples-rough-patch-or-real-crisis")
            report = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "dry_run_ok")
            self.assertEqual(report["published"], [])



    def test_article_post_only_executes_with_utm_while_reel_stays_blocked(self):
        article_only_receipt = {
            "contract_complete": False,
            "article_verified": True,
            "hero_verified": True,
            "status": "article_verified",
            "action": "daily",
            "stage_only": False,
            "dry_run": False,
            "slug": VALID_RECEIPT["slug"],
            "source_sha256": VALID_RECEIPT["source_sha256"],
            "article_url": VALID_RECEIPT["article_url"],
            "long_video_url": "",
            "short_video_url": "",
        }
        client = FakeMetaClient()
        # Reel remains strictly blocked without complete triad
        reel_rep = meta.execute_social_distribution(
            receipt=article_only_receipt,
            post=SAMPLE_POST,
            ledger={},
            client=client,
            platform_filter="facebook",
            slot_kind_filter="reel",
            ignore_schedule=True,
            verify_public_url_fn=lambda _u: True,
        )
        self.assertEqual(reel_rep["status"], "blocked")
        self.assertEqual(reel_rep["reason"], "contract_complete_triad_required")
        self.assertEqual(len([c for c in client.calls if c[0] == "POST"]), 0)

        # article_post executes cleanly with UTM-tagged link
        ledger = {}
        art_rep = meta.execute_social_distribution(
            receipt=article_only_receipt,
            post=SAMPLE_POST,
            ledger=ledger,
            client=client,
            platform_filter="facebook",
            slot_kind_filter="article_post",
            ignore_schedule=True,
            verify_public_url_fn=lambda _u: True,
        )
        self.assertEqual(art_rep["status"], "published_verified")
        self.assertEqual(art_rep["authorization_scope"], "article_post_only")
        self.assertEqual(len(art_rep["published"]), 1)
        fb_form = [c[2] for c in client.calls if c[0] == "POST"][0]
        self.assertIn("utm_source=facebook", fb_form["link"])
        self.assertIn("utm_campaign=article_post", fb_form["link"])
        self.assertIn(VALID_RECEIPT["slug"], fb_form["link"])

    def test_reconcile_adopts_utm_tagged_facebook_article_post(self):
        utm_link = f"{VALID_RECEIPT['article_url']}?utm_source=facebook&utm_medium=organic_social&utm_campaign=article_post&utm_content={VALID_RECEIPT['slug']}"
        client = FakeMetaClient(existing_feed=[{
            "id": "fb_utm_123",
            "link": utm_link,
            "permalink_url": "https://www.facebook.com/fb_utm_123",
        }])
        adopted = meta.reconcile_unknown_submission(
            client,
            platform="facebook",
            destination_id="1436293349576707",
            kind="article_post",
            article_url=VALID_RECEIPT["article_url"],
            caption_prefix="unrelated",
        )
        self.assertIsNotNone(adopted)
        self.assertEqual(adopted["post_id"], "fb_utm_123")

if __name__ == "__main__":
    unittest.main()


class FakeUnifiedInstagramClient(FakeMetaClient):
    """Simulates a Business Integration System User Access Token (Unified Login) scoped to IG."""

    def __init__(
        self,
        *,
        assigned_accounts=None,
        assigned_error=None,
        direct_node=None,
        ig_publish_error=None,
        existing_media=None,
    ):
        super().__init__(ig_publish_error=ig_publish_error)
        self._token = "EAAG_IG_UNIFIED_SECRET_TOKEN_987654321"
        self.assigned_accounts = (
            assigned_accounts
            if assigned_accounts is not None
            else [
                {
                    "id": "17841480920457824",
                    "username": "kesher.saharoni",
                    "name": "שירה סהרוני יועצת זוגית",
                }
            ]
        )
        self.assigned_error = assigned_error
        self.direct_node = direct_node
        self.existing_media = existing_media or []

    def get(self, path, *, params=None, timeout=30):
        meta.assert_organic_endpoint(path)
        self.calls.append(("GET", path, dict(params or {})))
        if path == "me/assigned_instagram_accounts":
            if self.assigned_error:
                raise self.assigned_error
            return {"data": self.assigned_accounts}
        if path == "17841480920457824":
            if self.direct_node is not None:
                return self.direct_node
            return {"id": "17841480920457824", "username": "kesher.saharoni", "name": "שירה סהרוני", "media_count": 3}
        if path.endswith("/media"):
            return {"data": self.existing_media}
        return super().get(path, params=params, timeout=timeout)


class KesherUnifiedInstagramTests(unittest.TestCase):
    def test_verify_connection_with_separate_unified_login_ig_token_succeeds_without_fb_ig_link(self):
        # FB Page token has NO linked instagram_business_account, mirroring live run 50868149862
        fb_client = FakeMetaClient(
            me_payload={
                "id": "1436293349576707",
                "name": "קשר שירה סהרוני ייעוץ זוגי והדרכת הורים",
                "category": "Counselor",
                "link": "https://www.facebook.com/profile.php?id=61597872869915",
            }
        )
        ig_client = FakeUnifiedInstagramClient()
        res = meta.verify_meta_connection(
            fb_client,
            ig_client=ig_client,
            env={"META_FB_PAGE_ACCESS_TOKEN": "present", "META_IG_ACCESS_TOKEN": "present"},
        )
        self.assertTrue(res["ok"])
        self.assertTrue(res["facebook_ready"])
        self.assertTrue(res["instagram_ready"])
        self.assertTrue(res["secrets_present"]["META_IG_ACCESS_TOKEN"])
        self.assertEqual(res["instagram_business"]["id"], "17841480920457824")
        self.assertEqual(res["instagram_business"]["username"], "kesher.saharoni")
        self.assertEqual(res["instagram_business"]["auth_mode"], "unified_login_ig_token")
        # Ensure FB client did not probe IG endpoints and IG client did not leak token
        self.assertFalse(any("content_publishing_limit" in p for _, p, _ in fb_client.calls))
        self.assertTrue(any(p == "me/assigned_instagram_accounts" for _, p, _ in ig_client.calls))
        self.assertTrue(any(p == "17841480920457824/content_publishing_limit" for _, p, _ in ig_client.calls))
        dumped = json.dumps(res)
        self.assertNotIn(fb_client._token, dumped)
        self.assertNotIn(ig_client._token, dumped)

    def test_verify_connection_unified_login_falls_back_to_direct_node_when_assigned_edge_errors(self):
        fb_client = FakeMetaClient(
            me_payload={
                "id": "1436293349576707",
                "name": "קשר שירה סהרוני",
                "category": "Counselor",
                "link": "https://www.facebook.com/1436293349576707",
            }
        )
        ig_client = FakeUnifiedInstagramClient(
            assigned_error=meta.MetaGraphError(400, "edge unavailable", code=100),
            direct_node={"id": "17841480920457824", "username": "kesher.saharoni", "name": "KESHER", "media_count": 7},
        )
        res = meta.verify_meta_connection(fb_client, ig_client=ig_client, env={})
        self.assertTrue(res["ok"])
        self.assertTrue(res["instagram_ready"])
        self.assertEqual(res["instagram_business"]["media_count"], 7)

    def test_verify_connection_unified_login_rejects_wrong_ig_account_while_fb_stays_ready(self):
        fb_client = FakeMetaClient(
            me_payload={
                "id": "1436293349576707",
                "name": "קשר שירה סהרוני",
                "category": "Counselor",
                "link": "https://www.facebook.com/1436293349576707",
            }
        )
        ig_client = FakeUnifiedInstagramClient(
            assigned_accounts=[{"id": "999999999999", "username": "other.account", "name": "Other"}]
        )
        res = meta.verify_meta_connection(fb_client, ig_client=ig_client, env={})
        self.assertFalse(res["ok"])
        self.assertTrue(res["facebook_ready"])
        self.assertFalse(res["instagram_ready"])
        self.assertTrue(any("instagram_account_id_mismatch" in e for e in res["errors"]))
        self.assertTrue(any("instagram_username_mismatch" in e for e in res["errors"]))

    def test_execute_distribution_routes_fb_and_ig_calls_to_separate_clients(self):
        fb_client = FakeMetaClient(
            me_payload={
                "id": "1436293349576707",
                "name": "קשר שירה סהרוני",
                "category": "Counselor",
                "link": "https://www.facebook.com/1436293349576707",
            }
        )
        ig_client = FakeUnifiedInstagramClient()
        ledger = meta.load_ledger(None)
        with tempfile.TemporaryDirectory() as td:
            mp4 = Path(td) / "short.mp4"
            mp4.write_bytes(b"0" * 500_000)
            manifest = {
                "slug": VALID_RECEIPT["slug"],
                "source_sha256": VALID_RECEIPT["source_sha256"],
                "mp4_sha256": assets.sha256_file(mp4),
                "audio": "original_hebrew_notebooklm_only",
                "no_landscape_crop": True,
                "readable_rtl_verified": True,
            }
            fake_probe = lambda _p: {
                "width": 1080,
                "height": 1920,
                "duration_sec": 35.0,
                "video_streams": 1,
                "audio_streams": 1,
            }
            res = meta.execute_social_distribution(
                receipt=VALID_RECEIPT,
                post=SAMPLE_POST,
                ledger=ledger,
                client=fb_client,
                ig_client=ig_client,
                reel_mp4_path=mp4,
                reel_manifest=manifest,
                ignore_schedule=True,
                fetch_ig_image_fn=lambda _u: {"ok": True, "width": 1080, "height": 1350},
                verify_public_url_fn=lambda _u: True,
                probe_video_fn=fake_probe,
            )
            self.assertEqual(res["status"], "published_verified")
            self.assertEqual(len(res["published"]), 4)
            # FB client handled only FB endpoints
            fb_posts = [p for m, p, _ in fb_client.calls if m == "POST"]
            self.assertIn("1436293349576707/feed", fb_posts)
            self.assertIn("1436293349576707/video_reels", fb_posts)
            self.assertFalse(any("17841480920457824" in p for p in fb_posts))
            # IG client handled only IG endpoints
            ig_posts = [p for m, p, _ in ig_client.calls if m == "POST"]
            self.assertIn("17841480920457824/media", ig_posts)
            self.assertIn("17841480920457824/media_publish", ig_posts)
            self.assertFalse(any("1436293349576707" in p for p in ig_posts))

class SocialFailClosedReviewTests(unittest.TestCase):
    def test_unknown_reconciliation_requires_exact_verified_selected_platform_and_kind(self):
        for platform, kind, verified, ready, account in [
            ('facebook', 'all', True, True, '17841480920457824'),
            ('all', 'reel', True, True, '17841480920457824'),
            ('all', 'all', False, False, '999999999999'),
            ('all', 'all', True, False, '17841480920457824'),
            ('all', 'all', True, True, '999999999999'),
        ]:
            with self.subTest(platform=platform, kind=kind, account=account, ready=ready):
                client = FakeUnifiedInstagramClient()
                ledger = meta.load_ledger(None)
                key = f"instagram:kesher.saharoni:{VALID_RECEIPT['slug']}:article_post"
                ledger['slots'][key] = {'state': 'submission_unknown'}
                report = {'facebook_page': {'id': '1436293349576707', 'verified': True},
                          'facebook_ready': True, 'instagram_ready': ready,
                          'instagram_business': {'id': account, 'username': 'kesher.saharoni', 'verified': verified}}
                with mock.patch.object(meta, 'verify_meta_connection', return_value=report), \
                     mock.patch.object(meta, 'reconcile_unknown_submission', return_value={'post_id': 'foreign'}) as lookup:
                    result = meta.execute_social_distribution(receipt=VALID_RECEIPT, post=SAMPLE_POST,
                        ledger=ledger, client=FakeMetaClient(), ig_client=client,
                        platform_filter=platform, slot_kind_filter=kind, max_posts=0)
                lookup.assert_not_called()
                self.assertEqual(ledger['slots'][key]['state'], 'submission_unknown')
                self.assertEqual(result['reconciled'], [])
                self.assertFalse(any(m != 'GET' for m, _, _ in client.calls))

    def test_explicit_negative_introspection_overrides_successful_probes(self):
        for data in [
            {'is_valid': False, 'scopes': ['instagram_basic', 'instagram_content_publish']},
            {'is_valid': True, 'scopes': ['instagram_basic']},
        ]:
            with self.subTest(data=data):
                ig = FakeUnifiedInstagramClient()
                original = ig.get
                ig.get = lambda path, **kw: {'data': data} if path == 'debug_token' else original(path, **kw)
                result = meta.verify_meta_connection(FakeMetaClient(), ig_client=ig,
                    env={'META_APP_ID': 'test-app', 'META_APP_SECRET': 'test-secret'})
                self.assertFalse(result['instagram_ready'])
                self.assertTrue(result['facebook_ready'])

    def test_unavailable_optional_introspection_preserves_probe_verification(self):
        ig = FakeUnifiedInstagramClient()
        original = ig.get
        def get(path, **kw):
            if path == 'debug_token':
                raise meta.MetaGraphError(400, 'introspection unavailable')
            return original(path, **kw)
        ig.get = get
        result = meta.verify_meta_connection(FakeMetaClient(), ig_client=ig,
            env={'META_APP_ID': 'test-app', 'META_APP_SECRET': 'test-secret'})
        self.assertTrue(result['instagram_ready'])


class SocialExactAccountReconciliationTests(unittest.TestCase):
    def test_wrong_unified_account_never_reads_unknown_media_or_leaks_account(self):
        ig = FakeUnifiedInstagramClient(assigned_accounts=[{'id': '999999999999', 'username': 'other.account', 'name': 'Private Other'}])
        ledger = meta.load_ledger(None)
        key = f"instagram:kesher.saharoni:{VALID_RECEIPT['slug']}:article_post"
        ledger['slots'][key] = {'state': 'submission_unknown'}
        result = meta.execute_social_distribution(receipt=VALID_RECEIPT, post=SAMPLE_POST,
            ledger=ledger, client=FakeMetaClient(), ig_client=ig, max_posts=0)
        self.assertEqual(result['reconciled'], [])
        self.assertEqual(ledger['slots'][key]['state'], 'submission_unknown')
        self.assertFalse(any(path.endswith('/media') for _, path, _ in ig.calls))
        for unrelated in ['999999999999', 'other.account', 'Private Other']:
            self.assertNotIn(unrelated, json.dumps(result))

    def test_exact_authorized_unknown_media_reconciles_without_post(self):
        ig = FakeUnifiedInstagramClient(existing_media=[{'id': 'ig_existing', 'caption': SAMPLE_POST['title'],
            'permalink': 'https://www.instagram.com/p/exact/', 'media_type': 'IMAGE'}])
        ledger = meta.load_ledger(None)
        key = f"instagram:kesher.saharoni:{VALID_RECEIPT['slug']}:article_post"
        ledger['slots'][key] = {'state': 'submission_unknown', 'caption_prefix': SAMPLE_POST['title']}
        result = meta.execute_social_distribution(receipt=VALID_RECEIPT, post=SAMPLE_POST,
            ledger=ledger, client=FakeMetaClient(), ig_client=ig, platform_filter='instagram',
            slot_kind_filter='article_post', max_posts=0, verify_public_url_fn=lambda _u: True)
        self.assertEqual(len(result['reconciled']), 1)
        self.assertEqual(ledger['slots'][key]['state'], 'public_verified')
        self.assertFalse(any(method != 'GET' for method, _, _ in ig.calls))

class ExplicitMetaDenialTests(unittest.TestCase):
    def test_invalid_oauth_introspection_is_not_optional_unavailability(self):
        for platform in ('facebook', 'instagram'):
            with self.subTest(platform=platform):
                fb, ig = FakeMetaClient(), FakeUnifiedInstagramClient()
                target = fb if platform == 'facebook' else ig
                original = target.get
                def get(path, **kw):
                    if path == 'debug_token':
                        raise meta.MetaGraphError(400, 'Invalid OAuth access token', code=190)
                    return original(path, **kw)
                target.get = get
                result = meta.verify_meta_connection(fb, ig_client=ig,
                    env={'META_APP_ID': 'test-app', 'META_APP_SECRET': 'test-secret'})
                self.assertFalse(result[f'{platform}_ready'])

    def test_unrelated_page_is_not_reported(self):
        result = meta.verify_meta_connection(FakeMetaClient(me_payload={
            'id': '999888777666', 'name': 'Private Other Page', 'category': 'Counselor',
            'link': 'https://facebook.com/private-other-page'}), env={})
        self.assertFalse(result['facebook_ready'])
        for value in ('999888777666', 'Private Other Page', 'private-other-page'):
            self.assertNotIn(value, json.dumps(result))

class ReturnedIntrospectionMatrixTests(unittest.TestCase):
    def test_each_explicit_negative_scope_blocks_the_relevant_platform(self):
        fb_scopes = ['pages_show_list', 'pages_read_engagement', 'pages_manage_posts']
        ig_scopes = ['instagram_basic', 'instagram_content_publish']
        for mode in ('facebook', 'instagram', 'page_linked'):
            scopes = fb_scopes if mode == 'facebook' else ig_scopes
            for missing in [None, *scopes]:
                with self.subTest(mode=mode, missing=missing):
                    fb, ig = FakeMetaClient(), FakeUnifiedInstagramClient()
                    target = ig if mode == 'instagram' else fb
                    original = target.get
                    granted = fb_scopes + ig_scopes
                    data = {'is_valid': missing is not None, 'scopes': [s for s in granted if s != missing]}
                    target.get = lambda path, _data=data, _original=original, **kw: {'data': _data} if path == 'debug_token' else _original(path, **kw)
                    result = meta.verify_meta_connection(fb, ig_client=None if mode == 'page_linked' else ig,
                        env={'META_APP_ID': 'test-app', 'META_APP_SECRET': 'test-secret'})
                    self.assertFalse(result['facebook_ready' if mode == 'facebook' else 'instagram_ready'])


class InstagramQuotaIsolationTests(unittest.TestCase):
    def test_quota_hold_does_not_spend_attempts_or_block_facebook(self):
        for payload, expected_ig, reason in (
            ({"data": [{"config": {"quota_total": 100}, "quota_usage": 100}]}, 0, "instagram_quota_exhausted"),
            ({"data": [{"config": {"quota_total": 100}, "quota_usage": 99}]}, 1, "instagram_quota_exhausted"),
            ({"data": [{"config": {"quota_total": 100}, "quota_usage": None}]}, 0, "instagram_quota_unverified"),
        ):
            with self.subTest(payload=payload), tempfile.TemporaryDirectory() as tmp:
                fb, ig = FakeMetaClient(), FakeUnifiedInstagramClient()
                original_get = ig.get
                def get(path, **kwargs):
                    if path.endswith("/content_publishing_limit"):
                        return payload
                    return original_get(path, **kwargs)
                ig.get = get
                mp4 = Path(tmp) / "short.mp4"
                mp4.write_bytes(b"SHORT_REEL_MP4" * 1000)
                manifest = {
                    "slug": VALID_RECEIPT["slug"],
                    "source_sha256": VALID_RECEIPT["source_sha256"],
                    "mp4_sha256": assets.sha256_file(mp4),
                    "audio": "original_hebrew_notebooklm_only",
                    "no_landscape_crop": True,
                    "readable_rtl_verified": True,
                }
                ledger = meta.load_ledger(None)
                with mock.patch.object(meta.time, "sleep", return_value=None):
                    result = meta.execute_social_distribution(
                        receipt=VALID_RECEIPT, post=SAMPLE_POST, ledger=ledger,
                        client=fb, ig_client=ig, reel_mp4_path=mp4,
                        reel_manifest=manifest, ignore_schedule=True,
                        fetch_ig_image_fn=lambda _u: {"ok": True},
                        verify_public_url_fn=lambda _u: True,
                        probe_video_fn=lambda _p: {"width": 1080, "height": 1920,
                            "duration_sec": 35.0, "video_streams": 1, "audio_streams": 1},
                    )
                self.assertEqual(sum(p["platform"] == "facebook" for p in result["published"]), 2)
                self.assertEqual(sum(p["platform"] == "instagram" for p in result["published"]), expected_ig)
                held = [r for r in result["skipped"] if r["reason"] == reason]
                self.assertEqual(len(held), 2 - expected_ig)
                self.assertTrue(all(ledger["slots"][r["key"]]["attempts"] == 0 for r in held))
                self.assertEqual(sum(m == "POST" and path.endswith("/media_publish") for m, path, _ in ig.calls), expected_ig)


class SocialPublicReadbackTests(unittest.TestCase):
    def test_unreachable_permalink_is_not_success_and_is_never_reposted(self):
        ledger = meta.load_ledger(None)
        client = FakeMetaClient()
        kwargs = dict(receipt=VALID_RECEIPT, post=SAMPLE_POST, ledger=ledger,
                      platform_filter="facebook", slot_kind_filter="article_post",
                      ignore_schedule=True, verify_public_url_fn=lambda _u: False)
        result = meta.execute_social_distribution(client=client, **kwargs)
        self.assertEqual(result["status"], "review_required")
        key = f"facebook:1436293349576707:{VALID_RECEIPT['slug']}:article_post"
        self.assertEqual(ledger["slots"][key]["state"], "published_unverified")
        retry_client = FakeMetaClient()
        result = meta.execute_social_distribution(client=retry_client, **kwargs)
        self.assertEqual(result["status"], "review_required")
        self.assertFalse(any(method == "POST" for method, _, _ in retry_client.calls))

    def test_timeout_is_uncertain_not_retryable(self):
        ledger = meta.load_ledger(None)
        client = FakeMetaClient(feed_post_error=meta.MetaGraphError(408, "request timeout"))
        meta.execute_social_distribution(receipt=VALID_RECEIPT, post=SAMPLE_POST, ledger=ledger,
            client=client, platform_filter="facebook", slot_kind_filter="article_post", ignore_schedule=True)
        key = f"facebook:1436293349576707:{VALID_RECEIPT['slug']}:article_post"
        self.assertEqual(ledger["slots"][key]["state"], "submission_unknown")
