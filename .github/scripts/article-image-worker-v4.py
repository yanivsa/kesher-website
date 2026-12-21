#!/usr/bin/env python3
"""Trusted article image worker for Kesher Pipeline V4.

Production strategy:
1. Try two materially different Gemini hero generations; reserve the third for catalog exhaustion.
2. Try verified Pexels and Pixabay photography.
3. Try unused owned assets from the managed fallback bank.
4. Try an unused repository-curated seed reservoir with 40 real JPG candidates
   per article category.
5. Never reuse pixels already published as an article hero; catalog exhaustion proceeds to the reserved third owned generation.
6. Never fabricate an abstract placeholder.

Catalog exhaustion automatically requests the reserved fresh owned hero through the existing pixel-verified provider. Total generation budget remains three. The worker fails closed for missing/unhealthy providers or rejected pixels; no abstract placeholder or reuse bypass is allowed.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
import urllib.parse
from datetime import date
from pathlib import Path
from typing import Any

V3_PATH = Path(__file__).with_name("article-image-worker-v3.py")
spec = importlib.util.spec_from_file_location("kesher_article_image_worker_v3", V3_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Unable to load image worker v3 from {V3_PATH}")
v3 = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = v3
spec.loader.exec_module(v3)

core = v3.core
REPO_ROOT = Path(__file__).resolve().parents[2]
SEED_MANIFEST_PATH = REPO_ROOT / "config" / "article-image-fallback-manifest.json"
BANK_MANIFEST_PATH = REPO_ROOT / "public" / "images" / "fallback" / "manifest.json"

try_gemini = v3.try_gemini
try_pexels = v3.try_pexels
verify_pixels = v3.verify_pixels
summaries = v3.summaries
trusted_image_present = v3.trusted_image_present
commit_files = v3.commit_files

CATEGORY_DESCRIPTIONS = {
    "dating": "צילום מציאותי של שיחה או מפגש אנושי המתאים להיכרות ולבניית קשר",
    "singles": "צילום מציאותי של אדם או אינטראקציה חברתית המתאימים לנושא רווקות וקשרים",
    "relocation": "צילום מציאותי של זוג או משפחה בתקופת מעבר, הסתגלות או רילוקיישן",
    "premarital": "צילום מציאותי של זוג צעיר בשיחה ותכנון לקראת חיים משותפים",
    "parenting": "צילום מציאותי של הורה וילד באינטראקציה ביתית או לימודית תומכת",
    "gifted": "צילום מציאותי של ילד בסביבה לימודית עם תמיכה רגישה של מבוגר",
    "adhd": "צילום מציאותי של הורה וילד סביב שגרה, לימודים, קשב והתארגנות",
    "couples": "צילום מציאותי של זוג בשיחה טבעית המדגישה תקשורת, קרבה והקשבה",
}

TOPIC_FILENAME_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    # Preschool separation is not interchangeable with a generic parenting
    # or couples photograph. Require recognisable preschool/daycare context.
    (r"גן ילדים|גננת|מעון|הסתגלות לגן|פרידה בגן|kindergarten|daycare|preschool|morning.dropoff|child.does.not.want.kindergarten",
     ("daycare", "kindergarten", "preschool", "separation", "dropoff", "nursery")),
    (r"גמילה|חיתול|עצירות|potty|toilet|constipation",
     ("potty", "toilet", "bathroom", "constipation", "training")),
    (r"כיתה|בית ספר|ילקוט|בוקר|התארגנות", ("first-grade", "school", "morning", "adhd")),
    (r"מחונ|פרפקציונ", ("gifted", "perfectionism")),
    (r"קשב|adhd", ("adhd", "executive", "attention")),
    (r"רילוקיישן|עלייה|חזרה לארץ|הגירה", ("relocation", "aliyah", "returning-to-israel")),
    (r"דייט|היכרות|אפליקציות", ("dating", "new-relationship")),
    (r"רווק", ("single", "singleness", "dating-fatigue")),
    (r"חתונה|נישוא|מאורס", ("premarital", "wedding", "newlywed", "marriage-prep", "marriage-preparation")),
    (r"תקשורת|הקשבה|מריב|קונפליקט", ("communication", "listening", "relationship", "couples")),
)

REQUIRED_CATEGORIES = {"dating", "singles", "relocation", "premarital", "parenting", "gifted", "adhd", "couples"}

CATEGORY_FALLBACK_ORDER: dict[str, tuple[str, ...]] = {
    "dating": ("dating", "singles", "couples", "premarital"),
    "singles": ("singles", "dating", "couples", "premarital"),
    "couples": ("couples", "premarital", "dating", "singles", "relocation"),
    "premarital": ("premarital", "couples", "dating", "singles"),
    "relocation": ("relocation", "couples", "parenting"),
    "parenting": ("parenting", "adhd", "gifted", "couples"),
    "gifted": ("gifted", "parenting", "adhd"),
    "adhd": ("adhd", "parenting", "gifted"),
}


def provider_preflight() -> dict[str, bool]:
    availability = {
        "gemini": bool((os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_API_KEY") or "").strip()),
        "pexels": bool((os.environ.get("PEXELS_API_KEY") or "").strip()),
        "pixabay": bool((os.environ.get("PIXABAY_API_KEY") or "").strip()),
        "local": True,
    }
    print(
        "IMAGE_PROVIDER_PREFLIGHT "
        + " ".join(f"{name}={'configured' if ready else 'missing'}" for name, ready in availability.items()),
        file=sys.stderr,
        flush=True,
    )
    return availability


def load_seed_manifest() -> dict[str, Any]:
    manifest = json.loads(SEED_MANIFEST_PATH.read_text(encoding="utf-8"))
    if manifest.get("target_per_category") != 40:
        raise RuntimeError("Article seed fallback manifest must target exactly 40 candidates per category")
    categories = manifest.get("categories") or {}
    if set(categories) != REQUIRED_CATEGORIES:
        raise RuntimeError("Article seed fallback manifest category set is incomplete")
    for category, block in categories.items():
        paths = list(block.get("primary") or []) + list(block.get("reserve") or [])
        if len(paths) < 40 or len(set(paths)) < 40:
            raise RuntimeError(f"Article seed fallback category {category} has fewer than 40 unique candidates")
        if any(not str(path).lower().endswith(".jpg") for path in paths):
            raise RuntimeError(f"Article seed fallback category {category} contains a non-JPG asset")
    return manifest


def load_bank_manifest() -> dict[str, Any]:
    if not BANK_MANIFEST_PATH.is_file():
        return {"version": 1, "assets": []}
    try:
        payload = json.loads(BANK_MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"version": 1, "assets": []}
    return payload if isinstance(payload, dict) else {"version": 1, "assets": []}


def collect_existing_image_usage(repo_root: Path) -> tuple[set[str], dict[str, int], dict[str, date]]:
    """Collect published hero hashes, lifetime use counts, and latest publication dates."""
    hashes: set[str] = set()
    usage: dict[str, int] = {}
    last_used: dict[str, date] = {}
    posts_path = repo_root / "src" / "data" / "posts.json"
    try:
        posts = json.loads(posts_path.read_text(encoding="utf-8"))
    except Exception:
        return hashes, usage, last_used

    for post in posts if isinstance(posts, list) else []:
        if not isinstance(post, dict):
            continue
        image = str(post.get("image") or "").strip()
        if not image.startswith("/images/"):
            continue
        path = repo_root / "public" / image.lstrip("/")
        if not path.is_file():
            continue
        try:
            data = path.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            pixels = "pixels:" + core.image_pixel_sha256(data)
        except Exception:
            continue
        hashes.update((digest, pixels))
        usage[digest] = usage.get(digest, 0) + 1
        usage[pixels] = usage.get(pixels, 0) + 1
        try:
            used_on = date.fromisoformat(str(post.get("date") or "")[:10])
        except Exception:
            continue
        for key in (digest, pixels):
            previous = last_used.get(key)
            if previous is None or used_on > previous:
                last_used[key] = used_on
    return hashes, usage, last_used


def collect_existing_hashes(repo_root: Path) -> set[str]:
    return collect_existing_image_usage(repo_root)[0]

def collect_banned_paths(repo_root: Path) -> set[str]:
    """Exclude published source assets even when their JPEG bytes were recompressed."""
    banned: set[str] = set()
    for name in ("posts.json", "postsRecent.json"):
        try:
            posts = json.loads((repo_root / "src" / "data" / name).read_text(encoding="utf-8"))
        except Exception:
            continue
        for post in posts if isinstance(posts, list) else []:
            if not isinstance(post, dict):
                continue
            source = str(post.get("imageSourceUrl") or "").strip()
            if source.startswith("local://public/images/"):
                banned.add(source.removeprefix("local://"))
            alt = str(post.get("imageAlt") or "")
            image = str(post.get("image") or "")
            if image.startswith("/images/") and ("איור עריכתי מופשט" in alt or "תמונה זמנית" in alt or "ממלאת מקום" in alt):
                banned.add("public/" + image.lstrip("/"))
    return banned


def _trusted_candidate_path(source_path: str) -> Path:
    candidate_path = (REPO_ROOT / source_path).resolve()
    trusted_root = REPO_ROOT.resolve()
    if trusted_root != candidate_path and trusted_root not in candidate_path.parents:
        raise RuntimeError("Refusing local fallback path outside trusted checkout")
    return candidate_path


def _topic_score(post: dict[str, Any], source_path: str) -> int:
    text = " ".join(str(post.get(k) or "") for k in ("id", "title", "category", "subcategory", "excerpt")).lower()
    filename = Path(source_path).stem.lower()
    score = 0
    for pattern, hints in TOPIC_FILENAME_RULES:
        if re.search(pattern, text, re.I):
            score += sum(20 for hint in hints if hint in filename)
    return score


def _requires_specific_visual_scene(post: dict[str, Any]) -> bool:
    """Sensitive, concrete article subjects must not receive generic stock."""
    text = " ".join(str(post.get(k) or "") for k in
                    ("id", "title", "subcategory", "excerpt")).lower()
    return bool(re.search(
        r"גן ילדים|גננת|מעון|הסתגלות לגן|פרידה בגן|kindergarten|daycare|preschool|"
        r"morning.dropoff|child.does.not.want.kindergarten|"
        r"גמילה|חיתול|עצירות|potty|toilet|constipation", text, re.I))


def _stable_tiebreak(post: dict[str, Any], source_path: str) -> str:
    identity = str(post.get("slug") or post.get("id") or post.get("title") or "article")
    return hashlib.sha256(f"{identity}|{source_path}".encode("utf-8")).hexdigest()


def _bank_candidates(category: str, banned_paths: set[str]) -> list[tuple[int, str]]:
    rows: list[tuple[int, str]] = []
    payload = load_bank_manifest()
    for entry in payload.get("assets") or []:
        if not isinstance(entry, dict) or entry.get("category") != category:
            continue
        source_path = str(entry.get("path") or "").strip()
        if not source_path or source_path in banned_paths:
            continue
        if not source_path.startswith(f"public/images/fallback/{category}/"):
            continue
        rows.append((0, source_path))
    return rows


def _seed_candidates_for_category(category: str, banned_paths: set[str]) -> list[tuple[int, str]]:
    manifest = load_seed_manifest()
    categories = manifest.get("categories") or {}
    block = categories.get(category) or {}
    rows: list[tuple[int, str]] = []
    seen: set[str] = set()
    for tier, field in ((1, "primary"), (2, "reserve")):
        for source_path in block.get(field) or []:
            source_path = str(source_path)
            if source_path in seen or source_path in banned_paths:
                continue
            seen.add(source_path)
            rows.append((tier, source_path))
    return rows


def _seed_candidates(post: dict[str, Any], banned_paths: set[str]) -> list[tuple[int, str]]:
    return _seed_candidates_for_category(core.article_key(post), banned_paths)


def _candidate_pool(post: dict[str, Any], banned_paths: set[str]) -> list[tuple[int, str]]:
    primary_category = core.article_key(post)
    cascade = CATEGORY_FALLBACK_ORDER.get(primary_category, (primary_category,))
    rows: list[tuple[int, str]] = []
    for step_index, cat in enumerate(cascade):
        tier_offset = step_index * 10
        bank = [(tier + tier_offset, path) for tier, path in _bank_candidates(cat, banned_paths)]
        seed = [(tier + tier_offset, path) for tier, path in _seed_candidates_for_category(cat, banned_paths)]
        rows.extend(bank)
        rows.extend(seed)
    seen: set[str] = set()
    result: list[tuple[int, str]] = []
    for tier, source_path in rows:
        if source_path in seen:
            continue
        seen.add(source_path)
        result.append((tier, source_path))

    return result


def audit_image_pool_capacity(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    existing_hashes, _, _ = collect_existing_image_usage(repo_root)
    bank_payload = load_bank_manifest()
    categories: dict[str, dict[str, int]] = {}
    total_assets = 0
    total_available = 0

    for entry in bank_payload.get("assets") or []:
        if not isinstance(entry, dict):
            continue
        cat = str(entry.get("category") or "generic")
        p = str(entry.get("path") or "").strip()
        cat_stats = categories.setdefault(cat, {"total": 0, "used": 0, "available": 0})
        cat_stats["total"] += 1
        total_assets += 1
        try:
            full_path = (repo_root / p).resolve()
            if full_path.is_file():
                data = full_path.read_bytes()
                if core.candidate_is_duplicate(data, existing_hashes):
                    cat_stats["used"] += 1
                else:
                    cat_stats["available"] += 1
                    total_available += 1
            else:
                cat_stats["used"] += 1
        except Exception:
            cat_stats["used"] += 1

    return {
        "categories": categories,
        "total_assets": total_assets,
        "total_available": total_available,
        "capacity_alert": total_available <= 2,
    }


def try_gemini_variants(
    post: dict[str, Any],
    attempts: list[str],
    existing_hashes: set[str] | None = None,
    *, generation_limit: int = 3,
) -> core.ImageCandidate | None:
    """Use distinct compositions instead of repeating the same image request."""
    variants = (
        "Visual direction: candid medium shot, natural eye-level interaction, warm daylight.",
        "Visual direction: wider environmental documentary frame with relevant home, school, street or cafe context.",
        "Visual direction: intimate but natural emotional moment, restrained expressions, realistic editorial composition.",
    )
    for index, direction in enumerate(variants[:generation_limit], start=1):
        variant_post = dict(post)
        excerpt = str(post.get("excerpt") or "")
        variant_post["excerpt"] = f"{direction} {excerpt}"
        before = len(attempts)
        candidate = try_gemini(variant_post, attempts, existing_hashes=existing_hashes)
        if len(attempts) == before:
            attempts.append(f"gemini-{index}")
        elif attempts[-1] == "gemini":
            attempts[-1] = f"gemini-{index}"
        if candidate:
            candidate.attempts = attempts.copy()
            return candidate
    return None


def try_pixabay(
    post: dict[str, Any],
    attempts: list[str],
    existing_hashes: set[str] | None = None,
) -> core.ImageCandidate | None:
    attempts.append("pixabay")
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key or not v3.google_key():
        return None

    for query_text in core.stock_queries(post):
        query = urllib.parse.quote(query_text)
        try:
            result = core.request_json(
                "GET",
                "https://pixabay.com/api/"
                f"?key={urllib.parse.quote(key)}&q={query}&image_type=photo&orientation=horizontal"
                "&safesearch=true&min_width=1200&min_height=675&per_page=8",
            )
            for photo in result.get("hits") or []:
                if not isinstance(photo, dict):
                    continue
                url = photo.get("largeImageURL") or photo.get("webformatURL")
                source = photo.get("pageURL")
                if not url or not source:
                    continue
                data = core.download(str(url))
                _w, _h, ext = core.validate_candidate(data)
                digest = hashlib.sha256(data).hexdigest()
                if core.candidate_is_duplicate(data, existing_hashes):
                    print("IMAGE_STOCK_REJECTED provider=pixabay reason=sha256_collision", file=sys.stderr)
                    continue
                matched, description = verify_pixels(post, data, ext)
                if matched:
                    return core.ImageCandidate(
                        "Pixabay",
                        data,
                        ext,
                        str(source),
                        description,
                        attempts.copy(),
                    )
        except Exception as exc:
            print(f"IMAGE_PROVIDER_FAILED provider=pixabay error={type(exc).__name__}", file=sys.stderr)
    return None


def local_fallback(
    repo: str,
    post: dict[str, Any],
    _head_ref: str,
    _token: str,
    attempts: list[str],
    *args: Any,
    existing_hashes: set[str] | None = None,
    existing_usage: dict[str, int] | None = None,
    last_used: dict[str, date] | None = None,
    banned_paths: set[str] | None = None,
    **kwargs: Any,
) -> core.ImageCandidate | None:
    """Choose the best concrete local asset; published hero pixels are never reused."""
    attempts.append("local-curated")
    if existing_hashes is None or existing_usage is None or last_used is None:
        discovered_hashes, discovered_usage, discovered_last_used = collect_existing_image_usage(REPO_ROOT)
        existing_hashes = discovered_hashes if existing_hashes is None else existing_hashes
        existing_usage = discovered_usage if existing_usage is None else existing_usage
        last_used = discovered_last_used if last_used is None else last_used
    banned_paths = collect_banned_paths(REPO_ROOT) if banned_paths is None else banned_paths

    category = core.article_key(post)
    policy = load_seed_manifest().get("policy") or {}
    cooldown_days = int(policy.get("reuse_cooldown_days") or 90)
    max_lifetime_uses = int(policy.get("max_lifetime_uses") or 3)
    reserve_min_topic_score = int(policy.get("reserve_min_topic_score") or 1)
    today = date.today()
    unused: list[tuple[int, int, str, str, bytes, str]] = []

    for tier, source_path in _candidate_pool(post, banned_paths):
        try:
            candidate_path = _trusted_candidate_path(source_path)
            if not candidate_path.is_file():
                continue
            data = candidate_path.read_bytes()
            _width, _height, ext = core.validate_candidate(data)
            digest = hashlib.sha256(data).hexdigest()
            score = _topic_score(post, source_path)

            # Image format, dimensions, and category membership are NOT
            # evidence that the depicted scene fits a specific article.
            # Block generic parent/child photos for daycare, potty-training,
            # and similarly concrete editorial subjects. On exhaustion the
            # upstream provider can generate a new photo; otherwise fail closed.
            if _requires_specific_visual_scene(post) and score < 20:
                print(
                    f"IMAGE_LOCAL_FALLBACK_REJECTED category={category} path={source_path} reason=topic_mismatch",
                    file=sys.stderr, flush=True,
                )
                continue

            # Seed reserves are inventory-only unless the article itself gives a
            # concrete semantic reason to use them. This prevents a technically
            # valid but off-topic couples image from becoming a parenting hero.
            if tier == 2 and score < reserve_min_topic_score:
                continue

            pixels = "pixels:" + core.image_pixel_sha256(data)
            if not core.candidate_is_duplicate(data, existing_hashes):
                unused.append((tier, -score, _stable_tiebreak(post, source_path), source_path, data, ext))
                continue

            # Any byte- or pixel-level match is already a published hero and is not reusable.
            continue
        except Exception as exc:
            print(
                f"IMAGE_LOCAL_FALLBACK_REJECTED category={category} path={source_path} error={type(exc).__name__}",
                file=sys.stderr,
                flush=True,
            )

    if unused:
        unused.sort()
        tier, _neg_score, _stable, source_path, data, ext = unused[0]
        print(
            f"IMAGE_LOCAL_FALLBACK_READY category={category} tier={tier} path={source_path} reuse=0",
            file=sys.stderr,
            flush=True,
        )
        visual_match = CATEGORY_DESCRIPTIONS.get(category, CATEGORY_DESCRIPTIONS["couples"])
        bank_payload = load_bank_manifest()
        for entry in bank_payload.get("assets") or []:
            if isinstance(entry, dict) and entry.get("path") == source_path and entry.get("description"):
                visual_match = str(entry["description"]).strip()
                break
        return core.ImageCandidate(
            "Local",
            data,
            ext,
            f"local://{source_path}",
            visual_match,
            attempts.copy(),
        )

    print(
        f"IMAGE_LOCAL_FALLBACK_EXHAUSTED category={category} reason=no_unused_unique_asset",
        file=sys.stderr,
        flush=True,
    )
    return None

def choose_candidate(
    repo: str,
    post: dict[str, Any],
    head_ref: str,
    token: str,
    *args: Any,
    existing_hashes: set[str] | None = None,
    **kwargs: Any,
) -> core.ImageCandidate | None:
    discovered_hashes, existing_usage, last_used = collect_existing_image_usage(REPO_ROOT)
    if existing_hashes is None:
        existing_hashes = discovered_hashes
    attempts: list[str] = []

    for provider in (try_gemini_variants, try_pexels, try_pixabay):
        options = {'generation_limit': 2} if provider is try_gemini_variants else {}
        candidate = provider(post, attempts, existing_hashes=existing_hashes, **options)
        if candidate:
            return candidate

    candidate = local_fallback(
        repo, post, head_ref, token, attempts,
        existing_hashes=existing_hashes, existing_usage=existing_usage,
        last_used=last_used, banned_paths=collect_banned_paths(REPO_ROOT),
    )
    if candidate:
        return candidate
    # Spend the final existing owned-generation slot on a genuinely new scene,
    # rather than redispatching a workflow or relaxing the catalog reuse gate.
    fresh_post = dict(post)
    fresh_post['excerpt'] = (
        'IMAGE_CATALOG_EXHAUSTED: Generate a fresh owned replacement photograph. '
        'Use a distinct concrete scene relevant to this article, real people and '
        'natural interaction. No text, logos, symbolic placeholders or recycled '
        'composition. ' + str(post.get('excerpt') or '')
    )
    candidate = try_gemini(fresh_post, attempts, existing_hashes=existing_hashes)
    if attempts and attempts[-1] == 'gemini':
        attempts[-1] = 'gemini-3-catalog-replenishment'
    if candidate:
        candidate.attempts = attempts.copy()
    return candidate



v3.local_fallback = local_fallback
v3.choose_candidate = choose_candidate
ensure_image = v3.ensure_image


def main() -> int:
    provider_preflight()
    load_seed_manifest()
    return v3.main()


if __name__ == "__main__":
    raise SystemExit(main())
