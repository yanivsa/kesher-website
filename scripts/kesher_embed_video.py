#!/usr/bin/env python3
"""Automatically embed a verified YouTube Overview or Short ID into src/data/articleVideos.json."""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIDEOS_FILE = ROOT / "src" / "data" / "articleVideos.json"
POSTS_FILE = ROOT / "src" / "data" / "posts.json"
RECENT_POSTS_FILE = ROOT / "src" / "data" / "postsRecent.json"


def _git_auth_args() -> list[str]:
    """Build git -c extraheader args when GH_TOKEN/GITHUB_TOKEN is set and no extraheader exists."""
    token = (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
    if not token:
        return []
    existing = subprocess.run(
        ["git", "config", "--get", "http.https://github.com/.extraheader"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if existing.returncode == 0 and existing.stdout.strip():
        return []
    encoded = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
    return ["-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {encoded}"]


def _sync_catalog_cross_links(slug: str, *, youtube_id: str = "", short_id: str = "") -> list[Path]:
    """Mirror youtubeVideoId / youtubeShortId into posts.json and postsRecent.json without touching content."""
    touched: list[Path] = []
    for path in (POSTS_FILE, RECENT_POSTS_FILE):
        if not path.is_file():
            continue
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            continue
        file_changed = False
        for row in rows:
            if not isinstance(row, dict):
                continue
            row_slug = str(row.get("slug") or row.get("id") or "").strip()
            if row_slug != slug:
                continue
            if youtube_id and row.get("youtubeVideoId") != youtube_id:
                row["youtubeVideoId"] = youtube_id
                file_changed = True
            if short_id and row.get("youtubeShortId") != short_id:
                row["youtubeShortId"] = short_id
                file_changed = True
        if file_changed:
            path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            touched.append(path)
    return touched


def embed_video(slug: str, *, youtube_id: str = "", short_id: str = "", commit_and_deploy: bool = False) -> bool:
    if not slug or (not youtube_id and not short_id):
        return False
    data = json.loads(VIDEOS_FILE.read_text(encoding="utf-8"))
    entry = dict(data.get(slug) or {})
    changed = False
    if youtube_id and entry.get("youtubeId") != youtube_id:
        entry["youtubeId"] = youtube_id
        changed = True
    if short_id and entry.get("youtubeShortId") != short_id:
        entry["youtubeShortId"] = short_id
        entry["shortYoutubeId"] = short_id
        changed = True
    for catalog in (RECENT_POSTS_FILE, POSTS_FILE):
        if "title" in entry or not catalog.is_file():
            continue
        for p in json.loads(catalog.read_text(encoding="utf-8")):
            if isinstance(p, dict) and (p.get("slug") or p.get("id")) == slug and p.get("title"):
                entry["title"] = p["title"]
                changed = True
                break
    resolved_yt = str(entry.get("youtubeId") or youtube_id or "").strip()
    resolved_sh = str(entry.get("youtubeShortId") or entry.get("shortYoutubeId") or short_id or "").strip()
    touched_catalogs = _sync_catalog_cross_links(slug, youtube_id=resolved_yt, short_id=resolved_sh)
    if not changed and not touched_catalogs:
        return False
    if changed:
        data[slug] = entry
        VIDEOS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if commit_and_deploy:
        auth = _git_auth_args()
        staged = [str(VIDEOS_FILE), *(str(p) for p in touched_catalogs)]
        subprocess.run(["git", "add", *staged], cwd=ROOT, check=True)
        subprocess.run(["git", "commit", "-m", f"chore(video): auto-embed media for {slug}"], cwd=ROOT, check=True)
        pull = subprocess.run(["git", *auth, "pull", "--rebase", "origin", "main"], cwd=ROOT, check=False)
        if pull.returncode != 0:
            subprocess.run(["git", "rebase", "--abort"], cwd=ROOT, check=False)
        subprocess.run(["git", *auth, "push", "origin", "main"], cwd=ROOT, check=True)
        subprocess.run(["gh", "workflow", "run", "deploy.yml", "--ref", "main"], cwd=ROOT, check=False)
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--slug", required=True)
    parser.add_argument("--youtube-id", default="")
    parser.add_argument("--short-id", default="")
    parser.add_argument("--commit-and-deploy", action="store_true")
    args = parser.parse_args()
    changed = embed_video(
        args.slug.strip(),
        youtube_id=args.youtube_id.strip(),
        short_id=args.short_id.strip(),
        commit_and_deploy=args.commit_and_deploy,
    )
    print(f"EMBED_VIDEO slug={args.slug} changed={changed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
