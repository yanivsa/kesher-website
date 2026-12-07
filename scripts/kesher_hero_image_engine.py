#!/usr/bin/env python3
"""Unified, resilient 16:9 photographic hero image engine for KESHER.

Tries up to 3 attempts across AI & stock providers (Gemini -> DeepAI ->
Pollinations.ai (no API key required) -> Pexels -> Pixabay -> Unsplash),
and if all external providers fail, falls back to the local image bank
(unused images first, then 30-day smart reuse) so publishing never stalls.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import random
import re
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
TARGET_W = 1200
TARGET_H = 675
MIN_BYTES = 15_000


def _http_get_bytes(url: str, headers: dict[str, str] | None = None, timeout: int = 45) -> bytes:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "kesher-hero-engine/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str] | None = None, timeout: int = 60) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    hdrs = {"Content-Type": "application/json", "User-Agent": "kesher-hero-engine/1.0"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _normalize_to_16_9_jpeg(raw_bytes: bytes) -> bytes:
    """Center-crop and resize any valid image to 1200x675 JPEG."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        rgb = img.convert("RGB")
        w, h = rgb.size
        if w < 400 or h < 250:
            raise ValueError(f"Image too small: {w}x{h}")
        target_ratio = TARGET_W / TARGET_H
        cur_ratio = w / h
        if cur_ratio > target_ratio:
            new_w = int(h * target_ratio)
            left = (w - new_w) // 2
            rgb = rgb.crop((left, 0, left + new_w, h))
        elif cur_ratio < target_ratio:
            new_h = int(w / target_ratio)
            top = (h - new_h) // 2
            rgb = rgb.crop((0, top, w, top + new_h))
        resized = rgb.resize((TARGET_W, TARGET_H), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        resized.save(out, format="JPEG", quality=90, optimize=True)
        result = out.getvalue()
        if len(result) < MIN_BYTES:
            raise ValueError(f"Normalized JPEG too small: {len(result)} bytes")
        return result


def _english_prompt(post: dict[str, Any]) -> str:
    slug = str(post.get("slug") or post.get("id") or "family-support").replace("-", " ")
    cat = str(post.get("category") or "")
    if "זוגי" in cat or "couple" in slug:
        scene = "warm natural editorial photograph of an Israeli couple in their 30s-40s talking calmly together in a sunlit modern living room, coffee cups on wooden table, authentic candid moment"
    elif "גישור" in cat or "divorce" in slug or "two homes" in slug:
        scene = "warm natural editorial photograph of two parents having a calm respectful conversation at a bright wooden table, soft daylight, supportive atmosphere"
    else:
        scene = "warm natural editorial photograph of a supportive parent and child together in a sunlit modern home, authentic candid moment, soft natural light"
    return (
        f"{scene}, topic: {slug}, photorealistic 35mm photography, shallow depth of field, "
        "no text, no watermarks, no logos, 16:9 widescreen"
    )


def _try_gemini(prompt: str) -> bytes | None:
    key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if not key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent?key={key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }
    res = _http_post_json(url, payload, timeout=60)
    for cand in res.get("candidates") or []:
        for part in (cand.get("content") or {}).get("parts") or []:
            inline = part.get("inlineData") or {}
            if inline.get("data"):
                import base64
                return _normalize_to_16_9_jpeg(base64.b64decode(inline["data"]))
    return None


def _try_deepai(prompt: str) -> bytes | None:
    key = os.environ.get("DEEPAI_API_KEY", "").strip()
    if not key:
        return None
    body = urllib.parse.urlencode({"text": prompt, "width": "1280", "height": "720"}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.deepai.org/api/text2img",
        data=body,
        headers={"api-key": key, "User-Agent": "kesher-hero-engine/1.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    out_url = res.get("output_url")
    if not out_url:
        return None
    return _normalize_to_16_9_jpeg(_http_get_bytes(out_url, timeout=45))


def _try_pollinations(prompt: str, seed: int) -> bytes | None:
    encoded = urllib.parse.quote(prompt[:400])
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1200&height=675&nologo=true&seed={seed}&model=flux"
    raw = _http_get_bytes(url, timeout=60)
    return _normalize_to_16_9_jpeg(raw)


def _try_pexels(slug: str) -> bytes | None:
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        return None
    q = urllib.parse.quote(slug.replace("-", " ")[:80])
    req = urllib.request.Request(
        f"https://api.pexels.com/v1/search?query={q}&orientation=landscape&per_page=5",
        headers={"Authorization": key, "User-Agent": "kesher-hero-engine/1.0"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    for photo in res.get("photos") or []:
        src = (photo.get("src") or {}).get("large2x") or (photo.get("src") or {}).get("landscape")
        if src:
            return _normalize_to_16_9_jpeg(_http_get_bytes(src, timeout=30))
    return None


def _local_bank_fallback(slug: str, existing_posts: list[dict[str, Any]]) -> tuple[bytes, str]:
    """Pick an unused image from public/images, or smart-reuse one older than 30 days."""
    used_paths: dict[str, str] = {}
    for p in existing_posts:
        img = str(p.get("image") or "").lstrip("/")
        if img:
            used_paths[img] = str(p.get("date") or "2026-01-01")[:10]

    candidates: list[Path] = []
    for folder in ("public/images/generated/blog", "public/images/blog", "public/images/fallback"):
        d = ROOT / folder
        if d.is_dir():
            for f in d.rglob("*"):
                if f.is_file() and f.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    candidates.append(f)

    unused = [f for f in candidates if str(f.relative_to(ROOT / "public")) not in used_paths]
    if unused:
        chosen = random.Random(slug).choice(unused)
        return _normalize_to_16_9_jpeg(chosen.read_bytes()), f"local-unused:{chosen.name}"

    cutoff = (date.today() - timedelta(days=30)).isoformat()
    stale = [f for f in candidates if used_paths.get(str(f.relative_to(ROOT / "public")), "9999-99-99") <= cutoff]
    pool = stale or candidates
    if not pool:
        raise RuntimeError("NO_LOCAL_FALLBACK_IMAGES_FOUND")
    chosen = random.Random(slug).choice(pool)
    return _normalize_to_16_9_jpeg(chosen.read_bytes()), f"local-reuse-30d:{chosen.name}"


def ensure_hero_image(
    post: dict[str, Any],
    existing_posts: list[dict[str, Any]],
    *,
    max_attempts: int = 3,
) -> dict[str, Any]:
    """Generate or select a 16:9 photographic hero image with 3-attempt retry + local fallback."""
    slug = str(post.get("slug") or post.get("id") or "article").strip()
    rel_path = f"/images/blog/{slug}.jpg"
    out_file = ROOT / "public" / rel_path.lstrip("/")
    out_file.parent.mkdir(parents=True, exist_ok=True)

    prompt = _english_prompt(post)
    providers = [
        ("Gemini", lambda attempt: _try_gemini(prompt)),
        ("Pollinations", lambda attempt: _try_pollinations(prompt, seed=abs(hash(f"{slug}-{attempt}")) % 100000)),
        ("Pexels", lambda attempt: _try_pexels(slug)),
        ("DeepAI", lambda attempt: _try_deepai(prompt)),
    ]

    jpeg_bytes: bytes | None = None
    provider_used = ""
    is_fallback = False

    for attempt in range(1, max_attempts + 1):
        for name, fn in providers:
            try:
                res = fn(attempt)
                if res:
                    jpeg_bytes = res
                    provider_used = name
                    break
            except Exception as exc:
                print(f"[hero-image] attempt {attempt} {name} failed: {exc}")
        if jpeg_bytes:
            break

    if not jpeg_bytes:
        jpeg_bytes, provider_used = _local_bank_fallback(slug, existing_posts)
        is_fallback = True

    out_file.write_bytes(jpeg_bytes)
    alt = str(post.get("imageAlt") or "").strip()
    if len(alt) < 20 or not re.search(r"[\u0590-\u05FF]", alt):
        title = str(post.get("title") or "הדרכת הורים וזוגיות").strip()
        alt = f"צילום עריכתי הממחיש את הנושא: {title}"[:160]

    return {
        "image": rel_path,
        "imageAlt": alt,
        "imageProvider": provider_used,
        "imageIsFallback": is_fallback,
        "imageSha256": hashlib.sha256(jpeg_bytes).hexdigest(),
    }
