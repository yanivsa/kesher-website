"""Plan, schedule, and caption organic KESHER distribution from a canonical receipt.

Preserves strict separation between planning and external Meta Graph API calls:
- Only `contract_complete=True` canonical triads (Article + 16:9 Overview + 9:16 Short)
  are eligible for organic Facebook/Instagram distribution.
- Reels strictly bind to the original 9:16 Short with original Hebrew NotebookLM audio.
- Supports Israel-daytime staggered scheduling, idempotent ledger keys, and partial
  recovery without duplicate posting.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from scripts.kesher_publish_recovery import complete_receipt

ISRAEL_TZ = ZoneInfo("Asia/Jerusalem")
FACEBOOK_PAGE_ID = "1436293349576707"
INSTAGRAM_USERNAME = "kesher.saharoni"
BRAND_URL = "https://kesher.saharoni.com"
DAYTIME_START_HOUR = 8
DAYTIME_START_MINUTE = 30
DAYTIME_END_HOUR = 20
DAYTIME_END_MINUTE = 30
MAX_SLOT_ATTEMPTS = 3
RETRY_COOLDOWN_MINUTES = 30

DESTINATIONS = (
    ("facebook", FACEBOOK_PAGE_ID, "article_post"),
    ("instagram", INSTAGRAM_USERNAME, "article_post"),
    ("facebook", FACEBOOK_PAGE_ID, "reel"),
    ("instagram", INSTAGRAM_USERNAME, "reel"),
)

STAGGER_HOURS = {
    ("facebook", "article_post"): 0,
    ("instagram", "article_post"): 2,
    ("facebook", "reel"): 4,
    ("instagram", "reel"): 6,
}

CATEGORY_HASHTAGS = {
    "ייעוץ זוגי": ("#ייעוץזוגי", "#זוגיות", "#תקשורתזוגית", "#שירהסהרוני", "#קשר"),
    "הדרכת הורים": ("#הדרכתהורים", "#הורות", "#חינוךילדים", "#שירהסהרוני", "#קשר"),
    "גישור": ("#גישורמשפחתי", "#גישור", "#תקשורתמכבדת", "#שירהסהרוני", "#קשר"),
}


def next_israel_daytime_utc(dt_utc: datetime) -> datetime:
    """Clamp a UTC timestamp into the next organic Israel daytime window (08:30–20:30)."""
    if dt_utc.tzinfo is None:
        dt_utc = dt_utc.replace(tzinfo=timezone.utc)
    local = dt_utc.astimezone(ISRAEL_TZ)
    start = local.replace(hour=DAYTIME_START_HOUR, minute=DAYTIME_START_MINUTE, second=0, microsecond=0)
    end = local.replace(hour=DAYTIME_END_HOUR, minute=DAYTIME_END_MINUTE, second=0, microsecond=0)
    if local < start:
        local = start
    elif local > end:
        local = (start + timedelta(days=1))
    return local.astimezone(timezone.utc)


def compute_schedule_slots(base_utc: datetime | None = None) -> dict[tuple[str, str], str]:
    """Compute staggered UTC ISO timestamps in Israel daytime hours for all 4 slots."""
    now = base_utc or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    anchor = next_israel_daytime_utc(now)
    schedule: dict[tuple[str, str], str] = {}
    for pair, offset_hours in STAGGER_HOURS.items():
        slot_time = next_israel_daytime_utc(anchor + timedelta(hours=offset_hours))
        schedule[pair] = slot_time.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return schedule


def is_slot_due(
    slot_entry: dict[str, Any],
    *,
    now_utc: datetime | None = None,
    ignore_schedule: bool = False,
) -> tuple[bool, str]:
    """Check whether a planned/failed slot is ready to run now."""
    now = now_utc or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    state = str(slot_entry.get("state") or "qa_pending")
    if state == "public_verified":
        return False, "already_verified"
    if state in {"submission_unknown", "review_required"}:
        return False, "reconciliation_required"
    attempts = int(slot_entry.get("attempts") or 0)
    if attempts >= MAX_SLOT_ATTEMPTS:
        return False, "max_attempts_reached"

    last_attempt = str(slot_entry.get("last_attempt_at") or "").strip()
    if last_attempt and not ignore_schedule:
        try:
            prev = datetime.fromisoformat(last_attempt.replace("Z", "+00:00"))
            if (now - prev).total_seconds() < RETRY_COOLDOWN_MINUTES * 60:
                return False, "retry_cooldown_active"
        except ValueError:
            pass

    scheduled_for = str(slot_entry.get("scheduled_for_utc") or "").strip()
    if scheduled_for and not ignore_schedule:
        try:
            due_at = datetime.fromisoformat(scheduled_for.replace("Z", "+00:00"))
            if now < due_at:
                return False, f"scheduled_for:{scheduled_for}"
        except ValueError:
            pass
    return True, "due"


def build_hebrew_caption(post: dict[str, Any], *, platform: str, kind: str) -> str:
    """Build a clean, readable Hebrew organic caption tailored to platform & kind."""
    slug = str(post.get("slug") or post.get("id") or "").strip()
    title = str(post.get("title") or "").strip()
    excerpt = str(post.get("excerpt") or "").strip()
    short_hook = str(post.get("shortHook") or "").strip()
    category = str(post.get("category") or "").strip()
    article_url = f"{BRAND_URL}/blog/{slug}"
    hashtags = " ".join(CATEGORY_HASHTAGS.get(category, ("#ייעוץזוגי", "#הדרכתהורים", "#שירהסהרוני", "#קשר")))

    if kind == "reel":
        lead = short_hook or excerpt or title
        if platform == "facebook":
            body = (
                f"{title}\n\n"
                f"{lead}\n\n"
                f"למאמר המלא באתר קשר:\n{article_url}\n\n"
                f"{hashtags}"
            )
        else:
            body = (
                f"{title}\n\n"
                f"{lead}\n\n"
                f"המאמר המלא מחכה לכם באתר קשר (קישור בביו): kesher.saharoni.com\n\n"
                f"{hashtags}"
            )
    else:
        lead = excerpt or title
        if platform == "facebook":
            body = (
                f"{title}\n\n"
                f"{lead}\n\n"
                f"קראו את המדריך המלא באתר קשר:\n{article_url}\n\n"
                f"{hashtags}"
            )
        else:
            body = (
                f"{title}\n\n"
                f"{lead}\n\n"
                f"לקריאת המאמר המלא והכלים המעשיים — היכנסו לקישור בביו או לכתובת kesher.saharoni.com\n\n"
                f"{hashtags}"
            )
    return re.sub(r"\n{3,}", "\n\n", body).strip()


def validate_hebrew_caption(caption: str) -> tuple[bool, list[str]]:
    """Verify caption is readable Hebrew without placeholders or truncation artifacts."""
    errors: list[str] = []
    text = (caption or "").strip()
    if len(text) < 40:
        errors.append("caption_too_short")
    if len(text) > 2100:
        errors.append("caption_too_long")
    if not re.search(r"[\u0590-\u05FF]{6,}", text):
        errors.append("caption_missing_hebrew")
    for bad in ("TODO", "TBD", "None", "{{", "}}", "undefined", "http://"):
        if bad in text:
            errors.append(f"caption_contains_forbidden_token:{bad}")
    return (not errors), errors


def build_verified_receipt_from_catalog(
    slug: str,
    *,
    root: Path | None = None,
    supervisor_report: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Construct a strict canonical receipt from catalog + verified supervisor report."""
    from scripts.kesher_daily_pipeline import source_metadata

    repo_root = root or Path(__file__).resolve().parents[1]
    posts_raw = json.loads((repo_root / "src" / "data" / "posts.json").read_text(encoding="utf-8"))
    posts = posts_raw if isinstance(posts_raw, list) else posts_raw.get("posts", [])
    post = next((p for p in posts if isinstance(p, dict) and (p.get("slug") == slug or p.get("id") == slug)), None)
    if post is None:
        return {"contract_complete": False, "status": "not_found", "slug": slug}

    videos = json.loads((repo_root / "src" / "data" / "articleVideos.json").read_text(encoding="utf-8"))
    vid = videos.get(slug) if isinstance(videos, dict) else {}
    yt_long = str((vid or {}).get("youtubeId") or post.get("youtubeVideoId") or "").strip()
    yt_short = str((vid or {}).get("youtubeShortId") or (vid or {}).get("shortYoutubeId") or post.get("youtubeShortId") or "").strip()
    sha = source_metadata(post)["content_sha256"]

    contract_ok = False
    if isinstance(supervisor_report, dict):
        contract_ok = bool(supervisor_report.get("complete") is True)

    return {
        "contract_complete": contract_ok,
        "status": "success" if contract_ok else "incomplete",
        "action": "daily",
        "stage_only": False,
        "dry_run": False,
        "slug": slug,
        "slot": str(post.get("date") or ""),
        "source_sha256": sha,
        "article_url": f"{BRAND_URL}/blog/{slug}",
        "long_video_url": f"https://www.youtube.com/watch?v={yt_long}" if yt_long else "",
        "short_video_url": f"https://www.youtube.com/shorts/{yt_short}" if yt_short else "",
    }


