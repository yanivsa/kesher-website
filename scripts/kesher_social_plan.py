"""Plan organic KESHER distribution from a canonical publisher receipt.

No network, upload, credentials, scheduler, or publishing authority. An actual
publisher must verify the official destination and persist the post ledger.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.kesher_publish_recovery import complete_receipt

DESTINATIONS = (
    ("facebook", "1436293349576707", "article_post"),
    ("instagram", "kesher.saharoni", "article_post"),
    ("facebook", "1436293349576707", "reel"),
    ("instagram", "kesher.saharoni", "reel"),
)
BRAND_URL = "https://kesher.saharoni.com"


def plan(receipt: dict, ledger: dict | None = None) -> dict:
    """Create only QA-pending work for a valid live triad, never publish.

    Keys are stable across content revisions. Revisions or uncertain previous
    submissions route to review; the future publisher must reconcile them with
    Meta before retrying. This function does not persist or write the ledger.
    """
    result = {"schema": "kesher-social-plan-v1", "publication_enabled": False,
              "status": "blocked", "items": [], "review": []}
    if not complete_receipt(receipt):
        result["reason"] = "canonical_publisher_receipt_required"
        return result
    if ledger is not None and not isinstance(ledger, dict):
        result["reason"] = "invalid_ledger"
        return result
    ledger = ledger or {}
    slug, sha = receipt["slug"], receipt["source_sha256"]
    article, long, short = (receipt[k] for k in
                            ("article_url", "long_video_url", "short_video_url"))
    result.update(slug=slug, source_sha256=sha, article_url=article,
                  long_video_url=long, short_video_url=short)
    for platform, destination, kind in DESTINATIONS:
        key = f"{platform}:{destination}:{slug}:{kind}"
        url = article if kind == "article_post" else short
        prior = ledger.get(key)
        if prior is not None:
            if (isinstance(prior, dict) and prior.get("state") == "public_verified"
                    and prior.get("post_id") and prior.get("source_sha256") == sha
                    and prior.get("source_url") == url):
                continue
            result["review"].append({"key": key, "reason": "reconcile_prior_or_revision"})
            continue
        item = {"key": key, "platform": platform, "destination": destination,
                "kind": kind, "source_sha256": sha, "source_url": url,
                "article_url": article, "brand_url": BRAND_URL,
                "state": "qa_pending", "publish": False}
        if kind == "reel":
            item.update(target_aspect_ratio="9:16", preferred_dimensions=[1080, 1920],
                        audio="original_hebrew_notebooklm_only",
                        qa_required=["exact_original_asset", "complete_spoken_thought",
                                     "sampled_frames_readable_rtl", "no_landscape_crop",
                                     "native_9_16_safe_zones", "audio_playback",
                                     "destination_preview", "verified_official_account"])
        else:
            item.update(long_video_url=long,
                        target_aspect_ratio="4:5" if platform == "instagram" else "link_preview",
                        qa_required=["canonical_article", "reviewed_platform_caption",
                                     "relevant_visual_or_link_preview",
                                     "verified_official_account"])
        result["items"].append(item)
    result["status"] = ("review_required" if result["review"] else
                        "qa_pending" if result["items"] else "already_verified")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = json.loads(args.receipt.read_text())
        ledger = json.loads(args.ledger.read_text()) if args.ledger else None
        result = plan(receipt, ledger)
    except (OSError, ValueError, TypeError):
        result = {"schema": "kesher-social-plan-v1", "publication_enabled": False,
                  "status": "blocked", "reason": "invalid_or_absent_receipt_or_ledger",
                  "items": [], "review": []}
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
