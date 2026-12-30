"""Data-only rehearsal of an in-place historical revision. Never publishes.

Only the historical posts.json catalog is supported by this first pilot.
No checkout writes, credentials, Git operations, queue, provider or deploy.
The existing protected owner must independently implement/admit a release.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
from pathlib import Path

from scripts.kesher_editorial_quality import load_catalog, identity
from scripts.kesher_editorial_revision_review import (
    exact_post, review_revision, source_identity, _unique_object, _invalid_constant,
)
from scripts.kesher_runtime.identity import digest, require_sha

ROOT = Path(__file__).resolve().parents[1]
CATALOG_MEDIA = ("youtubeVideoId", "youtubeShortId", "shortYoutubeId", "video")
BINDING_MEDIA = {"youtubeId", "youtubeShortId", "shortYoutubeId", "title"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique_ids(rows):
    require(isinstance(rows, list) and all(isinstance(p, dict) for p in rows),
            "REPLACEMENT_CATALOG_INVALID")
    ids = [p.get("id") for p in rows]
    require(all(isinstance(i, str) and i for i in ids)
            and len(set(ids)) == len(ids), "REPLACEMENT_DUPLICATE_ID")
    return ids


def rehearse(catalog, historical, bindings, predecessor, candidate, *,
             main_sha, expected_bindings_sha256, root=ROOT):
    """Return a proposed change and rollback proof without touching any input."""
    require_sha(main_sha, 40)
    require_sha(expected_bindings_sha256)
    require(isinstance(bindings, dict)
            and digest(bindings) == expected_bindings_sha256,
            "REPLACEMENT_STALE_MEDIA_INVENTORY")
    require(isinstance(predecessor, dict) and isinstance(candidate, dict),
            "REPLACEMENT_INPUT_INVALID")
    slug = identity(predecessor)
    ids = unique_ids(historical)
    effective_ids = unique_ids(catalog)
    old = exact_post(historical, slug)
    effective = exact_post(catalog, slug)
    require(digest(old) == digest(predecessor) == digest(effective),
            "REPLACEMENT_STALE_OR_SHADOWED_PREDECESSOR")
    review = review_revision(catalog, slug, candidate,
                             expected_post_sha256=digest(predecessor), root=root)
    require(review["source_changed"] and not review["new_editorial_flags"],
            "REPLACEMENT_REQUIRES_DISTINCT_EDITORIALLY_CLEAN_SOURCE")
    require(review["new_source"] == review["new_rendered_source"]
            and review["old_source"] == review["old_rendered_source"],
            "REPLACEMENT_BACKFILL_SOURCE_REQUIRES_REVIEW")
    # First pilot supports a fully known existing pair or no binding at all.
    # Unknown aliases, partial pairs or conflicting registry entries hold.
    long_id, short_id = old.get("youtubeVideoId"), old.get("youtubeShortId")
    require(not old.get("video") and (not old.get("shortYoutubeId")
            or old.get("shortYoutubeId") == short_id),
            "REPLACEMENT_UNRECOGNIZED_LEGACY_MEDIA")
    binding = bindings.get(slug)
    if long_id or short_id:
        require(isinstance(long_id, str) and len(long_id) == 11
                and isinstance(short_id, str) and len(short_id) == 11
                and long_id != short_id and isinstance(binding, dict)
                and set(binding) <= BINDING_MEDIA
                and binding.get("youtubeId") == long_id
                and (binding.get("youtubeShortId") or binding.get("shortYoutubeId")) == short_id
                and all(binding.get(k, short_id) == short_id
                        for k in ("youtubeShortId", "shortYoutubeId")),
                "REPLACEMENT_MEDIA_BINDING_MISMATCH")
    else:
        require(slug not in bindings, "REPLACEMENT_UNEXPECTED_MEDIA_BINDING")

    revised = copy.deepcopy(candidate)
    for field in CATALOG_MEDIA:
        revised.pop(field, None)
    new_rows = [copy.deepcopy(revised if p["id"] == slug else p)
                for p in historical]
    new_effective = [copy.deepcopy(revised if p["id"] == slug else p)
                     for p in catalog]
    new_bindings = copy.deepcopy(bindings)
    new_bindings.pop(slug, None)
    require(unique_ids(new_rows) == ids and unique_ids(new_effective) == effective_ids,
            "REPLACEMENT_IDENTITY_ORDER_CHANGED")
    require(source_identity(revised).to_dict() == review["new_source"],
            "REPLACEMENT_DETACH_CHANGED_SOURCE")
    require(all(a == b for a, b in zip(historical, new_rows)
                if a["id"] != slug), "REPLACEMENT_UNRELATED_ROW_CHANGED")
    require(all(a == b for a, b in zip(catalog, new_effective)
                if a["id"] != slug), "REPLACEMENT_UNRELATED_EFFECTIVE_ROW_CHANGED")
    require(all(new_bindings.get(k) == v for k, v in bindings.items() if k != slug),
            "REPLACEMENT_UNRELATED_MEDIA_CHANGED")

    # Rehearse exact rollback of the one row and its original media binding.
    restored = [copy.deepcopy(predecessor if p["id"] == slug else p)
                for p in new_rows]
    restored_bindings = copy.deepcopy(new_bindings)
    if slug in bindings:
        restored_bindings[slug] = copy.deepcopy(binding)
    require(digest(restored) == digest(historical)
            and digest(restored_bindings) == digest(bindings),
            "REPLACEMENT_ROLLBACK_MISMATCH")
    return {
        "schema": "kesher-editorial-replacement-rehearsal-v1",
        "status": "REPLACEMENT_REHEARSED_PROTECTED_HOLD",
        "main_sha": main_sha, "slug": slug,
        "canonical_url": review["canonical_url"],
        "old_source": review["old_source"], "new_source": review["new_source"],
        "old_post_sha256": digest(predecessor), "candidate_post_sha256": digest(candidate),
        "proposed_detached_post_sha256": digest(revised),
        "historical_before_sha256": digest(historical),
        "historical_after_sha256": digest(new_rows),
        "effective_before_sha256": digest(catalog),
        "effective_after_sha256": digest(new_effective),
        "bindings_before_sha256": digest(bindings),
        "bindings_after_sha256": digest(new_bindings),
        "historical_count": len(ids), "effective_count": len(effective_ids),
        "prior_catalog_media": {k: old[k] for k in CATALOG_MEDIA if k in old},
        "prior_media_binding": copy.deepcopy(binding),
        "replacement_media_review_targets": review["replacement_media_review_targets"],
        "rollback_verified_in_memory": True,
        "release_quality": release_quality_review(catalog, revised),
        "publication_authorized": False, "provider_mutations": False,
        "contract_complete": False,
    }


def release_quality_review(catalog, candidate):
    """Apply existing full editorial rules to a historical revision, not the
    latest-date-only production scan. No provider or publication authority."""
    from scripts.article_claim_quality import full_article_violations
    from scripts.kesher_editorial_quality import words
    errors = list(full_article_violations(candidate))
    content = str(candidate.get("content") or "")
    if not all(str(candidate.get(k) or "").strip() for k in (
            "title", "excerpt", "directAnswer", "category", "subcategory")):
        errors.append("required_editorial_fields_missing")
    if len(words(content)) < 500 or len(re.findall(r"<h3(?:\\s|>)", content, re.I)) < 5:
        errors.append("article_length_or_sections")
    if re.search(r"[A-Za-z]", re.sub(r"<[^>]+>", " ", content)):
        errors.append("forbidden_latin_prose")
    targets = sorted(set(re.findall(r'href=["\'](/blog/[^"\'#?]+)["\']', content)))
    published = {"/blog/" + identity(p) for p in catalog}
    missing = sorted(set(targets) - published)
    errors.extend("missing_internal_target:" + target for target in missing)
    if len(targets) < 3:
        errors.append("three_distinct_internal_links_required")
    if not candidate.get("evidence"):
        errors.append("evidence_missing")
    source_url = str(candidate.get("imageSourceUrl") or "")
    hero_hold = (not source_url or "fallback/" in source_url.lower()
                 or candidate.get("imageIsFallback") is True)
    return {
        "editorial_errors": sorted(set(errors)),
        "internal_blog_targets": targets,
        "hero_requires_topic_specific_review": True,
        "generic_or_unknown_hero_provenance": hero_hold,
        "hero_approved": False,
        "publication_authorized": False,
    }


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=_unique_object, parse_constant=_invalid_constant)


def main():
    import subprocess
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predecessor", required=True, type=Path)
    parser.add_argument("--candidate", required=True, type=Path)
    parser.add_argument("--expected-main", required=True)
    parser.add_argument("--expected-bindings-sha256", required=True)
    args = parser.parse_args()
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                  text=True, timeout=15).strip()
    require(sha == args.expected_main, "REPLACEMENT_CHECKOUT_CHANGED")
    require(not subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=ROOT, text=True, timeout=15).strip(), "REPLACEMENT_CHECKOUT_DIRTY")
    report = rehearse(load_catalog(), read_json(ROOT / "src/data/posts.json"),
                      read_json(ROOT / "src/data/articleVideos.json"),
                      read_json(args.predecessor), read_json(args.candidate),
                      main_sha=sha, expected_bindings_sha256=args.expected_bindings_sha256,
                      root=ROOT)
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
