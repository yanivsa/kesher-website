"""GEO/AEO prompt builder, composer, and transcript-driven generator for YouTube.

Implements the Kesher YouTube GEO/AEO standard (Issue #1597) for both:
- ``overview``: Full Video Overviews (16:9), with bullets + timestamps + canonical links
- ``short``: Native YouTube Shorts (9:16), with focused bullets + canonical links

Follows ``.agents/skills/aeo-kesher/SKILL.md`` truthfulness boundaries:
descriptions are grounded exclusively in the video transcript and canonical article
metadata, with zero emojis, zero em dashes, zero marketing buzzwords, and strict
UTF-8 byte compliance under YouTube Data API v3's 5,000-byte ceiling.
"""

from __future__ import annotations

import os
import re
from typing import Any

try:
    from youtube_description_validator import (
        SITE_URL,
        YOUTUBE_BODY_MAX_UTF8_BYTES,
        YOUTUBE_DESCRIPTION_MAX_UTF8_BYTES,
        assert_valid_youtube_geo_aeo_description,
        sanitize_geo_aeo_text,
        validate_youtube_geo_aeo_description,
    )
except ImportError:
    from scripts.youtube_description_validator import (
        SITE_URL,
        YOUTUBE_BODY_MAX_UTF8_BYTES,
        YOUTUBE_DESCRIPTION_MAX_UTF8_BYTES,
        assert_valid_youtube_geo_aeo_description,
        sanitize_geo_aeo_text,
        validate_youtube_geo_aeo_description,
    )

APPOINTMENT_URL = f"{SITE_URL}/appointment"
PARENTING_COORDINATION_INTAKE_URL = f"{SITE_URL}/contact?service=parenting_coordination"
BRAND_SIGNATURE = "קשר - ייעוץ זוגי ומשפחתי | שירה סהרוני"


def format_timestamp_mmss(seconds: float) -> str:
    """Format seconds into YouTube chapter timestamp (MM:SS or H:MM:SS)."""
    total = max(0, int(round(float(seconds))))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_transcript_with_timestamps(segments: list[dict[str, Any]]) -> str:
    """Render Whisper segments as timestamped Hebrew lines for LLM prompting."""
    lines: list[str] = []
    for seg in segments:
        text = str(seg.get("text") or "").strip()
        if not text:
            continue
        ts = format_timestamp_mmss(seg.get("start", 0))
        lines.append(f"[{ts}] {text}")
    return "\n".join(lines)


def build_title_prompt(transcript: str, *, kind: str = "overview") -> str:
    """Step 1 prompt (Issue #1597): search-intent title selection from transcript."""
    format_label = "סרטון יוטיוב (Video Overview)" if kind == "overview" else "סרטון YouTube Short אנכי (9:16)"
    return (
        'יש לי ערוץ יוטיוב מקצועי בשם "קשר - ייעוץ זוגי ומשפחתי" מאת שירה סהרוני, '
        "שעוסק בייעוץ זוגי, הדרכת הורים, תיאום הורי וגישור משפחתי.\n"
        f"הנה התמליל של {format_label} חדש. הצע כותרת אחת מדויקת, ברורה וממוקדת כוונת חיפוש "
        "בעברית ליוטיוב (עד 90 תווים, ללא אימוג'ים, ללא מקף ארוך וללא קליקבייט).\n\n"
        f"תמליל הסרטון:\n{transcript.strip()}"
    )


