#!/usr/bin/env python3
"""Backfill YouTube video descriptions with validated GEO/AEO copy.

Preserves existing title, tags, categoryId, language, and privacyStatus.
Saves a full pre-update backup JSON before issuing any PUT requests, then
reads back each updated video to verify the live description matches.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

EXPECTED_CHANNEL_ID = "UCx5fEFvdVf28HLAR2dFW64Q"
MAX_UTF8_BYTES = 5000
MAX_CHARS = 5000


def validate_description(video_id: str, description: str) -> list[str]:
    errors: list[str] = []
    if not description or not description.strip():
        errors.append("empty description")
    if "\u2014" in description:
        errors.append("contains em dash (\\u2014)")
    emojis = [
        ch for ch in description
        if ord(ch) >= 0x1F000 or (0x2600 <= ord(ch) <= 0x27BF)
    ]
    if emojis:
        errors.append(f"contains emojis: {''.join(emojis[:5])}")
    if len(description) > MAX_CHARS:
        errors.append(f"char length {len(description)} exceeds {MAX_CHARS}")
    utf8_len = len(description.encode("utf-8"))
    if utf8_len > MAX_UTF8_BYTES:
        errors.append(f"utf-8 byte length {utf8_len} exceeds {MAX_UTF8_BYTES}")
    if "\n- " not in description:
        errors.append("missing bullet list ('\\n- ')")
    if "https://kesher.saharoni.com" not in description:
        errors.append("missing https://kesher.saharoni.com link")
    return [f"{video_id}: {err}" for err in errors]


def request_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    data: bytes | None = None,
) -> dict:
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} on {method} {url}: {body[:500]}") from exc


def refresh_access_token() -> str:
    required = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
    missing = [k for k in required if not os.environ.get(k, "").strip()]
    if missing:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
    payload = urllib.parse.urlencode({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"].strip(),
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),
        "grant_type": "refresh_token",
    }).encode("utf-8")
    resp = request_json("https://oauth2.googleapis.com/token", method="POST", data=payload)
    token = resp.get("access_token")
    if not token:
        raise RuntimeError("OAuth token refresh succeeded without access_token")
    return token


def main() -> int:
    parser = argparse.ArgumentParser(description="Backfill YouTube GEO/AEO descriptions")
    parser.add_argument("--manifest", required=True, help="Path to JSON manifest")
    parser.add_argument("--backup-out", default="youtube_descriptions_backup.json")
    parser.add_argument("--receipt-out", default="youtube_backfill_receipt.json")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with open(args.manifest, encoding="utf-8") as f:
        manifest = json.load(f)

    expected_channel = manifest.get("channel_id") or EXPECTED_CHANNEL_ID
    videos = manifest.get("videos") or []
    if not videos:
        print("ERROR: manifest contains no videos", file=sys.stderr)
        return 2

    all_errors: list[str] = []
    for entry in videos:
        all_errors.extend(validate_description(entry["video_id"], entry["description"]))
    if all_errors:
        print("VALIDATION_FAILED:", file=sys.stderr)
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 3

    print(f"VALIDATION_OK count={len(videos)}")
    if args.validate_only:
        return 0

    token = refresh_access_token()
    auth_headers = {"Authorization": f"Bearer {token}"}

    mine = request_json(
        "https://www.googleapis.com/youtube/v3/channels?part=id&mine=true",
        headers=auth_headers,
    )
    channel_ids = [item.get("id") for item in mine.get("items", [])]
    if channel_ids != [expected_channel]:
        raise RuntimeError(f"Channel mismatch: expected [{expected_channel}], got {channel_ids}")
    print(f"CHANNEL_VERIFIED id={expected_channel}")

    ids_param = ",".join(v["video_id"] for v in videos)
    query = urllib.parse.urlencode({"part": "snippet,status", "id": ids_param})
    before_resp = request_json(
        f"https://www.googleapis.com/youtube/v3/videos?{query}",
        headers=auth_headers,
    )
    by_id = {row["id"]: row for row in before_resp.get("items", [])}

    missing_ids = [v["video_id"] for v in videos if v["video_id"] not in by_id]
    if missing_ids:
        raise RuntimeError(f"Videos not found via YouTube API: {missing_ids}")

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    backup_payload = {
        "backed_up_at": now_iso,
        "channel_id": expected_channel,
        "manifest": args.manifest,
        "videos": {},
    }
    for entry in videos:
        vid = entry["video_id"]
        row = by_id[vid]
        snippet = row.get("snippet") or {}
        if snippet.get("channelId") != expected_channel:
            raise RuntimeError(f"Refusing to modify foreign video {vid} (channel={snippet.get('channelId')})")
        backup_payload["videos"][vid] = {
            "title": snippet.get("title", ""),
            "description": snippet.get("description", ""),
            "tags": snippet.get("tags", []),
            "categoryId": snippet.get("categoryId", "22"),
            "defaultLanguage": snippet.get("defaultLanguage"),
            "defaultAudioLanguage": snippet.get("defaultAudioLanguage"),
            "privacyStatus": (row.get("status") or {}).get("privacyStatus"),
        }

    with open(args.backup_out, "w", encoding="utf-8") as f:
        json.dump(backup_payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"BACKUP_SAVED path={args.backup_out} count={len(backup_payload['videos'])}")

    results = []
    for entry in videos:
        vid = entry["video_id"]
        target_desc = entry["description"]
        prev = backup_payload["videos"][vid]
        old_len = len(prev["description"])
        new_len = len(target_desc)

        hebrew_codes = {"he", "iw"}
        lang_needs_repair = (
            prev.get("defaultLanguage") not in hebrew_codes
            or prev.get("defaultAudioLanguage") not in hebrew_codes
        )

        if prev["description"] == target_desc and not lang_needs_repair:
            print(f"VIDEO_UNCHANGED {vid} chars={new_len}")
            results.append({
                "video_id": vid,
                "title": prev["title"],
                "status": "unchanged",
                "old_chars": old_len,
                "new_chars": new_len,
            })
            continue

        if args.dry_run:
            print(f"DRY_RUN_WOULD_UPDATE {vid} old_chars={old_len} new_chars={new_len} lang_repair={lang_needs_repair}")
            results.append({
                "video_id": vid,
                "title": prev["title"],
                "status": "dry_run",
                "old_chars": old_len,
                "new_chars": new_len,
                "lang_repair": lang_needs_repair,
            })
            continue

        new_snippet: dict = {
            "title": prev["title"],
            "description": target_desc,
            "categoryId": str(prev.get("categoryId") or "22"),
            "defaultLanguage": prev["defaultLanguage"] if prev.get("defaultLanguage") in hebrew_codes else "iw",
            "defaultAudioLanguage": prev["defaultAudioLanguage"] if prev.get("defaultAudioLanguage") in hebrew_codes else "iw",
        }
        if prev.get("tags"):
            new_snippet["tags"] = prev["tags"]

        body_bytes = json.dumps(
            {"id": vid, "snippet": new_snippet},
            ensure_ascii=False,
        ).encode("utf-8")
        put_headers = {
            **auth_headers,
            "Content-Type": "application/json; charset=UTF-8",
            "Content-Length": str(len(body_bytes)),
        }
        request_json(
            "https://www.googleapis.com/youtube/v3/videos?part=snippet",
            method="PUT",
            headers=put_headers,
            data=body_bytes,
        )

        # Read back and verify
        v_query = urllib.parse.urlencode({"part": "snippet,status", "id": vid})
        after_resp = request_json(
            f"https://www.googleapis.com/youtube/v3/videos?{v_query}",
            headers=auth_headers,
        )
        after_rows = after_resp.get("items") or []
        if len(after_rows) != 1 or (after_rows[0].get("snippet") or {}).get("description") != target_desc:
            raise RuntimeError(f"POST_UPDATE_VERIFY_FAILED for {vid}")

        print(f"VIDEO_UPDATED_VERIFIED {vid} old_chars={old_len} new_chars={new_len} privacy={(after_rows[0].get('status') or {}).get('privacyStatus')}")
        results.append({
            "video_id": vid,
            "title": prev["title"],
            "status": "updated_verified",
            "old_chars": old_len,
            "new_chars": new_len,
            "privacyStatus": (after_rows[0].get("status") or {}).get("privacyStatus"),
            "url": f"https://www.youtube.com/watch?v={vid}",
        })

    receipt = {
        "completed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "channel_id": expected_channel,
        "manifest": args.manifest,
        "dry_run": args.dry_run,
        "results": results,
    }
    with open(args.receipt_out, "w", encoding="utf-8") as f:
        json.dump(receipt, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"RECEIPT_SAVED path={args.receipt_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
