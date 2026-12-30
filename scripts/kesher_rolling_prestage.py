#!/usr/bin/env python3
"""Fail-closed Phase 2 pre-stage media contract & manifest builder for KESHER rolling inventory.

Default-disabled: requires KESHER_ROLLING_PRESTAGE_ENABLED=true and an approved,
non-HOLD immutable candidate from docs/kesher-rolling-inventory.json.
Never publishes publicly, never bypasses QA/voice/CI gates, and never creates a new cron.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ISRAEL_TZ = ZoneInfo("Asia/Jerusalem")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+){2,6}$")
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
REQUIRED_QA_GATES = (
    "visual_status",
    "semantic_status",
    "metadata_status",
    "female_hebrew_voice_verified",
    "native_portrait_short_verified",
)


class PrestageError(ValueError):
    """Raised whenever a fail-closed rolling pre-stage invariant is violated."""


def is_prestage_enabled(env: dict[str, str] | None = None) -> bool:
    source = os.environ if env is None else env
    return str(source.get("KESHER_ROLLING_PRESTAGE_ENABLED") or "").strip().lower() in {
        "true",
        "1",
        "yes",
    }


def canonical_content_sha256(post: dict[str, Any]) -> str:
    payload = {
        "slug": str(post.get("slug") or "").strip(),
        "title": str(post.get("title") or "").strip(),
        "excerpt": str(post.get("excerpt") or "").strip(),
        "directAnswer": str(post.get("directAnswer") or "").strip(),
        "content": str(post.get("content") or "").strip(),
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def compute_scheduled_publish_at_utc(slot_date: str, israel_hour: int = 7) -> str:
    parsed = dt.date.fromisoformat(slot_date)
    if parsed.isoformat() != slot_date:
        raise PrestageError("invalid_slot_date")
    if not 0 <= israel_hour <= 23:
        raise PrestageError("invalid_israel_hour")
    local_dt = dt.datetime(parsed.year, parsed.month, parsed.day, israel_hour, 0, 0, tzinfo=ISRAEL_TZ)
    return local_dt.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_prestage_manifest(
    entry: dict[str, Any],
    post: dict[str, Any],
    contract: dict[str, Any],
    *,
    env: dict[str, str] | None = None,
    privacy_status: str = "private",
) -> dict[str, Any]:
    if not is_prestage_enabled(env):
        raise PrestageError("prestage_disabled_by_default")

    slug = str(entry.get("slug") or "").strip()
    if not SLUG_RE.fullmatch(slug):
        raise PrestageError("invalid_slug")
    if str(post.get("slug") or "").strip() != slug:
        raise PrestageError("post_slug_mismatch")

    hold_slugs = set(contract.get("hold_slugs") or [])
    if slug in hold_slugs:
        raise PrestageError(f"candidate_on_hold:{slug}")

    required_privacy = str(contract.get("required_privacy_status_on_prestage") or "private")
    if privacy_status != required_privacy or privacy_status != "private":
        raise PrestageError("prestage_must_be_private_only")

    slot = str(entry.get("slot") or "").strip()
    israel_hour = int(contract.get("default_israel_publish_hour", 7))
    publish_at_utc = compute_scheduled_publish_at_utc(slot, israel_hour)
    source_sha = canonical_content_sha256(post)

    return {
        "version": 1,
        "mode": "prestage_private_only",
        "backlog_id": str(entry.get("backlog_id") or "").strip(),
        "issue": int(entry["issue"]),
        "slug": slug,
        "slot": slot,
        "source_sha256": source_sha,
        "youtube_upload_policy": {
            "privacyStatus": "private",
            "publishAt": publish_at_utc,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
            "requires_video_update_scope": False,
        },
        "media_formats": {
            "overview_16_9": {"status": "pending_generation", "youtube_id": None, "media_sha256": None},
            "short_9_16": {"status": "pending_generation", "youtube_id": None, "media_sha256": None},
        },
        "qa_receipt": {gate: "pending" for gate in REQUIRED_QA_GATES},
        "release_authorized": False,
    }


def verify_release_readiness(
    manifest: dict[str, Any],
    *,
    live_article_http_status: int,
    live_article_sha256: str,
) -> dict[str, Any]:
    if live_article_http_status != 200:
        raise PrestageError(f"live_article_not_public:HTTP_{live_article_http_status}")

    expected_sha = str(manifest.get("source_sha256") or "")
    if not SHA256_RE.fullmatch(expected_sha) or live_article_sha256 != expected_sha:
        raise PrestageError("live_article_sha256_mismatch")

    qa = manifest.get("qa_receipt") or {}
    for gate in REQUIRED_QA_GATES:
        val = qa.get(gate)
        if val not in ("approved", True):
            raise PrestageError(f"qa_gate_not_approved:{gate}")

    media = manifest.get("media_formats") or {}
    for fmt in ("overview_16_9", "short_9_16"):
        row = media.get(fmt) or {}
        if not str(row.get("youtube_id") or "").strip():
            raise PrestageError(f"missing_prestaged_youtube_id:{fmt}")
        if not SHA256_RE.fullmatch(str(row.get("media_sha256") or "")):
            raise PrestageError(f"missing_prestaged_media_sha256:{fmt}")

    return {
        "slug": manifest["slug"],
        "slot": manifest["slot"],
        "source_sha256": expected_sha,
        "ready_for_public_activation": True,
        "overview_youtube_id": media["overview_16_9"]["youtube_id"],
        "short_youtube_id": media["short_9_16"]["youtube_id"],
    }


def self_test() -> None:
    contract = {
        "required_privacy_status_on_prestage": "private",
        "default_israel_publish_hour": 7,
        "hold_slugs": ["winter-potty-training-clothes-kindergarten"],
    }
    entry = {
        "issue": 1728,
        "backlog_id": "KB-059",
        "slot": "2026-12-30",
        "slug": "children-independent-study-habits",
    }
    post = {
        "slug": "children-independent-study-habits",
        "title": "הרגלי למידה אצל ילדים",
        "excerpt": "תקציר",
        "directAnswer": "תשובה ישירה",
        "content": "<p>גוף מאמר נעול</p>",
    }

    # 1. Default disabled must fail closed
    try:
        build_prestage_manifest(entry, post, contract, env={})
    except PrestageError as exc:
        assert str(exc) == "prestage_disabled_by_default"
    else:
        raise AssertionError("prestage allowed when disabled")

    enabled_env = {"KESHER_ROLLING_PRESTAGE_ENABLED": "true"}

    # 2. HOLD candidate must fail closed
    hold_entry = {**entry, "slug": "winter-potty-training-clothes-kindergarten"}
    hold_post = {**post, "slug": "winter-potty-training-clothes-kindergarten"}
    try:
        build_prestage_manifest(hold_entry, hold_post, contract, env=enabled_env)
    except PrestageError as exc:
        assert "candidate_on_hold" in str(exc)
    else:
        raise AssertionError("HOLD candidate allowed")

    # 3. Non-private upload during prestage must fail closed
    try:
        build_prestage_manifest(entry, post, contract, env=enabled_env, privacy_status="unlisted")
    except PrestageError as exc:
        assert str(exc) == "prestage_must_be_private_only"
    else:
        raise AssertionError("non-private prestage allowed")

    # 4. Valid prestage manifest builds cleanly with UTC publishAt (07:00 IST = 05:00Z in winter)
    manifest = build_prestage_manifest(entry, post, contract, env=enabled_env)
    assert manifest["youtube_upload_policy"]["privacyStatus"] == "private"
    assert manifest["youtube_upload_policy"]["publishAt"] == "2026-12-30T05:00:00Z"
    assert manifest["release_authorized"] is False

    # 5. Release readiness fails before QA and media IDs are complete
    try:
        verify_release_readiness(
            manifest,
            live_article_http_status=200,
            live_article_sha256=manifest["source_sha256"],
        )
    except PrestageError as exc:
        assert str(exc).startswith("qa_gate_not_approved:")
    else:
        raise AssertionError("release allowed before QA approval")

    # 6. Release readiness passes only when HTTP 200, exact SHA, all QA gates, and both media IDs exist
    manifest["qa_receipt"] = {gate: "approved" for gate in REQUIRED_QA_GATES}
    manifest["media_formats"]["overview_16_9"] = {
        "status": "prestaged_private",
        "youtube_id": "YT_OV_TEST1",
        "media_sha256": "a" * 64,
    }
    manifest["media_formats"]["short_9_16"] = {
        "status": "prestaged_private",
        "youtube_id": "YT_SH_TEST1",
        "media_sha256": "b" * 64,
    }
    ready = verify_release_readiness(
        manifest,
        live_article_http_status=200,
        live_article_sha256=manifest["source_sha256"],
    )
    assert ready["ready_for_public_activation"] is True

    # 7. SHA mismatch between locked candidate and live article must fail closed
    try:
        verify_release_readiness(
            manifest,
            live_article_http_status=200,
            live_article_sha256="0" * 64,
        )
    except PrestageError as exc:
        assert str(exc) == "live_article_sha256_mismatch"
    else:
        raise AssertionError("SHA mismatch allowed")

    print("rolling prestage phase 2 self-test passed")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument(
        "--contract",
        type=Path,
        default=ROOT / "docs" / "kesher-rolling-prestage-contract.json",
    )
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    contract = json.loads(args.contract.read_text(encoding="utf-8"))
    print(
        json.dumps(
            {
                "phase": contract.get("phase"),
                "enabled": is_prestage_enabled(),
                "required_privacy": contract.get("required_privacy_status_on_prestage"),
                "hold_count": len(contract.get("hold_slugs") or []),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