def build_description_prompt(
    title: str,
    transcript: str,
    *,
    kind: str = "overview",
    has_timestamps: bool = False,
) -> str:
    """Step 2 prompt (Issue #1597): GEO/AEO Hebrew description strictly from transcript."""
    if kind == "short":
        length_guidance = (
            "אורך גוף התיאור: בין 500 ל-1,400 תווים בעברית (ולא יותר מ-2,200 תווים), "
            "ממוקד ומדויק בלי ניפוח מלאכותי של סרטון קצר."
        )
        structure_guidance = (
            "מבנה נדרש:\n"
            "1. פסקת פתיחה קצרה ועניינית (2-3 משפטים) שמנסחת את הבעיה והתשובה המרכזית.\n"
            '2. כותרת משנה קצרה "עיקרי הדברים בסרטון:" ומתחתיה 3 עד 5 נקודות (כל נקודה מתחילה במקף רגיל "- ") '
            "שמפרטות את המושג, הדוגמה והכלי המעשי שמופיעים בפועל בתמליל.\n"
            "אין להוסיף חותמות זמן (timestamps) ל-Short ואין להוסיף קישורים (בלוק הקישורים מצורף אוטומטית)."
        )
    else:
        length_guidance = (
            "אורך גוף התיאור: בין 1,200 ל-2,400 תווים בעברית (מקסימום קשיח 3,500 תווים ו-3,800 בייט ב-UTF-8), "
            "כדי להשאיר מקום בטוח לחותמות זמן ולקישורים בתוך מגבלת 5,000 הבייט של יוטיוב."
        )
        ts_clause = (
            '3. בסוף הוסף בלוק "חותמות זמן:" עם 4 עד 8 פרקים בפורמט "00:00 כותרת פרק" '
            "המבוססים ישירות על חותמות הזמן בתמליל (הפרק הראשון חייב להתחיל ב-00:00).\n"
            if has_timestamps
            else "אין להמציא חותמות זמן אם אינן מופיעות בתמליל.\n"
        )
        structure_guidance = (
            "מבנה נדרש:\n"
            "1. פסקת פתיחה קצרה ועניינית (2-4 משפטים) שמציגה את השאלה/האתגר ואת מה שיוסבר בסרטון.\n"
            '2. כותרת משנה "מה תמצאו בסרטון:" או "עיקרי הדברים בסרטון:" ומתחתיה 5 עד 8 נקודות מפורטות '
            '(כל נקודה מתחילה במקף רגיל "- ") שמפרטות את המושגים, המודלים, הדוגמאות והכלים המעשיים שמופיעים בתמליל.\n'
            f"{ts_clause}"
            "אין להוסיף קישורים בסוף (בלוק הקישורים הקנוני מצורף אוטומטית)."
        )

    return (
        f"בחרתי את הכותרת הזו: {title.strip()}.\n"
        "כתוב תיאור יוטיוב מקצועי ומפורט בעברית לצורכי GEO/AEO על בסיס התמליל בלבד.\n\n"
        "כללי חובה מחייבים:\n"
        "- התבסס אך ורק על מה שנאמר בתמליל. אסור להמציא מחקרים, אחוזים, סיפורי מקרה או עובדות שלא נאמרו.\n"
        "- שירה סהרוני היא יועצת זוגית ומנחת הורים (ועורכת דין בהכשרתה). אסור לכנות אותה פסיכולוגית, פסיכותרפיסטית או מטפלת מוסמכת.\n"
        "- עברית ישראלית טבעית, ברורה, חמה ומקצועית.\n"
        "- ללא אימוג'ים בכלל.\n"
        "- ללא מקפים ארוכים (—) בכלל; השתמש במקף רגיל (-) בלבד.\n"
        "- ללא סימני < או >.\n"
        "- ללא buzzwords שיווקיים (כמו 'מטורף', 'חובה לצפות', 'לא תאמינו', 'משנה חיים', 'פורץ דרך').\n"
        f"- {length_guidance}\n\n"
        f"{structure_guidance}\n\n"
        f"תמליל הסרטון:\n{transcript.strip()}"
    )


def build_canonical_links_block(
    *,
    canonical_url: str = "",
    category: str = "",
    overview_video_id: str = "",
    include_signature: bool = False,
) -> str:
    """Build Kesher's canonical YouTube CTA/links footer, honoring intake rules."""
    parts: list[str] = []
    clean_url = str(canonical_url or "").strip()
    if clean_url:
        parts.append(f"לקריאת המאמר המלא:\n{clean_url}")

    clean_overview_id = str(overview_video_id or "").strip()
    if clean_overview_id:
        parts.append(
            f"לסרטון המלא בערוץ:\nhttps://www.youtube.com/watch?v={clean_overview_id}"
        )

    parts.append(f"לאתר קשר:\n{SITE_URL}")

    if str(category or "").strip() == "תיאום הורי":
        parts.append(f"לבירור התאמה ראשוני:\n{PARENTING_COORDINATION_INTAKE_URL}")
    else:
        parts.append(f"לתיאום פגישה:\n{APPOINTMENT_URL}")

    if include_signature:
        parts.append(BRAND_SIGNATURE)

    return "\n\n".join(parts)


def _trim_utf8_cleanly(text: str, max_bytes: int) -> str:
    """Trim UTF-8 text on a line/sentence boundary without breaking multibyte chars."""
    raw = text.strip()
    if len(raw.encode("utf-8")) <= max_bytes:
        return raw
    if max_bytes <= 0:
        return ""
    # Prefer cutting at complete lines so bullets/timestamps aren't cut mid-thought
    kept_lines: list[str] = []
    for line in raw.splitlines():
        candidate = "\n".join(kept_lines + [line]).strip()
        if len(candidate.encode("utf-8")) <= max_bytes:
            kept_lines.append(line)
        else:
            break
    if kept_lines:
        return "\n".join(kept_lines).strip()
    return raw.encode("utf-8")[:max_bytes].decode("utf-8", errors="ignore").rstrip()


