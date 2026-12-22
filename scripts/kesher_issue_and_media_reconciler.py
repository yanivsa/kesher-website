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
import io
import json
import os
import re
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

if __package__:
    from .kesher_runtime.policy import RECOVERY_ATTEMPTS, VOICE_ATTEMPTS
else:
    from kesher_runtime.policy import RECOVERY_ATTEMPTS, VOICE_ATTEMPTS

ROOT = Path(__file__).resolve().parents[1]
POSTS_FILE = ROOT / "src" / "data" / "posts.json"
RECENT_POSTS_FILE = ROOT / "src" / "data" / "postsRecent.json"
VIDEOS_FILE = ROOT / "src" / "data" / "articleVideos.json"
SITE = "https://kesher.saharoni.com"
REPO = "yanivsa/kesher-website"
EXHAUSTED_STATUSES = {"released_without_short", "released_without_video"}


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


def _recent_run_cooldown(wf: str, minutes: int = 20) -> bool:
    """Avoid tight retry/callback loops after any recent run (success or failure)."""
    try:
        runs = _gh_json(["run", "list", "--workflow", wf, "--limit", "1", "--json", "status,conclusion,createdAt,updatedAt"])
        if not runs:
            return False
        latest = runs[0]
        if latest.get("status") != "completed":
            return True
        ts = str(latest.get("updatedAt") or latest.get("createdAt") or "")
        if not ts:
            return False
        completed_at = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        age_seconds = (datetime.now(timezone.utc) - completed_at).total_seconds()
        return age_seconds < minutes * 60
    except Exception:
        return False


def _youtube_upload_limit_hold(minutes: int = 120) -> bool:
    """Derive a shared, bounded retry hold from durable Actions failures.

    YouTube's channel upload limit affects both media kinds. The hold is a
    conservative retry interval, not a claim about the provider's reset time.
    A fresh exact limit response renews it; unrelated failures keep the
    normal per-workflow cooldown. No credentials or log contents are printed.
    """
    now = datetime.now(timezone.utc)
    for workflow in ("kesher-daily-video.yml", "kesher-short-v4.yml"):
        try:
            runs = _gh_json([
                "run", "list", "--workflow", workflow, "--limit", "8",
                "--json", "databaseId,status,conclusion,createdAt,updatedAt",
            ])
        except Exception:
            print(f"[reconciler] media quota history unavailable: {workflow}")
            return True
        for run in runs:
            if run.get("status") != "completed" or run.get("conclusion") != "failure":
                continue
            try:
                stamp = datetime.fromisoformat(
                    str(run.get("updatedAt") or run.get("createdAt") or "").replace("Z", "+00:00")
                )
                if (now - stamp).total_seconds() >= minutes * 60:
                    continue
                run_id = int(run["databaseId"])
                logs = subprocess.check_output(
                    ["gh", "run", "view", str(run_id), "--log-failed"],
                    cwd=ROOT, text=True, timeout=30, stderr=subprocess.DEVNULL,
                )
            except (KeyError, TypeError, ValueError, OSError, subprocess.SubprocessError):
                print(f"[reconciler] recent failed media run could not be classified: {workflow}")
                return True
            if re.search(
                r"\b(?:SHORT_PIPELINE_V4_BLOCKED|PIPELINE_BLOCKED) YouTube resumable session creation failed[^\n]*\breason=uploadLimitExceeded(?:;|\))",
                logs,
            ):
                print(f"[reconciler] shared YouTube upload-limit hold: run {run_id}; retry after bounded cooldown")
                return True
    return False


def _generation_budget_exhausted(item: dict[str, Any]) -> bool:
    """Observe the existing budget, without authorizing a new provider effect."""
    status = item.get("status")
    if status in EXHAUSTED_STATUSES:
        return True
    if item.get("uploaded") or status == "superseded":
        return False
    attempt = int(item.get("fresh_generation_attempt") or 0)
    # The final in-flight attempt still needs readback/QA, not exhaustion.
    if status != "rejected" or item.get("technical_verified") is True:
        return False
    note = str((item.get("review_notes") or {}).get("technical", ""))
    rejection = item.get("generation_rejection")
    voice = (item.get("failure_signature") == "wrong_narrator_gender"
             or any(marker in note for marker in ("Detected male voice", "Suspected male voice", "Voice pitch analysis inconclusive"))
             or (isinstance(rejection, dict) and rejection.get("reason") == "voice"))
    return attempt >= (VOICE_ATTEMPTS if voice else RECOVERY_ATTEMPTS)


