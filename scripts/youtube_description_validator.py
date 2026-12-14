"""GEO/AEO validation and metrics for YouTube video and Shorts descriptions.

Enforces YouTube Data API v3 hard limits (5,000 UTF-8 bytes, no angle brackets)
alongside Kesher's Peec-AI-inspired GEO/AEO editorial rules:
- Grounded, structured prose with bullet points (and timestamps for overviews)
- Zero emojis, zero em dashes (U+2014), zero generic hype buzzwords
- Dual profiles: ``overview`` (long-form / Video Overview) and ``short`` (9:16 Short),
  plus ``legacy`` hygiene-only mode for backward compatibility with historical items.
"""

from __future__ import annotations

import re
from typing import Any

SITE_URL = "https://kesher.saharoni.com"
YOUTUBE_DESCRIPTION_MAX_CHARS = 5000
YOUTUBE_DESCRIPTION_MAX_UTF8_BYTES = 5000
YOUTUBE_BODY_MAX_CHARS = 3500
YOUTUBE_BODY_MAX_UTF8_BYTES = 3800

PROFILE_LIMITS: dict[str, dict[str, Any]] = {
    "overview": {
        "min_body_chars": 1000,
        "max_body_chars": YOUTUBE_BODY_MAX_CHARS,
        "max_body_utf8_bytes": YOUTUBE_BODY_MAX_UTF8_BYTES,
        "min_bullets": 3,
        "require_timestamps": True,
    },
    "short": {
        "min_body_chars": 300,
        "max_body_chars": 2500,
        "max_body_utf8_bytes": YOUTUBE_BODY_MAX_UTF8_BYTES,
        "min_bullets": 2,
        "require_timestamps": False,
    },
    "legacy": {
        "min_body_chars": 0,
        "max_body_chars": YOUTUBE_DESCRIPTION_MAX_CHARS,
        "max_body_utf8_bytes": YOUTUBE_DESCRIPTION_MAX_UTF8_BYTES,
        "min_bullets": 0,
        "require_timestamps": False,
    },
}

_EMOJI_RE = re.compile(
    "["
    "\U0001F1E6-\U0001F1FF"  # regional indicator flags
    "\U0001F300-\U0001FAFF"  # symbols, pictographs, supplemental emojis
    "\U00002600-\U000027BF"  # misc symbols & dingbats
    "\U0000FE0F"             # variation selector-16
    "\U0000200D"             # zero-width joiner
    "\U000020E3"             # combining enclosing keycap
    "]"
)
_EM_DASH = "\u2014"
_BULLET_LINE_RE = re.compile(r"^\s*-\s+\S+", re.MULTILINE)
_TIMESTAMP_LINE_RE = re.compile(r"^\s*(?:\d{1,2}:)?\d{2}:\d{2}\s+\S+", re.MULTILINE)
_BODY_SECTION_MARKERS = (
    "\nחותמות זמן:",
    "\nפרקים:",
    "\nלקריאת המאמר המלא",
    "\nלמידע נוסף",
    "\nלאתר קשר:",
    "\nלתיאום פגישה",
    "\nלבירור התאמה ראשוני",
    "\nלסרטון המלא בערוץ:",
    f"\n{SITE_URL}",
)
_BANNED_BUZZWORDS = (
    "חובה לצפות",
    "לא תאמינו",
    "מטורף",
    "הלם מוחלט",
    "סוד נסתר",
    "משנה חיים",
    "פורץ דרך",
    "game changer",
    "mind blowing",
    "life changing",
)


def extract_description_body(description: str) -> str:
    """Return the main prose/bullets body before timestamps and canonical links."""
    text = str(description or "")
    cut_index = len(text)
    for marker in _BODY_SECTION_MARKERS:
        idx = text.find(marker)
        if idx != -1 and idx < cut_index:
            cut_index = idx
    return text[:cut_index].strip()


def find_buzzwords(text: str) -> list[str]:
    """Detect marketing hype clichés disallowed by Kesher GEO/AEO standards."""
    lowered = str(text or "").lower()
    return [word for word in _BANNED_BUZZWORDS if word.lower() in lowered]


