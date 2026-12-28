"""Read-only review of a revision to one existing KESHER article.

Uses the existing editorial and media identity functions. This module cannot
modify the catalog, enqueue media, merge, deploy, or authorize publication.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.kesher_daily_pipeline import source_metadata
from scripts.kesher_editorial_quality import (
    candidate_errors, identity, load_catalog,
)
from scripts.kesher_publication_manifest import _apply_backfill
from scripts.kesher_runtime.identity import (
    MediaIdentity, SourceIdentity, digest, require_sha,
)

ROOT = Path(__file__).resolve().parents[1]
EDITABLE = frozenset({
    "title", "excerpt", "content", "directAnswer", "evidence",
    "primaryKeyword", "primarySearchQuery", "tags", "updatedAt",
    "relatedPostIds",
})
# Never allow editorial input to claim a new media binding, approval, owner,
# category, image provenance, or identity. Those are separate trusted steps.


def exact_post(catalog: list[dict], slug: str) -> dict:
    matches = [p for p in catalog if identity(p) == slug]
    if len(matches) != 1 or matches[0].get("id") != slug:
        raise ValueError("REVISION_REQUIRES_ONE_EXACT_EXISTING_ID")
    post = matches[0]
    if "slug" in post and post["slug"] != slug:
        raise ValueError("REVISION_AMBIGUOUS_SLUG")
    return post


def source_identity(post: dict) -> SourceIdentity:
    source = source_metadata(post)
    return SourceIdentity(source["date"], source["slug"], source["content_sha256"])


def baseline(catalog: list[dict], slug: str) -> dict:
    old = exact_post(catalog, slug)
    return {"slug": slug, "expected_post_sha256": digest(old),
            "source": source_identity(old).to_dict(),
            "publication_authorized": False}


def review_revision(catalog: list[dict], slug: str, candidate: dict, *,
                    expected_post_sha256: str, root: Path = ROOT) -> dict:
    """Return an advisory plan; any source-changing revision remains on hold."""
    require_sha(expected_post_sha256)
    old = exact_post(catalog, slug)
    if digest(old) != expected_post_sha256:
        raise ValueError("REVISION_STALE_BASELINE")
    if not isinstance(candidate, dict):
        raise ValueError("REVISION_CANDIDATE_MUST_BE_OBJECT")
    # Fail even if a caller adds a null field or silently removes one.
    changed = sorted(k for k in set(old) | set(candidate)
                     if k not in old or k not in candidate or old[k] != candidate[k])
    forbidden = sorted(set(changed) - EDITABLE)
    if forbidden:
        raise ValueError("REVISION_FORBIDDEN_FIELDS:" + ",".join(forbidden))
    if not changed:
        raise ValueError("REVISION_NO_CHANGES")
    for field in ("title", "excerpt", "content", "directAnswer"):
        if field in changed and (not isinstance(candidate.get(field), str)
                                 or not candidate[field].strip()):
            raise ValueError("REVISION_EMPTY_FIELD:" + field)
    if "evidence" in changed:
        evidence = candidate.get("evidence")
        if (not isinstance(evidence, list) or not evidence
                or any(not isinstance(item, dict)
                       or any(not isinstance(item.get(k), str) or not item[k].strip()
                              for k in ("title", "source", "url", "note"))
                       or not item["url"].startswith("https://")
                       for item in evidence)):
            raise ValueError("REVISION_INVALID_EVIDENCE")

    old_source, new_source = source_identity(old), source_identity(candidate)
    # The build manifest may include existing contextual-link backfill.
    # Check both raw and effective sources; never assume the former is enough.
    old_effective = source_identity(_apply_backfill([old], root)[0])
    new_effective = source_identity(_apply_backfill([candidate], root)[0])
    if (old_source.slug != new_source.slug or old_source.slot != new_source.slot
            or old_effective.slug != new_effective.slug
            or old_effective.slot != new_effective.slot):
        raise ValueError("REVISION_IDENTITY_CHANGED")
    others = [p for p in catalog if identity(p) != slug]
    old_flags = sorted(candidate_errors(old, others))
    new_flags = sorted(candidate_errors(candidate, others))
    introduced = sorted(set(new_flags) - set(old_flags))
    source_changed = old_source != new_source or old_effective != new_effective
    if source_changed:
        status = "SOURCE_REVISION_PROTECTED_HOLD"
    elif set(changed) <= {"evidence", "updatedAt"} and "evidence" in changed:
        status = "REFERENCE_ONLY_REVIEW"
    else:
        status = "SOURCE_NEUTRAL_EDITORIAL_REVIEW"

    return {
        "status": status, "slug": slug, "canonical_url":
            "https://kesher.saharoni.com/blog/" + slug,
        "old_post_sha256": expected_post_sha256,
        "new_post_sha256": digest(candidate), "changed_fields": changed,
        "old_source": old_source.to_dict(), "new_source": new_source.to_dict(),
        "old_rendered_source": old_effective.to_dict(),
        "new_rendered_source": new_effective.to_dict(),
        "source_changed": source_changed,
        "old_editorial_flags": old_flags, "new_editorial_flags": new_flags,
        "introduced_editorial_flags": introduced,
        "prior_catalog_media": {
            "overview": old.get("youtubeVideoId"), "short": old.get("youtubeShortId"),
        },
        "replacement_media_review_targets": (
            [MediaIdentity(new_source, kind).to_dict()
             for kind in ("overview", "short")] if source_changed else []
        ),
        # These targets are proposals, not proof of existing or new media.
        "requires_independent_claim_review": True,
        "requires_live_source_and_media_inventory": True,
        "requires_protected_revision_release": source_changed,
        "publication_authorized": False, "contract_complete": False,
    }


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("REVISION_DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise ValueError("REVISION_NONFINITE_JSON")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-slug", required=True)
    parser.add_argument("--candidate", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--expected-post-sha256")
    group.add_argument("--predecessor", type=Path, help="Frozen exact prior post JSON; never substitute a newly read baseline")
    args = parser.parse_args()
    if bool(args.candidate) != bool(args.expected_post_sha256 or args.predecessor):
        parser.error("candidate requires one exact prior digest or frozen predecessor")
    catalog = load_catalog()
    if args.candidate:
        candidate = json.loads(args.candidate.read_text(encoding="utf-8"),
                               object_pairs_hook=_unique_object,
                               parse_constant=_invalid_constant)
        expected = args.expected_post_sha256
        if args.predecessor:
            predecessor = json.loads(args.predecessor.read_text(encoding="utf-8"),
                                     object_pairs_hook=_unique_object,
                                     parse_constant=_invalid_constant)
            if not isinstance(predecessor, dict):
                raise ValueError("REVISION_PREDECESSOR_MUST_BE_OBJECT")
            exact_post([predecessor], args.target_slug)
            expected = digest(predecessor)
        report = review_revision(catalog, args.target_slug, candidate,
                                 expected_post_sha256=expected)
    else:
        report = baseline(catalog, args.target_slug)
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
