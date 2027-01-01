#!/usr/bin/env python3
"""Read-only stock report; never dispatch, upload, merge or grant authority."""
import argparse
import datetime as dt
import json
import re
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
REPO = "yanivsa/kesher-website"
ISRAEL_TZ = ZoneInfo("Asia/Jerusalem")
BLOCKS = re.compile(r"(?m)^"+chr(96)*3+r"json[ \t]*\n([\s\S]*?)\n^"+chr(96)*3+r"[ \t]*$")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+){2,6}")
DEFAULT_EDITORIAL_INVENTORY = ROOT / "docs/kesher-editorial-review-inventory-2026-12-30.json"
EDITORIAL_SCHEMA = "kesher-editorial-review-inventory-v1"
PUBLISHED_STATES = {"published_verified_triad"}
HOLD_STATES = {"professional_review_hold"}
APPROVED_READY_STATES = {"approved_ready"}


def israel_today_iso(now=None):
    current = now if now is not None else dt.datetime.now(dt.timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=dt.timezone.utc)
    return current.astimezone(ISRAEL_TZ).date().isoformat()


def _parse_iso_date(value, label):
    if not isinstance(value, str) or dt.date.fromisoformat(value).isoformat() != value:
        raise ValueError(f"invalid {label}: {value!r}")
    return dt.date.fromisoformat(value)


def issue_snapshot(number):
    result = subprocess.run(
        ["gh", "api", f"repos/{REPO}/issues/{number}"],
        capture_output=True, check=True, text=True, timeout=30)
    data = json.loads(result.stdout)
    if data.get("number") != number or "pull_request" in data:
        raise ValueError("unexpected issue identity")
    return data


def articles(body):
    found = {}
    for raw in BLOCKS.findall(body):
        row = json.loads(raw)
        if isinstance(row, dict) and row.get("slug"):
            slug = row["slug"]
            if slug in found:
                raise ValueError("ambiguous duplicate article: " + slug)
            found[slug] = row
    return found


def inspect_text(post):
    body = str(post.get("content") or "")
    visible = re.sub(r"<[^>]+>", " ", body)
    count = len(visible.split())
    links = set(re.findall(r'href=["\'](/blog/[^"\']+)["\']', body))
    kw = str(post.get("primaryKeyword") or "")
    first = re.search(r"<p(?:\s[^>]*)?>(.*?)</p>", body, re.S)
    flags = []
    if not 1000 <= count <= 1100:
        flags.append("editorial_word_target")
    if not kw or not all(str(post.get(k) or "").startswith(kw)
                         for k in ("title", "excerpt", "directAnswer")):
        flags.append("keyword_metadata")
    if not kw or not first or not re.sub(r"<[^>]+>", "", first[1]).startswith(kw):
        flags.append("keyword_opening")
    if len(re.findall(r"<h3(?:\s|>)", body)) < 5:
        flags.append("sections")
    if len(links) < 3:
        flags.append("internal_links")
    service = post.get("serviceUrl")
    if not service or not re.search(r'href=["\']'+re.escape(service)+r'["\']', body):
        flags.append("service_link")
    evidence = post.get("evidence")
    if not isinstance(evidence, list) or len(evidence) < 2 or not any(
        isinstance(e, dict) and str(e.get("url", "")).startswith("https://pubmed.ncbi.nlm.nih.gov/")
        for e in evidence
    ):
        flags.append("evidence")
    if re.search("[A-Za-z]", visible):
        flags.append("latin_visible_body")
    if len(str(post.get("imageAlt") or "")) < 20:
        flags.append("image_alt")
    return count, flags


