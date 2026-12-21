#!/usr/bin/env python3
"""Media asset preparation and strict QA for KESHER organic social distribution.

Rules enforced:
- Full 16:9 Overview videos remain exclusively for YouTube and the website.
- Instagram article posts receive a dedicated 4:5 portrait JPEG (1080x1350)
  framed cleanly from the verified article hero photo (no watermarks, no broken text).
- Facebook & Instagram Reels MUST use the exact original verified 9:16 Short MP4
  with its original Hebrew NotebookLM narration. Never synthesize or replace audio,
  and never crop a 16:9 video into a Reel.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

IG_4X5_WIDTH = 1080
IG_4X5_HEIGHT = 1350
IG_4X5_RATIO = IG_4X5_WIDTH / IG_4X5_HEIGHT  # 0.8
REEL_MIN_DURATION_SEC = 10.0
REEL_MAX_DURATION_SEC = 90.0
REQUIRED_AUDIO_SOURCE = "original_hebrew_notebooklm_only"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_instagram_4x5_image(src_path: Path, dst_path: Path) -> dict[str, Any]:
    """Create a clean 1080x1350 (4:5) portrait JPEG from the verified article hero."""
    if not src_path.is_file():
        raise FileNotFoundError(f"HERO_IMAGE_MISSING: {src_path}")
    with Image.open(src_path) as im:
        rgb = im.convert("RGB")
        if rgb.width < 600 or rgb.height < 400:
            raise ValueError(f"HERO_IMAGE_TOO_SMALL: {rgb.width}x{rgb.height}")
        # Slightly upper-centered crop preserves faces and main subjects naturally.
        framed = ImageOps.fit(
            rgb,
            (IG_4X5_WIDTH, IG_4X5_HEIGHT),
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.42),
        )
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        framed.save(dst_path, format="JPEG", quality=90, optimize=True, progressive=True)
    return verify_instagram_4x5_image(dst_path)


def verify_instagram_4x5_image(source: Path | bytes) -> dict[str, Any]:
    """Validate that an Instagram article image is a crisp 4:5 (1080x1350) JPEG."""
    errors: list[str] = []
    raw = source.read_bytes() if isinstance(source, Path) else bytes(source)
    if len(raw) < 12_000:
        errors.append(f"image_too_small_bytes:{len(raw)}")
    width = height = 0
    fmt = ""
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            fmt = str(im.format or "").upper()
            width, height = im.size
    except Exception as exc:
        errors.append(f"invalid_image:{exc}")
        return {"ok": False, "errors": errors, "width": 0, "height": 0, "format": "", "bytes": len(raw)}

    if fmt != "JPEG":
        errors.append(f"unsupported_format:{fmt}")
    if width != IG_4X5_WIDTH or height != IG_4X5_HEIGHT:
        errors.append(f"unexpected_dimensions:{width}x{height}_expected_{IG_4X5_WIDTH}x{IG_4X5_HEIGHT}")
    ratio = round(width / height, 4) if height else 0.0
    if abs(ratio - IG_4X5_RATIO) > 0.01:
        errors.append(f"wrong_aspect_ratio:{ratio}")

    return {
        "ok": not errors,
        "errors": errors,
        "width": width,
        "height": height,
        "aspect_ratio": "4:5",
        "format": fmt,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def probe_video_streams(mp4_path: Path) -> dict[str, Any]:
    """Inspect video and audio stream metadata via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(mp4_path),
    ]
    out = subprocess.check_output(cmd, text=True, timeout=30)
    data = json.loads(out)
    streams = data.get("streams") or []
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    fmt = data.get("format") or {}
    duration = float(fmt.get("duration") or 0.0)
    width = int(video_streams[0].get("width") or 0) if video_streams else 0
    height = int(video_streams[0].get("height") or 0) if video_streams else 0
    return {
        "width": width,
        "height": height,
        "duration_sec": round(duration, 2),
        "video_streams": len(video_streams),
        "audio_streams": len(audio_streams),
        "video_codec": str(video_streams[0].get("codec_name") or "") if video_streams else "",
        "audio_codec": str(audio_streams[0].get("codec_name") or "") if audio_streams else "",
    }


def verify_reel_mp4_qa(
    mp4_path: Path,
    manifest: dict[str, Any],
    *,
    expected_slug: str,
    expected_source_sha256: str,
    probe_fn=probe_video_streams,
) -> dict[str, Any]:
    """Strictly verify a 9:16 Short MP4 before Facebook/Instagram Reel upload.

    Enforces:
    - Exact original NotebookLM Hebrew narration (never newly generated voiceover)
    - Native 9:16 portrait dimensions (1080x1920, no 16:9 landscape crop)
    - Readable Hebrew RTL / safe-zones QA flag from Short V4 technical gate
    - Exact SHA-256 binding to both the MP4 bytes and the canonical article source
    """
    errors: list[str] = []
    if not mp4_path.is_file():
        return {"ok": False, "errors": [f"reel_mp4_missing:{mp4_path}"]}
    if not isinstance(manifest, dict):
        return {"ok": False, "errors": ["reel_manifest_invalid"]}

    if str(manifest.get("slug") or "") != expected_slug:
        errors.append("manifest_slug_mismatch")
    if str(manifest.get("source_sha256") or "") != expected_source_sha256:
        errors.append("manifest_source_sha256_mismatch")
    if str(manifest.get("audio") or "") != REQUIRED_AUDIO_SOURCE:
        errors.append(f"invalid_audio_provenance:{manifest.get('audio')}")
    if manifest.get("no_landscape_crop") is not True:
        errors.append("no_landscape_crop_not_verified")
    if manifest.get("readable_rtl_verified") is not True:
        errors.append("readable_rtl_not_verified")

    actual_sha = sha256_file(mp4_path)
    expected_mp4_sha = str(manifest.get("mp4_sha256") or "").strip().lower()
    if not expected_mp4_sha or actual_sha != expected_mp4_sha:
        errors.append("reel_mp4_sha256_mismatch")

    try:
        probe = probe_fn(mp4_path)
    except Exception as exc:
        errors.append(f"ffprobe_failed:{exc}")
        return {"ok": False, "errors": errors, "mp4_sha256": actual_sha}

    w, h = int(probe.get("width") or 0), int(probe.get("height") or 0)
    if probe.get("video_streams", 0) < 1:
        errors.append("missing_video_stream")
    if probe.get("audio_streams", 0) < 1:
        errors.append("missing_audio_stream")
    if w != 1080 or h != 1920 or w >= h:
        errors.append(f"non_portrait_9_16_dimensions:{w}x{h}")
    duration = float(probe.get("duration_sec") or 0.0)
    if duration < REEL_MIN_DURATION_SEC or duration > REEL_MAX_DURATION_SEC:
        errors.append(f"duration_out_of_reel_bounds:{duration}")

    return {
        "ok": not errors,
        "errors": errors,
        "mp4_sha256": actual_sha,
        "bytes": mp4_path.stat().st_size,
        "probe": probe,
        "audio": REQUIRED_AUDIO_SOURCE,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Prepare and verify KESHER social media assets.")
    parser.add_argument("--slug", action="append", default=[], help="Article slug(s) to generate 4:5 IG images for")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()

    results = {}
    for slug in args.slug:
        src = args.root / "public" / "images" / "blog" / f"{slug}.jpg"
        dst = args.root / "public" / "images" / "social" / "ig-4x5" / f"{slug}.jpg"
        results[slug] = build_instagram_4x5_image(src, dst)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if all(r.get("ok") for r in results.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
