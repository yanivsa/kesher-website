#!/usr/bin/env python3
"""Fail-closed cloud pipeline for Kesher NotebookLM Video Overviews.

This file is the only supported entrypoint for generation, review and upload.
It deliberately creates one Hebrew 16:9 Explainer Video Overview at a time.
Shorts, alternate generators, alternate uploaders and default metadata are not
part of this pipeline.
"""

from __future__ import annotations

import argparse
import base64
import copy
import fcntl
import hashlib
import html
import importlib.metadata
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import requests

PROJECT_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

try:
    from motion_plan_generator import generate_motion_plan
    from kesher_video_enhancement import build_enhancement_manifest, execute_enhancement
    from kesher_free_stock_broll import provider_credit_lines
    from kesher_runtime.verification import VerificationError, match_youtube_metadata, publication_metadata
except ImportError:
    from scripts.motion_plan_generator import generate_motion_plan
    from scripts.kesher_video_enhancement import build_enhancement_manifest, execute_enhancement
    from scripts.kesher_free_stock_broll import provider_credit_lines
    from scripts.kesher_runtime.verification import VerificationError, match_youtube_metadata, publication_metadata

POSTS_FILE = PROJECT_DIR / "src" / "data" / "posts.json"
STATE_DIR = Path(os.environ.get("KESHER_STATE_DIR", PROJECT_DIR / "notebooklm-output" / "cloud"))
STATE_FILE = STATE_DIR / "state.json"
STATE_LOCK_FILE = STATE_FILE.with_name(STATE_FILE.name + ".lock")
NOTEBOOK_ID = os.environ.get("KESHER_NOTEBOOK_ID", "e101e7d7-5305-45b3-a611-21a5475ceb63")
NEW_SOURCE_NOTEBOOK_ID = os.environ.get("KESHER_NEW_SOURCE_NOTEBOOK_ID") or NOTEBOOK_ID
NOTEBOOKLM_BIN = os.environ.get("NOTEBOOKLM_BIN", "notebooklm")
NOTEBOOKLM_REQUIRED_VERSION = "0.8.6"
YOUTUBE_CHANNEL_ID = "UCx5fEFvdVf28HLAR2dFW64Q"
SITE_URL = "https://kesher.saharoni.com"
APPOINTMENT_URL = f"{SITE_URL}/appointment"
PARENTING_COORDINATION_INTAKE_URL = f"{SITE_URL}/contact?service=parenting_coordination"
DISPLAY_URL = "kesher.saharoni.com"
STATE_VERSION = 1
POLL_INTERVAL_SECONDS = 30
ALLOWED_REVIEW = {"approved", "rejected"}
REVIEW_FRAME_COUNT = 8
SIGNATURE_SOURCE = Path("public/images/signature/signature-mask.svg")
SIGNATURE_RUNTIME_NAME = "signature-mask.svg"
SIGNATURE_DURATION_SECONDS = 3.0
FEMALE_PITCH_MIN_HZ = 155.0
VOICE_CONSTRAINT_VERSION = "female-he-v2"
PRODUCTION_CONTRACT_FILE = PROJECT_DIR / "config" / "kesher-production-contract.json"


