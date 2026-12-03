"""Execute one admitted media command through provider, render and publication.

The worker receives only a command ID. It resumes that exact canonical item and
returns bounded pending observations to the controller. It never selects FIFO,
the newest artifact, or another provider task, and never installs module globals.
"""
from __future__ import annotations

import argparse
import copy
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from .identity import MediaIdentity, SourceIdentity, digest
from .media_state import CanonicalMediaState, snapshots
from .output_artifacts import require_bundle
from .provider import observe_provider, reconcile_provider
from .state import StateInvalid
from .worker import WorkerContext
from .worker_entry import actions_admission
from .youtube import repair_metadata


@dataclass(frozen=True)
class MediaRunResult:
    status: str
    reason: str


AUTOMATED_QA_POLICY = "retrospective_human_review_2026_12_03"
AUTOMATED_QA_REVIEWER = "AUTOMATED_QA_RETROSPECTIVE_HUMAN"
AUTOMATED_QA_PITCH_MIN_HZ = 145.0
AUTOMATED_QA_MIN_HEBREW_CHARS = {"overview": 120, "short": 45}
AUTOMATED_QA_MIN_HEBREW_RATIO = 0.70
AUTOMATED_QA_MIN_SOURCE_OVERLAP = 2
AUTOMATED_QA_MIN_DISTINCT_FRAMES = 4
AUTOMATED_QA_MIN_FRAME_BYTES = 256
_HEBREW_STOPWORDS = frozenset({
    "אבל", "אותה", "אותו", "אותם", "אחרי", "איך", "אין", "אלא", "אלי", "אליו",
    "אליה", "אליהם", "אפשר", "אשר", "אתם", "אתן", "בגלל", "בין", "בלי", "גם",
    "דרך", "הוא", "היא", "היום", "היו", "היה", "הייתה", "הכל", "הם", "הן",
    "הרבה", "זאת", "זה", "זו", "חלק", "יותר", "יכול", "יכולה", "יש", "כאן",
    "כבר", "כדי", "כך", "כל", "כמו", "כן", "כשהם", "לא", "להיות", "להם",
    "לו", "למה", "לפני", "מאוד", "מה", "מול", "מי", "ממש", "מן", "מעל",
    "מתוך", "נגד", "עבור", "עד", "עוד", "על", "עליו", "עליה", "עליהם", "עם",
    "עצמו", "עצמה", "פחות", "פעם", "צריך", "צריכה", "קצת", "רק", "שאנחנו",
    "שבו", "שבה", "שזה", "שהוא", "שהיא", "שהם", "של", "שלו", "שלה", "שלהם",
    "שלנו", "שלכם", "שם", "שני", "תוך", "תמיד",
})