def _controller_media_status(artifact_name: str) -> tuple[dict[str, str], set[str]]:
    """Return ({slug: youtube_id} uploaded, {slug} budget-exhausted) from controller state."""
    uploaded: dict[str, str] = {}
    exhausted: set[str] = set()
    active_replacements: set[str] = set()
    try:
        meta = _gh_json(["api", f"repos/{REPO}/actions/artifacts?name={artifact_name}&per_page=5"])
        artifacts = [a for a in (meta.get("artifacts") or []) if not a.get("expired")]
        if not artifacts:
            return uploaded, exhausted
        artifacts.sort(key=lambda a: str(a.get("created_at") or ""), reverse=True)
        art_id = artifacts[0]["id"]
        raw = subprocess.check_output(
            ["gh", "api", f"repos/{REPO}/actions/artifacts/{art_id}/zip"],
            cwd=ROOT,
            timeout=45,
        )
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            if "state.json" not in zf.namelist():
                return uploaded, exhausted
            state = json.loads(zf.read("state.json").decode("utf-8"))
        for item in state.get("items") or []:
            if not isinstance(item, dict):
                continue
            slug = str(item.get("slug") or (item.get("source") or {}).get("slug") or "").strip()
            if not slug:
                continue
            status = str(item.get("status") or "").strip()
            if status == "uploaded" and item.get("youtube_id"):
                uploaded[slug] = str(item["youtube_id"]).strip()
            elif item.get("replacement_lineage") and status not in {"superseded", *EXHAUSTED_STATUSES}:
                active_replacements.add(slug)
            elif _generation_budget_exhausted(item):
                exhausted.add(slug)
    except Exception:
        return uploaded, exhausted
    exhausted -= set(uploaded)
    exhausted -= active_replacements
    return uploaded, exhausted


def _controller_uploaded_ids(artifact_name: str) -> dict[str, str]:
    """Return {slug: youtube_id} for items already uploaded in lightweight controller state."""
    uploaded, _ = _controller_media_status(artifact_name)
    return uploaded


def _load_catalog_posts() -> list[dict[str, Any]]:
    posts: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in (RECENT_POSTS_FILE, POSTS_FILE):
        if not path.is_file():
            continue
        for post in json.loads(path.read_text(encoding="utf-8")):
            if not isinstance(post, dict):
                continue
            slug = str(post.get("slug") or post.get("id") or "").strip()
            if slug and slug not in seen:
                seen.add(slug)
                posts.append(post)
    posts.sort(key=lambda p: str(p.get("date") or ""), reverse=True)
    return posts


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


def _social_auto_publish_enabled() -> bool:
    """Fail-closed owner opt-in gate: scheduled organic social publish stays off until explicitly enabled."""
    env_val = (os.environ.get("META_SOCIAL_AUTO_PUBLISH_ENABLED") or "").strip().lower()
    if env_val:
        return env_val == "true"
    try:
        var_data = _gh_json(["api", f"repos/{REPO}/actions/variables/META_SOCIAL_AUTO_PUBLISH_ENABLED"])
        return str((var_data or {}).get("value") or "").strip().lower() == "true"
    except Exception:
        return False


