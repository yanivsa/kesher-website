#!/usr/bin/env python3
"""Update YouTube video or Shorts descriptions with GEO/AEO validation, backup, and readback.

Supports:
- Direct YouTube Data API v3 (OAuth env vars ``YOUTUBE_CLIENT_ID``/``YOUTUBE_CLIENT_SECRET``/
  ``YOUTUBE_REFRESH_TOKEN`` or cached ``scripts/token-kesher-youtube.pickle``)
- Composio MCP fallback (``--backend composio``)
- Single-video CLI mode and batch ``--manifest`` mode (with ``--dry-run``)

Safety invariants:
1. Validates description against Kesher's GEO/AEO + YouTube 5,000-byte UTF-8 rules first.
2. Enforces ``channelId == UCx5fEFvdVf28HLAR2dFW64Q`` before any write.
3. Fetches and backs up current snippet + statistics to ``backups/youtube/`` before mutation.
4. Preserves existing ``title`` (unless overridden), ``tags``, ``categoryId``, and Hebrew language codes.
5. Performs post-update GET readback verification to confirm exact remote match.
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from youtube_description_validator import (
    assert_valid_youtube_geo_aeo_description,
    inspect_description_metrics,
)

EXPECTED_CHANNEL_ID = "UCx5fEFvdVf28HLAR2dFW64Q"
DEFAULT_ACCOUNT_ID = "youtube_ransom-winish"
DEFAULT_BACKUP_DIR = Path("backups/youtube")
DEFAULT_TOKEN_PATH = SCRIPT_DIR / "token-kesher-youtube.pickle"
YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3/videos"
OAUTH_TOKEN_URL = "https://oauth2.googleapis.com/token"


class YouTubeUpdateError(RuntimeError):
    """Raised when a YouTube metadata preflight, backup, update, or readback fails."""


def backup_video_metadata(
    video_id: str, metadata: dict[str, Any], backup_dir: Path
) -> Path:
    """Save pre-update video metadata and baseline statistics to a timestamped JSON file."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"{video_id}_{ts}.json"
    backup_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return backup_path


def _resolve_google_access_token(token_path: Path = DEFAULT_TOKEN_PATH) -> str | None:
    """Obtain a Google OAuth access token from env vars or cached pickle credentials."""
    direct_token = os.environ.get("YOUTUBE_ACCESS_TOKEN", "").strip()
    if direct_token:
        return direct_token

    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    if client_id and client_secret and refresh_token:
        import requests

        resp = requests.post(
            OAUTH_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
            timeout=30,
        )
        if resp.status_code != 200:
            raise YouTubeUpdateError(
                f"Failed to refresh YouTube OAuth token: HTTP {resp.status_code}"
            )
        access_token = str(resp.json().get("access_token") or "").strip()
        if not access_token:
            raise YouTubeUpdateError("OAuth token refresh returned no access_token")
        return access_token

    if token_path.exists():
        try:
            from google.auth.transport.requests import Request

            with token_path.open("rb") as handle:
                creds = pickle.load(handle)
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            if creds and creds.valid and creds.token:
                return str(creds.token)
        except Exception as exc:
            raise YouTubeUpdateError(
                f"Failed loading cached YouTube token at {token_path}: {exc}"
            ) from exc

    return None


class GoogleYouTubeBackend:
    """Direct YouTube Data API v3 backend using OAuth Bearer token."""

    def __init__(self, access_token: str, requests_module: Any | None = None):
        import requests as default_requests

        self.access_token = access_token
        self.requests = requests_module or default_requests

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }

    def get_video(self, video_id: str) -> dict[str, Any]:
        resp = self.requests.get(
            YOUTUBE_API_BASE,
            params={"part": "snippet,status,statistics", "id": video_id},
            headers=self._headers(),
            timeout=30,
        )
        if resp.status_code != 200:
            raise YouTubeUpdateError(
                f"YouTube GET failed for {video_id}: HTTP {resp.status_code} {resp.text[:300]}"
            )
        items = resp.json().get("items") or []
        if len(items) != 1 or items[0].get("id") != video_id:
            raise YouTubeUpdateError(f"YouTube video not found or ambiguous: {video_id}")
        return items[0]

    def update_snippet(self, video_id: str, snippet: dict[str, Any]) -> dict[str, Any]:
        resp = self.requests.put(
            YOUTUBE_API_BASE,
            params={"part": "snippet"},
            json={"id": video_id, "snippet": snippet},
            headers=self._headers(),
            timeout=60,
        )
        if resp.status_code != 200:
            raise YouTubeUpdateError(
                f"YouTube PUT failed for {video_id}: HTTP {resp.status_code} {resp.text[:400]}"
            )
        payload = resp.json()
        if payload.get("id") != video_id:
            raise YouTubeUpdateError(
                f"YouTube PUT returned unexpected video id for {video_id}"
            )
        return payload


