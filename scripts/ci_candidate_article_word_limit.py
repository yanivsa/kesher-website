#!/usr/bin/env python3
"""Fail CI on newly staged article prose outside the protected word contract.

The production catalogue contains historical articles shorter than the current
700–1100-word contract. Inspect all new articles and content edits to existing
controller-managed articles in the PR's exact head relative to its exact base,
rather than rejecting unchanged historical content on main.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
POSTS_PATH = "src/data/posts.json"
MIN_WORDS = 700
MAX_WORDS = 1100
SHA_RE = re.compile(r"[0-9a-f]{40}\Z")


def protected_word_count(content: str) -> int:
    """Same HTML/whitespace semantics as validate-article-pr.py::word_count."""
    visible = html.unescape(re.sub(r"<[^>]+>", " ", content or ""))
    return len([word for word in re.split(r"\s+", visible.strip()) if word])


def article_id(row: dict) -> str:
    return str(row.get("slug") or row.get("id") or "").strip()


def by_article_id(rows: list[dict]) -> dict[str, dict]:
    result: dict[str, dict] = {}
    aliases: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("ARTICLE_CANDIDATE_CATALOG_INVALID")
        identity = article_id(row)
        if not identity or identity in result:
            raise ValueError("ARTICLE_CANDIDATE_IDENTITY_INVALID_OR_DUPLICATED")
        row_aliases = {str(row.get(key) or "").strip() for key in ("slug", "id")}
        row_aliases.discard("")
        if row_aliases & aliases:
            raise ValueError("ARTICLE_CANDIDATE_IDENTITY_INVALID_OR_DUPLICATED")
        aliases.update(row_aliases)
        result[identity] = row
    return result


def validate_candidates(base: list[dict], head: list[dict]) -> tuple[int, list[str]]:
    previous = by_article_id(base)
    current = by_article_id(head)
    checked = 0
    errors: list[str] = []
    for slug, candidate in current.items():
        existing = previous.get(slug)
        # A previously controller-managed article remains in scope even if a
        # PR strips its marker. Never trust an editable publication date as a
        # way to exempt new/rewritten controller content from the gate.
        # Any new published post is subject to the article contract; a PR
        # cannot opt out by omitting the controllerManaged marker altogether.
        if existing is not None and candidate.get("controllerManaged") is not True and (
            existing.get("controllerManaged") is not True
        ):
            continue
        if existing is not None and existing.get("content") == candidate.get("content"):
            continue
        checked += 1
        content = candidate.get("content")
        if not isinstance(content, str):
            errors.append(f"{slug}: new/edited article content must be an HTML string")
            continue
        count = protected_word_count(content)
        if not MIN_WORDS <= count <= MAX_WORDS:
            errors.append(f"{slug}: new/edited article has {count} words; required {MIN_WORDS}-{MAX_WORDS}")
    return checked, errors


def read_posts_at(sha: str) -> list[dict]:
    if not SHA_RE.fullmatch(sha):
        raise ValueError("ARTICLE_CANDIDATE_INVALID_GIT_SHA")
    raw = subprocess.check_output(
        ["git", "show", f"{sha}:{POSTS_PATH}"],
        cwd=ROOT,
        timeout=30,
    )
    if not raw or len(raw) > 16 * 1024 * 1024:
        raise ValueError("ARTICLE_CANDIDATE_CATALOG_SIZE_INVALID")
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("ARTICLE_CANDIDATE_CATALOG_NOT_A_LIST")
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    options = parser.parse_args(argv)
    try:
        base = read_posts_at(options.base_sha)
        head = read_posts_at(options.head_sha)
        count, errors = validate_candidates(base, head)
    except (OSError, ValueError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        print(f"ARTICLE_CANDIDATE_WORD_LIMIT_FAILED: {exc}")
        return 1
    if errors:
        print("ARTICLE_CANDIDATE_WORD_LIMIT_FAILED")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"ARTICLE_CANDIDATE_WORD_LIMIT_PASSED: checked={count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