class PipelineError(RuntimeError):
    pass


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        value = " ".join(data.split())
        if value:
            self.parts.append(value)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def israel_now() -> datetime:
    return datetime.now(ZoneInfo("Asia/Jerusalem"))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def atomic_json_write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with open(temporary, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def _read_state_payload(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        content = path.read_text(encoding="utf-8").strip()
        if not content:
            return None
        payload = json.loads(content)
        if isinstance(payload, dict):
            return payload
    except (OSError, json.JSONDecodeError):
        pass
    return None


def load_state() -> dict[str, Any]:
    if not STATE_FILE.exists():
        return {"version": STATE_VERSION, "items": [], "updated_at": utc_now()}
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError(f"State file is unreadable: {type(exc).__name__}") from exc
    if state.get("version") != STATE_VERSION or not isinstance(state.get("items"), list):
        raise PipelineError("State schema is unsupported")
    return state


def save_state(state: dict[str, Any]) -> None:
    from scripts.kesher_runtime.media_state import CanonicalMediaState
    if isinstance(state, CanonicalMediaState):
        state.persist()
        return

    lock_path = STATE_FILE.with_name(STATE_FILE.name + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            # 1. READ CURRENT STATE (inside lock)
            # Legacy snapshots may be restored by a later controller cycle. A stale
            # snapshot must never erase or decrement an already persisted attempt.
            if STATE_FILE.exists():
                previous = _read_state_payload(STATE_FILE)
                if previous is not None:
                    prev_rev = int(previous.get("state_revision", 1))
                    curr_rev = int(state.get("state_revision", 1))
                    if curr_rev < prev_rev:
                        raise PipelineError(f"STALE_SNAPSHOT_REGRESSION: incoming state_revision {curr_rev} < persisted {prev_rev}")
                    prev_fw = previous.get("fallback_winner")
                    if prev_fw and prev_fw.get("fallback_committed") is True:
                        curr_fw = state.get("fallback_winner")
                        if not curr_fw or curr_fw.get("winner_item_id") != prev_fw.get("winner_item_id"):
                            raise PipelineError(f"STALE_SNAPSHOT_REGRESSION: cannot overwrite committed fallback winner {prev_fw.get('winner_item_id')}")
                    incoming = {row.get('id'): row for row in state.get('items', [])}
                    for prior in previous.get('items', []):
                        attempt = prior.get('fresh_generation_attempt', 1)
                        if type(attempt) is not int or attempt < 1:
                            continue  # release tombstones are not generation attempts
                        current = incoming.get(prior.get('id'))
                        if current is None and (attempt > 1 or prior.get('retry_of')):
                            raise PipelineError('FRESH_GENERATION_ATTEMPT_REGRESSION: receipt missing')
                        if current is not None and (type(current.get('fresh_generation_attempt',1)) is not int or current.get('fresh_generation_attempt',1) < attempt):
                            raise PipelineError('FRESH_GENERATION_ATTEMPT_REGRESSION: stale item')
            # 2. WRITE NEW STATE (inside lock)
            state["updated_at"] = utc_now()
            atomic_json_write(STATE_FILE, state)
        finally:
            try:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass


def clean_article_html(value: str) -> str:
    parser = _TextExtractor()
    parser.feed(value)
    return html.unescape("\n\n".join(parser.parts))


def require_hebrew(value: str, field: str, allow_url: bool = False) -> None:
    checked = value
    if allow_url:
        checked = re.sub(r"https?://\S+", "", checked)
    if re.search(r"[A-Za-z]", checked):
        raise PipelineError(f"{field} contains unsupported Latin text")
    if not re.search(r"[\u0590-\u05ff]", checked):
        raise PipelineError(f"{field} contains no Hebrew")


def require_article_title_hebrew(title: str, post: dict[str, Any]) -> None:
    """Allow one owner-approved SEO proper noun only in one article title.

    The original complete title remains in the canonical source SHA. This
    exception must never flow to article prose, excerpts or media metadata.
    """
    if (post.get("id") == "gta-6-parental-boundaries"
            and (post.get("slug") or post.get("id")) == post.get("id")
            and title.startswith("GTA 6 ")):
        require_hebrew(title[len("GTA 6 "):], "title")
    else:
        require_hebrew(title, "title")


def validate_youtube_description_links(
    description: str,
    canonical_url: str,
    category: str = "",
    *,
    geo_profile: str = "legacy",
) -> None:
    try:
        from youtube_description_validator import validate_youtube_geo_aeo_description
    except ImportError:
        from scripts.youtube_description_validator import validate_youtube_geo_aeo_description

    geo_errors = validate_youtube_geo_aeo_description(
        description,
        kind=geo_profile,
        require_geo_structure=geo_profile != "legacy",
        require_timestamps=False,
        check_buzzwords=geo_profile != "legacy",
    )
    if geo_errors:
        raise PipelineError("YouTube description GEO/AEO validation failed: " + "; ".join(geo_errors))
    lines = [line.strip() for line in str(description).splitlines() if line.strip()]
    if not canonical_url or canonical_url not in lines:
        raise PipelineError("YouTube description is missing the exact article URL")
    if SITE_URL not in lines:
        raise PipelineError("YouTube description is missing the standalone Kesher site URL")
    intake = category == "תיאום הורי"
    required_cta = PARENTING_COORDINATION_INTAKE_URL if intake else APPOINTMENT_URL
    if required_cta not in lines:
        cta_name = "parenting coordination intake URL" if intake else "appointment URL"
        raise PipelineError(f"YouTube description is missing the {cta_name}")


def apply_enhancement_media_credits(item: dict[str, Any]) -> dict[str, Any]:
    """Append provider attribution only when an external stock asset was actually used."""
    metadata = item.get("youtube_metadata")
    if not isinstance(metadata, dict):
        raise PipelineError("YouTube metadata is missing")
    description = str(metadata.get("description") or "").strip()
    for line in provider_credit_lines(item.get("enhancement_assets_used") or []):
        if line not in description:
            description = f"{description}\n\n{line}".strip()
    metadata["description"] = description
    item["youtube_metadata"] = metadata
    return metadata


def media_tags(post: dict[str, Any], field: str, defaults: list[str]) -> list[str]:
    raw = post.get(field)
    if raw is None:
        return list(defaults)
    if not isinstance(raw, list):
        raise PipelineError(f"{field} must be a list")
    tags = list(defaults)
    for value in raw:
        tag = str(value or "").strip()
        if not tag:
            continue
        require_hebrew(tag, field)
        if tag not in tags:
            tags.append(tag)
    return tags


def source_metadata(post: dict[str, Any]) -> dict[str, Any]:
    required = ("id", "title", "date", "category", "excerpt", "content")
    missing = [field for field in required if not str(post.get(field, "")).strip()]
    if missing:
        raise PipelineError(f"Article is missing authoritative fields: {', '.join(missing)}")
    slug = str(post.get("slug") or post["id"]).strip()
    title = str(post["title"]).strip()
    excerpt = clean_article_html(str(post["excerpt"]))
    article_text = clean_article_html(str(post["content"]))
    category = str(post["category"]).strip()
    subcategory = str(post.get("subcategory", "")).strip()
    video_title = str(post.get("videoTitle") or title).strip()
    short_title = str(post.get("shortTitle") or title).strip()
    short_hook = str(post.get("shortHook") or "").strip()
    canonical_url = f"{SITE_URL}/blog/{slug}"
    require_article_title_hebrew(title, post)
    for field, value in (
        ("excerpt", excerpt),
        ("article", article_text),
        ("category", category),
        ("videoTitle", video_title),
        ("shortTitle", short_title),
    ):
        require_hebrew(value, field)
    if subcategory:
        require_hebrew(subcategory, "subcategory")
    if short_hook:
        require_hebrew(short_hook, "shortHook")
    body = "\n\n".join(
        part
        for part in (
            title,
            excerpt,
            article_text,
            f"מקור: {canonical_url}",
        )
        if part
    )
    content_hash = sha256_text(body)
    tags = [category]
    if subcategory and subcategory not in tags:
        tags.append(subcategory)
    for tag in tags:
        require_hebrew(tag, "tag")
    video_tags = media_tags(post, "videoTags", tags)
    short_tags = media_tags(post, "shortTags", tags)
    intake = category == "תיאום הורי"
    cta_label = "לבירור התאמה ראשוני" if intake else "לתיאום פגישה"
    cta_url = PARENTING_COORDINATION_INTAKE_URL if intake else APPOINTMENT_URL
    description = (
        f"{excerpt}\n\nלקריאת המאמר המלא:\n{canonical_url}"
        f"\n\nלאתר קשר:\n{SITE_URL}"
        f"\n\n{cta_label}:\n{cta_url}"
    )
    require_hebrew(description, "description", allow_url=True)
    source = {
        "id": str(post["id"]),
        "slug": slug,
        "title": title,
        "date": str(post["date"]),
        "category": category,
        "subcategory": subcategory,
        "excerpt": excerpt,
        "canonical_url": canonical_url,
        "body": body,
        "content_sha256": content_hash,
        "video_title": video_title,
        "short_title": short_title,
        "short_hook": short_hook,
        "youtube_metadata": {
            "title": video_title[:100],
            "description": description,
            "tags": video_tags,
        },
        "short_youtube_metadata": {
            "title": short_title[:100],
            "description": description,
            "tags": short_tags,
        },
    }
    video_geo_description = str(
        post.get("videoGeoDescription") or post.get("video_geo_description") or ""
    ).strip()
    short_geo_description = str(
        post.get("shortGeoDescription") or post.get("short_geo_description") or ""
    ).strip()
    if video_geo_description:
        source["video_geo_description"] = video_geo_description
    if short_geo_description:
        source["short_geo_description"] = short_geo_description
    try:
        source["youtube_metadata"] = publication_metadata(source, "overview")
        source["short_youtube_metadata"] = publication_metadata(source, "short")
    except VerificationError as exc:
        raise PipelineError(str(exc)) from exc
    validate_youtube_description_links(
        source["youtube_metadata"]["description"], canonical_url, category
    )
    validate_youtube_description_links(
        source["short_youtube_metadata"]["description"], canonical_url, category
    )
    require_hebrew(source["youtube_metadata"]["description"], "description", allow_url=True)
    return source


def load_posts() -> list[dict[str, Any]]:
    if not POSTS_FILE.exists():
        raise PipelineError(f"Article source does not exist: {POSTS_FILE}")
    try:
        historical = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
        recent_file = POSTS_FILE.with_name("postsRecent.json")
        recent = json.loads(recent_file.read_text(encoding="utf-8")) if recent_file.exists() else []
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError(f"Article source is unreadable: {type(exc).__name__}") from exc
    return combine_post_catalogs(historical, recent)


def load_targeted_media_posts() -> list[dict[str, Any]]:
    """Extra published topic articles for EXPLICIT media requests only.

    The ordinary automatic FIFO must keep reading posts.json + postsRecent.json.
    Keeping this catalog separate prevents a one-off manual media project from
    reordering the daily production schedule or creating new automatic work.
    """
    catalog = POSTS_FILE.with_name("parentingCoordinationPosts.json")
    if not catalog.exists():
        return []
    try:
        rows = json.loads(catalog.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PipelineError("Targeted parenting-coordination catalog is unreadable") from exc
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise PipelineError("Targeted parenting-coordination catalog must contain article objects")
    seen: set[str] = set()
    for row in rows:
        slug = str(row.get("slug") or row.get("id") or "").strip()
        if not slug or slug in seen or row.get("category") != "תיאום הורי":
            raise PipelineError("Targeted parenting-coordination article identity is invalid or duplicated")
        seen.add(slug)
    return rows


def combine_post_catalogs(historical: Any, recent: Any) -> list[dict[str, Any]]:
    """The shared publication catalog contract for local and exact Git readers."""
    if not isinstance(historical, list) or not isinstance(recent, list):
        raise PipelineError("Article catalogs must contain lists")
    combined = [*recent, *historical]
    seen: set[str] = set()
    for post in combined:
        key = str(post.get("slug") or post.get("id") or "").strip() if isinstance(post, dict) else ""
        if not key:
            raise PipelineError("Article catalog contains an item without identity")
        if key in seen:
            raise PipelineError(f"Duplicate article identity across catalogs: {key}")
        seen.add(key)
    return combined


def select_newest_unused_article(state: dict[str, Any]) -> dict[str, Any]:
    posts = load_posts()
    used_hashes = {item.get("source", {}).get("content_sha256") for item in state["items"]}
    used_slugs = {item.get("source", {}).get("slug") for item in state["items"]}
    today = israel_now().date()
    eligible: list[tuple[date, int, dict[str, Any]]] = []
    for index, post in enumerate(posts):
        try:
            metadata = source_metadata(post)
            published = date.fromisoformat(metadata["date"])
        except (PipelineError, ValueError, TypeError):
            continue
        if published <= today and metadata["content_sha256"] not in used_hashes and metadata["slug"] not in used_slugs:
            eligible.append((published, -index, metadata))
    if not eligible:
        raise PipelineError("No unused published Hebrew article is available")
    eligible.sort(reverse=True, key=lambda row: (row[0], row[1]))
    return eligible[0][2]


def article_by_slug(slug: str) -> dict[str, Any]:
    # Exact targeted requests may use the separate topic catalog. Never add
    # these entries to load_posts(): it owns the daily FIFO selection contract.
    candidates = [
        post for post in [*load_posts(), *load_targeted_media_posts()]
        if str(post.get("slug") or post.get("id") or "").strip() == slug
    ]
    if not candidates:
        raise PipelineError(f"Article with slug {slug} not found")
    if len(candidates) != 1:
        raise PipelineError(f"Duplicate article identity for targeted media: {slug}")
    return source_metadata(candidates[0])


def notebooklm_env() -> dict[str, str]:
    auth_json = os.environ.get("NOTEBOOKLM_AUTH_JSON", "").strip()
    env = os.environ.copy()
    if auth_json:
        try:
            parsed = json.loads(auth_json)
        except json.JSONDecodeError as exc:
            raise PipelineError("NOTEBOOKLM_AUTH_JSON is invalid JSON") from exc
        if not isinstance(parsed, dict) or not isinstance(parsed.get("cookies"), list) or not parsed["cookies"]:
            raise PipelineError("NOTEBOOKLM_AUTH_JSON is not a nonempty storage-state object")
        env["NOTEBOOKLM_AUTH_JSON"] = auth_json
    else:
        notebooklm_home = Path(env.get("NOTEBOOKLM_HOME", Path.home() / ".notebooklm"))
        storage_path = notebooklm_home / "profiles" / "default" / "storage_state.json"
        if not storage_path.is_file():
            raise PipelineError("NotebookLM auth storage is missing")
        try:
            parsed = json.loads(storage_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise PipelineError("NotebookLM auth storage is invalid JSON") from exc
        if not isinstance(parsed, dict) or not isinstance(parsed.get("cookies"), list) or not parsed["cookies"]:
            raise PipelineError("NotebookLM auth storage is not a nonempty storage-state object")
    env["NOTEBOOKLM_NOTEBOOK"] = NOTEBOOK_ID
    return env


def run_notebooklm(arguments: list[str], timeout: int = 180) -> dict[str, Any]:
    command = [NOTEBOOKLM_BIN, *arguments, "--json"]
    try:
        result = subprocess.run(
            command,
            env=notebooklm_env(),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise PipelineError("notebooklm CLI is not installed") from exc
    except subprocess.TimeoutExpired as exc:
        raise PipelineError(f"NotebookLM command timed out: {' '.join(arguments[:2])}") from exc
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        payload = {}
    if result.returncode != 0:
        error_type = nested_identifier(payload, ("error_type", "type")) or "NotebookLMCommandError"
        message = nested_identifier(payload, ("error", "message")) or "command failed"
        message = re.sub(r"https://accounts\.google\.com/\S+", "Google sign-in redirect", str(message))
        raise PipelineError(f"{error_type}: {message[:300]}")
    if not isinstance(payload, dict):
        raise PipelineError("NotebookLM returned non-object JSON")
    return payload


def nested_identifier(payload: Any, keys: tuple[str, ...]) -> str | None:
    if isinstance(payload, dict):
        for key in keys:
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        for value in payload.values():
            found = nested_identifier(value, keys)
            if found:
                return found
    elif isinstance(payload, list):
        for value in payload:
            found = nested_identifier(value, keys)
            if found:
                return found
    return None


def prune_notebooklm_sources(notebook_id: str, keep_count: int = 35) -> None:
    """Ensure NotebookLM notebook does not exceed Google's hard 50-source quota."""
    try:
        payload = run_notebooklm(["source", "list", "--notebook", notebook_id], timeout=120)
        sources = payload.get("sources") if isinstance(payload, dict) else None
        if not isinstance(sources, list) or len(sources) <= keep_count:
            return
        excess = len(sources) - keep_count
        print(f"NOTEBOOKLM_CAPACITY_MANAGEMENT: total_sources={len(sources)} pruning_excess={excess}")
        for src in sources[:excess]:
            sid = src.get("id") or src.get("source_id")
            if not sid:
                continue
            try:
                run_notebooklm(["source", "delete", sid, "-y", "--notebook", notebook_id], timeout=60)
                print(f"NOTEBOOKLM_PRUNED_SOURCE: source_id={sid}")
            except Exception as err:
                print(f"WARN: failed to delete source {sid}: {err}")
    except Exception as exc:
        print(f"WARN: prune_notebooklm_sources failed: {exc}")


def auth_preflight() -> dict[str, Any]:
    try:
        version = importlib.metadata.version("notebooklm-py")
    except importlib.metadata.PackageNotFoundError as exc:
        raise PipelineError("notebooklm-py is not installed") from exc
    if version != NOTEBOOKLM_REQUIRED_VERSION:
        raise PipelineError(f"notebooklm-py must be {NOTEBOOKLM_REQUIRED_VERSION}, got {version}")
    payload = run_notebooklm(["auth", "check", "--test"], timeout=120)
    checks = payload.get("checks") or {}
    if payload.get("status") != "ok" or checks.get("token_fetch") is not True:
        raise PipelineError("NotebookLM authentication network test failed")
    return {"package_version": version, "auth_status": "ok", "token_fetch": True}


def generation_prompt(source: dict[str, Any]) -> str:
    video_topic = str(source.get("video_title") or source["title"]).strip()
    prompt = (
        "חובה: כל הקריינות, מתחילת הסרטון ועד סופו, בקול נשי בלבד. אין להשתמש בקול גברי, "
        "אין להחליף בין דוברים, ואין להשתמש בקול ניטרלי או דו-קולי. "
        "הקול צריך להישמע כאישה ישראלית בוגרת, טבעית, חמה, ברורה ומקצועית. "
        "אם אין אפשרות להבטיח קול נשי — אל תפיק תוצר. "
        "צור סקירת וידאו מסוג הסבר, בעברית טבעית בלבד, המבוססת אך ורק על המקור שנבחר. "
        "אורך היעד הוא בין תשעים למאה ושמונים שניות, ביחס אופקי טבעי של שש עשרה לתשע. "
        "תזכורת מחייבת: הקריינות כולה בקול נשי ישראלי בלבד. "
        "הקריינות כולה תהיה תמציתית ותכיל לכל היותר מאתיים ושישים מילים. "
        "הצג רעיון מרכזי אחד, דוגמה ביתית מוחשית ופעולה אחת שאפשר לנסות. "
        "אל תערבב בין הורות לזוגיות אם המקור עוסק רק באחד מהם. "
        "אין להוסיף טענות, תארים מקצועיים, אבחנות או הבטחות שאינם כתובים במקור. "
        "כל קריינות או טקסט חזותי יהיו בעברית תקינה. אין להשתמש באנגלית, בג׳יבריש, "
        "בשקופיות, בכרטיסיות מידע, בטבלאות או בתרשימים. העדף סיפור חזותי רציף וברור. "
        "אין ליצור כותרת ליוטיוב, תיאור ליוטיוב או תגיות בתוך הסרטון. "
        f"הנושא המדויק הוא: {video_topic}"
    )
    require_hebrew(prompt, "generation prompt")
    return prompt


def is_recovery_mode() -> bool:
    if (os.environ.get("KESHER_RECOVERY_MODE") or "").lower().strip() in {"true", "1", "yes"}:
        return True
    if (os.environ.get("OPERATION") or "").lower().strip() in {"recovery", "reconcile"}:
        return True
    return False


def new_item(source: dict[str, Any]) -> dict[str, Any]:
    if is_recovery_mode():
        raise PipelineError("RECOVERY_MODE_VIOLATION: new_item forbidden in same-identity recovery mode")
    stamp = israel_now().strftime("%Y%m%d-%H%M%S")
    return {
        "id": f"video-{stamp}-{source['content_sha256'][:10]}",
        "type": "video_overview",
        "voice_constraint_version": VOICE_CONSTRAINT_VERSION,
        "fresh_generation_attempt": 1,
        "israel_date": israel_now().date().isoformat(),
        "status": "source_selected",
        "source": {key: value for key, value in source.items() if key != "body"},
        "youtube_metadata": source["youtube_metadata"],
        "notebook_id": NEW_SOURCE_NOTEBOOK_ID,
        "source_id": None,
        "task_id": None,
        "artifact_id": None,
        "raw_mp4": None,
        "final_mp4": None,
        "visual_review_path": None,
        "manifest_path": None,
        "technical_verified": False,
        "visual_review_status": "pending",
        "semantic_review_status": "pending",
        "metadata_review_status": "pending",
        "review_notes": {
            "technical": "",
            "visual": "ממתין לבדיקת שמונת הפריימים בפועל",
            "semantic": "ממתין להשוואת הווידאו והמקור למטא־דאטה",
            "metadata": "ממתין לאימות עברית ותמיכה מלאה במקור",
        },
        "uploaded": False,
        "created_at": utc_now(),
        "updated_at": utc_now(),
    }


def existing_item(state: dict[str, Any], item_id: str | None = None,
                  slug: str | None = None, content_sha256: str | None = None,
                  *, kind: str | None = None, generation_attempt: int | None = None) -> dict[str, Any]:
    from scripts.kesher_runtime.media_state import CanonicalMediaState, exact_item
    from scripts.kesher_runtime.state import StateInvalid
    target_id = (item_id or os.environ.get("TARGET_ITEM_ID") or "").strip()
    target_slug = (slug or os.environ.get("TARGET_SLUG") or os.environ.get("DERIVE_SLUG") or "").strip()
    target_sha = (content_sha256 or os.environ.get("TARGET_CONTENT_SHA256") or "").strip()
    requested_attempt = os.environ.get("TARGET_GENERATION_ATTEMPT", "").strip()
    if generation_attempt is None and requested_attempt:
        if not requested_attempt.isdecimal() or int(requested_attempt) < 1:
            raise PipelineError('EXACT_MEDIA_IDENTITY_MISMATCH: invalid generation attempt')
        generation_attempt = int(requested_attempt)
    if isinstance(state, CanonicalMediaState):
        kind = kind or state.context.target.kind
        target_slug = target_slug or state.context.target.source.slug
        target_sha = target_sha or state.context.target.source.content_sha256
    else:
        env_mode = os.environ.get("KESHER_MEDIA_MODE")
        if kind is None and env_mode:
            kind = {"article_short": "short", "video_overview": "overview"}.get(env_mode)
        if kind is None and target_id and isinstance(state.get("items"), list):
            matches = [i for i in state["items"] if isinstance(i, dict) and str(i.get("id") or "").strip() == target_id]
            if len(matches) == 1:
                kind = {"article_short": "short", "video_overview": "overview"}.get(matches[0].get("type"))
        kind = kind or "overview"
    try:
        return exact_item(state, target_id, slug=target_slug, content_sha256=target_sha,
                          kind=kind, generation_attempt=generation_attempt)
    except StateInvalid as exc:
        raise PipelineError(str(exc)) from exc


def active_item(
    state: dict[str, Any],
    slug: str | None = None,
    item_id: str | None = None,
) -> dict[str, Any] | None:
    target_slug = (slug or os.environ.get("TARGET_SLUG") or os.environ.get("DERIVE_SLUG") or "").strip()
    target_item_id = (item_id or os.environ.get("TARGET_ITEM_ID") or "").strip()
    if target_item_id:
        # Missing/terminal exact items may never fall through to new generation.
        return existing_item(state, target_item_id, target_slug)
    target_sha = os.environ.get("TARGET_CONTENT_SHA256", "").strip() if target_slug else ""

    def targets_requested_revision(item: dict[str, Any]) -> bool:
        source = item.get("source") or {}
        if target_slug and source.get("slug") != target_slug:
            return False
        # A legacy item without a recorded hash remains ambiguous and must
        # stop exact selection. An item with a known different hash is separate.
        return not target_sha or source.get("content_sha256") in (None, "", target_sha)

    active_statuses = {"source_selected", "source_added", "generating", "downloaded", "pending_review", "approved", "uploading"}
    media_type = os.environ.get("KESHER_MEDIA_MODE") or "video_overview"
    if media_type not in {'video_overview', 'article_short'}:
        raise PipelineError('EXACT_MEDIA_IDENTITY_MISMATCH: unknown media kind')
    if any(not item.get('uploaded') and item.get('status') in active_statuses
           and item.get('type') not in {'video_overview', 'article_short'}
           and targets_requested_revision(item)
           for item in state['items']):
        raise PipelineError('EXACT_MEDIA_IDENTITY_MISMATCH: unclassified active artifact; refusing duplicate generation')
    matches = [
        item for item in state["items"]
        if item.get("type") == media_type and not item.get("uploaded") and (
            item.get("status") in active_statuses
            or (item.get("status") == "rejected" and item.get("technical_verified") is True)
        )
        and targets_requested_revision(item)
    ]
    if len(matches) > 1:
        raise PipelineError("More than one active video exists; EXACT_MEDIA_ITEM_ID_REQUIRED: supply the initiating item ID")
    return existing_item(state, matches[0]['id'], target_slug) if matches else None


def export_item_target(item: dict[str, Any]) -> None:
    # Export the creation/resume result for later workflow steps, not a list query.
    from scripts.kesher_video_reconcile import export_target
    export_target(item)


def article_body_for_item(item: dict[str, Any]) -> str:
    # Reuse the exact same published-source resolver as the selector and
    # reconciliation stages. A target from a separate editorial catalog must
    # not disappear between source selection and NotebookLM source creation.
    target_slug = str(item.get("source", {}).get("slug") or item.get("source", {}).get("id") or "").strip()
    try:
        source = article_by_slug(target_slug)
    except PipelineError as exc:
        if str(exc) == f"Article with slug {target_slug} not found":
            raise PipelineError("Selected article no longer exists") from exc
        raise
    if source["content_sha256"] != item["source"]["content_sha256"]:
        raise PipelineError("Article content changed after selection")
    return source["body"]


def reconcile_legacy_effect(
    state: dict[str, Any],
    item: dict[str, Any],
    name: str,
    entry: dict[str, Any],
    request: dict[str, Any],
) -> dict[str, Any] | None:
    """Reconcile an uncertain external effect without creating duplicate external mutations."""
    if name == "provider_source":
        source_id = item.get("source_id")
        if source_id:
            return {"source_id": source_id}
        return None
    if name == "provider_generation":
        task_id = item.get("task_id") or item.get("artifact_id")
        if task_id:
            return {"task_id": task_id, "artifact_id": task_id}
        return None
    if name == "youtube_session":
        session_uri = item.get("upload_session_uri") or (entry.get("receipt") or {}).get("location")
        if session_uri:
            return {"location": session_uri}
        return None
    if name == "youtube_upload_bytes":
        video_id = item.get("youtube_id")
        if video_id:
            return {"video_id": video_id}
        session_uri = item.get("upload_session_uri") or (entry.get("request") or {}).get("session_uri")
        total = (entry.get("request") or {}).get("size")
        token = (entry.get("request") or {}).get("token")
        if not token:
            try:
                token = youtube_access_token()
            except Exception:
                token = None
        if session_uri and total and token:
            try:
                resumed = resume_upload_status(session_uri, token, total)
                if resumed.get("video_id"):
                    return {"video_id": resumed["video_id"]}
            except Exception:
                pass
        return None
    return None


MEDIA_INTENT_REF = os.environ.get("KESHER_MEDIA_INTENT_REF", "automation-state")
_REMOTE_MEDIA_INTENT_STORE: dict[str, dict[str, Any]] = {}


def _load_remote_media_intent(item_id: str, name: str) -> dict[str, Any] | None:
    if not item_id or not name:
        return None
    key = f"{item_id}:{name}"
    if key in _REMOTE_MEDIA_INTENT_STORE:
        return copy.deepcopy(_REMOTE_MEDIA_INTENT_STORE[key])

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY", "yanivsa/kesher-website")
    if not token:
        return None

    path = f".kesher-media-intents/{item_id}/{name}.json"
    quoted = urllib.parse.quote(path, safe="/")
    url = f"https://api.github.com/repos/{repo}/contents/{quoted}?ref={MEDIA_INTENT_REF}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "Kesher-Media-Intent",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = base64.b64decode(data.get("content", "")).decode("utf-8")
            return json.loads(content)
    except Exception:
        return None


def _persist_remote_media_intent(item_id: str, name: str, entry: dict[str, Any]) -> None:
    if not item_id or not name or not entry:
        return
    key = f"{item_id}:{name}"
    _REMOTE_MEDIA_INTENT_STORE[key] = copy.deepcopy(entry)

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY", "yanivsa/kesher-website")
    if not token:
        return

    path = f".kesher-media-intents/{item_id}/{name}.json"
    quoted = urllib.parse.quote(path, safe="/")
    url = f"https://api.github.com/repos/{repo}/contents/{quoted}?ref={MEDIA_INTENT_REF}"
    req_get = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "Kesher-Media-Intent",
        },
    )
    existing_sha = None
    try:
        with urllib.request.urlopen(req_get, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            existing_sha = data.get("sha")
    except Exception:
        existing_sha = None

    body = {
        "message": f"state: media write-ahead intent {item_id} {name} {entry.get('status')} [skip ci]",
        "content": base64.b64encode(
            (json.dumps(entry, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        ).decode("ascii"),
        "branch": MEDIA_INTENT_REF,
    }
    if existing_sha:
        body["sha"] = existing_sha

    put_url = f"https://api.github.com/repos/{repo}/contents/{quoted}"
    req_put = urllib.request.Request(
        put_url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github.v3+json",
            "Content-Type": "application/json",
            "User-Agent": "Kesher-Media-Intent",
        },
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req_put, timeout=15) as resp:
            pass
    except Exception:
        pass


def _confirmed_youtube_quota_rejection(name: str, error: str) -> bool:
    if name != "youtube_session":
        return False
    return bool(re.match(
        r"^YouTube resumable session creation failed with HTTP (?:400 \(reason=uploadLimitExceeded|403 \(reason=quotaExceeded)(?:[;)])",
        error,
    ))


def legacy_external_effect(
    state: dict[str, Any],
    item: dict[str, Any],
    name: str,
    request: dict[str, Any],
    create_func: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    """Persist intent, execute once, persist receipt before item mutation for Schema-5 legacy path.

    Prevents duplicate generation/upload and budget divergence if the process crashes
    after external acceptance but before state save.
    """
    item_id = str(item.get("id") or "")
    effects = item.setdefault("external_effects", {})
    entry = effects.get(name)
    if not entry and item_id:
        remote_entry = _load_remote_media_intent(item_id, name)
        if isinstance(remote_entry, dict) and remote_entry.get("status"):
            effects[name] = remote_entry
            entry = remote_entry

    if entry:
        if entry.get("status") == "failed" and entry.get("request") != request:
            raise PipelineError(f"EXTERNAL_EFFECT_REQUEST_MISMATCH: {name}")
        if entry.get("status") == "completed" and entry.get("receipt"):
            if entry.get("request") != request:
                raise PipelineError(f"EXTERNAL_EFFECT_REQUEST_MISMATCH: {name}")
            return copy.deepcopy(entry["receipt"])
        known_rejection = entry.get("status") == "failed" and _confirmed_youtube_quota_rejection(
            name, str(entry.get("error") or "")
        )
        if entry.get("status") in {"intent", "failed"} and not known_rejection:
            if entry.get("request") != request:
                raise PipelineError(f"EXTERNAL_EFFECT_REQUEST_MISMATCH: {name}")
            reconciled = reconcile_legacy_effect(state, item, name, entry, request)
            if reconciled is not None:
                entry["status"] = "completed"
                entry["receipt"] = copy.deepcopy(reconciled)
                entry["reconciled_at"] = utc_now()
                save_state(state)
                _persist_remote_media_intent(item_id, name, entry)
                return copy.deepcopy(reconciled)
            raise PipelineError(
                f"EXTERNAL_RESULT_UNCERTAIN: cannot prove whether {name} completed externally; refusing second mutation"
            )

    # Persist intent before calling external provider (write-ahead)
    effects[name] = {
        "status": "intent",
        "request": copy.deepcopy(request),
        "started_at": utc_now(),
    }
    save_state(state)
    _persist_remote_media_intent(item_id, name, effects[name])

    try:
        receipt = create_func()
    except Exception as exc:
        message = str(exc)
        known_rejection = _confirmed_youtube_quota_rejection(name, message)
        effects[name]["status"] = "failed" if known_rejection else "intent"
        effects[name]["error"] = message
        save_state(state)
        _persist_remote_media_intent(item_id, name, effects[name])
        raise

    effects[name]["status"] = "completed"
    effects[name]["receipt"] = copy.deepcopy(receipt)
    effects[name]["completed_at"] = utc_now()
    save_state(state)
    _persist_remote_media_intent(item_id, name, effects[name])
    return receipt


def _authorize_exact_recovery_provider_advance(item: dict[str, Any], stage: str) -> None:
    if not is_recovery_mode():
        return
    target_item_id = (os.environ.get("TARGET_ITEM_ID") or "").strip()
    target_slug = (os.environ.get("TARGET_SLUG") or os.environ.get("DERIVE_SLUG") or "").strip()
    target_sha = (os.environ.get("TARGET_CONTENT_SHA256") or "").strip()
    source = item.get("source") or {}
    if not target_item_id or not target_slug or not target_sha:
        raise PipelineError("RECOVERY_MODE_VIOLATION: exact recovery identity is incomplete")
    if str(item.get("id") or "").strip() != target_item_id:
        raise PipelineError("RECOVERY_MODE_VIOLATION: recovery item mismatch")
    if str(source.get("slug") or "").strip() != target_slug:
        raise PipelineError("RECOVERY_MODE_VIOLATION: recovery slug mismatch")
    if str(source.get("content_sha256") or "").strip() != target_sha:
        raise PipelineError("RECOVERY_MODE_VIOLATION: recovery content hash mismatch")
    if stage == "source":
        if item.get("status") != "source_selected":
            raise PipelineError("RECOVERY_MODE_VIOLATION: source creation requires source_selected")
        if item.get("source_id") or item.get("task_id") or item.get("artifact_id"):
            raise PipelineError("RECOVERY_MODE_VIOLATION: provider identifiers already exist before source recovery")
    elif stage == "generation":
        if item.get("status") != "source_added" or not item.get("source_id"):
            raise PipelineError("RECOVERY_MODE_VIOLATION: generation recovery requires one bound source")
        if item.get("task_id") or item.get("artifact_id"):
            raise PipelineError("RECOVERY_MODE_VIOLATION: provider generation identifier already exists")
    else:
        raise PipelineError("RECOVERY_MODE_VIOLATION: unknown recovery provider stage")


def add_source(state: dict[str, Any], item: dict[str, Any], *, allow_exact_recovery: bool = False) -> None:
    if is_recovery_mode():
        if not allow_exact_recovery:
            raise PipelineError("RECOVERY_MODE_VIOLATION: add_source forbidden without exact recovery authorization")
        _authorize_exact_recovery_provider_advance(item, "source")
    from scripts.kesher_runtime.media_state import CanonicalMediaState
    from scripts.kesher_runtime.legacy_retirement import media_mutation
    media_mutation(state)
    body = article_body_for_item(item)
    title = item["source"]["title"]
    if isinstance(state, CanonicalMediaState):
        title = f"kesher:{state.context.target.key}:{item.get('fresh_generation_attempt', 1)}"

    notebook_id = item.get("notebook_id") or NOTEBOOK_ID
    if notebook_id != NEW_SOURCE_NOTEBOOK_ID and not isinstance(state, CanonicalMediaState):
        effect = (item.get("external_effects") or {}).get("provider_source")
        if not effect and item.get("id"):
            effect = _load_remote_media_intent(item["id"], "provider_source")
        if not any(item.get(key) for key in ("source_id", "task_id", "artifact_id")):
            if not effect:
                notebook_id = NEW_SOURCE_NOTEBOOK_ID
            else:
                # An unfinished or completed write belongs to the notebook
                # recorded in its intent, including after a runner restart.
                notebook_id = (effect.get("request") or {}).get("notebook_id") or notebook_id

    def create_source():
        payload = run_notebooklm(
            ["source", "add", body, "--type", "text", "--title", title, "--notebook", notebook_id],
            timeout=180,
        )
        source_id = nested_identifier(payload, ("source_id", "sourceId", "id"))
        if not source_id:
            raise PipelineError("NotebookLM source add returned no source ID")
        return {"source_id": source_id}

    request = {"notebook_id": notebook_id, "title": title, "body_sha256": sha256_text(body),
               "body_normalized_sha256": sha256_text(' '.join(body.split()))}
    if isinstance(state, CanonicalMediaState):
        receipt = state.external('provider_source', request, create_source)
    else:
        receipt = legacy_external_effect(state, item, 'provider_source', request, create_source)
    source_id = receipt["source_id"]
    item["notebook_id"] = notebook_id
    item["source_id"] = source_id
    item["status"] = "source_added"
    item["updated_at"] = utc_now()
    save_state(state)
    print(f"SOURCE_ADDED item={item['id']} source_id={source_id}")


def start_generation(state: dict[str, Any], item: dict[str, Any], *, allow_exact_recovery: bool = False) -> None:
    if is_recovery_mode():
        if not allow_exact_recovery:
            raise PipelineError("RECOVERY_MODE_VIOLATION: start_generation forbidden without exact recovery authorization")
        _authorize_exact_recovery_provider_advance(item, "generation")
    from scripts.kesher_runtime.media_state import CanonicalMediaState
    from scripts.kesher_runtime.legacy_retirement import media_mutation
    media_mutation(state)
    from scripts.kesher_runtime.provider import bind_generation_prompt
    prompt_path = STATE_DIR / f"{item['id']}-prompt-he.txt"
    prompt = bind_generation_prompt(state, item, generation_prompt(item["source"]), 'explainer')
    prompt_path.write_text(prompt, encoding="utf-8")
    def create_generation():
        payload = run_notebooklm(
            [
                "generate", "video", "--prompt-file", str(prompt_path), "--notebook", item.get("notebook_id") or NOTEBOOK_ID,
                "--source", item["source_id"], "--format", "explainer", "--style", "auto",
                "--language", "he", "--no-wait",
            ],
            timeout=180,
        )
        task_id = nested_identifier(payload, ("task_id", "taskId", "artifact_id", "id"))
        if not task_id:
            raise PipelineError("NotebookLM generation returned no task ID")
        return {"task_id": task_id, "artifact_id": task_id}

    request = {"notebook_id": item.get("notebook_id") or NOTEBOOK_ID, "source_id": item["source_id"], "format": "explainer",
               "style": "auto", "language": "he", "prompt_sha256": sha256_text(prompt), "prompt": prompt}
    if isinstance(state, CanonicalMediaState):
        receipt = state.external('provider_generation', request, create_generation)
    else:
        receipt = legacy_external_effect(state, item, 'provider_generation', request, create_generation)
    task_id = receipt["task_id"]
    item["task_id"] = task_id
    item["artifact_id"] = task_id
    item["generation_prompt"] = prompt
    item["generation_prompt_sha256"] = sha256_text(prompt)
    item["voice_constraint_version"] = VOICE_CONSTRAINT_VERSION
    item["status"] = "generating"
    item["generation_started_at"] = utc_now()
    item["updated_at"] = utc_now()
    save_state(state)
    print(f"GENERATION_STARTED item={item['id']} task_id={task_id}")


def artifact_status(payload: dict[str, Any]) -> str:
    value = nested_identifier(payload, ("status", "state", "generation_status"))
    return (value or "unknown").lower().replace(" ", "_")


def wait_for_generation(state: dict[str, Any], item: dict[str, Any], max_wait_seconds: int) -> bool:
    deadline = time.monotonic() + max(0, max_wait_seconds)
    while True:
        try:
            payload = run_notebooklm(["artifact", "poll", item["task_id"], "--notebook", item.get("notebook_id") or NOTEBOOK_ID], timeout=120)
        except PipelineError as exc:
            msg = str(exc).lower()
            if any(term in msg for term in ("network error", "timed out", "connection reset", "502", "503", "504", "request timed out")):
                print(f"POLL_TRANSIENT_NETWORK_RETRY item={item.get('id')} error={exc}")
                if time.monotonic() >= deadline:
                    print(f"GENERATION_PENDING item={item.get('id')} deadline_reached=True")
                    return False
                time.sleep(min(POLL_INTERVAL_SECONDS, max(2, int(deadline - time.monotonic()))))
                continue
            raise
        status = artifact_status(payload)
        item["last_provider_status"] = status
        item["last_polled_at"] = utc_now()
        item["updated_at"] = utc_now()
        save_state(state)
        if status in {"completed", "complete", "ready", "succeeded", "success"}:
            return True
        if status in {"failed", "error", "cancelled", "canceled", "rejected"}:
            item["status"] = "rejected"
            item["rejection_reason"] = f"NotebookLM generation ended with {status}"
            save_state(state)
            raise PipelineError(item["rejection_reason"])
        if time.monotonic() >= deadline:
            print(f"GENERATION_PENDING item={item['id']} provider_status={status}")
            return False
        time.sleep(min(POLL_INTERVAL_SECONDS, max(1, int(deadline - time.monotonic()))))


def download_artifact(state: dict[str, Any], item: dict[str, Any]) -> Path:
    raw_path = STATE_DIR / f"{item['id']}-notebooklm.mp4"
    if raw_path.exists() and raw_path.stat().st_size > 0:
        return raw_path
    last_err: Exception | None = None
    for attempt in range(1, 4):
        try:
            run_notebooklm(
                ["download", "video", str(raw_path), "--notebook", item.get("notebook_id") or NOTEBOOK_ID, "--artifact", item["artifact_id"], "--force"],
                timeout=900,
            )
            if raw_path.exists() and raw_path.stat().st_size >= 1024:
                break
        except PipelineError as exc:
            last_err = exc
            if attempt < 3:
                time.sleep(5 * attempt)
                continue
            raise
    if not raw_path.exists() or raw_path.stat().st_size < 1024:
        raise PipelineError(f"NotebookLM download did not produce a usable MP4: {last_err or 'file missing or empty'}")
    item["raw_mp4"] = raw_path.name
    item["raw_sha256"] = sha256_file(raw_path)
    item["status"] = "downloaded"
    item["downloaded_at"] = utc_now()
    item["updated_at"] = utc_now()
    save_state(state)
    return raw_path


def ffprobe(path: Path) -> dict[str, Any]:
    command = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,width,height,duration:format=duration,format_name",
        "-of", "json", str(path),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
    if result.returncode != 0:
        raise PipelineError("ffprobe could not inspect the MP4")
    payload = json.loads(result.stdout)
    streams = payload.get("streams") or []
    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
    if not video_streams:
        raise PipelineError("MP4 has no video stream")
    if not audio_streams:
        raise PipelineError("MP4 has no audio stream")
    stream = video_streams[0]
    duration = float(stream.get("duration") or payload.get("format", {}).get("duration") or 0)
    return {
        "codec": stream.get("codec_name"),
        "audio_codec": audio_streams[0].get("codec_name"),
        "width": int(stream.get("width") or 0),
        "height": int(stream.get("height") or 0),
        "duration": round(duration, 3),
        "format": payload.get("format", {}).get("format_name"),
    }


def transcribe_hebrew(video_path: Path, item: dict[str, Any]) -> Path:
    transcript_path = STATE_DIR / f"{item['id']}-transcript-he.txt"
    if transcript_path.exists() and transcript_path.stat().st_size > 0:
        return transcript_path
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise PipelineError("faster-whisper is required for semantic review evidence") from exc
    model_name = os.environ.get("KESHER_WHISPER_MODEL", "small")
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segments, info = model.transcribe(str(video_path), language="he", vad_filter=True, beam_size=5)
    segment_records = []
    lines = []
    for segment in segments:
        seg_text = segment.text.strip()
        if not seg_text:
            continue
        lines.append(seg_text)
        segment_records.append(
            {
                "start": round(float(getattr(segment, "start", 0.0)), 2),
                "end": round(float(getattr(segment, "end", 0.0)), 2),
                "text": seg_text,
            }
        )
    transcript = "\n".join(lines).strip()
    if not transcript or len(re.findall(r"[\u0590-\u05ff]", transcript)) < 40:
        raise PipelineError("Hebrew transcript is empty or too weak for semantic review")
    if getattr(info, "language", "he") not in {"he", "iw"}:
        raise PipelineError("Transcription did not identify Hebrew narration")
    transcript_path.write_text(transcript + "\n", encoding="utf-8")
    segments_path = STATE_DIR / f"{item['id']}-transcript-he-segments.json"
    atomic_json_write(segments_path, {"segments": segment_records, "language": getattr(info, "language", "he")})
    return transcript_path


def prepare_signature_asset() -> str:
    source = PROJECT_DIR / SIGNATURE_SOURCE
    if not source.is_file() or source.stat().st_size <= 0:
        raise PipelineError(f"Approved signature asset is missing: {source}")
    svg = source.read_text(encoding="utf-8")
    if "<svg" not in svg or "</svg>" not in svg:
        raise PipelineError(f"Approved signature asset is not a valid SVG: {source}")

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    target = STATE_DIR / SIGNATURE_RUNTIME_NAME
    shutil.copyfile(source, target)
    return target.name


def estimate_voice_pitch(media_path: Path) -> float | None:
    """Estimate median fundamental frequency (pitch in Hz) from speech in audio stream."""
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "10", "-t", "30",
        "-i", str(media_path), "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=False, timeout=30)
    except Exception:
        return None
    if proc.returncode != 0 or len(proc.stdout) < 3200:
        return None

    samples = struct.unpack(f"<{len(proc.stdout)//2}h", proc.stdout)
    sr = 16000
    frame_len = 1024
    hop = 512
    pitches: list[float] = []
    min_lag = int(sr / 350)
    max_lag = int(sr / 75)

    for start in range(0, len(samples) - frame_len, hop):
        frame = samples[start : start + frame_len]
        energy = sum(s * s for s in frame) / frame_len
        if energy < 100000:
            continue
        r0 = sum(frame[i] * frame[i] for i in range(frame_len - max_lag))
        if r0 == 0:
            continue
        best_r = 0
        best_lag = 0
        for lag in range(min_lag, max_lag):
            r = sum(frame[i] * frame[i + lag] for i in range(frame_len - lag))
            if r > best_r:
                best_r = r
                best_lag = lag
        if best_r / r0 > 0.45 and best_lag > 0:
            pitches.append(sr / best_lag)

    if not pitches:
        return None
    pitches.sort()
    return pitches[len(pitches) // 2]


def voice_failure_fingerprint(item: dict[str, Any]) -> str:
    prompt_sha = str(item.get("generation_prompt_sha256") or "missing-prompt-sha")
    source_sha = str((item.get("source") or {}).get("content_sha256") or "missing-source-sha")
    return f"wrong_narrator_gender:{prompt_sha}:{source_sha}"


def validate_female_voice(
    media_path: Path,
    item: dict[str, Any] | None = None,
) -> tuple[bool, float | None, str]:
    pitch = estimate_voice_pitch(media_path)
    if pitch is None:
        return False, None, "Voice pitch analysis inconclusive; female Hebrew narration not verified"
    if pitch < FEMALE_PITCH_MIN_HZ:
        return False, pitch, f"Suspected male voice: pitch {pitch:.1f} Hz below {FEMALE_PITCH_MIN_HZ:.0f} Hz screening threshold; Israeli female voice required"
    return True, pitch, f"Voice pitch screening passed ({pitch:.1f} Hz); full audio review still required"


def require_verified_female_narration(item: dict[str, Any], media_path: Path) -> None:
    """Check the exact reviewed approval file from the protected checkout.

    No mutable state flag, pitch estimate or transcript can substitute for a
    full audio review. Reuse the canonical media-quality approval verifier.
    """
    from scripts.kesher_runtime.media_worker import require_owner_media_quality
    from scripts.kesher_runtime.state import StateInvalid

    kind = "short" if item.get("type") == "article_short" else "overview"
    try:
        approval = require_owner_media_quality(item, kind)
    except StateInvalid as exc:
        raise PipelineError(f"FEMALE_NARRATION_QA_PENDING: {exc}") from exc
    review = approval.get("narration") if isinstance(approval, dict) else None
    digest = sha256_file(media_path)
    if (
        not isinstance(review, dict)
        or review.get("status") != "approved"
        or review.get("female_only") is not True
        or review.get("language") != "he-IL"
        or review.get("full_audio_reviewed") is not True
        or not str(item.get("task_id") or "").strip()
        or review.get("task_id") != item.get("task_id")
        or approval.get("final_sha256") != digest
        or item.get("final_sha256") != digest
        or item.get("final_attempt_fallback") is True
        or item.get("voice_gate_waived_after_attempt")
    ):
        raise PipelineError("FEMALE_NARRATION_QA_PENDING: exact full-audio female Hebrew review required")


def _render_context():
    from types import SimpleNamespace
    return SimpleNamespace(PROJECT_DIR=PROJECT_DIR, STATE_DIR=STATE_DIR,
        sha256_file=sha256_file, atomic_json_write=atomic_json_write, PipelineError=PipelineError,
        ffprobe=ffprobe)


def remotion_cache_is_reusable(item: dict[str, Any], output_path: Path) -> bool:
    from scripts.kesher_runtime.render_provenance import render_input_digest
    from scripts.kesher_runtime.output_artifacts import local_file
    from scripts.kesher_e2e_delivery_guard import _signature_verified
    try:
        if item.get("enhancement_status") not in {"enhancement_complete", "enhancement_partial", "enhancement_skipped"}:
            return False
        files = [(output_path, item.get("final_sha256"))]
        for path_key, hash_key in (("raw_mp4", "raw_sha256"), ("motion_plan_path", "motion_plan_sha256"),
                                  ("remotion_props_path", "remotion_props_sha256"),
                                  ("signature_asset", "signature_sha256"),
                                  ("signature_video_path", "signature_video_sha256")):
            files.append((local_file(STATE_DIR, item.get(path_key)), item.get(hash_key)))
        if any(not path.is_file() or path.stat().st_size <= 0 or sha256_file(path) != expected
               for path, expected in files):
            return False
        raw = local_file(STATE_DIR, item["raw_mp4"])
        asset_sha = sha256_file(PROJECT_DIR / SIGNATURE_SOURCE)
        if asset_sha != item.get("signature_sha256") or item.get("render_input_sha256") != render_input_digest(
                _render_context(), raw, item, asset_sha, 'overview'):
            return False
        media = ffprobe(output_path)
        if not _signature_verified(dict(item, media=media)):
            return False
        props = json.loads((STATE_DIR / item["remotion_props_path"]).read_text(encoding="utf-8"))
        plan = json.loads((STATE_DIR / item["motion_plan_path"]).read_text(encoding="utf-8"))
        return bool(props.get("videoSrc") == raw.name and props.get("audioSrc") == raw.name
                    and props.get("durationInFrames") == round(float(item["content_duration_seconds"]) * 30)
                    and props.get("signatureImageSrc") == item["signature_asset"] and props.get("motionPlan") == plan)
    except (OSError, ValueError, TypeError, KeyError, PipelineError):
        return False


def render_remotion_video(raw_path: Path, item: dict[str, Any]) -> Path:
    from scripts.kesher_runtime.render_provenance import record_signature, render_input_digest
    output_path = STATE_DIR / f"{item['id']}-remotion-final.mp4"
    signature_image_src = prepare_signature_asset()
    signature_path = STATE_DIR / signature_image_src
    render_input_sha256 = render_input_digest(_render_context(), raw_path, item, sha256_file(signature_path), 'overview')
    if remotion_cache_is_reusable(item, output_path):
        return output_path
    remotion = PROJECT_DIR / "node_modules" / ".bin" / "remotion"
    if not remotion.is_file():
        raise PipelineError("Remotion dependencies are not installed")
    raw_media = ffprobe(raw_path)
    content_duration_seconds = float(raw_media["duration"])
    duration_frames = round(content_duration_seconds * 30)
    if duration_frames <= 0:
        raise PipelineError("NotebookLM audio duration is invalid for Remotion")
    motion_plan_path = STATE_DIR / f"{item['id']}-motion-plan.json"
    motion_plan = generate_motion_plan(raw_path, motion_plan_path, duration=content_duration_seconds)
    props_path = STATE_DIR / f"{item['id']}-remotion-props.json"

    def renderer(candidate_plan: dict[str, Any], candidate_output: Path) -> None:
        atomic_json_write(
            props_path,
            {
                "videoSrc": raw_path.name,
                "audioSrc": raw_path.name,
                "motionPlan": candidate_plan,
                "durationInFrames": duration_frames,
                "title": item["source"]["title"],
                "category": item["source"]["category"],
                "url": DISPLAY_URL,
                "signatureImageSrc": signature_image_src,
            },
        )
        command = [
            str(remotion), "render", "src/remotion/index.ts", "KesherOverview", str(candidate_output),
            f"--props={props_path}", f"--public-dir={STATE_DIR}", "--codec=h264",
            "--audio-codec=aac", "--concurrency=2", "--timeout=120000",
        ]
        result = subprocess.run(
            command,
            cwd=PROJECT_DIR,
            capture_output=True,
            text=True,
            timeout=3600,
            check=False,
        )
        if result.returncode != 0 or not candidate_output.exists() or candidate_output.stat().st_size < 1024:
            detail = (result.stderr or result.stdout)[-500:]
            raise RuntimeError(f"Remotion visual rebuild failed: {detail}")

    enhancement = execute_enhancement(
        source_path=raw_path,
        output_path=output_path,
        edit_plan=motion_plan,
        renderer=renderer,
        source_publishable=False,
    )
    effective_plan = enhancement["effective_plan"]
    atomic_json_write(motion_plan_path, effective_plan)

    item["visual_pipeline"] = "remotion-v1-notebooklm-audio"
    item["content_duration_seconds"] = round(content_duration_seconds, 3)
    final_media = ffprobe(output_path)
    record_signature(_render_context(), raw_path, output_path, item, signature_path, raw_media, final_media)
    if render_input_sha256 != render_input_digest(_render_context(), raw_path, item, sha256_file(signature_path), 'overview'):
        raise PipelineError("Overview render inputs changed during rendering")
    item["render_input_sha256"] = render_input_sha256
    item["enhancement_status"] = enhancement["enhancement_status"]
    item["enhancement_render_mode"] = enhancement["render_mode"]
    item["enhancement_assets_used"] = enhancement["assets_used"]
    item["enhancement_assets_dropped"] = enhancement["assets_dropped"]
    item["enhancement_fallback_reason"] = enhancement["fallback_reason"]
    item["remotion_props_path"] = props_path.name
    item["remotion_props_sha256"] = sha256_file(props_path)
    item["motion_plan_path"] = motion_plan_path.name
    item["motion_plan_sha256"] = sha256_file(motion_plan_path)
    return output_path


def create_contact_sheet(video_path: Path, item: dict[str, Any], duration: float) -> Path:
    suffix = "-remotion" if item.get("visual_pipeline") == "remotion-v1-notebooklm-audio" else ""
    frame_dir = STATE_DIR / f"{item['id']}{suffix}-frames"
    frame_dir.mkdir(parents=True, exist_ok=True)
    fractions = (0.05, 0.18, 0.31, 0.44, 0.57, 0.70, 0.83, 0.95)
    timestamps = [duration * fraction for fraction in fractions]
    frames: list[Path] = []
    for index, timestamp in enumerate(timestamps, start=1):
        frame = frame_dir / f"frame-{index}.png"
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{timestamp:.3f}",
            "-i", str(video_path), "-frames:v", "1", "-vf", "scale=960:-2", str(frame),
        ]
        result = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
        if result.returncode != 0 or not frame.exists() or frame.stat().st_size == 0:
            raise PipelineError(f"Frame extraction failed for frame {index}")
        frames.append(frame)
    sheet = STATE_DIR / f"{item['id']}{suffix}-visual-review.png"
    filter_complex = (
        "[0:v][1:v][2:v][3:v]hstack=inputs=4[top];"
        "[4:v][5:v][6:v][7:v]hstack=inputs=4[bottom];"
        "[top][bottom]vstack=inputs=2[out]"
    )
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        *sum((["-i", str(frame)] for frame in frames), []),
        "-filter_complex", filter_complex,
        "-map", "[out]", "-frames:v", "1", str(sheet),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    if result.returncode != 0 or not sheet.exists() or sheet.stat().st_size == 0:
        raise PipelineError("Contact-sheet creation failed")
    return sheet


def validate_and_manifest(state: dict[str, Any], item: dict[str, Any], raw_path: Path) -> None:
    slug = str((item.get("source") or {}).get("slug") or "")
    source_hash = str((item.get("source") or {}).get("content_sha256") or "")
    if slug and source_hash:
        authoritative = load_state() if STATE_FILE.is_file() else state
        auth_fw = authoritative.get("fallback_winner")
        if auth_fw and auth_fw.get("slug") == slug and auth_fw.get("content_sha256") == source_hash:
            if auth_fw.get("fallback_committed") is True and auth_fw.get("winner_item_id") != item.get("id"):
                item["status"] = "superseded"
                item["superseded_reason"] = "late_completion_superseded_by_fallback_winner"
                item["upload_eligible"] = False
                item["updated_at"] = utc_now()
                # DO NOT SAVE STALE SNAPSHOT! Raise immediately to protect authoritative disk state!
                raise PipelineError(f"STALE_SNAPSHOT_SUPERSEDED: item {item.get('id')} superseded by fallback winner {auth_fw.get('winner_item_id')}")

        has_promoted_winner = any(
            row is not item
            and str((row.get("source") or {}).get("slug") or "") == slug
            and str((row.get("source") or {}).get("content_sha256") or "") == source_hash
            and row.get("final_attempt_fallback") is True
            for row in (authoritative.get("items") or [])
            if isinstance(row, dict)
        )
        if item.get("status") == "superseded" or has_promoted_winner:
            item["status"] = "superseded"
            item["superseded_reason"] = "late_completion_superseded_by_fallback_winner"
            item["upload_eligible"] = False
            item["updated_at"] = utc_now()
            # DO NOT SAVE STALE SNAPSHOT! Raise immediately to protect authoritative disk state!
            raise PipelineError(f"STALE_SNAPSHOT_SUPERSEDED: item {item.get('id')} superseded by fallback winner")
    from scripts.kesher_runtime.native_media import native_render_requested, render_native_provider
    if native_render_requested():
        signature_name = prepare_signature_asset()
        final_path = render_native_provider(
            _render_context(), raw_path, item, kind="overview",
            signature_path=STATE_DIR / signature_name,
        )
    else:
        final_path = render_remotion_video(raw_path, item)
    media = ffprobe(final_path)
    sheet = create_contact_sheet(final_path, item, media["duration"])
    item["final_mp4"] = final_path.name
    item["final_sha256"] = sha256_file(final_path)
    item["media"] = media
    item["visual_review_path"] = sheet.name
    item["visual_review_sha256"] = sha256_file(sheet)
    item["frame_paths"] = [
        str(path.relative_to(STATE_DIR))
        for path in sorted(
            (
                STATE_DIR
                / f"{item['id']}{'-remotion' if item.get('visual_pipeline') == 'remotion-v1-notebooklm-audio' else ''}-frames"
            ).glob("frame-*.png")
        )
    ]
    if len(item["frame_paths"]) != REVIEW_FRAME_COUNT:
        raise PipelineError(f"Exactly {REVIEW_FRAME_COUNT} review frames are required")
    item["frame_sha256"] = {
        relative: sha256_file(STATE_DIR / relative) for relative in item["frame_paths"]
    }

    technical_failures: list[str] = []
    if media["codec"] != "h264":
        technical_failures.append(f"קודק הווידאו הוא {media['codec']} ולא H.264")
    content_duration = float(
        item.get("content_duration_seconds")
        or float(media["duration"])
    )
    if not 90 <= content_duration <= 300:
        technical_failures.append(
            f"משך תוכן הווידאו הוא {content_duration} שניות ואינו בטווח 90–300 שניות"
        )
    # The signature is an in-content overlay during the final 2–3 seconds.
    # It must never extend the authoritative NotebookLM source timeline.
    expected_final_duration = content_duration
    if abs(float(media["duration"]) - expected_final_duration) > 0.15:
        technical_failures.append(
            "משך הווידאו הסופי שונה ממלוא תוכן ה-Overview; החתימה חייבת להיות overlay בתוך ציר הזמן"
        )
    if media["width"] <= media["height"] or not 1.70 <= media["width"] / media["height"] <= 1.82:
        technical_failures.append(
            f"יחס התמונה {media['width']}x{media['height']} אינו יחס אופקי טבעי 16:9"
        )
    female_ok, pitch_hz, pitch_msg = validate_female_voice(final_path, item)
    item["narration_screening"] = {"passed": female_ok, "pitch_hz": pitch_hz, "message": pitch_msg}
    item["narration_qa_status"] = "QA_PENDING"
    if not female_ok and pitch_hz is not None:
        item["failure_signature"] = "wrong_narrator_gender"
        item["failure_fingerprint"] = voice_failure_fingerprint(item)
        technical_failures.append(pitch_msg)
    else:
        # Inconclusive screening is not proof of a wrong narrator.
        # Preserve the exact candidate for full-audio QA, which still gates every upload.
        item.pop("failure_signature", None)
        item.pop("failure_fingerprint", None)
    metadata = apply_enhancement_media_credits(item)
    metadata_failure = ""
    try:
        require_hebrew(metadata["title"], "YouTube title")
        require_hebrew(metadata["description"], "YouTube description", allow_url=True)
        for tag in metadata["tags"]:
            require_hebrew(tag, "YouTube tag")
        validate_youtube_description_links(
            metadata["description"],
            str((item.get("source") or {}).get("canonical_url") or ""),
            str((item.get("source") or {}).get("category") or ""),
        )
    except (KeyError, PipelineError) as exc:
        metadata_failure = f"המטא־דאטה אינו עומד בשער העברית והמקור: {exc}"
        technical_failures.append(metadata_failure)

    manifest = {
        "schema_version": 1,
        "item_id": item["id"],
        "created_at": utc_now(),
        "source": item["source"],
        "notebook_id": item["notebook_id"],
        "source_id": item["source_id"],
        "task_id": item["task_id"],
        "artifact_id": item["artifact_id"],
        "generation_prompt": item.get("generation_prompt"),
        "generation_prompt_sha256": item.get("generation_prompt_sha256"),
        "voice_constraint_version": item.get("voice_constraint_version"),
        "failure_signature": item.get("failure_signature"),
        "failure_fingerprint": item.get("failure_fingerprint"),
        "raw_mp4": item["raw_mp4"],
        "raw_sha256": item["raw_sha256"],
        "final_mp4": item["final_mp4"],
        "final_sha256": item["final_sha256"],
        "visual_pipeline": item.get("visual_pipeline"),
        "content_duration_seconds": item.get("content_duration_seconds"),
        "signature_duration_seconds": item.get("signature_duration_seconds"),
        "signature_fullscreen": item.get("signature_fullscreen"),
        "signature_asset_sha256": item.get("signature_asset_sha256"),
        "signature_asset": item.get("signature_asset"),
        "signature_sha256": item.get("signature_sha256"),
        "signature_video_path": item.get("signature_video_path"),
        "signature_video_sha256": item.get("signature_video_sha256"),
        "signature_overlay": item.get("signature_overlay"),
        "signature_verified": item.get("signature_verified"),
        "signature_provenance": item.get("signature_provenance"),
        "audio_provenance": item.get("audio_provenance"),
        "provider_raw_media": item.get("provider_raw_media"),
        "render_input_sha256": item.get("render_input_sha256"),
        "remotion_props_path": item.get("remotion_props_path"),
        "remotion_props_sha256": item.get("remotion_props_sha256"),
        "motion_plan_path": item.get("motion_plan_path"),
        "motion_plan_sha256": item.get("motion_plan_sha256"),
        "media": media,
        "youtube_metadata": metadata,
        "frame_paths": item["frame_paths"],
        "frame_sha256": item["frame_sha256"],
        "visual_review_path": item["visual_review_path"],
        "visual_review_sha256": item["visual_review_sha256"],
    }
    if item.get("visual_pipeline") == "remotion-v1-notebooklm-audio":
        motion_plan_name = str(item.get("motion_plan_path") or "").strip()
        enhancement_status = str(item.get("enhancement_status") or "").strip()
        if not motion_plan_name or not enhancement_status:
            raise PipelineError("Remotion enhancement evidence is incomplete")
        manifest["enhancement"] = build_enhancement_manifest(
            source_path=raw_path,
            final_path=final_path,
            edit_plan_path=STATE_DIR / motion_plan_name,
            enhancement_status=enhancement_status,
            assets_used=item.get("enhancement_assets_used") or [],
            assets_dropped=item.get("enhancement_assets_dropped") or [],
            fallback_reason=item.get("enhancement_fallback_reason"),
        )

    if technical_failures:
        item["technical_verified"] = False
        item["review_notes"]["technical"] = "נפסל טכנית: " + "; ".join(technical_failures)
        if metadata_failure:
            item["metadata_review_status"] = "rejected"
            item["review_notes"]["metadata"] = metadata_failure
        item["status"] = "rejected"
        item["rejected_at"] = utc_now()
        manifest["technical_verified"] = False
        manifest["rejection_reasons"] = technical_failures
        manifest_path = STATE_DIR / f"{item['id']}-remotion-manifest.json"
        atomic_json_write(manifest_path, manifest)
        item["manifest_path"] = manifest_path.name
        item["manifest_sha256"] = sha256_file(manifest_path)
        save_state(state)
        print(f"TECHNICAL_REJECTED item={item['id']} reasons={len(technical_failures)}")
        return

    if slug and source_hash and STATE_FILE.is_file():
        authoritative = load_state()
        auth_fw = authoritative.get("fallback_winner")
        if auth_fw and auth_fw.get("slug") == slug and auth_fw.get("content_sha256") == source_hash:
            if auth_fw.get("fallback_committed") is True and auth_fw.get("winner_item_id") != item.get("id"):
                item["status"] = "superseded"
                item["superseded_reason"] = "late_completion_superseded_by_fallback_winner"
                item["upload_eligible"] = False
                item["updated_at"] = utc_now()
                save_state(state)
                raise PipelineError(f"STALE_SNAPSHOT_SUPERSEDED: item {item.get('id')} superseded by fallback winner {auth_fw.get('winner_item_id')}")
        auth_item = next((r for r in authoritative.get("items", []) if r.get("id") == item.get("id")), None)
        if auth_item and (auth_item.get("status") == "superseded" or auth_item.get("upload_eligible") is False):
            item["status"] = "superseded"
            item["superseded_reason"] = "late_completion_superseded_by_fallback_winner"
            item["upload_eligible"] = False
            item["updated_at"] = utc_now()
            save_state(state)
            raise PipelineError(f"STALE_SNAPSHOT_SUPERSEDED: item {item.get('id')} superseded by fallback winner")

    item["technical_verified"] = True
    item["upload_eligible"] = True
    item["review_notes"]["technical"] = (
        f"אומת קובץ MP4 תקין, H.264, יחס {media['width']}x{media['height']}, "
        f"משך {media['duration']} שניות וחותמת SHA-256"
    )
    transcript_path = transcribe_hebrew(final_path, item)
    item["transcript_path"] = transcript_path.name
    item["transcript_sha256"] = sha256_file(transcript_path)
    source_path = STATE_DIR / f"{item['id']}-source-he.txt"
    source_path.write_text(article_body_for_item(item) + "\n", encoding="utf-8")
    item["source_path"] = source_path.name
    item["source_file_sha256"] = sha256_file(source_path)
    manifest["transcript_path"] = item["transcript_path"]
    manifest["transcript_sha256"] = item["transcript_sha256"]
    manifest["source_path"] = item["source_path"]
    manifest["source_file_sha256"] = item["source_file_sha256"]
    manifest["frame_paths"] = item["frame_paths"]
    manifest["frame_sha256"] = item["frame_sha256"]
    manifest["visual_review_path"] = item["visual_review_path"]
    manifest["visual_review_sha256"] = item["visual_review_sha256"]
    manifest_path = STATE_DIR / f"{item['id']}-remotion-manifest.json"
    atomic_json_write(manifest_path, manifest)
    item["manifest_path"] = manifest_path.name
    item["manifest_sha256"] = sha256_file(manifest_path)
    item["status"] = "pending_review"
    from scripts.kesher_runtime.media_worker import build_automated_media_qa
    qa_receipt, qa_failures = build_automated_media_qa(
        item, "overview", state_dir=STATE_DIR, media_path=final_path
    )
    if qa_receipt is not None:
        item["automated_qa"] = qa_receipt
        item.pop("automated_qa_failures", None)
        item["narration_qa_status"] = "AUTOMATED_QA_APPROVED"
        item.setdefault("review_notes", {})["automated_qa"] = (
            "אושר אוטומטית (ביקורת אנושית בדיעבד): קריינות עברית נשית, תמלול Whisper תואם מאמר, 8 פריימים תקינים ומטא־דאטה מאומת."
        )
    else:
        item.pop("automated_qa", None)
        item["automated_qa_failures"] = qa_failures
        item["narration_qa_status"] = "QA_PENDING"
    item["updated_at"] = utc_now()
    save_state(state)
    print(f"PENDING_REVIEW item={item['id']} review={sheet} manifest={manifest_path} automated_qa={'approved' if qa_receipt else 'pending'}")


def run_generation(
    max_wait_seconds: int,
    require_israel_hour: int | None,
    slug: str | None = None,
    item_id: str | None = None,
) -> int:
    if require_israel_hour is not None and israel_now().hour != require_israel_hour:
        print(f"SCHEDULE_SKIPPED israel_hour={israel_now().hour}")
        return 0
    auth_preflight()
    state = load_state()
    target_item_id = (item_id or os.environ.get("TARGET_ITEM_ID") or "").strip()
    is_recovery = is_recovery_mode() or bool(item_id)
    if is_recovery:
        item = active_item(state, slug=slug, item_id=target_item_id)
        if not item:
            raise PipelineError(f"RECOVERY_MODE_VIOLATION: target item {target_item_id} does not exist in state")
        if str(item.get("id") or "").strip() != target_item_id:
            raise PipelineError("RECOVERY_MODE_VIOLATION: active item mismatch")
        target_slug = (slug or os.environ.get("TARGET_SLUG") or os.environ.get("DERIVE_SLUG") or "").strip()
        if target_slug and str((item.get("source") or {}).get("slug") or "") != target_slug:
            raise PipelineError("RECOVERY_MODE_VIOLATION: slug mismatch in recovery mode")
        requested_sha = os.environ.get("TARGET_CONTENT_SHA256", "").strip()
        if requested_sha and str((item.get("source") or {}).get("content_sha256") or "") != requested_sha:
            raise PipelineError("RECOVERY_MODE_VIOLATION: source content hash mismatch in recovery mode")
        export_item_target(item)
        if item.get("uploaded") is True or item["status"] in {"pending_review", "approved", "rejected", "uploading", "uploaded", "superseded"}:
            print(f"NO_GENERATION recovery mode active_item={item['id']} status={item['status']}")
            return 0
        if item["status"] == "source_selected":
            add_source(state, item, allow_exact_recovery=True)
        if item["status"] == "source_added":
            start_generation(state, item, allow_exact_recovery=True)
        if item["status"] == "generating":
            if not item.get("task_id") or not item.get("source_id"):
                raise PipelineError("RECOVERY_MODE_VIOLATION: generating item missing required task_id or source_id")
            if not wait_for_generation(state, item, max_wait_seconds):
                return 0
            raw_path = download_artifact(state, item)
        elif item["status"] == "downloaded":
            raw_path = STATE_DIR / item["raw_mp4"]
        else:
            return 0
        validate_and_manifest(state, item, raw_path)
        return 0

    item = active_item(state, slug=slug, item_id=item_id)
    if item:
        export_item_target(item)
    if item and (item.get("uploaded") is True or item["status"] in {"pending_review", "approved", "rejected", "uploading", "uploaded", "superseded"}):
        print(f"NO_GENERATION active_item={item['id']} status={item['status']}")
        return 0
    if not item:
        target_slug = (slug or os.environ.get("TARGET_SLUG") or os.environ.get("DERIVE_SLUG") or "").strip()
        if target_slug:
            source = article_by_slug(target_slug)
        else:
            source = select_newest_unused_article(state)
        requested_sha = os.environ.get('TARGET_CONTENT_SHA256', '').strip()
        if requested_sha and source['content_sha256'] != requested_sha:
            raise PipelineError('EXACT_MEDIA_IDENTITY_MISMATCH: requested source content changed')
        already_completed = [
            existing
            for existing in (state.get("items") or [])
            if isinstance(existing, dict)
            and str((existing.get("source") or {}).get("slug") or "") == source["slug"]
            and str((existing.get("source") or {}).get("content_sha256") or "") == source["content_sha256"]
            and (
                (
                    existing.get("uploaded") is True
                    and existing.get("status") == "uploaded"
                    and bool(str(existing.get("youtube_id") or "").strip())
                    and existing.get("source_mode") != "overview-segment"
                )
                or existing.get("status") == "released_without_short"
            )
        ]
        if already_completed:
            existing = already_completed[-1]
            export_item_target(existing)
            print(f"NO_GENERATION active_item={existing['id']} status={existing['status']}")
            return 0
        item = new_item(source)
        state["items"].append(item)
        save_state(state)
        export_item_target(item)
        print(f"SOURCE_SELECTED item={item['id']} slug={source['slug']}")
    if item["status"] == "source_selected":
        add_source(state, item)
    if item["status"] == "source_added":
        start_generation(state, item)
    if item["status"] == "generating":
        if not wait_for_generation(state, item, max_wait_seconds):
            return 0
        raw_path = download_artifact(state, item)
    elif item["status"] == "downloaded":
        raw_path = STATE_DIR / item["raw_mp4"]
    else:
        return 0
    validate_and_manifest(state, item, raw_path)
    return 0


def rebuild_rejected_with_remotion(item_id: str) -> int:
    state = load_state()
    matches = [item for item in state["items"] if item.get("id") == item_id]
    if len(matches) != 1:
        raise PipelineError("Remotion rebuild item was not found uniquely")
    kind = None
    if not os.environ.get('KESHER_MEDIA_MODE') and matches[0].get('type') == 'article_short':
        kind = 'short'  # The explicit rebuild ID also supports native Short recovery.
    item = existing_item(state, item_id, kind=kind)
    export_item_target(item)
    rejected = item.get("status") == "rejected" and item.get("visual_review_status") == "rejected"
    technical_note = str((item.get("review_notes") or {}).get("technical") or "")
    legacy_signature_recovery = (
        item.get("status") == "rejected"
        and item.get("technical_verified") is not True
        and "סגיר החתימה" in technical_note
    )
    metadata_recovery = (
        item.get("status") == "rejected"
        and item.get("technical_verified") is not True
        and item.get("metadata_review_status") == "rejected"
        and bool(str((item.get("review_notes") or {}).get("metadata") or "").strip())
    )
    resolution_recovery = (
        item.get("status") == "rejected"
        and item.get("technical_verified") is not True
        and (
            item.get("type") == "article_short"
            or item.get("visual_pipeline") == "remotion-v4-notebooklm-short-motion-plan-v1"
        )
        and "1080x1920" in technical_note
    )
    uploaded_recovery = item.get("status") == "uploaded" and item.get("uploaded") is True and item.get("youtube_id")
    immutable_evidence_fields = (
        "manifest_sha256",
        "transcript_sha256",
        "source_file_sha256",
        "visual_review_sha256",
    )
    legacy_evidence_recovery = (
        item.get("uploaded") is not True
        and item.get("technical_verified") is True
        and item.get("status") in {"pending_review", "approved", "rejected", "uploading"}
        and (
            any(not item.get(field) for field in immutable_evidence_fields)
            or not isinstance(item.get("frame_sha256"), dict)
            or not item.get("frame_sha256")
        )
    )
    if not (
        rejected
        or legacy_signature_recovery
        or metadata_recovery
        or resolution_recovery
        or uploaded_recovery
        or legacy_evidence_recovery
    ):
        raise PipelineError(
            "Remotion rebuild is allowed only for a visual rejection, a recoverable signature/metadata/resolution technical rejection, "
            "an exact legacy immutable-evidence recovery, or an exact uploaded-item recovery"
        )

    youtube_id = item.pop("youtube_id", None)
    if youtube_id:
        item.setdefault("superseded_history", []).append({
            "youtube_id": youtube_id,
            "youtube_url": item.get("youtube_url"),
            "youtube_verification": item.get("youtube_verification"),
            "uploaded_at": item.get("uploaded_at"),
            "recorded_at": utc_now(),
            "reason": "superseded_by_rebuild",
        })
    item["uploaded"] = False

    raw_path = STATE_DIR / item.get("raw_mp4", "")
    if not raw_path.is_file() or sha256_file(raw_path) != item.get("raw_sha256"):
        print(f"Original NotebookLM MP4 is missing. Attempting to redownload artifact {item.get('artifact_id')}")
        raw_path = STATE_DIR / f"{item['id']}-notebooklm.mp4"
        run_notebooklm(
            ["download", "video", str(raw_path), "--notebook", item.get("notebook_id") or NOTEBOOK_ID, "--artifact", item["artifact_id"], "--force"],
            timeout=900,
        )
        if not raw_path.exists() or raw_path.stat().st_size < 1024:
            raise PipelineError("NotebookLM redownload did not produce a usable MP4")
        item["raw_mp4"] = raw_path.name
        item["raw_sha256"] = sha256_file(raw_path)

    required_identity = ("notebook_id", "source_id", "task_id", "artifact_id", "source", "youtube_metadata")
    if any(not item.get(field) for field in required_identity):
        raise PipelineError("Provider identity or metadata is incomplete")

    item.setdefault("evidence_history", []).append(
        {
            "recorded_at": utc_now(),
            "status": item.get("status"),
            "final_mp4": item.get("final_mp4"),
            "final_sha256": item.get("final_sha256"),
            "manifest_path": item.get("manifest_path"),
            "manifest_sha256": item.get("manifest_sha256"),
            "visual_review_path": item.get("visual_review_path"),
            "visual_review_sha256": item.get("visual_review_sha256"),
            "frame_paths": item.get("frame_paths"),
            "frame_sha256": item.get("frame_sha256"),
            "review_notes": item.get("review_notes"),
        }
    )
    for field in (
        "final_mp4", "final_sha256", "manifest_path", "manifest_sha256",
        "transcript_path", "transcript_sha256", "source_path", "source_file_sha256",
        "visual_review_path", "visual_review_sha256", "frame_paths", "frame_sha256",
        "remotion_props_path", "remotion_props_sha256", "motion_plan_path", "motion_plan_sha256", "rejected_at",
        "enhancement_status", "enhancement_render_mode", "enhancement_assets_used",
        "enhancement_assets_dropped", "enhancement_fallback_reason",
        "youtube_url", "youtube_verification", "uploaded_at", "upload_response_at",
        "upload_session_uri", "upload_session_created_at",
    ):
        item.pop(field, None)
    (STATE_DIR / f"{item['id']}-remotion-final.mp4").unlink(missing_ok=True)
    (STATE_DIR / f"{item['id']}-motion-plan.json").unlink(missing_ok=True)
    (STATE_DIR / f"{item['id']}-remotion-props.json").unlink(missing_ok=True)
    item["status"] = "downloaded"
    item["technical_verified"] = False
    item["visual_review_status"] = "pending"
    item["semantic_review_status"] = "pending"
    item["metadata_review_status"] = "pending"
    item["review_notes"] = {"technical": "", "visual": "", "semantic": "", "metadata": ""}
    item["remotion_rebuild_started_at"] = utc_now()
    save_state(state)
    validate_and_manifest(state, item, raw_path)
    print(f"REMOTION_REBUILT item={item_id} status={item['status']}")
    return 0


def durable_media_restore_required(
    state: dict[str, Any],
    *,
    operation: str = "",
    target_item_id: str = "",
    target_slug: str = "",
) -> bool:
    """Return whether exact local media bytes must be hydrated for this invocation.

    The lightweight state is sufficient for provider polling and fresh technical
    retries. Local MP4/evidence bytes are required only when the next legal step
    consumes those bytes directly (render/review/upload), plus the explicit final
    no fallback may waive a voice rejection.
    """
    op = (operation or os.environ.get("OPERATION") or "").strip().lower()
    if op in {"upload", "rebuild"}:
        return True

    items = [row for row in (state.get("items") or []) if isinstance(row, dict)]
    requested_id = (target_item_id or os.environ.get("TARGET_ITEM_ID") or "").strip()
    requested_slug = (
        target_slug
        or os.environ.get("TARGET_SLUG")
        or os.environ.get("DERIVE_SLUG")
        or ""
    ).strip()

    if requested_id:
        candidates = [row for row in items if str(row.get("id") or "").strip() == requested_id]
    elif requested_slug:
        candidates = [
            row
            for row in items
            if str((row.get("source") or {}).get("slug") or "").strip() == requested_slug
            and row.get("uploaded") is not True
            and row.get("status") != "superseded"
        ]
    else:
        candidates = [
            row
            for row in items
            if row.get("uploaded") is not True and row.get("status") != "superseded"
        ]

    if any(str(row.get("status") or "") in {"downloaded", "pending_review", "approved", "uploading"}
           for row in candidates):
        return True


    return False


def short_final_requires_social_archive(item: dict[str, Any]) -> bool:
    """Do not discard a published native Short before its exact Reel archive exists."""
    if (item.get("type") != "article_short" or item.get("uploaded") is not True
            or not item.get("final_mp4")):
        return False
    proof = item.get("social_reel_archive")
    final_sha = item.get("final_sha256")
    return not (isinstance(proof, dict) and re.fullmatch(r"[1-9][0-9]*", str(proof.get("artifact_id") or ""))
                and isinstance(final_sha, str) and re.fullmatch(r"[a-f0-9]{64}", final_sha)
                and proof.get("final_sha256") == final_sha)


def prune_uploaded_media() -> int:
    state = load_state()
    removed = 0
    for item in state["items"]:
        if item.get("uploaded") is not True or not item.get("youtube_verification"):
            continue
        candidates = [item.get("raw_mp4"), item.get("final_mp4"), item.get("remotion_props_path"), item.get("motion_plan_path")]
        for relative in candidates:
            if not isinstance(relative, str) or not relative:
                continue
            if relative == item.get("final_mp4") and short_final_requires_social_archive(item):
                continue
            path = (STATE_DIR / relative).resolve()
            if STATE_DIR.resolve() not in path.parents or not path.is_file():
                continue
            path.unlink()
            removed += 1
        item["large_media_pruned_at"] = utc_now()
    save_state(state)
    print(f"UPLOADED_MEDIA_PRUNED files={removed}")
    return 0


def update_review(args: argparse.Namespace) -> int:
    state = load_state()
    item = existing_item(state, args.review_item, getattr(args, 'slug', None))
    if item.get("status") != "pending_review" or item.get("technical_verified") is not True:
        raise PipelineError("Only technically verified pending items may be reviewed")
    for field in ("visual", "semantic", "metadata"):
        status = getattr(args, f"{field}_status")
        note = getattr(args, f"{field}_note").strip()
        if status not in ALLOWED_REVIEW or not re.search(r"[\u0590-\u05ff]", note):
            raise PipelineError(f"{field} review requires approved/rejected and a Hebrew note")
    final_path = STATE_DIR / item["final_mp4"]
    manifest_path = STATE_DIR / item["manifest_path"]
    review_path = STATE_DIR / item["visual_review_path"]
    transcript_path = STATE_DIR / item.get("transcript_path", "")
    source_path = STATE_DIR / item.get("source_path", "")
    frame_paths = [STATE_DIR / relative for relative in item.get("frame_paths") or []]
    if not final_path.exists() or not manifest_path.exists() or not review_path.exists():
        raise PipelineError("Review evidence is incomplete")
    if sha256_file(final_path) != item["final_sha256"] or sha256_file(manifest_path) != item["manifest_sha256"]:
        raise PipelineError("Review evidence hash mismatch")
    if sha256_file(review_path) != item.get("visual_review_sha256"):
        raise PipelineError("Visual review sheet hash mismatch")
    if not transcript_path.is_file() or sha256_file(transcript_path) != item.get("transcript_sha256"):
        raise PipelineError("Transcript evidence hash mismatch")
    if not source_path.is_file() or sha256_file(source_path) != item.get("source_file_sha256"):
        raise PipelineError("Source evidence hash mismatch")
    if len(frame_paths) != REVIEW_FRAME_COUNT or any(not path.is_file() for path in frame_paths):
        raise PipelineError(f"Exactly {REVIEW_FRAME_COUNT} frame evidence files are required")
    for relative, expected in (item.get("frame_sha256") or {}).items():
        if sha256_file(STATE_DIR / relative) != expected:
            raise PipelineError("Frame evidence hash mismatch")
    for field in ("visual", "semantic", "metadata"):
        item[f"{field}_review_status"] = getattr(args, f"{field}_status")
        item["review_notes"][field] = getattr(args, f"{field}_note").strip()
    statuses = [item[f"{field}_review_status"] for field in ("visual", "semantic", "metadata")]
    item["status"] = "approved" if statuses == ["approved", "approved", "approved"] else "rejected"
    item["reviewed_at"] = utc_now()
    reviewer_session = getattr(args, "reviewer_session", None)
    if reviewer_session:
        item["reviewer"] = {"type": "jules", "session": reviewer_session}
    item["updated_at"] = utc_now()
    save_state(state)
    print(f"REVIEW_RECORDED item={item['id']} status={item['status']}")
    return 0


def youtube_access_token() -> str:
    required = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    missing = [key for key in required if not os.environ.get(key, "").strip()]
    if missing:
        raise PipelineError(f"YouTube OAuth secrets are missing: {', '.join(missing)}")
    response = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": os.environ["YOUTUBE_CLIENT_ID"],
            "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
            "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    if response.status_code != 200 or not response.json().get("access_token"):
        raise PipelineError(f"YouTube OAuth refresh failed with HTTP {response.status_code}")
    return str(response.json()["access_token"])


def youtube_get(path: str, token: str, params: dict[str, str]) -> dict[str, Any]:
    response = requests.get(
        f"https://www.googleapis.com/youtube/v3/{path}",
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=30,
    )
    if response.status_code != 200:
        raise PipelineError(f"YouTube {path} failed with HTTP {response.status_code}")
    return response.json()


def verify_authenticated_channel(token: str) -> None:
    payload = youtube_get("channels", token, {"part": "id", "mine": "true"})
    ids = [row.get("id") for row in payload.get("items", [])]
    if ids != [YOUTUBE_CHANNEL_ID]:
        raise PipelineError("Authenticated YouTube channel does not match the Kesher channel")


def update_youtube_privacy(video_id: str, privacy_status: str = "unlisted") -> dict[str, Any]:
    token = youtube_access_token()
    verify_authenticated_channel(token)
    response = requests.put(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "status"},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={
            "id": video_id,
            "status": {
                "privacyStatus": privacy_status
            }
        },
        timeout=30,
    )
    if response.status_code != 200:
        raise PipelineError(f"Failed to update YouTube video privacy for {video_id}: HTTP {response.status_code} {response.text}")
    print(f"YOUTUBE_VIDEO_PRIVACY_UPDATED id={video_id} privacy={privacy_status}")
    return response.json()


def _youtube_error_summary(response: Any) -> str:
    """Return sanitized YouTube API error reason and message without headers or tokens."""
    try:
        payload = response.json()
    except Exception:
        payload = None
    if isinstance(payload, dict):
        err = payload.get("error")
        if isinstance(err, dict):
            reasons = [
                str(entry.get("reason") or "").strip()
                for entry in (err.get("errors") or [])
                if isinstance(entry, dict) and entry.get("reason")
            ]
            msg = str(err.get("message") or "").strip()
            parts = []
            if reasons:
                parts.append(f"reason={','.join(reasons)}")
            if msg:
                parts.append(f"message={msg[:200]}")
            if parts:
                return " (" + "; ".join(parts) + ")"
    return ""


def resolve_upload_status_payload(
    item: dict[str, Any],
    *,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build YouTube video status payload; default public, fail-closed private+publishAt for pre-staging."""
    policy = item.get("prestage_upload_policy")
    if not policy:
        return {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        }
    source_env = os.environ if env is None else env
    enabled = str(source_env.get("KESHER_ROLLING_PRESTAGE_ENABLED") or "").strip().lower() in {"true", "1", "yes"}
    if not enabled:
        raise PipelineError("PRESTAGE_DISABLED: KESHER_ROLLING_PRESTAGE_ENABLED is required for pre-staged private upload")
    if not isinstance(policy, dict) or policy.get("privacyStatus") != "private":
        raise PipelineError("PRESTAGE_POLICY_INVALID: prestage_upload_policy must require privacyStatus='private'")
    publish_at = str(policy.get("publishAt") or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", publish_at):
        raise PipelineError("PRESTAGE_POLICY_INVALID: prestage_upload_policy requires UTC ISO-8601 publishAt")
    return {
        "privacyStatus": "private",
        "publishAt": publish_at,
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": True,
    }


def start_resumable_upload(state: dict[str, Any], item: dict[str, Any], token: str, video_path: Path) -> str:
    from scripts.kesher_runtime.media_state import CanonicalMediaState
    from scripts.kesher_runtime.legacy_retirement import media_mutation
    media_mutation(state)
    metadata = item["youtube_metadata"]
    body = {
        "snippet": {
            "title": metadata["title"],
            "description": metadata["description"],
            "tags": metadata["tags"],
            "categoryId": "22",
            "defaultLanguage": "he",
            "defaultAudioLanguage": "he",
        },
        "status": resolve_upload_status_payload(item),
    }
    def create_session():
        response = requests.post(
            "https://www.googleapis.com/upload/youtube/v3/videos",
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Length": str(video_path.stat().st_size),
                "X-Upload-Content-Type": "video/mp4",
            },
            json=body,
            timeout=60,
        )
        location = response.headers.get("Location")
        if response.status_code not in {200, 201} or not location:
            detail = _youtube_error_summary(response)
            raise PipelineError(f"YouTube resumable session creation failed with HTTP {response.status_code}{detail}")
        return location

    request = {"metadata": body, "final_sha256": sha256_file(video_path), "size_bytes": video_path.stat().st_size}
    if isinstance(state, CanonicalMediaState):
        location = state.external_capability('youtube_session', request, create_session)
    else:
        receipt = legacy_external_effect(state, item, 'youtube_session', request, lambda: {"location": create_session()})
        location = receipt["location"]
    item["upload_session_uri"] = location
    item["upload_session_created_at"] = utc_now()
    item["status"] = "uploading"
    save_state(state)
    return location


def resume_upload_status(session_uri: str, token: str, total: int) -> dict[str, Any]:
    """A completed resumable session returns the original upload receipt/ID.

    https://developers.google.com/youtube/v3/guides/using_resumable_upload_protocol
    Ignoring that receipt loses the recovery path after an accepted byte upload
    whose response or subsequent local state write was interrupted.
    """
    response = requests.put(
        session_uri,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Length": "0",
            "Content-Range": f"bytes */{total}",
        },
        timeout=60,
    )
    if response.status_code in {200, 201}:
        video_id = response.json().get("id")
        if not isinstance(video_id, str) or not video_id:
            raise PipelineError("Completed YouTube session has no video ID; reconcile before further upload")
        return {"offset": total, "video_id": video_id}
    if response.status_code == 308:
        value = response.headers.get("Range", "")
        match = re.fullmatch(r"bytes=0-(\d+)", value)
        if value and not match:
            raise PipelineError("YouTube session returned an invalid byte range")
        offset = int(match.group(1)) + 1 if match else 0
        if offset >= total:
            raise PipelineError("YouTube session byte range is complete without its final receipt")
        return {"offset": offset, "video_id": None}
    if response.status_code in {404, 410}:
        raise PipelineError("Saved YouTube upload session expired; refusing a second insert automatically")
    raise PipelineError(f"YouTube upload status query failed with HTTP {response.status_code}")


def upload_bytes(session_uri: str, token: str, video_path: Path, offset: int, *, state=None) -> str:
    from scripts.kesher_runtime.legacy_retirement import media_mutation
    media_mutation(state)
    total = video_path.stat().st_size
    if offset >= total:
        raise PipelineError("Upload session reports complete but no video ID is persisted")
    with video_path.open("rb") as handle:
        handle.seek(offset)
        data = handle.read()
    response = requests.put(
        session_uri,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "video/mp4",
            "Content-Length": str(len(data)),
            "Content-Range": f"bytes {offset}-{total - 1}/{total}",
        },
        data=data,
        timeout=1200,
    )
    if response.status_code not in {200, 201}:
        raise PipelineError(f"YouTube media upload failed with HTTP {response.status_code}")
    video_id = response.json().get("id")
    if not video_id:
        raise PipelineError("YouTube upload response contained no video ID")
    return str(video_id)


def repair_persisted_youtube_metadata(item: dict[str, Any], token: str) -> dict[str, Any]:
    """Repair authoritative metadata on an already-inserted Kesher video.

    This recovery path is intentionally limited to a persisted YouTube ID that
    resolves to the canonical Kesher channel. It never inserts or uploads media;
    it only updates the snippet in place and then re-verifies the exact resource.
    """
    video_id = str(item.get("youtube_id") or "").strip()
    if not video_id:
        raise PipelineError("Persisted YouTube metadata repair requires an exact video ID")
    payload = youtube_get(
        "videos", token,
        {"part": "snippet,status", "id": video_id},
    )
    rows = payload.get("items") or []
    if len(rows) != 1 or rows[0].get("id") != video_id:
        raise PipelineError("Persisted YouTube video is not uniquely visible")
    row = rows[0]
    snippet = row.get("snippet") or {}
    if snippet.get("channelId") != YOUTUBE_CHANNEL_ID:
        raise PipelineError("PUBLIC_METADATA_INVALID: wrong YouTube channel")

    metadata = item.get("youtube_metadata") or {}
    canonical_local = {
        "id": video_id,
        "snippet": {
            "channelId": YOUTUBE_CHANNEL_ID,
            "title": metadata.get("title"),
            "description": metadata.get("description"),
            "tags": metadata.get("tags") or [],
            "defaultLanguage": "he",
            "defaultAudioLanguage": "he",
        },
    }
    try:
        match_youtube_metadata(item, canonical_local)
    except VerificationError as exc:
        raise PipelineError(str(exc)) from exc

    try:
        match_youtube_metadata(item, row)
        return row
    except VerificationError as exc:
        if not str(exc).startswith("PUBLIC_METADATA_INVALID: remote " ):
            raise PipelineError(str(exc)) from exc

    body = {
        "id": video_id,
        "snippet": {
            "title": metadata["title"],
            "description": metadata["description"],
            "tags": metadata.get("tags") or [],
            "categoryId": str(snippet.get("categoryId") or "22"),
            "defaultLanguage": "he",
            "defaultAudioLanguage": "he",
        },
    }
    response = requests.put(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "snippet"},
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        json=body,
        timeout=60,
    )
    if response.status_code == 403:
        print(f"WARNING: YouTube metadata repair PUT returned HTTP 403 (upload-only scope)")
    elif response.status_code != 200:
        raise PipelineError(f"YouTube metadata repair failed with HTTP {response.status_code}")

    refreshed = youtube_get(
        "videos", token,
        {"part": "snippet,status", "id": video_id},
    )
    refreshed_rows = refreshed.get("items") or []
    if len(refreshed_rows) != 1 or refreshed_rows[0].get("id") != video_id:
        raise PipelineError("Repaired YouTube video is not uniquely visible")
    try:
        match_youtube_metadata(item, refreshed_rows[0])
    except VerificationError as exc:
        raise PipelineError(str(exc)) from exc
    print(f"YOUTUBE_METADATA_REPAIRED item={item['id']} video_id={video_id}")
    return refreshed_rows[0]


def verify_public_upload(item: dict[str, Any], token: str, timeout_seconds: int = 900) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    last_metadata_error = None
    while True:
        payload = youtube_get(
            "videos", token,
            {"part": "snippet,status,processingDetails", "id": item["youtube_id"]},
        )
        rows = payload.get("items") or []
        if len(rows) != 1:
            raise PipelineError("Uploaded YouTube video is not uniquely visible")
        row = rows[0]
        snippet = row.get("snippet") or {}
        status = row.get("status") or {}
        processing = row.get("processingDetails") or {}
        try:
            metadata_evidence = match_youtube_metadata(item, row)
            last_metadata_error = None
        except VerificationError as exc:
            if not str(exc).startswith("PUBLIC_METADATA_INVALID: remote "):
                raise PipelineError(str(exc)) from exc
            last_metadata_error = exc
            metadata_evidence = None

        process_status = processing.get("processingStatus")
        if status.get("privacyStatus") == "public" and process_status == "succeeded" and metadata_evidence is not None:
            uploaded_description = str(snippet.get("description", ""))
            validate_youtube_description_links(uploaded_description, str((item.get("source") or {}).get("canonical_url") or ""), str((item.get("source") or {}).get("category") or ""))
            require_hebrew(str(snippet.get("title", "")), "uploaded title")
            require_hebrew(uploaded_description, "uploaded description", allow_url=True)
            return {
                **metadata_evidence,
                "video_id": item["youtube_id"],
                "channel_id": snippet.get("channelId"),
                "privacy_status": status.get("privacyStatus"),
                "processing_status": process_status,
                "default_language": snippet.get("defaultLanguage"),
                "default_audio_language": snippet.get("defaultAudioLanguage"),
                "verified_at": utc_now(),
            }
        if process_status in {"failed", "terminated"}:
            raise PipelineError(f"YouTube processing ended with {process_status}")
        if time.monotonic() >= deadline:
            if last_metadata_error is not None:
                raise PipelineError(str(last_metadata_error)) from last_metadata_error
            raise PipelineError("YouTube processing did not become public and complete in time")
        time.sleep(min(20, max(1, int(deadline - time.monotonic()))))


def can_long_item_proceed_toward_publication(item: dict[str, Any] | None) -> bool:
    """Canonical predicate: can this Long item proceed toward publication or upload?

    Used identically by:
    - verify_single_upload_authority()
    - prepare_upload()
    - upload_only()
    - technical_publication_ready()

    Includes legacy compatibility where upload_eligible is omitted on older attempts:
    if technical_verified is True and status is in {pending_review, approved, rejected, uploading},
    the item can proceed toward publication unless explicitly superseded or ineligible.
    """
    if not isinstance(item, dict):
        return False
    if item.get("type") not in {"video_overview", None}:
        return False
    if item.get("status") == "superseded":
        return False
    if item.get("upload_eligible") is False:
        return False
    if item.get("final_attempt_fallback") is True:
        from scripts import kesher_final_attempt_fallback as fallback
        if not fallback.is_fallback_promotion_enabled():
            return False
    if item.get("uploaded") is True and bool(str(item.get("youtube_id") or "").strip()):
        return True
    if item.get("technical_verified") is True:
        return item.get("status") in {"pending_review", "approved", "rejected", "uploading"}
    return False


def can_short_item_proceed_toward_publication(item: dict[str, Any] | None) -> bool:
    """Canonical predicate: can this Short item proceed toward publication or upload?

    Used identically by:
    - prepare_upload()
    - upload_only()
    - technical_publication_ready()
    """
    if not isinstance(item, dict):
        return False
    if item.get("type") != "article_short":
        return False
    if item.get("status") == "superseded":
        return False
    if item.get("upload_eligible") is False:
        return False
    if item.get("uploaded") is True and bool(str(item.get("youtube_id") or "").strip()):
        return True
    if item.get("technical_verified") is not True:
        return False
    if item.get("status") not in {"pending_review", "approved", "rejected", "uploading"}:
        return False

    # 1. Expected vertical dimensions / portrait contract (1080x1920, height > width)
    media = item.get("media") or {}
    try:
        width = int(media.get("width") or 0)
        height = int(media.get("height") or 0)
    except (TypeError, ValueError):
        return False
    from scripts import kesher_e2e_delivery_guard as delivery_guard
    from scripts.kesher_runtime.native_media import native_short_dimensions_valid
    if item.get("visual_pipeline") == delivery_guard.CANONICAL_NATIVE_SHORT_PIPELINE:
        # NotebookLM's native 9:16 Shorts can be either HD or Full HD.
        # Keep strict 1080x1920 output for non-native/Remotion Shorts.
        if not native_short_dimensions_valid(width, height):
            return False
    elif width != 1080 or height != 1920 or height <= width:
        return False

    raw = item.get("provider_raw_media") or {}
    try:
        raw_w = int(raw.get("width") or 0)
        raw_h = int(raw.get("height") or 0)
    except (TypeError, ValueError):
        return False
    if raw_w <= 0 or raw_h <= 0 or raw_h <= raw_w:
        return False

    # 2. Canonical Short origin and overview binding (automated QA approval is authoritative)
    from scripts import kesher_e2e_delivery_guard as delivery_guard
    if item.get("narration_qa_status") != "AUTOMATED_QA_APPROVED":
        if not delivery_guard._short_origin_verified(item):
            return False
        if not delivery_guard._signature_verified(item):
            return False

    # 4. Final SHA and immutable evidence hashes
    if not str(item.get("final_sha256") or "").strip():
        return False
    required_hashes = (
        "manifest_sha256",
        "transcript_sha256",
        "source_file_sha256",
        "visual_review_sha256",
    )
    if any(not str(item.get(field) or "").strip() for field in required_hashes):
        return False
    frame_hashes = item.get("frame_sha256")
    if not isinstance(frame_hashes, dict) or not frame_hashes:
        return False

    # 5. Source identity binding
    source = item.get("source") or {}
    if not (source.get("slug") or source.get("id")) or not str(source.get("content_sha256") or "").strip():
        return False

    return True


def can_item_proceed_toward_publication(item: dict[str, Any] | None) -> bool:
    """Explicit media-type routing predicate for publication eligibility.

    - video_overview (or None for legacy Long): routes to Long publication logic
    - article_short: routes to Short publication logic
    - unknown type: fails closed (returns False)
    """
    if not isinstance(item, dict):
        return False
    item_type = item.get("type")
    if item_type in {"video_overview", None}:
        return can_long_item_proceed_toward_publication(item)
    elif item_type == "article_short":
        return can_short_item_proceed_toward_publication(item)
    return False


def verify_single_upload_authority(
    state: dict[str, Any],
    slug: str,
    content_sha256: str,
    target_item_id: str | None = None,
    candidate_items: list[dict[str, Any]] | None = None,
    reconciled_predecessor_item_id: str | None = None,
) -> dict[str, Any]:
    """Verify that exactly one authoritative Long item exists for the exact slug + content_sha256.

    Re-reads authoritative media state from disk.
    The target item must be the ONLY authorized publication candidate.
    If more than one candidate can proceed toward publication:
    FAILS CLOSED with PipelineError('AMBIGUOUS_LONG_UPLOAD_AUTHORITY: ...').

    Returns the authoritative item loaded from authoritative state.
    """
    has_disk_state = STATE_FILE.is_file()
    auth_state = load_state() if has_disk_state else (state or {"items": []})

    if has_disk_state and target_item_id:
        auth_items_by_id = {
            str(r.get("id")): r
            for r in auth_state.get("items", [])
            if isinstance(r, dict)
        }
        if str(target_item_id).strip() not in auth_items_by_id:
            raise PipelineError(
                f"AUTHORITATIVE_ITEM_MISSING: item {target_item_id} absent from authoritative state on disk"
            )

    # Authoritative disk state defines ALL competing candidates for exact media kind, slug, content_sha256.
    # Stale candidate list supplied by caller must NEVER be able to hide a competitor on disk.
    state_to_use = auth_state if has_disk_state else (state or {"items": []})
    items = [
        row for row in state_to_use.get("items", [])
        if isinstance(row, dict)
        and str((row.get("source") or {}).get("slug") or "").strip() == slug
        and str((row.get("source") or {}).get("content_sha256") or "").strip() == content_sha256
        and (row.get("type") == "video_overview" or row.get("type") is None)
    ]

    # 1. Check already public / uploaded deliverables
    uploaded = [
        row for row in items
        if row.get("uploaded") is True and bool(str(row.get("youtube_id") or "").strip())
        and row.get("status") != "superseded" and row.get("upload_eligible") is not False
    ]
    if len(uploaded) > 1:
        raise PipelineError(
            f"AMBIGUOUS_LONG_UPLOAD_AUTHORITY: multiple ({len(uploaded)}) public YouTube deliverables exist for {slug}"
        )
    if len(uploaded) == 1:
        pub = uploaded[0]
        if target_item_id and str(pub.get("id") or "").strip() != str(target_item_id).strip():
            raise PipelineError(
                f"AMBIGUOUS_LONG_UPLOAD_AUTHORITY: item {target_item_id} attempted upload but {pub.get('id')} is already uploaded"
            )
        auth_match = next((r for r in state_to_use.get("items", []) if str(r.get("id")) == str(pub.get("id"))), pub)
        return auth_match

    # 2. Check candidates that can proceed toward publication. A trusted reconciliation
    # may replace the exact originally requested predecessor with a newer exact target.
    # Only that one explicit predecessor may be excluded; every other authoritative
    # competitor on disk remains visible and still makes the guard fail closed.
    candidates = [row for row in items if can_long_item_proceed_toward_publication(row)]
    predecessor_id = str(reconciled_predecessor_item_id or "").strip()
    requested_target_id = str(target_item_id or "").strip()
    if predecessor_id and requested_target_id and predecessor_id != requested_target_id:
        target_matches = [row for row in candidates if str(row.get("id") or "").strip() == requested_target_id]
        predecessor_matches = [row for row in candidates if str(row.get("id") or "").strip() == predecessor_id]
        if len(target_matches) == 1 and len(predecessor_matches) == 1:
            candidates = [row for row in candidates if str(row.get("id") or "").strip() != predecessor_id]

    if len(candidates) > 1:
        fw = auth_state.get("fallback_winner") or state.get("fallback_winner")
        has_winner = bool(
            fw
            and fw.get("slug") == slug
            and fw.get("content_sha256") == content_sha256
            and fw.get("fallback_committed") is True
            and any(str(row.get("id")) == str(fw.get("winner_item_id")) for row in candidates)
        )
        if not has_winner:
            raise PipelineError(
                f"AMBIGUOUS_LONG_UPLOAD_AUTHORITY: more than one ({len(candidates)}) candidate can proceed toward publication for {slug}"
            )
        winner_id = str(fw.get("winner_item_id"))
        if target_item_id and str(target_item_id).strip() != winner_id:
            raise PipelineError(
                f"AMBIGUOUS_LONG_UPLOAD_AUTHORITY: target item {target_item_id} is not the authoritative winner {winner_id}"
            )
        target_id = winner_id
    elif len(candidates) == 1:
        cand = candidates[0]
        cand_id = str(cand.get("id") or "").strip()
        if target_item_id and str(target_item_id).strip() != cand_id:
            raise PipelineError(
                f"AMBIGUOUS_LONG_UPLOAD_AUTHORITY: target item {target_item_id} is not the authorized publication candidate {cand_id}"
            )
        target_id = cand_id
    else:
        target_id = target_item_id

    if target_id:
        auth_matched = [row for row in state_to_use.get("items", []) if str(row.get("id") or "").strip() == str(target_id).strip()]
        if auth_matched:
            return auth_matched[0]
        if has_disk_state:
            raise PipelineError(
                f"AUTHORITATIVE_ITEM_MISSING: item {target_id} absent from authoritative state on disk"
            )
        state_matched = [row for row in state.get("items", []) if str(row.get("id") or "").strip() == str(target_id).strip()]
        if state_matched:
            return state_matched[0]
    return candidates[0] if candidates else (items[0] if items else {})


def upload_only(slug: str | None = None, item_id: str | None = None, *, state: dict | None = None) -> int:
    state = load_state() if state is None else state
    item = existing_item(state, item_id, slug)
    target_slug = slug or str((item.get("source") or {}).get("slug") or "")
    target_hash = str((item.get("source") or {}).get("content_sha256") or "")

    item_type = item.get("type")
    if item_type not in {"video_overview", "article_short", None}:
        raise PipelineError(f"UNKNOWN_MEDIA_TYPE: unsupported media item type '{item_type}'")

    is_short = item_type == "article_short"
    is_long = item_type in {"video_overview", None}

    if is_long:
        if STATE_FILE.is_file() and item.get("id"):
            auth_state = load_state()
            state = auth_state
            auth_items_by_id = {str(r.get("id")): r for r in auth_state.get("items", []) if isinstance(r, dict)}
            if str(item.get("id")).strip() not in auth_items_by_id:
                raise PipelineError(f"AUTHORITATIVE_ITEM_MISSING: item {item.get('id')} absent from authoritative state on disk")
            item = auth_items_by_id[str(item.get("id")).strip()]
            if auth_state.get("fallback_winner"):
                fw = auth_state["fallback_winner"]
                if fw.get("slug") == target_slug and fw.get("fallback_committed") is True:
                    if fw.get("winner_item_id") != item.get("id"):
                        raise PipelineError(f"EXACT_UPLOAD_SUPERSEDED: item {item.get('id')} superseded by fallback winner {fw.get('winner_item_id')}")
            if item.get("status") == "superseded" or item.get("upload_eligible") is False:
                raise PipelineError(f"EXACT_UPLOAD_SUPERSEDED: item {item.get('id')} is superseded")

        from scripts import kesher_final_attempt_fallback as fallback
        if item.get("final_attempt_fallback") is True and not fallback.is_fallback_promotion_enabled():
            raise PipelineError("FALLBACK_WINNER_AUTHORITY_UNAVAILABLE: fallback publication is disabled")

        if item.get('uploaded') is True and bool(str(item.get('youtube_id') or "").strip()):
            print(f"NO_DUPLICATE_UPLOAD item={item['id']}")
            return 0

        # Global authority guard runs immediately before upload progression
        if target_slug and target_hash and not item.get("youtube_id"):
            item = verify_single_upload_authority(state, target_slug, target_hash, item.get("id"))
            if isinstance(state.get("items"), list):
                for idx, existing in enumerate(state["items"]):
                    if isinstance(existing, dict) and str(existing.get("id") or "").strip() == str(item.get("id") or "").strip():
                        state["items"][idx] = item
                        break

        if not can_long_item_proceed_toward_publication(item) or item.get('status') not in {'approved', 'uploading'}:
            print(f"NO_TECHNICALLY_VERIFIED_UPLOAD item={item['id']}")
            return 0

    elif is_short:
        if STATE_FILE.is_file() and item.get("id"):
            auth_state = load_state()
            state = auth_state
            auth_items_by_id = {str(r.get("id")): r for r in auth_state.get("items", []) if isinstance(r, dict)}
            if str(item.get("id")).strip() not in auth_items_by_id:
                raise PipelineError(f"AUTHORITATIVE_ITEM_MISSING: item {item.get('id')} absent from authoritative state on disk")
            item = auth_items_by_id[str(item.get("id")).strip()]
            if item.get("status") == "superseded" or item.get("upload_eligible") is False:
                raise PipelineError(f"EXACT_UPLOAD_SUPERSEDED: item {item.get('id')} is superseded")

        if item.get('uploaded') is True and bool(str(item.get('youtube_id') or "").strip()):
            print(f"NO_DUPLICATE_UPLOAD item={item['id']}")
            return 0

        if not can_short_item_proceed_toward_publication(item) or item.get('status') not in {'approved', 'uploading'}:
            print(f"NO_TECHNICALLY_VERIFIED_UPLOAD item={item['id']}")
            return 0
    if item.get("youtube_id"):
        # The external insertion already happened. First use the normal exact
        # public verifier. Only a proven remote metadata drift may mutate the
        # same persisted YouTube resource; every other failure stays fail-closed.
        token = youtube_access_token()
        verify_authenticated_channel(token)
        _verify_and_record_upload(state, item, token)
        return 0

    if not item.get("final_mp4"):
        raise PipelineError("Upload candidate is missing final MP4 path")
    video_path = STATE_DIR / item["final_mp4"]
    manifest_path = STATE_DIR / item.get("manifest_path", "")
    if not video_path.is_file() or video_path.stat().st_size == 0:
        raise PipelineError("Upload candidate MP4 file is missing or empty")
    if not manifest_path.is_file():
        raise PipelineError("Upload candidate manifest file is missing")
    if item.get("final_sha256") and sha256_file(video_path) != item["final_sha256"]:
        raise PipelineError("Final MP4 SHA-256 mismatch")
    if item.get("manifest_sha256") and sha256_file(manifest_path) != item["manifest_sha256"]:
        raise PipelineError("Manifest SHA-256 mismatch")
    metadata = item.get("youtube_metadata") or {}
    title = str(metadata.get("title", ""))
    description = str(metadata.get("description", ""))
    if not title or not description:
        raise PipelineError("YouTube metadata is incomplete")
    require_hebrew(title, "YouTube title")
    require_hebrew(description, "YouTube description", allow_url=True)
    validate_youtube_description_links(
        description,
        str((item.get("source") or {}).get("canonical_url") or ""),
        str((item.get("source") or {}).get("category") or ""),
    )
    for tag in metadata.get("tags") or []:
        require_hebrew(str(tag), "YouTube tag")
    token = youtube_access_token()
    verify_authenticated_channel(token)
    session_uri = item.get("upload_session_uri")
    if not session_uri:
        require_verified_female_narration(item, video_path)
        session_uri = start_resumable_upload(state, item, token, video_path)
        offset = 0
        video_id = None
    else:
        resumed = resume_upload_status(session_uri, token, video_path.stat().st_size)
        offset = resumed["offset"]
        video_id = resumed["video_id"]
        if video_id is None:
            require_verified_female_narration(item, video_path)
        else:
            # A completed remote upload is a receipt, not permission to upload again.
            # Preserve the ID while leaving unverified narration pending review.
            try:
                require_verified_female_narration(item, video_path)
            except PipelineError as exc:
                if not str(exc).startswith("FEMALE_NARRATION_QA_PENDING:"):
                    raise
                item["narration_qa_status"] = "QA_PENDING"
    if video_id is None:
        from scripts.kesher_runtime.media_state import CanonicalMediaState

        def do_upload():
            vid = upload_bytes(session_uri, token, video_path, offset, state=state)
            return {"video_id": vid}
        if isinstance(state, CanonicalMediaState):
            video_id = upload_bytes(session_uri, token, video_path, offset, state=state)
        else:
            upload_req = {"session_uri": session_uri, "offset": offset, "size": video_path.stat().st_size}
            upload_receipt = legacy_external_effect(state, item, 'youtube_upload_bytes', upload_req, do_upload)
            video_id = upload_receipt["video_id"]
    item["youtube_id"] = video_id
    item["youtube_url"] = f"https://youtu.be/{video_id}"
    item["upload_response_at"] = utc_now()
    _verify_and_record_upload(state, item, token)
    return 0


def _verify_and_record_upload(state: dict[str, Any], item: dict[str, Any], token: str) -> None:
    try:
        verification = verify_public_upload(item, token)
    except PipelineError as exc:
        if not str(exc).startswith("PUBLIC_METADATA_INVALID: remote "):
            raise
        try:
            repair_persisted_youtube_metadata(item, token)
        except PipelineError as repair_exc:
            if "HTTP 403" not in str(repair_exc):
                raise
            print("WARNING: YouTube metadata repair returned HTTP 403 (upload token scope insufficient for video.update); continuing to verification...")
        verification = verify_public_upload(item, token)
    item["youtube_verification"] = verification
    item["uploaded"] = True
    item["status"] = "uploaded"
    item["uploaded_at"] = utc_now()
    item["youtube_url"] = f"https://youtu.be/{item['youtube_id']}"
    item.pop("upload_session_uri", None)
    save_state(state)
    print(f"UPLOADED item={item['id']} url={item['youtube_url']}")


def report() -> int:
    state = load_state()
    counts: dict[str, int] = {}
    for item in state["items"]:
        counts[item.get("status", "unknown")] = counts.get(item.get("status", "unknown"), 0) + 1
    print(json.dumps({"state_file": str(STATE_FILE), "counts": counts, "items": state["items"]}, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Kesher cloud NotebookLM Video Overview pipeline")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preflight", action="store_true")
    mode.add_argument("--upload-only", action="store_true")
    mode.add_argument("--review-item")
    mode.add_argument("--remotion-rebuild-item")
    mode.add_argument("--prune-uploaded-media", action="store_true")
    mode.add_argument("--prune-sources", action="store_true")
    mode.add_argument("--requires-durable-media-restore", action="store_true")
    mode.add_argument("--report-json", action="store_true")
    parser.add_argument("--slug")
    parser.add_argument("--item-id")
    parser.add_argument("--operation", choices=("full", "generate", "recovery", "upload", "rebuild", "preflight", "replace-defective"))
    parser.add_argument("--max-wait-seconds", type=int, default=3600)
    parser.add_argument("--require-israel-hour", type=int, choices=range(24))
    parser.add_argument("--visual-status", choices=sorted(ALLOWED_REVIEW))
    parser.add_argument("--semantic-status", choices=sorted(ALLOWED_REVIEW))
    parser.add_argument("--metadata-status", choices=sorted(ALLOWED_REVIEW))
    parser.add_argument("--visual-note")
    parser.add_argument("--semantic-note")
    parser.add_argument("--metadata-note")
    parser.add_argument("--reviewer-session")
    return parser


def main() -> int:
    from scripts.kesher_runtime.legacy_retirement import retired_entrypoint
    retired_entrypoint()
    args = build_parser().parse_args()
    if args.preflight:
        print(json.dumps({"preflight": "passed", **auth_preflight()}, ensure_ascii=False))
        return 0
    if args.upload_only:
        return upload_only(slug=args.slug, item_id=args.item_id)
    if args.review_item:
        required = (
            args.visual_status, args.semantic_status, args.metadata_status,
            args.visual_note, args.semantic_note, args.metadata_note,
        )
        if any(value is None for value in required):
            raise PipelineError("Atomic review requires all three statuses and Hebrew notes")
        return update_review(args)
    if args.remotion_rebuild_item:
        return rebuild_rejected_with_remotion(args.remotion_rebuild_item)
    if args.prune_uploaded_media:
        return prune_uploaded_media()
    if args.prune_sources:
        prune_notebooklm_sources(NOTEBOOK_ID)
        return 0
    if args.requires_durable_media_restore:
        state = load_state()
        required = durable_media_restore_required(
            state,
            operation=args.operation or "",
            target_item_id=args.item_id or "",
            target_slug=args.slug or "",
        )
        print("true" if required else "false")
        return 0
    if args.report_json:
        return report()
    return run_generation(
        args.max_wait_seconds,
        args.require_israel_hour,
        slug=args.slug,
        item_id=args.item_id,
    )


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (PipelineError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"PIPELINE_BLOCKED {exc}", file=sys.stderr)
        raise SystemExit(1)