class ComposioYouTubeBackend:
    """Composio MCP backend fallback for environments without local OAuth pickle/env vars."""

    def __init__(self, account_id: str = DEFAULT_ACCOUNT_ID):
        from composio_mcp_client import ComposioMCPClient

        self.account_id = account_id
        self.client = ComposioMCPClient()
        self._connected = False

    def __enter__(self) -> "ComposioYouTubeBackend":
        self.client.connect()
        self._connected = True
        return self

    def __exit__(self, *_: Any) -> None:
        if self._connected:
            self.client.disconnect()
            self._connected = False

    def get_video(self, video_id: str) -> dict[str, Any]:
        result = self.client.call_tool(
            "COMPOSIO_MULTI_EXECUTE_TOOL",
            {
                "sync_response_to_workbench": False,
                "current_step": "FETCHING_CURRENT_VIDEO_METADATA",
                "memory": {},
                "tools": [
                    {
                        "tool_slug": "YOUTUBE_GET_VIDEO_DETAILS_BATCH",
                        "connected_account_id": self.account_id,
                        "arguments": {
                            "id": [video_id],
                            "parts": ["snippet", "status", "statistics"],
                        },
                    }
                ],
            },
        )
        return _extract_composio_video_item(result, video_id)

    def update_snippet(self, video_id: str, snippet: dict[str, Any]) -> dict[str, Any]:
        # Use raw YouTube Data API v3 via COMPOSIO_PROXY_EXECUTE so defaultLanguage
        # and defaultAudioLanguage ('iw'/'he') are preserved verbatim. Composio's
        # YOUTUBE_UPDATE_VIDEO wrapper omits defaultAudioLanguage and can reset it to en-US.
        return self.client.call_tool(
            "COMPOSIO_PROXY_EXECUTE",
            {
                "toolkit_slug": "youtube",
                "endpoint": "https://www.googleapis.com/youtube/v3/videos",
                "method": "PUT",
                "parameters": [{"name": "part", "type": "query", "value": "snippet"}],
                "body": {"id": video_id, "snippet": snippet},
            },
        )


def _extract_composio_video_item(payload: dict[str, Any], video_id: str) -> dict[str, Any]:
    """Extract a YouTube video item dict from nested Composio MCP response wrappers."""
    stack: list[Any] = [payload]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if node.get("id") == video_id and isinstance(node.get("snippet"), dict):
                return node
            items = node.get("items")
            if isinstance(items, list):
                stack.extend(items)
            for key in ("data", "results", "response", "response_data", "content"):
                if key in node:
                    val = node[key]
                    if isinstance(val, str):
                        try:
                            stack.append(json.loads(val))
                        except json.JSONDecodeError:
                            pass
                    else:
                        stack.append(val)
        elif isinstance(node, list):
            stack.extend(node)
    raise YouTubeUpdateError(
        f"Could not extract video snippet for {video_id} from Composio response"
    )