def plan(
    receipt: dict,
    ledger: dict | None = None,
    *,
    facebook_page_id: str = FACEBOOK_PAGE_ID,
    instagram_username: str = INSTAGRAM_USERNAME,
    base_utc: datetime | None = None,
) -> dict:
    """Create only QA-pending work for a valid live triad, never publish.

    Keys are stable across content revisions. Revisions or uncertain previous
    submissions route to review; the publisher must reconcile them with
    Meta before retrying. This function does not persist or write the ledger.
    """
    result = {"schema": "kesher-social-plan-v1", "publication_enabled": False,
              "status": "blocked", "items": [], "review": []}
    if not complete_receipt(receipt):
        result["reason"] = "canonical_publisher_receipt_required"
        return result
    if ledger is not None and not isinstance(ledger, dict):
        result["reason"] = "invalid_ledger"
        return result
    ledger = ledger or {}
    slug, sha = receipt["slug"], receipt["source_sha256"]
    article, long, short = (receipt[k] for k in
                            ("article_url", "long_video_url", "short_video_url"))
    result.update(slug=slug, source_sha256=sha, article_url=article,
                  long_video_url=long, short_video_url=short)
    destinations = (
        ("facebook", facebook_page_id, "article_post"),
        ("instagram", instagram_username, "article_post"),
        ("facebook", facebook_page_id, "reel"),
        ("instagram", instagram_username, "reel"),
    )
    schedule_map = compute_schedule_slots(base_utc)
    for platform, destination, kind in destinations:
        key = f"{platform}:{destination}:{slug}:{kind}"
        url = article if kind == "article_post" else short
        prior = ledger.get(key)
        if prior is not None:
            if (isinstance(prior, dict) and prior.get("state") == "public_verified"
                    and prior.get("post_id") and prior.get("source_sha256") == sha
                    and prior.get("source_url") == url):
                continue
            if isinstance(prior, dict) and prior.get("state") in {"qa_pending", "scheduled", "failed_retryable"} and prior.get("source_sha256") == sha and prior.get("source_url") == url:
                # Partial-failure recovery: carry forward schedule & attempt count cleanly
                item_schedule = prior.get("scheduled_for_utc") or schedule_map[(platform, kind)]
                attempts = int(prior.get("attempts") or 0)
                last_attempt_at = prior.get("last_attempt_at")
            else:
                result["review"].append({"key": key, "reason": "reconcile_prior_or_revision"})
                continue
        else:
            item_schedule = schedule_map[(platform, kind)]
            attempts = 0
            last_attempt_at = None

        item = {"key": key, "platform": platform, "destination": destination,
                "kind": kind, "source_sha256": sha, "source_url": url,
                "article_url": article, "brand_url": BRAND_URL,
                "scheduled_for_utc": item_schedule,
                "attempts": attempts,
                "last_attempt_at": last_attempt_at,
                "state": "qa_pending", "publish": False}
        if kind == "reel":
            item.update(target_aspect_ratio="9:16", preferred_dimensions=[1080, 1920],
                        audio="original_hebrew_notebooklm_only",
                        qa_required=["exact_original_asset", "complete_spoken_thought",
                                     "sampled_frames_readable_rtl", "no_landscape_crop",
                                     "native_9_16_safe_zones", "audio_playback",
                                     "destination_preview", "verified_official_account"])
        else:
            item.update(long_video_url=long,
                        target_aspect_ratio="4:5" if platform == "instagram" else "link_preview",
                        qa_required=["canonical_article", "reviewed_platform_caption",
                                     "relevant_visual_or_link_preview",
                                     "verified_official_account"])
        result["items"].append(item)
    result["status"] = ("review_required" if result["review"] else
                        "qa_pending" if result["items"] else "already_verified")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = json.loads(args.receipt.read_text())
        ledger = json.loads(args.ledger.read_text()) if args.ledger else None
        result = plan(receipt, ledger)
    except (OSError, ValueError, TypeError):
        result = {"schema": "kesher-social-plan-v1", "publication_enabled": False,
                  "status": "blocked", "reason": "invalid_or_absent_receipt_or_ledger",
                  "items": [], "review": []}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
