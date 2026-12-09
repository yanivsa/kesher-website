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
    if "title" not in entry and POSTS_FILE.is_file():
        for p in json.loads(POSTS_FILE.read_text(encoding="utf-8")):
            if (p.get("slug") or p.get("id")) == slug and p.get("title"):
                entry["title"] = p["title"]
                changed = True
                break
    if not changed:
        return False
    data[slug] = entry
    VIDEOS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if commit_and_deploy:
        auth = _git_auth_args()
        subprocess.run(["git", "add", str(VIDEOS_FILE)], cwd=ROOT, check=True)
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