def sanitize_geo_aeo_text(text: str) -> str:
    """Clean forbidden symbols (emojis, em dashes, angle brackets) from generated copy."""
    cleaned = str(text or "")
    cleaned = cleaned.replace(_EM_DASH, " - ")
    cleaned = _EMOJI_RE.sub("", cleaned)
    cleaned = cleaned.replace("<", "").replace(">", "")
    # Collapse excessive spaces on each line without destroying indentation or newlines
    lines = [re.sub(r"[ \t]{2,}", " ", line).rstrip() for line in cleaned.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def inspect_description_metrics(description: str) -> dict[str, Any]:
    """Return structured metrics for GEO/AEO QA audits and dry-run reports."""
    text = str(description or "")
    body = extract_description_body(text)
    bullets = _BULLET_LINE_RE.findall(body)
    timestamps = _TIMESTAMP_LINE_RE.findall(text)
    return {
        "total_chars": len(text),
        "total_utf8_bytes": len(text.encode("utf-8")),
        "body_chars": len(body),
        "body_utf8_bytes": len(body.encode("utf-8")),
        "bullet_count": len(bullets),
        "timestamp_count": len(timestamps),
        "has_site_link": SITE_URL in text,
        "has_emoji": bool(_EMOJI_RE.search(text)),
        "has_em_dash": _EM_DASH in text,
        "has_angle_brackets": any(ch in text for ch in "<>"),
        "buzzwords_found": find_buzzwords(text),
    }


def validate_youtube_geo_aeo_description(
    description: str,
    *,
    kind: str = "overview",
    require_geo_structure: bool = True,
    require_timestamps: bool | None = None,
    require_site_link: bool = True,
    check_buzzwords: bool = True,
    max_total_chars: int = YOUTUBE_DESCRIPTION_MAX_CHARS,
    max_total_utf8_bytes: int = YOUTUBE_DESCRIPTION_MAX_UTF8_BYTES,
    max_body_chars: int | None = None,
    max_body_utf8_bytes: int | None = None,
) -> list[str]:
    """Return a list of GEO/AEO and YouTube API validation errors."""
    if kind not in PROFILE_LIMITS:
        raise ValueError(f"Unsupported YouTube description profile: {kind!r}")

    profile = PROFILE_LIMITS[kind]
    effective_max_body_chars = (
        profile["max_body_chars"] if max_body_chars is None else max_body_chars
    )
    effective_max_body_bytes = (
        profile["max_body_utf8_bytes"]
        if max_body_utf8_bytes is None
        else max_body_utf8_bytes
    )
    effective_require_timestamps = (
        profile["require_timestamps"]
        if require_timestamps is None
        else require_timestamps
    )

    errors: list[str] = []
    text = str(description or "")

    if not text.strip():
        return ["Description must not be empty."]

    metrics = inspect_description_metrics(text)

    if metrics["total_chars"] > max_total_chars:
        errors.append(
            f"Description exceeds YouTube character limit: "
            f"{metrics['total_chars']} > {max_total_chars} chars."
        )

    if metrics["total_utf8_bytes"] > max_total_utf8_bytes:
        errors.append(
            f"Description exceeds YouTube UTF-8 byte limit: "
            f"{metrics['total_utf8_bytes']} > {max_total_utf8_bytes} bytes."
        )

    if metrics["has_angle_brackets"]:
        errors.append("Description contains forbidden angle brackets (< or >).")

    if kind != "legacy":
        if metrics["has_em_dash"]:
            errors.append("Description contains forbidden em dash (\u2014).")

        if metrics["has_emoji"]:
            errors.append("Description contains forbidden emoji characters.")

        if metrics["body_chars"] > effective_max_body_chars:
            errors.append(
                f"Description body exceeds GEO/AEO char limit ({kind}): "
                f"{metrics['body_chars']} > {effective_max_body_chars} chars."
            )

        if metrics["body_utf8_bytes"] > effective_max_body_bytes:
            errors.append(
                f"Description body exceeds GEO/AEO UTF-8 byte limit ({kind}): "
                f"{metrics['body_utf8_bytes']} > {effective_max_body_bytes} bytes."
            )

        if check_buzzwords and metrics["buzzwords_found"]:
            errors.append(
                "Description contains disallowed marketing buzzwords: "
                + ", ".join(metrics["buzzwords_found"])
            )

    if require_geo_structure and kind != "legacy":
        min_body_chars = profile["min_body_chars"]
        if metrics["body_chars"] < min_body_chars:
            errors.append(
                f"Description body is shorter than GEO/AEO minimum ({kind}): "
                f"{metrics['body_chars']} < {min_body_chars} chars."
            )

        min_bullets = profile["min_bullets"]
        if metrics["bullet_count"] < min_bullets:
            errors.append(
                f"Description requires at least {min_bullets} bullet points (- ...) "
                f"for {kind}; found {metrics['bullet_count']}."
            )

        if effective_require_timestamps and metrics["timestamp_count"] < 2:
            errors.append(
                f"Description requires structured timestamps (e.g. 00:00 ...) "
                f"for {kind}; found {metrics['timestamp_count']}."
            )

        if require_site_link and not metrics["has_site_link"]:
            errors.append(f"Description is missing canonical Kesher link ({SITE_URL}).")

    return errors


def assert_valid_youtube_geo_aeo_description(
    description: str,
    *,
    kind: str = "overview",
    require_geo_structure: bool = True,
    require_timestamps: bool | None = None,
    require_site_link: bool = True,
    check_buzzwords: bool = True,
) -> None:
    """Raise ValueError if description violates GEO/AEO or YouTube API rules."""
    errors = validate_youtube_geo_aeo_description(
        description,
        kind=kind,
        require_geo_structure=require_geo_structure,
        require_timestamps=require_timestamps,
        require_site_link=require_site_link,
        check_buzzwords=check_buzzwords,
    )
    if errors:
        raise ValueError("; ".join(errors))