def report(index, read_issue):
    if index.get("version") != 1:
        raise ValueError("unsupported inventory version")
    rows = []
    seen_slugs, seen_ids, seen_dates, snapshots = set(), set(), set(), {}
    for item in index["entries"]:
        slot = item["slot"]
        if dt.date.fromisoformat(slot).isoformat() != slot:
            raise ValueError("invalid slot")
        slug, bid = item["slug"], item["backlog_id"]
        if bid in seen_ids or slot in seen_dates or (slug and slug in seen_slugs):
            raise ValueError("duplicate backlog ID, planned slot or slug")
        seen_ids.add(bid)
        seen_dates.add(slot)
        if slug:
            if not SLUG.fullmatch(slug):
                raise ValueError("invalid slug")
            seen_slugs.add(slug)
        row = {**item, "text": "brief_only", "hero": "not_verified",
               "overview": "not_verified", "short": "not_verified",
               "release_authorized": False}
        if slug:
            try:
                number = item["issue"]
                if number not in snapshots:
                    snapshots[number] = read_issue(number)
                snapshot = snapshots[number]
                post = articles(snapshot["body"]).get(slug)
                if not post:
                    row["text"] = "missing_source"
                else:
                    count, flags = inspect_text(post)
                    if snapshot.get("state") != "open":
                        flags.append("issue_not_open")
                    row.update(text="needs_editorial_review" if flags else "text_precheck_pass",
                               words=count, flags=flags, issue_updated_at=snapshot.get("updated_at"))
            except (ValueError, KeyError, TypeError, subprocess.SubprocessError, OSError) as exc:
                row.update(text="source_unverified", error=type(exc).__name__)
        rows.append(row)
    return {"mode": "read_only_no_publication_authority", "targets": index["targets"],
            "registered": len(rows),
            "text_precheck_pass": sum(r["text"] == "text_precheck_pass" for r in rows),
            "text_needs_review": sum(r["text"] == "needs_editorial_review" for r in rows),
            "brief_only": sum(r["text"] == "brief_only" for r in rows),
            "verified_ready_triads": None,
            "media_inventory_status": "not verified by this report; use canonical receipts and protected media authority",
            "entries": rows}


def _row_preflight_flags(row):
    preflight = row.get("revised_structural_preflight") or row.get("structural_preflight") or {}
    flags = preflight.get("flags")
    return list(flags) if isinstance(flags, list) else []