def build_updated_snippet(
    current_video: dict[str, Any],
    *,
    description: str,
    title: str | None = None,
    tags: list[str] | None = None,
    category_id: str | None = None,
) -> dict[str, Any]:
    """Merge new description into existing YouTube snippet while preserving safe fields."""
    current_snippet = current_video.get("snippet") or {}
    channel_id = current_snippet.get("channelId")
    if channel_id != EXPECTED_CHANNEL_ID:
        raise YouTubeUpdateError(
            f"Channel guard blocked update: expected {EXPECTED_CHANNEL_ID}, got {channel_id!r}"
        )

    resolved_title = (title if title is not None else current_snippet.get("title") or "").strip()
    if not resolved_title:
        raise YouTubeUpdateError("Resolved video title is empty")

    resolved_category = str(category_id or current_snippet.get("categoryId") or "22")
    resolved_tags = (
        list(tags) if tags is not None else list(current_snippet.get("tags") or [])
    )

    updated: dict[str, Any] = {
        "title": resolved_title,
        "description": description,
        "categoryId": resolved_category,
        "defaultLanguage": current_snippet.get("defaultLanguage") or "he",
        "defaultAudioLanguage": current_snippet.get("defaultAudioLanguage") or "he",
    }
    if resolved_tags:
        updated["tags"] = resolved_tags
    return updated


def update_video(
    *,
    video_id: str,
    description: str,
    title: str | None = None,
    tags: list[str] | None = None,
    category_id: str | None = None,
    profile: str = "overview",
    require_timestamps: bool | None = None,
    backend_name: str = "auto",
    account_id: str = DEFAULT_ACCOUNT_ID,
    backup_dir: Path = DEFAULT_BACKUP_DIR,
    skip_backup: bool = False,
    dry_run: bool = False,
    backend_override: Any | None = None,
) -> dict[str, Any]:
    """Validate GEO/AEO description, back up existing metadata, update YouTube, and verify readback."""
    assert_valid_youtube_geo_aeo_description(
        description,
        kind=profile,
        require_geo_structure=profile != "legacy",
        require_timestamps=require_timestamps,
    )
    metrics = inspect_description_metrics(description)

    if dry_run:
        return {
            "status": "dry_run_valid",
            "videoId": video_id,
            "profile": profile,
            "title_override": title,
            "metrics": metrics,
        }

    def _run_with_backend(backend: Any) -> dict[str, Any]:
        current = backend.get_video(video_id)
        backup_path: Path | None = None
        if not skip_backup:
            backup_path = backup_video_metadata(video_id, current, backup_dir)

        current_snippet = current.get("snippet") or {}
        previous_desc = str(current_snippet.get("description") or "")
        snippet = build_updated_snippet(
            current,
            description=description,
            title=title,
            tags=tags,
            category_id=category_id,
        )

        if (
            previous_desc == snippet["description"]
            and current_snippet.get("title") == snippet["title"]
        ):
            return {
                "status": "already_up_to_date",
                "videoId": video_id,
                "backup_path": str(backup_path) if backup_path else None,
                "metrics": metrics,
                "baseline_statistics": current.get("statistics") or {},
            }

        backend.update_snippet(video_id, snippet)

        # Readback verification
        refreshed = backend.get_video(video_id)
        refreshed_snippet = refreshed.get("snippet") or {}
        if refreshed_snippet.get("description") != snippet["description"]:
            raise YouTubeUpdateError(
                f"Readback verification failed for {video_id}: remote description mismatch"
            )
        hebrew_codes = {"he", "iw"}
        lang_warnings: list[str] = []
        if refreshed_snippet.get("defaultLanguage") not in hebrew_codes:
            lang_warnings.append(
                f"defaultLanguage={refreshed_snippet.get('defaultLanguage')!r}"
            )
        if refreshed_snippet.get("defaultAudioLanguage") not in hebrew_codes:
            lang_warnings.append(
                f"defaultAudioLanguage={refreshed_snippet.get('defaultAudioLanguage')!r}"
            )

        return {
            "status": "updated_and_verified",
            "videoId": video_id,
            "title": refreshed_snippet.get("title"),
            "backup_path": str(backup_path) if backup_path else None,
            "previous_description_chars": len(previous_desc),
            "new_description_chars": len(snippet["description"]),
            "new_description_utf8_bytes": metrics["total_utf8_bytes"],
            "language_warnings": lang_warnings,
            "baseline_statistics": current.get("statistics") or {},
            "metrics": metrics,
        }

    if backend_override is not None:
        return _run_with_backend(backend_override)

    if backend_name in {"auto", "google"}:
        token = _resolve_google_access_token()
        if token:
            return _run_with_backend(GoogleYouTubeBackend(token))
        if backend_name == "google":
            raise YouTubeUpdateError(
                "No Google YouTube OAuth credentials found in env vars or "
                f"{DEFAULT_TOKEN_PATH}"
            )

    with ComposioYouTubeBackend(account_id=account_id) as composio_backend:
        return _run_with_backend(composio_backend)


