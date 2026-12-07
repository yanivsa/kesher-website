#!/usr/bin/env python3
"""Autonomous Hebrew SEO+AEO article writer for KESHER.

1. In daily mode (no explicit topic_brief), first checks
   docs/pending-snapshots-backup/*.json for any pre-validated article not yet
   published in the catalog.
2. Otherwise, if GEMINI_API_KEY or OPENAI_API_KEY is available, fetches real
   PubMed citations via NCBI E-utilities and generates a full 900-1,150 word
   Hebrew article with up to 3 self-healing attempts.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKUP_DIR = ROOT / "docs" / "pending-snapshots-backup"
BACKLOG_FILE = ROOT / "docs" / "kesher-editorial-backlog.json"


def next_backed_up_snapshot(existing_slugs: set[str], slot: str) -> dict[str, Any] | None:
    """Return the next unpublished pre-validated snapshot from docs/pending-snapshots-backup."""
    if not BACKUP_DIR.is_dir():
        return None
    for path in sorted(BACKUP_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        post = data.get("candidate_post")
        if not isinstance(post, dict):
            continue
        slug = str(post.get("slug") or post.get("id") or "").strip()
        if not slug or slug in existing_slugs:
            continue
        from datetime import date as _date
        effective_slot = min(slot, _date.today().isoformat())
        post = dict(post)
        post["date"] = effective_slot
        post["updatedAt"] = effective_slot
        return post
    return None


def _fetch_pubmed_citations(query: str, limit: int = 2) -> list[dict[str, str]]:
    """Fetch real PubMed article titles and URLs via NCBI E-utilities."""
    try:
        q = urllib.parse.quote(query[:120])
        search_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term={q}&retmax={limit}&retmode=json"
        with urllib.request.urlopen(search_url, timeout=15) as r:
            ids = (json.loads(r.read().decode("utf-8")).get("esearchresult") or {}).get("idlist") or []
        if not ids:
            return []
        sum_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={','.join(ids)}&retmode=json"
        with urllib.request.urlopen(sum_url, timeout=15) as r:
            result = json.loads(r.read().decode("utf-8")).get("result") or {}
        out = []
        for pmid in ids:
            item = result.get(pmid) or {}
            title = str(item.get("title") or "").strip()
            if title:
                out.append({"title": title, "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"})
        return out
    except Exception:
        return []


def _call_llm_json(prompt: str) -> dict[str, Any] | None:
    gemini_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if gemini_key:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=90) as r:
            res = json.loads(r.read().decode("utf-8"))
        text = (((res.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "")
        if text:
            return json.loads(text)

    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        payload = {
            "model": "gpt-4o-mini",
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.6,
        }
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {openai_key}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=90) as r:
            res = json.loads(r.read().decode("utf-8"))
        text = (((res.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
        if text:
            return json.loads(text)

    return None


def generate_autonomous_article(
    slot: str,
    *,
    topic_brief: str = "",
    idea_id: str = "",
    primary_keyword: str = "",
    existing_posts: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    """Generate a full Hebrew SEO+AEO article autonomously (up to 3 attempts)."""
    existing_posts = existing_posts or []
    existing_slugs = {str(p.get("slug") or p.get("id") or "").strip() for p in existing_posts}

    if not topic_brief:
        snap = next_backed_up_snapshot(existing_slugs, slot)
        if snap:
            return snap

    if not topic_brief and BACKLOG_FILE.is_file():
        try:
            backlog = json.loads(BACKLOG_FILE.read_text(encoding="utf-8"))
            items = backlog if isinstance(backlog, list) else (backlog.get("ideas") or backlog.get("items") or [])
            for item in items:
                bid = str(item.get("id") or item.get("slug") or "").strip()
                if bid and bid not in existing_slugs:
                    topic_brief = str(item.get("title") or item.get("topic") or bid)
                    idea_id = idea_id or bid
                    primary_keyword = primary_keyword or str(item.get("primaryKeyword") or topic_brief[:40])
                    break
        except Exception:
            pass

    if not topic_brief:
        return None

    citations = _fetch_pubmed_citations(idea_id.replace("-", " ") or "parenting couples psychology")
    internal_links = [
        f"/blog/{p.get('slug') or p.get('id')}"
        for p in existing_posts[:12]
        if p.get("slug") or p.get("id")
    ][:3]

    prompt = (
        "אתה כותב תוכן מקצועי עבור אתר קשר של שירה סהרוני (ייעוץ זוגי, הדרכת הורים, גישור משפחתי).\n"
        f"נושא: {topic_brief}\n"
        f"ביטוי מפתח ראשי (חובה בכותרת ובפסקה הראשונה): {primary_keyword or topic_brief[:35]}\n"
        f"תאריך פרסום: {slot}\n"
        f"מחקרי PubMed זמינים לציטוט (אם רלוונטי): {json.dumps(citations, ensure_ascii=False)}\n"
        f"קישורים פנימיים זמינים: {json.dumps(internal_links, ensure_ascii=False)}\n\n"
        "החזר אובייקט JSON תקין בלבד עם השדות הבאים:\n"
        "- slug: באנגלית lowercase עם מקפים (3-6 מילים)\n"
        "- title: כותרת SEO מושכת בעברית הכוללת את ביטוי המפתח\n"
        "- category: אחד מ: 'הדרכת הורים' | 'ייעוץ זוגי' | 'גישור משפחתי'\n"
        "- subcategory: תת-קטגוריה בעברית\n"
        "- tags: מערך של 3-5 תגיות בעברית\n"
        "- serviceUrl: '/services/parenting' או '/services/couples'\n"
        "- serviceLabel: 'הדרכת הורים' או 'ייעוץ זוגי'\n"
        "- excerpt: תקציר 120-160 תווים בעברית\n"
        "- directAnswer: תשובה ישירה קצרה (AEO) 40-70 מילים בעברית\n"
        "- primaryKeyword: ביטוי המפתח הראשי בעברית\n"
        "- imageAlt: תיאור תמונה בעברית (לפחות 25 תווים)\n"
        "- evidence: מערך אובייקטים {title, url}\n"
        "- content: HTML עברי טבעי, 900-1150 מילים, לפחות 5 כותרות <h3>, פסקת פתיחה עם ביטוי המפתח, 2-3 קישורי <a> פנימיים, ללא תגית <h1>."
    )

    for attempt in range(1, 4):
        try:
            post = _call_llm_json(prompt)
            if not isinstance(post, dict):
                continue
            slug = re.sub(r"[^a-z0-9-]+", "-", str(post.get("slug") or idea_id or "kesher-article").lower()).strip("-")
            post["id"] = slug
            post["slug"] = slug
            post["date"] = slot
            post["updatedAt"] = slot
            post["author"] = "שירה סהרוני"
            post["controllerManaged"] = True
            return post
        except Exception as exc:
            print(f"[autonomous-writer] attempt {attempt} failed: {exc}")
    return None