def editorial_readiness_report(
    inventory,
    *,
    as_of=None,
    target_daily_slots=14,
    target_reserve_candidates=7,
    low_water_slots=7,
    low_water_reserves=3,
):
    """Read-only 14-day schedule readiness, reserve pool, and low-water alert report (#1756)."""
    if not isinstance(inventory, dict) or inventory.get("schema") != EDITORIAL_SCHEMA:
        raise ValueError("unsupported editorial review inventory schema")
    raw_rows = inventory.get("rows")
    if not isinstance(raw_rows, list):
        raise ValueError("editorial review inventory missing rows list")
    if target_daily_slots < 1 or target_reserve_candidates < 0:
        raise ValueError("invalid target thresholds")
    if low_water_slots < 0 or low_water_reserves < 0:
        raise ValueError("invalid low-water thresholds")

    as_of_date = _parse_iso_date(as_of, "as_of") if as_of is not None else _parse_iso_date(israel_today_iso(), "as_of")
    window_dates = [(as_of_date + dt.timedelta(days=offset)).isoformat() for offset in range(1, target_daily_slots + 1)]
    window_set = set(window_dates)

    seen_slugs = set()
    seen_pilot_dates = set()
    counts = {
        "total_rows": len(raw_rows),
        "published_verified_triad": 0,
        "professional_review_hold": 0,
        "review_required": 0,
        "approved_ready": 0,
        "other_states": 0,
    }
    window_by_date = {}
    reserve_pool = []
    validated_reserve_pool = []
    flagged_candidates = []

    for row in raw_rows:
        if not isinstance(row, dict):
            raise ValueError("invalid inventory row")
        slug = row.get("slug")
        if not isinstance(slug, str) or not SLUG.fullmatch(slug):
            raise ValueError(f"invalid slug: {slug!r}")
        if slug in seen_slugs:
            raise ValueError(f"duplicate slug: {slug}")
        seen_slugs.add(slug)

        state = str(row.get("state") or "")
        if state in PUBLISHED_STATES:
            counts["published_verified_triad"] += 1
            continue
        if state in HOLD_STATES:
            counts["professional_review_hold"] += 1
            continue
        if state == "review_required":
            counts["review_required"] += 1
        elif state in APPROVED_READY_STATES:
            counts["approved_ready"] += 1
        else:
            counts["other_states"] += 1

        pilot_date = row.get("proposed_pilot_date")
        if pilot_date is not None:
            _parse_iso_date(pilot_date, "proposed_pilot_date")
            if pilot_date in seen_pilot_dates:
                raise ValueError(f"duplicate proposed_pilot_date: {pilot_date}")
            seen_pilot_dates.add(pilot_date)

        flags = _row_preflight_flags(row)
        missing_links = row.get("missing_from_main_sitemap") or []
        blockers = row.get("blockers") or []
        structurally_clean = len(flags) == 0 and len(missing_links) == 0
        validated_ready = (state in APPROVED_READY_STATES) and len(blockers) == 0 and structurally_clean

        summary = {
            "slug": slug,
            "state": state,
            "proposed_pilot_date": pilot_date,
            "original_target": row.get("original_target"),
            "structurally_clean": structurally_clean,
            "validated_ready": validated_ready,
            "preflight_flags": flags,
            "blocker_count": len(blockers),
            "release_authorized": False,
        }

        if not structurally_clean:
            flagged_candidates.append(summary)

        if pilot_date in window_set:
            window_by_date[pilot_date] = summary
        elif structurally_clean:
            reserve_pool.append(summary)
            if validated_ready:
                validated_reserve_pool.append(summary)

    window_slots = []
    missing_dates = []
    for day in window_dates:
        slot_row = window_by_date.get(day)
        if slot_row is None:
            missing_dates.append(day)
        window_slots.append({
            "date": day,
            "assigned": slot_row is not None,
            "slug": slot_row["slug"] if slot_row else None,
            "state": slot_row["state"] if slot_row else None,
            "structurally_clean": slot_row["structurally_clean"] if slot_row else False,
            "validated_ready": slot_row["validated_ready"] if slot_row else False,
            "release_authorized": False,
        })

    consecutive_planned_days = 0
    for slot in window_slots:
        if slot["assigned"] and slot["structurally_clean"]:
            consecutive_planned_days += 1
        else:
            break

    consecutive_validated_days = 0
    for slot in window_slots:
        if slot["validated_ready"]:
            consecutive_validated_days += 1
        else:
            break

    alert_reasons = []
    if consecutive_validated_days < low_water_slots:
        alert_reasons.append("validated_consecutive_slots_below_low_water")
    if len(validated_reserve_pool) < low_water_reserves:
        alert_reasons.append("validated_reserves_below_low_water")
    if missing_dates:
        alert_reasons.append("planned_window_gaps")

    planned_low_water_alert = (
        consecutive_planned_days < low_water_slots
        or len(reserve_pool) < low_water_reserves
    )
    low_water_alert = (
        consecutive_validated_days < low_water_slots
        or len(validated_reserve_pool) < low_water_reserves
    )

    return {
        "mode": "read_only_no_publication_authority",
        "schema": "kesher-editorial-readiness-report-v1",
        "timezone": "Asia/Jerusalem",
        "as_of": as_of_date.isoformat(),
        "window_start": window_dates[0],
        "window_end": window_dates[-1],
        "targets": {
            "daily_slots": target_daily_slots,
            "reserve_candidates": target_reserve_candidates,
            "low_water_slots": low_water_slots,
            "low_water_reserves": low_water_reserves,
        },
        "counts": counts,
        "readiness": {
            "consecutive_planned_days": consecutive_planned_days,
            "consecutive_validated_days": consecutive_validated_days,
            "planned_slots_in_window": len(window_by_date),
            "missing_window_dates": missing_dates,
            "reserve_candidates_pool": len(reserve_pool),
            "validated_reserve_candidates": len(validated_reserve_pool),
            "flagged_non_hold_candidates": len(flagged_candidates),
            "planned_low_water_alert": planned_low_water_alert,
            "low_water_alert": low_water_alert,
            "alert_reasons": alert_reasons,
        },
        "window_slots": window_slots,
        "reserve_slugs": [item["slug"] for item in reserve_pool],
        "validated_reserve_slugs": [item["slug"] for item in validated_reserve_pool],
    }