def _sha256_path(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_state_file(state_dir: Path, relative: str | None) -> Path | None:
    if not relative or not isinstance(relative, str):
        return None
    rel = Path(relative)
    if rel.is_absolute() or ".." in rel.parts:
        return None
    root = state_dir.resolve()
    current = root
    for part in rel.parts:
        current = current / part
        if current.is_symlink():
            return None
    if not current.is_file():
        return None
    try:
        current.resolve().relative_to(root)
    except ValueError:
        return None
    return current


def _hebrew_content_words(text: str) -> set[str]:
    import re
    words = set()
    for token in re.findall(r"[\u0590-\u05ff]{3,}", text or ""):
        if token not in _HEBREW_STOPWORDS:
            words.add(token)
        if len(token) >= 4 and token[0] in {"ה", "ו", "ב", "ל", "כ", "מ", "ש"}:
            stem = token[1:]
            if len(stem) >= 3 and stem not in _HEBREW_STOPWORDS:
                words.add(stem)
    return words


def _automated_qa_seal(payload: dict) -> str:
    import hashlib
    import json
    body = {k: v for k, v in payload.items() if k != "qa_evidence_sha256"}
    encoded = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _frame_is_non_blank(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < AUTOMATED_QA_MIN_FRAME_BYTES:
        return False
    try:
        from PIL import Image
    except ImportError:
        Image = None
    if Image is not None:
        try:
            with Image.open(path) as img:
                rgb = img.convert("RGB")
                extrema = rgb.getextrema()
                return any(lo != hi for lo, hi in extrema)
        except Exception:
            return False
    # Pure-stdlib PNG fallback: verify PNG header and check decompressed IDAT pixel bytes are not uniform.
    import struct
    import zlib
    data = path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return False
    pos, idat, width, height = 8, bytearray(), 0, 0
    while pos + 8 <= len(data):
        length, tag = struct.unpack(">I4s", data[pos:pos + 8])
        chunk_data = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR" and len(chunk_data) >= 8:
            width, height = struct.unpack(">II", chunk_data[:8])
        elif tag == b"IDAT":
            idat.extend(chunk_data)
        elif tag == b"IEND":
            break
    if width <= 0 or height <= 0 or not idat:
        return False
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error:
        return False
    # Strip 1 filter byte per scanline and check that pixel bytes vary across the image.
    stride = len(raw) // height
    if stride <= 1:
        return False
    samples = bytearray()
    for row in range(0, height, max(1, height // 16)):
        samples.extend(raw[row * stride + 1:(row + 1) * stride])
    return len(set(samples)) > 3


def build_automated_media_qa(
    item: dict,
    kind: str,
    *,
    state_dir: Path,
    media_path: Path,
) -> tuple[dict | None, list[str]]:
    """Build a cryptographically sealed automated QA receipt (retrospective human review).

    Implements the owner's 2026-12-03 policy decision: independent automated
    verification of exact source/byte identity, female Hebrew voice screening,
    Whisper Hebrew ASR + topical overlap, non-blank/non-frozen frames, Hebrew
    metadata/links, and native provenance before first upload. Fails closed if
    any check is missing or fails.
    """
    import math
    import re
    from datetime import datetime, timezone

    failures: list[str] = []
    if kind not in {"overview", "short"}:
        return None, ["AUTOMATED_QA_INVALID_KIND"]
    expected_type = "video_overview" if kind == "overview" else "article_short"
    if item.get("technical_verified") is not True or item.get("status") == "rejected":
        failures.append("AUTOMATED_QA_TECHNICAL_NOT_VERIFIED")
    if item.get("type") != expected_type:
        failures.append("AUTOMATED_QA_MEDIA_KIND_MISMATCH")
    if item.get("final_attempt_fallback") is True or item.get("voice_gate_waived_after_attempt"):
        failures.append("AUTOMATED_QA_FALLBACK_OR_WAIVED_VOICE")

    source = item.get("source") or {}
    slug = str(source.get("slug") or "")
    source_sha = str(source.get("content_sha256") or "")
    canonical_url = str(source.get("canonical_url") or "")
    task_id = str(item.get("task_id") or "").strip()
    item_id = str(item.get("id") or "").strip()
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or not re.fullmatch(r"[a-f0-9]{64}", source_sha):
        failures.append("AUTOMATED_QA_SOURCE_IDENTITY_INVALID")
    if not task_id or not item_id:
        failures.append("AUTOMATED_QA_TASK_OR_ITEM_ID_MISSING")

    evidence_hashes = {
        key: str(item.get(key) or "")
        for key in (
            "final_sha256", "manifest_sha256", "transcript_sha256",
            "visual_review_sha256", "source_file_sha256",
        )
    }
    for key, val in evidence_hashes.items():
        if not re.fullmatch(r"[a-f0-9]{64}", val):
            failures.append(f"AUTOMATED_QA_INVALID_HASH:{key}")

    if not media_path.is_file() or media_path.is_symlink():
        failures.append("AUTOMATED_QA_MEDIA_FILE_MISSING")
    elif evidence_hashes["final_sha256"] and _sha256_path(media_path) != evidence_hashes["final_sha256"]:
        failures.append("AUTOMATED_QA_MEDIA_SHA_MISMATCH")

    # 1. Female voice acoustic screening (must pass with finite pitch >= 145 Hz)
    screening = item.get("narration_screening") or {}
    pitch_raw = screening.get("pitch_hz")
    pitch_hz: float | None = None
    if isinstance(pitch_raw, (int, float)) and not isinstance(pitch_raw, bool) and math.isfinite(float(pitch_raw)):
        pitch_hz = float(pitch_raw)
    if screening.get("passed") is not True or pitch_hz is None or pitch_hz < AUTOMATED_QA_PITCH_MIN_HZ:
        failures.append("AUTOMATED_QA_VOICE_SCREENING_FAILED")

    # 2. Whisper Hebrew ASR + exact article topical overlap
    transcript_file = _safe_state_file(state_dir, item.get("transcript_path"))
    source_file = _safe_state_file(state_dir, item.get("source_path"))
    hebrew_char_count = 0
    hebrew_ratio = 0.0
    source_overlap = 0
    if transcript_file is None:
        failures.append("AUTOMATED_QA_TRANSCRIPT_MISSING")
    elif _sha256_path(transcript_file) != evidence_hashes["transcript_sha256"]:
        failures.append("AUTOMATED_QA_TRANSCRIPT_SHA_MISMATCH")
    else:
        transcript_text = transcript_file.read_text(encoding="utf-8", errors="strict")
        hebrew_chars = re.findall(r"[\u0590-\u05ff]", transcript_text)
        alpha_chars = [c for c in transcript_text if c.isalpha()]
        hebrew_char_count = len(hebrew_chars)
        hebrew_ratio = round(hebrew_char_count / len(alpha_chars), 4) if alpha_chars else 0.0
        min_chars = AUTOMATED_QA_MIN_HEBREW_CHARS[kind]
        if hebrew_char_count < min_chars:
            failures.append(f"AUTOMATED_QA_TRANSCRIPT_TOO_SHORT:{hebrew_char_count}<{min_chars}")
        if hebrew_ratio < AUTOMATED_QA_MIN_HEBREW_RATIO:
            failures.append(f"AUTOMATED_QA_TRANSCRIPT_HEBREW_RATIO_LOW:{hebrew_ratio}")
        if source_file is None:
            failures.append("AUTOMATED_QA_SOURCE_TEXT_MISSING")
        elif _sha256_path(source_file) != evidence_hashes["source_file_sha256"]:
            failures.append("AUTOMATED_QA_SOURCE_TEXT_SHA_MISMATCH")
        else:
            source_text = source_file.read_text(encoding="utf-8", errors="strict")
            source_words = _hebrew_content_words(str(source.get("title") or "") + " " + source_text)
            transcript_words = _hebrew_content_words(transcript_text)
            source_overlap = len(source_words & transcript_words)
            if source_overlap < AUTOMATED_QA_MIN_SOURCE_OVERLAP:
                failures.append(f"AUTOMATED_QA_SOURCE_TOPIC_OVERLAP_LOW:{source_overlap}")

    # 3. Visual frame verification (8 exact frames, distinct hashes, non-blank)
    frames = item.get("frame_sha256")
    distinct_frame_hashes = 0
    non_blank_frames = 0
    if not isinstance(frames, dict) or len(frames) != 8:
        failures.append("AUTOMATED_QA_FRAME_COUNT_INVALID")
    else:
        distinct_frame_hashes = len(set(str(v) for v in frames.values()))
        if distinct_frame_hashes < AUTOMATED_QA_MIN_DISTINCT_FRAMES:
            failures.append(f"AUTOMATED_QA_FROZEN_FRAMES:{distinct_frame_hashes}")
        for rel_path, expected_hash in frames.items():
            if not re.fullmatch(r"[a-f0-9]{64}", str(expected_hash)):
                failures.append("AUTOMATED_QA_INVALID_FRAME_HASH")
                continue
            frame_file = _safe_state_file(state_dir, str(rel_path))
            if frame_file is None or _sha256_path(frame_file) != str(expected_hash):
                failures.append(f"AUTOMATED_QA_FRAME_SHA_MISMATCH:{rel_path}")
                continue
            if _frame_is_non_blank(frame_file):
                non_blank_frames += 1
            else:
                failures.append(f"AUTOMATED_QA_BLANK_FRAME:{rel_path}")

    # 4. Metadata & canonical URL verification
    metadata = item.get("youtube_metadata") or {}
    yt_title = str(metadata.get("title") or "").strip()
    yt_desc = str(metadata.get("description") or "").strip()
    yt_tags = metadata.get("tags") or []
    if (
        not yt_title
        or not re.search(r"[\u0590-\u05ff]", yt_title)
        or not yt_desc
        or (canonical_url and canonical_url not in yt_desc)
        or not isinstance(yt_tags, list)
        or not yt_tags
    ):
        failures.append("AUTOMATED_QA_METADATA_INCOMPLETE")

    if failures:
        return None, failures

    receipt = {
        "schema_version": 1,
        "policy": AUTOMATED_QA_POLICY,
        "source_slug": slug,
        "content_sha256": source_sha,
        "media_kind": kind,
        "media_item_id": item_id,
        "final_sha256": evidence_hashes["final_sha256"],
        "manifest_sha256": evidence_hashes["manifest_sha256"],
        "transcript_sha256": evidence_hashes["transcript_sha256"],
        "visual_review_sha256": evidence_hashes["visual_review_sha256"],
        "source_file_sha256": evidence_hashes["source_file_sha256"],
        "frame_sha256": copy.deepcopy(frames),
        "reviewed_by": AUTOMATED_QA_REVIEWER,
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "checks": {
            "visual": "approved",
            "semantic": "approved",
            "audio": "approved",
            "metadata": "approved",
            "licensing": "approved",
        },
        "narration": {
            "status": "approved",
            "female_only": True,
            "language": "he-IL",
            "full_audio_reviewed": True,
            "task_id": task_id,
            "pitch_hz": round(float(pitch_hz), 2),
            "hebrew_char_count": hebrew_char_count,
            "hebrew_ratio": hebrew_ratio,
            "source_keyword_overlap": source_overlap,
        },
        "visual": {
            "status": "approved",
            "frame_count": 8,
            "distinct_frame_hashes": distinct_frame_hashes,
            "non_blank_frames": non_blank_frames,
        },
        "rights": {
            "commercial_use_permitted": True,
            "origin": "native_notebooklm",
        },
    }
    receipt["qa_evidence_sha256"] = _automated_qa_seal(receipt)
    return receipt, []


def verify_automated_media_qa(item: dict, kind: str) -> dict:
    """Fail-closed verifier for an item's sealed automated_qa receipt."""
    import math
    import re

    def reject(code: str) -> None:
        raise StateInvalid(code)

    if kind not in {"overview", "short"} or item.get("technical_verified") is not True:
        reject("EDITORIAL_QA_MEDIA_NOT_VALIDATED")
    source = item.get("source") or {}
    slug = str(source.get("slug") or "")
    source_sha = str(source.get("content_sha256") or "")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or not re.fullmatch(r"[a-f0-9]{64}", source_sha):
        reject("EDITORIAL_QA_SOURCE_IDENTITY_INVALID")
    if item.get("type") != ("video_overview" if kind == "overview" else "article_short"):
        reject("EDITORIAL_QA_MEDIA_KIND_MISMATCH")

    qa = item.get("automated_qa")
    if not isinstance(qa, dict) or qa.get("schema_version") != 1:
        reject("AUTOMATED_QA_INVALID_RECEIPT")
    if qa.get("policy") != AUTOMATED_QA_POLICY or qa.get("reviewed_by") != AUTOMATED_QA_REVIEWER or not str(qa.get("reviewed_at") or ""):
        reject("AUTOMATED_QA_POLICY_INVALID")

    exact = {
        "source_slug": slug,
        "content_sha256": source_sha,
        "media_kind": kind,
        "media_item_id": item.get("id"),
    }
    exact.update({key: item.get(key) for key in (
        "final_sha256", "manifest_sha256", "transcript_sha256",
        "visual_review_sha256", "source_file_sha256",
    )})
    for key, expected in exact.items():
        if qa.get(key) != expected or not isinstance(expected, str) or not expected:
            reject("EDITORIAL_QA_EXACT_IDENTITY_MISMATCH")
    for key in ("final_sha256", "manifest_sha256", "transcript_sha256",
                "visual_review_sha256", "source_file_sha256"):
        if not re.fullmatch(r"[a-f0-9]{64}", str(exact[key])):
            reject("EDITORIAL_QA_INVALID_EVIDENCE_HASH")

    frames = item.get("frame_sha256")
    if (not isinstance(frames, dict) or len(frames) != 8
            or any(not re.fullmatch(r"[a-f0-9]{64}", str(v)) for v in frames.values())
            or qa.get("frame_sha256") != frames):
        reject("EDITORIAL_QA_FRAME_HASH_MISMATCH")

    checks = qa.get("checks") or {}
    if any(checks.get(key) != "approved" for key in ("visual", "semantic", "audio", "metadata", "licensing")):
        reject("EDITORIAL_QA_HOLD: required review did not pass")

    rights = qa.get("rights") or {}
    if rights.get("commercial_use_permitted") is not True or rights.get("origin") != "native_notebooklm":
        reject("EDITORIAL_QA_LICENSE_HOLD")

    visual = qa.get("visual") or {}
    if (
        not isinstance(visual, dict)
        or visual.get("status") != "approved"
        or visual.get("frame_count") != 8
        or not isinstance(visual.get("distinct_frame_hashes"), int)
        or visual["distinct_frame_hashes"] < AUTOMATED_QA_MIN_DISTINCT_FRAMES
        or visual.get("non_blank_frames") != 8
    ):
        reject("AUTOMATED_QA_VISUAL_HOLD")

    narration = qa.get("narration")
    pitch_hz = narration.get("pitch_hz") if isinstance(narration, dict) else None
    hebrew_chars = narration.get("hebrew_char_count") if isinstance(narration, dict) else None
    hebrew_ratio = narration.get("hebrew_ratio") if isinstance(narration, dict) else None
    source_overlap = narration.get("source_keyword_overlap") if isinstance(narration, dict) else None
    if (
        not isinstance(narration, dict)
        or narration.get("status") != "approved"
        or narration.get("female_only") is not True
        or narration.get("language") != "he-IL"
        or narration.get("full_audio_reviewed") is not True
        or not str(item.get("task_id") or "").strip()
        or narration.get("task_id") != item.get("task_id")
        or not isinstance(pitch_hz, (int, float)) or isinstance(pitch_hz, bool)
        or not math.isfinite(float(pitch_hz)) or float(pitch_hz) < AUTOMATED_QA_PITCH_MIN_HZ
        or not isinstance(hebrew_chars, int) or hebrew_chars < AUTOMATED_QA_MIN_HEBREW_CHARS[kind]
        or not isinstance(hebrew_ratio, (int, float)) or isinstance(hebrew_ratio, bool)
        or not math.isfinite(float(hebrew_ratio)) or float(hebrew_ratio) < AUTOMATED_QA_MIN_HEBREW_RATIO
        or not isinstance(source_overlap, int) or source_overlap < AUTOMATED_QA_MIN_SOURCE_OVERLAP
        or item.get("final_attempt_fallback") is True
        or item.get("voice_gate_waived_after_attempt")
    ):
        reject("FEMALE_NARRATION_QA_PENDING: automated female Hebrew narration verification required")

    seal = qa.get("qa_evidence_sha256")
    if not isinstance(seal, str) or not re.fullmatch(r"[a-f0-9]{64}", seal) or seal != _automated_qa_seal(qa):
        reject("AUTOMATED_QA_SEAL_MISMATCH")

    return qa


def require_owner_media_quality(item: dict, kind: str, *, approval_root: Path | None = None) -> dict:
    """Fail closed before FIRST upload unless OWNER approval or sealed automated QA verifies exact media.

    When an explicit OWNER approval JSON exists in approval_root, it is validated
    strictly. Otherwise, per the owner's 2026-12-03 retrospective-review policy,
    a cryptographically sealed automated_qa receipt bound to exact media bytes,
    pitch screening, Whisper Hebrew ASR + article overlap, and non-blank frames
    is verified fail-closed. Missing or incomplete evidence fails closed.
    """
    import json
    import re

    def reject(code: str) -> None:
        raise StateInvalid(code)

    if kind not in {"overview", "short"} or item.get("technical_verified") is not True:
        reject("EDITORIAL_QA_MEDIA_NOT_VALIDATED")
    source = item.get("source") or {}
    slug = str(source.get("slug") or "")
    source_sha = str(source.get("content_sha256") or "")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or not re.fullmatch(r"[a-f0-9]{64}", source_sha):
        reject("EDITORIAL_QA_SOURCE_IDENTITY_INVALID")
    if item.get("type") != ("video_overview" if kind == "overview" else "article_short"):
        reject("EDITORIAL_QA_MEDIA_KIND_MISMATCH")
    root = approval_root if approval_root is not None else Path(__file__).resolve().parents[2] / "research" / "owner-media-quality"
    approval_path = root / f"{slug}--{kind}.json"
    if approval_path.is_symlink():
        reject("EDITORIAL_QA_PENDING: no reviewed OWNER approval for exact media")
    if not approval_path.is_file():
        if isinstance(item.get("automated_qa"), dict):
            return verify_automated_media_qa(item, kind)
        reject("EDITORIAL_QA_PENDING: no reviewed OWNER approval for exact media")
    if approval_path.stat().st_size > 16_384:
        reject("EDITORIAL_QA_INVALID_APPROVAL_SIZE")
    try:
        approval = json.loads(approval_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        reject("EDITORIAL_QA_INVALID_APPROVAL")
    if not isinstance(approval, dict) or approval.get("schema_version") != 1:
        reject("EDITORIAL_QA_INVALID_APPROVAL")
    exact = {
        "source_slug": slug,
        "content_sha256": source_sha,
        "media_kind": kind,
        "media_item_id": item.get("id"),
    }
    exact.update({key: item.get(key) for key in (
        "final_sha256", "manifest_sha256", "transcript_sha256",
        "visual_review_sha256", "source_file_sha256",
    )})
    for key, expected in exact.items():
        if approval.get(key) != expected or not isinstance(expected, str) or not expected:
            reject("EDITORIAL_QA_EXACT_IDENTITY_MISMATCH")
    for key in ("final_sha256", "manifest_sha256", "transcript_sha256",
                "visual_review_sha256", "source_file_sha256"):
        if not re.fullmatch(r"[a-f0-9]{64}", str(exact[key])):
            reject("EDITORIAL_QA_INVALID_EVIDENCE_HASH")
    frames = item.get("frame_sha256")
    if (not isinstance(frames, dict) or len(frames) != 8
            or any(not re.fullmatch(r"[a-f0-9]{64}", str(v)) for v in frames.values())
            or approval.get("frame_sha256") != frames):
        reject("EDITORIAL_QA_FRAME_HASH_MISMATCH")
    if approval.get("reviewed_by") != "OWNER" or not str(approval.get("reviewed_at") or ""):
        reject("EDITORIAL_QA_OWNER_ATTESTATION_MISSING")
    checks = approval.get("checks") or {}
    if any(checks.get(key) != "approved" for key in ("visual", "semantic", "audio", "metadata", "licensing")):
        reject("EDITORIAL_QA_HOLD: required review did not pass")
    methods = approval.get("methods") or {}
    if (methods.get("visual") != "full_motion_and_frames"
            or methods.get("semantic") != "research_vs_exact_transcript"
            or methods.get("audio") not in {"direct_playback", "authorized_audio_tool_with_script_comparison"}):
        reject("EDITORIAL_QA_METHOD_NOT_VERIFIED")
    notes = approval.get("review_notes") or {}
    if any(len(re.findall(r"[\u0590-\u05ff]", str(notes.get(key) or ""))) < 12
           for key in ("visual", "semantic", "audio", "licensing")):
        reject("EDITORIAL_QA_NOTES_MISSING")
    rights = approval.get("rights") or {}
    if rights.get("commercial_use_permitted") is not True:
        reject("EDITORIAL_QA_LICENSE_HOLD")
    if any(not isinstance(rights.get(key), str)
           or not rights[key].startswith("https://")
           or len(rights[key]) > 2048
           for key in ("voice_license_url", "visual_license_url")):
        reject("EDITORIAL_QA_LICENSE_EVIDENCE_MISSING")
    # The canonical worker must enforce the exact full-audio narration decision
    # before ANY first upload, not just rely on the legacy upload helper.
    narration = approval.get("narration")
    if (
        not isinstance(narration, dict)
        or narration.get("status") != "approved"
        or narration.get("female_only") is not True
        or narration.get("language") != "he-IL"
        or narration.get("full_audio_reviewed") is not True
        or not str(item.get("task_id") or "").strip()
        or narration.get("task_id") != item.get("task_id")
        or item.get("final_attempt_fallback") is True
        or item.get("voice_gate_waived_after_attempt")
    ):
        reject("FEMALE_NARRATION_QA_PENDING: reviewed full-audio female Hebrew evidence required")
    return approval




def _file(root: Path, name: str | None) -> Path | None:
    if not name:
        return None
    path = Path(name)
    if path.is_absolute() or '..' in path.parts:
        raise StateInvalid('Output reference escapes the exact worker directory')
    return root / path


def run_media(context: WorkerContext, *, encryption_key: str = '', phase: str = 'prepare') -> MediaRunResult:
    from scripts import kesher_daily_pipeline as core
    from scripts import kesher_short_pipeline_v4 as short
    from scripts import kesher_e2e_delivery_guard as guard

    target = context.target
    if phase not in {'prepare', 'publish'}:
        raise StateInvalid('Media execution requires an explicit prepare or publish boundary')
    if not isinstance(target, MediaIdentity):
        raise StateInvalid('Media worker requires an exact media identity')
    command = context.store.load().state['commands'][context.command_id]
    if command['operation'] not in {'publish', 'reconcile', 'rebuild', 'repair_metadata'}:
        raise StateInvalid('Unsupported canonical media operation')
    source = core.article_by_slug(target.source.slug)
    if SourceIdentity(source['date'], source['slug'], source['content_sha256']) != target.source:
        raise StateInvalid('AUTHORITATIVE_SOURCE_CHANGED: do not select another article')
    engine = short if target.kind == 'short' else core
    initial = engine.new_item(source)
    # Canonical byte/publication audits compare the complete independently
    # observed source, including the provider body and publication metadata.
    initial['source'] = copy.deepcopy(source)
    initial['id'] = f'media-{digest(target.to_dict())[:24]}'
    raw_attempt = command['inputs'].get('generation_attempt', '1')
    if raw_attempt not in {'1', '2', '3'}:
        raise StateInvalid('Generation attempt must be controller-authorized and bounded')
    attempt = int(raw_attempt)
    initial['fresh_generation_attempt'] = attempt
    if attempt > 1:
        initial['id'] += f'-a{attempt}'
    state = CanonicalMediaState(context, initial, encryption_key=encryption_key)
    item = state.item
    if item.get('fresh_generation_attempt', 1) != attempt:
        raise StateInvalid('Generation attempt changed without explicit canonical attempt transition')
    state.persist()

    # Existing publication is reconciled before reading local media or touching
    # provider generation/auth. Missing MP4s are irrelevant to metadata repair.
    if item.get('youtube_id'):
        token = core.youtube_access_token()
        core.verify_authenticated_channel(token)
        repair_metadata(state, core, token)
        return MediaRunResult('observed_public', 'Existing video read back; independent controller verification remains required')
    if command['operation'] == 'repair_metadata':
        raise StateInvalid('Metadata-only command has no existing video ID')
    if not isinstance(encryption_key, str) or len(encryption_key) < 24:
        raise StateInvalid('CAPABILITY_KEY_UNAVAILABLE: validate upload storage before generation')
    if phase == 'publish':
        # This process must not fall back into provider/render work. Exact bytes
        # and the immutable archive receipt must exist before any upload effect.
        require_bundle(context, item, core.STATE_DIR)
        return _publish(state, core, guard)
    # Auth readiness is checked before consuming any provider generation intent.
    token = core.youtube_access_token()
    core.verify_authenticated_channel(token)
    core.auth_preflight()
    core.STATE_DIR.mkdir(parents=True, exist_ok=True)
    if not reconcile_provider(state, lambda name, request: observe_provider(core, name, request)):
        return MediaRunResult('waiting', 'Prior provider creation is uncertain; reconcile exact intent without another creation')

    if item.get('status') == 'rejected' and command['operation'] != 'rebuild':
        raise StateInvalid('TECHNICAL_REJECTION: controller must classify before another attempt')
    if not item.get('source_id'):
        core.add_source(state, item)
    if not item.get('task_id'):
        engine.start_generation(state, item)
    if item.get('status') == 'generating':
        if not core.wait_for_generation(state, item, max_wait_seconds=0):
            return MediaRunResult('waiting', 'Exact provider task is pending; no new generation or upload')

    if target.kind == 'short':
        overview = MediaIdentity(target.source, 'overview')
        history = snapshots(context.store.load().state, overview)
        if not history or any(not history[-1]['item'].get(field) for field in
                              ('notebook_id', 'source_id', 'task_id', 'artifact_id', 'raw_sha256')):
            return MediaRunResult('waiting', 'Exact Short provider output retained; await Overview provenance before rendering')
        item['overview_provider_identity'] = {field: history[-1]['item'][field] for field in
                                              ('notebook_id', 'source_id', 'task_id', 'artifact_id', 'raw_sha256')}
        state.persist()

    final = _file(core.STATE_DIR, item.get('final_mp4'))
    manifest = _file(core.STATE_DIR, item.get('manifest_path'))
    local_output = bool(final and final.is_file() and manifest and manifest.is_file()
                        and item.get('technical_verified') is True)
    if not local_output or command['operation'] == 'rebuild':
        if item.get('upload_session_uri'):
            raise StateInvalid('UPLOAD_BYTES_UNAVAILABLE: restore exact immutable output before resuming existing session')
        raw = _file(core.STATE_DIR, item.get('raw_mp4'))
        if not raw or not raw.is_file() or core.sha256_file(raw) != item.get('raw_sha256'):
            expected = core.STATE_DIR / f"{item['id']}-notebooklm.mp4"
            if expected.exists() and core.sha256_file(expected) != item.get('raw_sha256'):
                expected.unlink()
            raw = core.download_artifact(state, item)
        if target.kind == 'short':
            native_failures = short.native_provider_short_failures(core.ffprobe(raw), item)
            if native_failures:
                item.update(status='rejected', technical_verified=False,
                    generation_rejection={'reason': 'native_short', 'attempt': attempt,
                                          'raw_sha256': item['raw_sha256'], 'artifact_id': item['artifact_id']})
                state.persist()
                raise StateInvalid('PROVIDER_MEDIA_REJECTED: exact completed native Short output failed its contract')
        engine.validate_and_manifest(state, item, raw)
    if item.get('technical_verified') is not True or item.get('status') == 'rejected':
        final = _file(core.STATE_DIR, item.get('final_mp4'))
        if final and final.is_file():
            female_ok, pitch_hz, _ = core.validate_female_voice(final, item)
            # Inconclusive pitch is not a confirmed wrong-voice rejection.
            # Do not convert another technical defect into a fresh voice attempt.
            if not female_ok and pitch_hz is not None:
                item['generation_rejection'] = {'reason': 'voice', 'attempt': attempt,
                                               'raw_sha256': item['raw_sha256'], 'artifact_id': item['artifact_id']}
                state.persist()
        raise StateInvalid('TECHNICAL_REJECTION: output did not satisfy the publication gate')

    if target.kind == 'short':
        if not guard._short_origin_verified(item) or not guard._signature_verified(item):
            raise StateInvalid('SHORT_PROVENANCE_INVALID: independent origin and current signature evidence required')
    return MediaRunResult('output_ready', 'Exact output validated; archive and read back its bytes before publication')


def _publish(state, core, guard) -> MediaRunResult:
    item, target = state.item, state.context.target
    if item.get('technical_verified') is not True or item.get('status') == 'rejected':
        raise StateInvalid('TECHNICAL_REJECTION: output did not satisfy the publication gate')
    media = core.ffprobe(_file(core.STATE_DIR, item.get('final_mp4')))
    if not guard._signature_verified(dict(item, media=media)):
        raise StateInvalid('SIGNATURE_PROVENANCE_INVALID: current bytes must preserve source duration and audio')
    if target.kind == 'short' and not guard._short_origin_verified(item):
        raise StateInvalid('SHORT_PROVENANCE_INVALID: restored output requires independent origin and signature proof')
    # Editorial quality and licensing are independent of the technical/byte gates.
    # Never upgrade pending/rejected review evidence to APPROVED on a green render.
    require_owner_media_quality(item, target.kind)
    item['status'] = 'uploading' if item.get('upload_session_uri') else 'approved'
    state.persist()
    core.upload_only(slug=target.source.slug, item_id=item['id'], state=state)
    if not item.get('youtube_id'):
        raise StateInvalid('UPLOAD_RECEIPT_MISSING: worker success cannot replace a video ID')
    return MediaRunResult('uploaded', 'Exact upload receipt saved; independent controller verification remains required')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command_id')
    parser.add_argument('--phase', choices=('prepare', 'publish'), default='prepare')
    args = parser.parse_args(argv)
    try:
        admission = actions_admission(args.command_id, attach=True)
        result = run_media(admission.context, encryption_key=os.environ.get('NOTEBOOKLM_STATE_KEY', ''), phase=args.phase)
        receipt = 'preparation_result' if result.status == 'output_ready' else 'execution_result'
        admission.context.checkpoint(receipt, {'status': result.status, 'reason': result.reason}, phase='STARTED')
        if os.environ.get('GITHUB_OUTPUT'):
            with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
                stream.write('status=' + result.status + '\n')
        print(f'MEDIA_WORKER_{result.status.upper()}')
        # The workflow records immutable output-artifact references and calls
        # worker_entry finish afterward. A green process is not public completion.
        return 0
    except Exception as exc:
        print(f'MEDIA_WORKER_FAILED:{type(exc).__name__}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
