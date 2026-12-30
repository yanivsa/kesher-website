#!/usr/bin/env python3
"""Read-only stock report; never dispatch, upload, merge or grant authority."""
import argparse
import datetime as dt
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "yanivsa/kesher-website"
BLOCKS = re.compile(r"(?m)^"+chr(96)*3+r"json[ \t]*\n([\s\S]*?)\n^"+chr(96)*3+r"[ \t]*$")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+){2,6}")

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
    print("inventory self-test passed")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--index", type=Path, default=ROOT/"docs/kesher-rolling-inventory.json")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        print(json.dumps(report(json.loads(args.index.read_text(encoding="utf-8")), issue_snapshot),
                         ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
