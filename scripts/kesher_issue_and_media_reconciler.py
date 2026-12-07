#!/usr/bin/env python3
"""Autonomous Open-Issue & Media Backfill Reconciler for KESHER.

Runs on the 3-hour schedule alongside daily publishing without ever blocking
the daily 01:00 slot:
1. Checks open [Publish] issues:
   - If the article is live (HTTP 200) and both Overview & Short are embedded
     in src/data/articleVideos.json -> comments the 3 live URLs and closes it.
   - If the article is live (HTTP 200) and missing Overview or Short ->
     dispatches the missing media workflow (max 1 per tick to protect YouTube quota).
2. Checks the newest 10 published articles in src/data/posts.json:
   - If no media workflow is currently active and no issue already dispatched
     this tick, dispatches Overview or Short for the newest article missing it.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import re
import subprocess
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
POSTS_FILE = ROOT / "src" / "data" / "posts.json"
VIDEOS_FILE = ROOT / "src" / "data" / "articleVideos.json"
SITE = "https://kesher.saharoni.com"


def _gh_json(args: list[str]) -> Any:
    out = subprocess.check_output(["gh", *args], cwd=ROOT, text=True, timeout=45)
    return json.loads(out)


def _http_200(url: str) -> bool:
    try:
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "kesher-reconciler/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status == 200
    except Exception:
        return False


def _workflow_active(wf: str) -> bool:
    try:
        runs = _gh_json(["run", "list", "--workflow", wf, "--limit", "3", "--json", "status"])
        return any(r.get("status") in {"queued", "in_progress", "waiting", "pending", "requested"} for r in runs)
    except Exception:
        return True


def _recent_failure_cooldown(wf: str, minutes: int = 15) -> bool:
    """Avoid tight retry loops when the latest completed run failed within cooldown."""
    try:
        runs = _gh_json(["run", "list", "--workflow", wf, "--limit", "1", "--json", "status,conclusion,createdAt"])
        if not runs:
            return False
        latest = runs[0]
        if latest.get("status") != "completed" or latest.get("conclusion") != "failure":
            return False
        created = datetime.fromisoformat(str(latest["createdAt"]).replace("Z", "+00:00"))
        age_seconds = (datetime.now(timezone.utc) - created).total_seconds()
        return age_seconds < minutes * 60
    except Exception:
        return False


def _issue_blocks_retry(issue: dict[str, Any]) -> bool:
    parts = [str(issue.get("title") or ""), str(issue.get("body") or "")]
    for c in issue.get("comments") or []:
        if isinstance(c, dict):
            parts.append(str(c.get("body") or ""))
    combined = "\n".join(parts).lower()
    return "do not retry" in combined


def _extract_slug(issue: dict[str, Any]) -> str:
    text = f"{issue.get('title', '')}\n{issue.get('body', '')}"
    for key in ("target_slug", "idea_id", "slug"):
        m = re.search(rf"(?m)^{key}\s*:\s*([a-z0-9]+(?:-[a-z0-9]+)*)", text)
        if m:
            return m.group(1)
    m = re.search(r"https://kesher\.saharoni\.com/blog/([a-z0-9]+(?:-[a-z0-9]+)*)", text)
    return m.group(1) if m else ""


def main() -> int:
    posts = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
    videos = json.loads(VIDEOS_FILE.read_text(encoding="utf-8"))
    video_active = _workflow_active("kesher-daily-video.yml") or _recent_failure_cooldown("kesher-daily-video.yml")
    short_active = _workflow_active("kesher-short-v4.yml") or _recent_failure_cooldown("kesher-short-v4.yml")
    dispatched_video = False
    dispatched_short = False
    blocked_slugs: set[str] = set()

    # 1. Reconcile open [Publish] issues
    try:
        issues = _gh_json(["issue", "list", "--state", "open", "--limit", "30", "--json", "number,title,body,comments"])
    except Exception as exc:
        print(f"[reconciler] could not list issues: {exc}")
        issues = []

    for issue in issues:
        title = str(issue.get("title") or "")
        if not title.startswith("[Publish]"):
            continue
        num = str(issue["number"])
        slug = _extract_slug(issue)
        if not slug:
            continue
        if _issue_blocks_retry(issue):
            blocked_slugs.add(slug)
            print(f"[reconciler] skipping issue #{num} ({slug}): do-not-retry hold")
            continue
        url = f"{SITE}/blog/{slug}"
        if not _http_200(url):
            print(f"[reconciler] issue #{num} ({slug}) article not yet live (non-200)")
            continue
        v = videos.get(slug) or {}
        yt_id = str(v.get("youtubeId") or "").strip()
        short_id = str(v.get("youtubeShortId") or v.get("shortYoutubeId") or "").strip()
        if yt_id and short_id:
            body = (
                f"✅ **שלישיית הנכסים הושלמה ואומתה אוטומטית:**\n"
                f"- מאמר חי: {url}\n"
                f"- וידאו Overview: https://youtu.be/{yt_id}\n"
                f"- שורט: https://youtube.com/shorts/{short_id}\n"
            )
            subprocess.run(["gh", "issue", "comment", num, "--body", body], cwd=ROOT, check=False)
            subprocess.run(["gh", "issue", "close", num], cwd=ROOT, check=False)
            print(f"[reconciler] closed completed issue #{num} ({slug})")
            continue
        if not yt_id and not video_active and not dispatched_video:
            subprocess.run(
                ["gh", "workflow", "run", "kesher-daily-video.yml", "--ref", "main", "-f", "operation=full", "-f", f"target_slug={slug}"],
                cwd=ROOT, check=False,
            )
            dispatched_video = True
            print(f"[reconciler] dispatched Overview for issue #{num} ({slug})")
        if not short_id and not short_active and not dispatched_short:
            subprocess.run(
                ["gh", "workflow", "run", "kesher-short-v4.yml", "--ref", "main", "-f", "operation=full", "-f", f"derive_slug={slug}"],
                cwd=ROOT, check=False,
            )
            dispatched_short = True
            print(f"[reconciler] dispatched Short for issue #{num} ({slug})")

    # 2. Backfill newest 10 published articles missing Overview or Short
    for post in posts[:10]:
        slug = str(post.get("slug") or post.get("id") or "").strip()
        if not slug or slug in blocked_slugs:
            continue
        v = videos.get(slug) or {}
        yt_id = str(v.get("youtubeId") or "").strip()
        short_id = str(v.get("youtubeShortId") or v.get("shortYoutubeId") or "").strip()
        if not yt_id and not video_active and not dispatched_video:
            if _http_200(f"{SITE}/blog/{slug}"):
                subprocess.run(
                    ["gh", "workflow", "run", "kesher-daily-video.yml", "--ref", "main", "-f", "operation=full", "-f", f"target_slug={slug}"],
                    cwd=ROOT, check=False,
                )
                dispatched_video = True
                print(f"[reconciler] dispatched backfill Overview for {slug}")
        if not short_id and not short_active and not dispatched_short:
            if _http_200(f"{SITE}/blog/{slug}"):
                subprocess.run(
                    ["gh", "workflow", "run", "kesher-short-v4.yml", "--ref", "main", "-f", "operation=full", "-f", f"derive_slug={slug}"],
                    cwd=ROOT, check=False,
                )
                dispatched_short = True
                print(f"[reconciler] dispatched backfill Short for {slug}")
        if dispatched_video and dispatched_short:
            break

    print(f"RECONCILER_DONE dispatched_video={dispatched_video} dispatched_short={dispatched_short}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