def compose_youtube_geo_description(
    body: str,
    *,
    kind: str = "overview",
    canonical_url: str = "",
    category: str = "",
    timestamps: list[tuple[str, str]] | None = None,
    overview_video_id: str = "",
    include_signature: bool = False,
    validate: bool = True,
    require_timestamps: bool | None = None,
) -> str:
    """Combine cleaned GEO/AEO body, optional chapters, and canonical links within 5,000 bytes."""
    clean_body = sanitize_geo_aeo_text(body)
    links_block = build_canonical_links_block(
        canonical_url=canonical_url,
        category=category,
        overview_video_id=overview_video_id,
        include_signature=include_signature,
    )

    timestamps_block = ""
    if timestamps:
        ts_lines = [
            f"{str(ts).strip()} {sanitize_geo_aeo_text(label)}"
            for ts, label in timestamps
            if str(ts).strip() and str(label).strip()
        ]
        if ts_lines:
            timestamps_block = "חותמות זמן:\n" + "\n".join(ts_lines)

    # Reserve exact UTF-8 byte budget for links (and timestamps) first
    suffix_parts = [p for p in (timestamps_block, links_block) if p]
    suffix = "\n\n" + "\n\n".join(suffix_parts) if suffix_parts else ""
    max_body_bytes = min(
        YOUTUBE_BODY_MAX_UTF8_BYTES,
        YOUTUBE_DESCRIPTION_MAX_UTF8_BYTES - len(suffix.encode("utf-8")),
    )
    if max_body_bytes < 0:
        raise ValueError("Canonical links and timestamps exceed YouTube 5,000-byte limit.")

    fitted_body = _trim_utf8_cleanly(clean_body, max_body_bytes)
    full_description = (fitted_body + suffix).strip()

    if validate:
        assert_valid_youtube_geo_aeo_description(
            full_description,
            kind=kind,
            require_geo_structure=True,
            require_timestamps=require_timestamps,
        )
    return full_description


def generate_geo_description_with_gemini(
    *,
    title: str,
    transcript: str,
    kind: str = "overview",
    segments: list[dict[str, Any]] | None = None,
    canonical_url: str = "",
    category: str = "",
    overview_video_id: str = "",
    api_key: str | None = None,
    model: str | None = None,
    timeout: int = 60,
) -> str | None:
    """Generate a validated GEO/AEO YouTube description body from transcript via Gemini.

    Returns the validated body (including timestamps if generated for ``overview``,
    WITHOUT the canonical links footer, so ``publication_metadata`` can attach the
    authoritative links block cleanly), or ``None`` if no API key is configured or
    generation fails validation.
    """
    resolved_key = (
        api_key
        or os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or ""
    ).strip()
    if not resolved_key:
        return None

    import requests

    resolved_model = (
        model
        or os.environ.get("KESHER_GEO_DESCRIPTION_MODEL")
        or "gemini-2.5-flash"
    ).strip()

    has_timestamps = bool(segments) and kind == "overview"
    prompt_transcript = (
        format_transcript_with_timestamps(segments)
        if has_timestamps and segments
        else str(transcript or "").strip()
    )
    if not prompt_transcript:
        return None

    prompt = build_description_prompt(
        title,
        prompt_transcript,
        kind=kind,
        has_timestamps=has_timestamps,
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{resolved_model}:generateContent"
    response = requests.post(
        url,
        params={"key": resolved_key},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        },
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    candidates = payload.get("candidates") or []
    if not candidates:
        return None
    parts = ((candidates[0].get("content") or {}).get("parts")) or []
    raw_text = "\n".join(str(p.get("text") or "") for p in parts).strip()
    if not raw_text:
        return None

    cleaned_body = sanitize_geo_aeo_text(raw_text)
    # Strip markdown code fences if the model wrapped its output
    cleaned_body = re.sub(r"^```[a-zA-Z]*\n|\n```$", "", cleaned_body).strip()

    composed = compose_youtube_geo_description(
        cleaned_body,
        kind=kind,
        canonical_url=canonical_url,
        category=category,
        overview_video_id=overview_video_id,
        validate=False,
    )
    errors = validate_youtube_geo_aeo_description(
        composed,
        kind=kind,
        require_geo_structure=True,
        require_timestamps=has_timestamps,
    )
    if errors:
        return None
    return cleaned_body