def run_manifest(
    manifest_path: Path,
    *,
    only_ids: set[str] | None = None,
    backend_name: str = "auto",
    account_id: str = DEFAULT_ACCOUNT_ID,
    backup_dir: Path = DEFAULT_BACKUP_DIR,
    skip_backup: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Validate and optionally apply a batch manifest of YouTube GEO/AEO updates."""
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    videos = data.get("videos") if isinstance(data, dict) else data
    if not isinstance(videos, list):
        raise YouTubeUpdateError("Manifest must contain a 'videos' list")

    results: list[dict[str, Any]] = []
    for entry in videos:
        video_id = str(entry.get("videoId") or entry.get("video_id") or "").strip()
        if not video_id:
            raise YouTubeUpdateError("Manifest video entry missing videoId/video_id")
        if only_ids and video_id not in only_ids:
            continue
        res = update_video(
            video_id=video_id,
            description=str(entry["description"]),
            title=entry.get("title") if entry.get("updateTitle") else None,
            tags=entry.get("tags"),
            category_id=entry.get("categoryId"),
            profile=str(entry.get("profile") or "overview"),
            require_timestamps=entry.get("requireTimestamps"),
            backend_name=backend_name,
            account_id=account_id,
            backup_dir=backup_dir,
            skip_backup=skip_backup,
            dry_run=dry_run,
        )
        results.append(res)

    return {
        "manifest": str(manifest_path),
        "dry_run": dry_run,
        "processed_count": len(results),
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Update YouTube videos/Shorts with GEO/AEO validation, backup, and readback."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--video-id", help="Single YouTube video/Short ID")
    mode.add_argument("--manifest", type=Path, help="Path to batch JSON manifest")

    parser.add_argument(
        "--only",
        help="Comma-separated video IDs to filter when using --manifest",
    )
    parser.add_argument(
        "--title",
        default=None,
        help="Optional title override (preserves existing YouTube title if omitted)",
    )
    parser.add_argument("--description", help="New description text (single-video mode)")
    parser.add_argument(
        "--description-file",
        type=Path,
        help="Path to UTF-8 file with description (single-video mode)",
    )
    parser.add_argument("--tags", nargs="*", default=None, help="Optional list of tags")
    parser.add_argument("--category-id", default=None, help="Optional YouTube category ID")
    parser.add_argument(
        "--profile",
        default="overview",
        choices=["overview", "short", "legacy"],
        help="GEO/AEO validation profile (default: overview)",
    )
    parser.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "google", "composio"],
        help="API backend (default: auto)",
    )
    parser.add_argument(
        "--account-id",
        default=DEFAULT_ACCOUNT_ID,
        help="Composio connected account ID",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=DEFAULT_BACKUP_DIR,
        help="Directory for pre-update metadata backups",
    )
    parser.add_argument(
        "--skip-backup", action="store_true", help="Skip saving pre-update backup"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate descriptions and print metrics without calling YouTube",
    )
    args = parser.parse_args()

    if args.manifest:
        only_ids = (
            {v.strip() for v in args.only.split(",") if v.strip()}
            if args.only
            else None
        )
        output = run_manifest(
            args.manifest,
            only_ids=only_ids,
            backend_name=args.backend,
            account_id=args.account_id,
            backup_dir=args.backup_dir,
            skip_backup=args.skip_backup,
            dry_run=args.dry_run,
        )
    else:
        if args.description_file:
            description = args.description_file.read_text(encoding="utf-8")
        elif args.description:
            description = args.description
        else:
            parser.error("Single-video mode requires --description or --description-file")
        output = update_video(
            video_id=args.video_id,
            description=description,
            title=args.title,
            tags=args.tags,
            category_id=args.category_id,
            profile=args.profile,
            backend_name=args.backend,
            account_id=args.account_id,
            backup_dir=args.backup_dir,
            skip_backup=args.skip_backup,
            dry_run=args.dry_run,
        )

    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