def self_test():
    index = {"version": 1, "targets": {}, "entries": [
        {"issue": 1, "backlog_id": "KB-1", "slot": "2027-01-01", "slug": "test-article-one"},
        {"issue": 1, "backlog_id": "KB-2", "slot": "2027-01-02", "slug": None}]}
    fence = chr(96)*3
    post = {"slug": "test-article-one", "content": "<p>מילה</p>",
            "primaryKeyword": "מילה", "title": "מילה"}
    snapshot = {"body": fence+"json\n"+json.dumps(post)+"\n"+fence+"\n", "state": "open"}
    result = report(index, lambda _: snapshot)
    assert result["text_needs_review"] == 1 and result["brief_only"] == 1
    assert result["verified_ready_triads"] is None
    assert not any(x["release_authorized"] for x in result["entries"])
    snapshot["body"] *= 2
    assert report(index, lambda _: snapshot)["entries"][0]["text"] == "source_unverified"
    index["entries"][1]["slot"] = index["entries"][0]["slot"]
    try:
        report(index, lambda _: snapshot)
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate slot accepted")

    # Editorial readiness self-test (#1756)
    sample_inv = {
        "schema": EDITORIAL_SCHEMA,
        "rows": [
            {"slug": "already-live-post", "state": "published_verified_triad", "proposed_pilot_date": "2027-01-01", "blockers": [], "structural_preflight": {"flags": []}, "missing_from_main_sitemap": []},
            {"slug": "slot-day-one-ready", "state": "approved_ready", "proposed_pilot_date": "2027-01-02", "blockers": [], "structural_preflight": {"flags": []}, "missing_from_main_sitemap": []},
            {"slug": "slot-day-two-review", "state": "review_required", "proposed_pilot_date": "2027-01-03", "blockers": ["canonical_editorial_review"], "structural_preflight": {"flags": []}, "missing_from_main_sitemap": []},
            {"slug": "held-clinical-topic", "state": "professional_review_hold", "proposed_pilot_date": "2027-01-04", "blockers": ["clinical_hold"], "structural_preflight": {"flags": []}, "missing_from_main_sitemap": []},
            {"slug": "reserve-clean-one", "state": "approved_ready", "proposed_pilot_date": None, "blockers": [], "structural_preflight": {"flags": []}, "missing_from_main_sitemap": []},
        ],
    }
    readiness = editorial_readiness_report(
        sample_inv,
        as_of="2027-01-01",
        target_daily_slots=3,
        target_reserve_candidates=2,
        low_water_slots=2,
        low_water_reserves=1,
    )
    assert readiness["readiness"]["consecutive_planned_days"] == 2
    assert readiness["readiness"]["consecutive_validated_days"] == 1
    assert readiness["readiness"]["missing_window_dates"] == ["2027-01-04"]
    assert readiness["readiness"]["reserve_candidates_pool"] == 1
    assert readiness["readiness"]["validated_reserve_candidates"] == 1
    assert readiness["readiness"]["low_water_alert"] is True
    assert readiness["readiness"]["planned_low_water_alert"] is False
    assert all(not slot["release_authorized"] for slot in readiness["window_slots"])
    print("inventory self-test passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--editorial-readiness", action="store_true")
    parser.add_argument("--index", type=Path, default=ROOT/"docs/kesher-rolling-inventory.json")
    parser.add_argument("--inventory", type=Path, default=DEFAULT_EDITORIAL_INVENTORY)
    parser.add_argument("--as-of", type=str, default=None)
    parser.add_argument("--target-slots", type=int, default=14)
    parser.add_argument("--target-reserves", type=int, default=7)
    parser.add_argument("--low-water-slots", type=int, default=7)
    parser.add_argument("--low-water-reserves", type=int, default=3)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.editorial_readiness:
        inv = json.loads(args.inventory.read_text(encoding="utf-8"))
        print(json.dumps(
            editorial_readiness_report(
                inv,
                as_of=args.as_of,
                target_daily_slots=args.target_slots,
                target_reserve_candidates=args.target_reserves,
                low_water_slots=args.low_water_slots,
                low_water_reserves=args.low_water_reserves,
            ),
            ensure_ascii=False,
            indent=2,
        ))
    else:
        print(json.dumps(report(json.loads(args.index.read_text(encoding="utf-8")), issue_snapshot),
                         ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
