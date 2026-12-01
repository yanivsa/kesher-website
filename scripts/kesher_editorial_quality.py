"""Deterministic editorial checks and read-only historical audit. No publication authority."""
from __future__ import annotations

import html
import itertools
import json
import re
import subprocess
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

from scripts.kesher_primary_keyword_contract import (
    extract_first_paragraph, keyword_in_opening, matches_keyword,
    normalize_hebrew_text, SEMANTIC_KEYWORD_DICTIONARY, BACKLOG_KEYWORD_SLUGS, keyword_in_title, slug_represents_keyword,
)

ROOT = Path(__file__).resolve().parents[1]
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+){2,6}")
OPAQUE = re.compile(r"^(?:guidance|article|post)-[a-f0-9]{6,}(?:-|$)|(?:^|-)[a-f0-9]{8,}(?:-|$)|-\d+$")
GENERIC_TITLE = re.compile(r"מדריך מעשי לחיזוק הקשר|\(חלק\s+\d+\)")
ORIGIN = "https://kesher.saharoni.com"

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)

def words(value):
    parser = Text()
    parser.feed(str(value or ""))
    text = unicodedata.normalize("NFKC", " ".join(parser.parts)).casefold()
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.findall(r"[א-תa-z0-9]+", html.unescape(text))

def identity(post):
    return str(post.get("slug") or post.get("id") or "")

def fingerprint(post):
    tokens = words(post.get("content"))
    return {tuple(tokens[i:i+5]) for i in range(len(tokens)-4)} if len(tokens) >= 200 else set()

def opening(post):
    return tuple(words(extract_first_paragraph(str(post.get("content") or ""))))

def normalized(value):
    return " ".join(words(value))

def metadata_errors(post, *, historical=False):
    errors = []
    slug = identity(post)
    title = str(post.get("title") or "")
    keyword = str(post.get("primaryKeyword") or post.get("primarySearchQuery") or "").strip()
    # Numeric versions such as gta-6-parental-boundaries are fine; trailing
    # numeric suffixes require explicit editorial handling, not renumbering.
    if not SLUG.fullmatch(slug) or OPAQUE.search(slug):
        errors.append("slug_shape_or_opaque")
    if post.get("slug") and post.get("id") and post["slug"] != post["id"]:
        errors.append("slug_id_mismatch")
    if not title.strip() or GENERIC_TITLE.search(title):
        errors.append("generic_or_missing_title")
    if not keyword:
        errors.append("primary_keyword_missing")
    else:
        if not keyword_in_title(post, keyword):
            errors.append("keyword_missing_h1")
        if not keyword_in_opening(extract_first_paragraph(str(post.get("content") or "")), keyword):
            errors.append("keyword_missing_opening")
        # Reuse trusted semantic dictionary; unknown topics require human
        # semantic review in the existing canonical admission path.
        norm = normalize_hebrew_text(keyword).lower()
        if (norm in SEMANTIC_KEYWORD_DICTIONARY or norm in BACKLOG_KEYWORD_SLUGS) and not slug_represents_keyword(slug, keyword)[0]:
            errors.append("slug_keyword_semantic_mismatch")
    if re.search(r"<h1(?:\s|>)", str(post.get("content") or ""), re.I):
        errors.append("extra_h1_in_body")
    for key in ("canonicalUrl", "url"):
        url = post.get(key)
        if url and url not in (f"/blog/{slug}", f"{ORIGIN}/blog/{slug}"):
            errors.append("canonical_url_mismatch")
    for key in ("excerpt", "directAnswer"):
        if not str(post.get(key) or "").strip():
            errors.append(f"{key}_missing")
    return errors

def pair_reason(a, b, fa=None, fb=None, oa=None, ob=None):
    if identity(a) == identity(b):
        return None
    ta, tb = normalized(a.get("title")), normalized(b.get("title"))
    ka, kb = normalized(a.get("primaryKeyword")), normalized(b.get("primaryKeyword"))
    if ta and ta == tb:
        return ("title_duplicate", 1.0)
    oa = opening(a) if oa is None else oa
    ob = opening(b) if ob is None else ob
    if len(oa) >= 18 and oa == ob:
        return ("opening_duplicate", 1.0)
    fa = fingerprint(a) if fa is None else fa
    fb = fingerprint(b) if fb is None else fb
    if fa and fb:
        shared = len(fa & fb)
        jaccard = shared / len(fa | fb)
        containment = shared / min(len(fa), len(fb))
        if jaccard >= .75 or (shared >= 100 and containment >= .9):
            return ("body_near_duplicate", round(max(jaccard, containment), 4))
    if ka and ka == kb:
        return ("keyword_overlap_review", 1.0)
    return None

def candidate_errors(post, catalog):
    result = metadata_errors(post)
    if any(identity(p) == identity(post) for p in catalog):
        result.append("slug_collision")
    fp, op = fingerprint(post), opening(post)
    for p in catalog:
        reason = pair_reason(post, p, fa=fp, oa=op)
        if reason:
            result.append(f"{reason[0]}:{identity(p)}")
    return result

def load_catalog(root=ROOT):
    # Use the same effective, deduplicated catalog as the public site.
    cmd = "const {loadPosts}=require('./scripts/load-posts.cjs');const {isPublishable}=require('./scripts/content-policy.cjs');process.stdout.write(JSON.stringify(loadPosts().filter(isPublishable)));"
    out = subprocess.run(["node", "-e", cmd], cwd=root, check=True, capture_output=True, text=True, timeout=45)
    data = json.loads(out.stdout)
    if not isinstance(data, list):
        raise ValueError("EDITORIAL_CATALOG_INVALID")
    return data

def audit(posts):
    fps = [fingerprint(p) for p in posts]
    ops = [opening(p) for p in posts]
    pairs = []
    for i, j in itertools.combinations(range(len(posts)), 2):
        reason = pair_reason(posts[i], posts[j], fps[i], fps[j], ops[i], ops[j])
        if reason:
            pairs.append({"left": identity(posts[i]), "right": identity(posts[j]), "reason": reason[0], "score": reason[1]})
    rows = []
    for p in posts:
        issues = metadata_errors(p, historical=True)
        if issues:
            rows.append({"slug": identity(p), "title": p.get("title"), "flags": issues})
    return {"articles": len(posts), "flagged": rows, "pairs": pairs,
            "policy": "Read-only review signals; do not rename, delete, redirect or alter media identity automatically."}

if __name__ == "__main__":
    print(json.dumps(audit(load_catalog()), ensure_ascii=False, indent=2))
