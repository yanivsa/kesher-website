#!/usr/bin/env python3
"""Validate and upsert measured Kesher content-performance observations.

This module deliberately does not fetch analytics data. It only persists observations
that were already measured by an authenticated external collector, so missing metrics
remain missing rather than being inferred or invented.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import math
import os
import tempfile
import stat
import fcntl
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
ALLOWED_WINDOWS = {"24h", "7d"}
ALLOWED_TYPES = {"article", "video", "short"}
ALLOWED_DECISIONS = {
    "continue_topic",
    "change_headline",
    "change_time",
    "stop_type",
    "double_down",
    "iterate",
    "retire",
    "observe",
}
METRIC_FIELDS = {
    "users",
    "sessions",
    "pageviews",
    "engagement_seconds",
    "shares",
    "lead_clicks",
    "search_clicks",
    "search_impressions",
    "search_ctr",
    "search_position",
}


def private_path(path: Path) -> Path:
    """CLI storage must be explicitly outside Git, in an owner-only directory."""
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or path.name.endswith(".lock"):
        raise ValueError("Explicit absolute, non-symlink private path required")
    resolved = path.resolve()
    for candidate in (path, resolved):
        for parent in candidate.parents:
            if parent.name == ".git" or (parent / ".git").exists() or (parent / ".git").is_symlink() or ((parent / "HEAD").is_file() and (parent / "objects").is_dir() and (parent / "refs").is_dir()):
                raise ValueError("Analytics storage must be outside Git repositories")
    if resolved.name.endswith(".lock"):
        raise ValueError("Reserved lock filename")
    for ancestor in resolved.parents:
        info = ancestor.stat()
        if info.st_uid not in (0, os.getuid()) or (info.st_mode & 0o022 and not info.st_mode & stat.S_ISVTX):
            raise ValueError("Untrusted writable analytics ancestor")
    parent = resolved.parent.stat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise ValueError("Use an existing owner-only private directory (0700)")
    if resolved.exists():
        info = resolved.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1:
            raise ValueError("Existing analytics file must be private and singly linked")
    return resolved


def atomic_private_write(path: Path, payload: str) -> None:
    path = private_path(path)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def stamp(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return result


def canonical_content_id(content_type: str, slug_or_id: str) -> str:
    clean = slug_or_id.strip()
    if clean.startswith(f"{content_type}:"):
        return clean
    return f"{content_type}:{clean}"


def observation_key(record: dict[str, Any]) -> tuple[str, str, str]:
    return (record["content_id"], record["window"], record["source"])


def validate_record(record: dict[str, Any]) -> dict[str, Any]:
    if record.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {SCHEMA_VERSION}")

    content_type = record.get("content_type") or record.get("type")
    if not content_type or content_type not in ALLOWED_TYPES:
        raise ValueError(f"content_type/type must be one of {sorted(ALLOWED_TYPES)}")

    for field in (
        "content_id",
        "slug",
        "publish_date",
        "topic",
        "public_url",
        "window",
        "source",
        "observed_at",
        "metrics",
    ):
        if field not in record or record[field] is None:
            raise ValueError(f"missing required field: {field}")

    if not isinstance(record["content_id"], str) or not record["content_id"].strip():
        raise ValueError("content_id must be a non-empty string")
    if not isinstance(record["slug"], str) or not record["slug"].strip():
        raise ValueError("slug must be a non-empty string")
    if not isinstance(record["publish_date"], str) or not record["publish_date"].strip():
        raise ValueError("publish_date must be a non-empty string")
    try:
        datetime.strptime(record["publish_date"], "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("publish_date must be a valid YYYY-MM-DD date string") from exc

    if not isinstance(record["topic"], str) or not record["topic"].strip():
        raise ValueError("topic must be a non-empty string")
    if not isinstance(record["public_url"], str) or not record["public_url"].startswith("https://"):
        raise ValueError("public_url must be a valid HTTPS URL")
    if record["window"] not in ALLOWED_WINDOWS:
        raise ValueError(f"window must be one of {sorted(ALLOWED_WINDOWS)}")
    if not isinstance(record["source"], str) or not record["source"].strip():
        raise ValueError("source must be a non-empty string")
    if not isinstance(record["observed_at"], str) or not record["observed_at"].strip():
        raise ValueError("observed_at must be a non-empty ISO-8601 string")
    try:
        observed_at = datetime.fromisoformat(record["observed_at"].replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("observed_at must be a valid ISO-8601 timestamp") from exc
    if observed_at.tzinfo is None:
        raise ValueError("observed_at must include a timezone offset")

    if "last_unavailable_at" in record:
        if not isinstance(record["last_unavailable_at"], str) or stamp(record["last_unavailable_at"]) < observed_at:
            raise ValueError("Invalid unavailability timestamp")

    metrics = record["metrics"]
    if not isinstance(metrics, dict) or not metrics:
        raise ValueError("metrics must be a non-empty object of measured values")
    unknown = sorted(set(metrics) - METRIC_FIELDS)
    if unknown:
        raise ValueError(f"unknown metric fields: {unknown}")

    for name, value in metrics.items():
        if value is None:
            continue
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise ValueError(f"metric {name} must be numeric or null")
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"metric {name} must be non-negative")
        if name == "search_ctr" and value > 1:
            raise ValueError("search_ctr must be expressed as a ratio from 0 to 1")

    decision = record.get("decision")
    if decision is not None and decision not in ALLOWED_DECISIONS:
        raise ValueError(f"decision must be one of {sorted(ALLOWED_DECISIONS)} or omitted")

    normalized = dict(record)
    normalized["content_type"] = content_type
    normalized["type"] = content_type
    normalized["metrics"] = {name: metrics[name] for name in sorted(metrics)}
    return normalized


def read_ledger(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(validate_record(json.loads(line)))
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(f"invalid ledger row {number}: {exc}") from exc
    return rows


def upsert(path: Path, record: dict[str, Any]) -> None:
    upsert_many(path, [record])


def upsert_many(path: Path, records: list[dict[str, Any]], *, unavailable_keys=(), checked_at=None) -> None:
    path = private_path(path)
    validated = [validate_record(record) for record in records]
    lock_path = path.with_name(path.name + '.lock')
    fd = os.open(lock_path, os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'a') as lock:
        info = os.fstat(lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise ValueError("Unsafe ledger lock")
        os.fchmod(lock.fileno(), 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX)
        rows = {observation_key(row): row for row in read_ledger(path)}
        for key in unavailable_keys:
            previous = rows.get(key)
            if previous is None:
                continue
            if checked_at is None:
                raise ValueError("Missing checked_at")
            last = previous.get("last_unavailable_at", previous["observed_at"])
            if stamp(checked_at) >= max(stamp(last), stamp(previous["observed_at"])):
                rows[key] = dict(previous, last_unavailable_at=checked_at)
        for row in validated:
            key = observation_key(row)
            previous = rows.get(key)
            if previous:
                incoming = stamp(row["observed_at"])
                observed = stamp(previous["observed_at"])
                unavailable = previous.get("last_unavailable_at")
                # An unavailable refresh wins a tie; only a strictly newer
                # measured observation can clear the marker.
                if incoming < observed or (unavailable and incoming <= stamp(unavailable)):
                    continue
                if incoming == observed:
                    if {k:v for k,v in previous.items() if k != "observed_at"} != {k:v for k,v in row.items() if k != "observed_at"}:
                        raise ValueError("Conflicting observations at equal timestamp")
                    continue
            rows[key] = row
        payload = "".join(json.dumps(rows[key], ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n" for key in sorted(rows))
        if path.exists() and path.read_text(encoding='utf-8') == payload:
            return
        atomic_private_write(path, payload)


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate/upsert a measured content-performance observation")
    parser.add_argument("record", type=Path, help="JSON file containing one measured observation")
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    record = json.loads(args.record.read_text(encoding="utf-8"))
    upsert(private_path(args.ledger), record)
    print(f"CONTENT_PERFORMANCE_LEDGER_UPDATED key={observation_key(record)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