def main() -> int:
    posts = _load_catalog_posts()
    videos = json.loads(VIDEOS_FILE.read_text(encoding="utf-8"))
    quota_hold = _youtube_upload_limit_hold()
    video_active = quota_hold or _workflow_active("kesher-daily-video.yml") or _recent_run_cooldown("kesher-daily-video.yml")
    short_active = quota_hold or _workflow_active("kesher-short-v4.yml") or _recent_run_cooldown("kesher-short-v4.yml")
    uploaded_videos, exhausted_videos = _controller_media_status("kesher-video-controller-state")
    uploaded_shorts, exhausted_shorts = _controller_media_status("kesher-short-v4-controller-state")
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
            if slug in uploaded_videos:
                print(f"[reconciler] skipping Overview for issue #{num} ({slug}): already uploaded ({uploaded_videos[slug]}) awaiting embed")
            elif slug in exhausted_videos:
                print(f"[reconciler] skipping Overview for issue #{num} ({slug}): generation budget exhausted")
            else:
                subprocess.run(
                    ["gh", "workflow", "run", "kesher-daily-video.yml", "--ref", "main", "-f", "operation=full", "-f", f"target_slug={slug}"],
                    cwd=ROOT, check=False,
                )
                dispatched_video = True
                print(f"[reconciler] dispatched Overview for issue #{num} ({slug})")
        if not short_id and not short_active and not dispatched_short:
            if slug in uploaded_shorts:
                print(f"[reconciler] skipping Short for issue #{num} ({slug}): already uploaded ({uploaded_shorts[slug]}) awaiting embed")
            elif slug in exhausted_shorts:
                print(f"[reconciler] skipping Short for issue #{num} ({slug}): generation budget exhausted")
            else:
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
            if slug in uploaded_videos:
                print(f"[reconciler] skipping backfill Overview for {slug}: already uploaded ({uploaded_videos[slug]}) awaiting embed")
            elif slug in exhausted_videos:
                print(f"[reconciler] skipping backfill Overview for {slug}: generation budget exhausted")
            elif _http_200(f"{SITE}/blog/{slug}"):
                subprocess.run(
                    ["gh", "workflow", "run", "kesher-daily-video.yml", "--ref", "main", "-f", "operation=full", "-f", f"target_slug={slug}"],
                    cwd=ROOT, check=False,
                )
                dispatched_video = True
                print(f"[reconciler] dispatched backfill Overview for {slug}")
        if not short_id and not short_active and not dispatched_short:
            if slug in uploaded_shorts:
                print(f"[reconciler] skipping backfill Short for {slug}: already uploaded ({uploaded_shorts[slug]}) awaiting embed")
            elif slug in exhausted_shorts:
                print(f"[reconciler] skipping backfill Short for {slug}: generation budget exhausted")
            elif _http_200(f"{SITE}/blog/{slug}"):
                subprocess.run(
                    ["gh", "workflow", "run", "kesher-short-v4.yml", "--ref", "main", "-f", "operation=full", "-f", f"derive_slug={slug}"],
                    cwd=ROOT, check=False,
                )
                dispatched_short = True
                print(f"[reconciler] dispatched backfill Short for {slug}")
        if dispatched_video and dispatched_short:
            break

    # 3. Organic social distribution scheduling & partial-failure recovery (single existing 3h schedule, owner opt-in)
    dispatched_social = False
    try:
        if not _social_auto_publish_enabled():
            print("[reconciler] organic social auto-publish held until vars.META_SOCIAL_AUTO_PUBLISH_ENABLED=true")
        else:
            social_ledger_slots: dict[str, Any] = {}
            try:
                meta = _gh_json(["api", f"repos/{REPO}/actions/artifacts?name=kesher-social-distribution-state&per_page=5"])
                arts = [a for a in (meta.get("artifacts") or []) if not a.get("expired")]
                if arts:
                    arts.sort(key=lambda a: str(a.get("created_at") or ""), reverse=True)
                    raw = subprocess.check_output(["gh", "api", f"repos/{REPO}/actions/artifacts/{arts[0]['id']}/zip"], cwd=ROOT, timeout=45)
                    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                        if "ledger.json" in zf.namelist():
                            loaded = json.loads(zf.read("ledger.json").decode("utf-8"))
                            social_ledger_slots = loaded.get("slots") if isinstance(loaded.get("slots"), dict) else {}
            except Exception:
                social_ledger_slots = {}

            if not _workflow_active("kesher-publish-request.yml") and not _recent_run_cooldown("kesher-publish-request.yml", minutes=30):
                for post in posts[:5]:
                    slug = str(post.get("slug") or post.get("id") or "").strip()
                    if not slug or slug in blocked_slugs:
                        continue
                    v = videos.get(slug) or {}
                    yt_id = str(v.get("youtubeId") or "").strip()
                    short_id = str(v.get("youtubeShortId") or v.get("shortYoutubeId") or "").strip()
                    if not (yt_id and short_id and yt_id != short_id):
                        continue
                    verified_for_slug = sum(
                        1
                        for k, row in social_ledger_slots.items()
                        if f":{slug}:" in k and isinstance(row, dict) and row.get("state") == "public_verified"
                    )
                    if verified_for_slug >= 4:
                        continue
                    if _http_200(f"{SITE}/blog/{slug}"):
                        subprocess.run(
                            [
                                "gh", "workflow", "run", "kesher-publish-request.yml", "--ref", "main",
                                "-f", "action=social_publish",
                                "-f", f"target_slug={slug}",
                            ],
                            cwd=ROOT, check=False,
                        )
                        dispatched_social = True
                        print(f"[reconciler] dispatched organic social_publish for completed triad {slug}")
                        break
    except Exception as exc:
        print(f"[reconciler] non-blocking social reconciliation error: {exc}")

    print(f"RECONCILER_DONE dispatched_video={dispatched_video} dispatched_short={dispatched_short} dispatched_social={dispatched_social}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

