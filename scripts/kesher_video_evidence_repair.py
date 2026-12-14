#!/usr/bin/env python3
"""Repair missing immutable evidence for one exact technically verified Video Overview.

This never creates a new NotebookLM task or source binding. It revalidates the
existing authoritative provider MP4 under the same durable item identity.
"""

from __future__ import annotations

import argparse

from scripts import kesher_daily_pipeline as pipeline

IMMUTABLE_EVIDENCE_FIELDS = (
    "transcript_path",
    "transcript_sha256",
    "source_path",
    "source_file_sha256",
    "manifest_path",
    "manifest_sha256",
    "visual_review_path",
    "visual_review_sha256",
    "frame_paths",
    "frame_sha256",
)


def evidence_complete(item: dict) -> bool:
    return all(item.get(field) for field in IMMUTABLE_EVIDENCE_FIELDS)


def repair_pending_evidence(item_id: str) -> int:
    state = pipeline.load_state()
    matches = [item for item in state["items"] if item.get("id") == item_id]
    if len(matches) != 1:
        raise pipeline.PipelineError("Evidence repair item was not found uniquely")
    item = matches[0]
    if item.get("status") != "pending_review" or item.get("technical_verified") is not True:
        raise pipeline.PipelineError("Evidence repair requires one technically verified pending-review item")
    if item.get("uploaded") is True or item.get("youtube_verification"):
        raise pipeline.PipelineError("Evidence repair refuses an already published item")
    if evidence_complete(item):
        raise pipeline.PipelineError("Immutable evidence is already complete; repair is not applicable")

    required_identity = ("notebook_id", "source_id", "task_id", "artifact_id", "source", "youtube_metadata")
    if any(not item.get(field) for field in required_identity):
        raise pipeline.PipelineError("Provider identity is incomplete; refusing evidence repair")

    raw_name = str(item.get("raw_mp4") or "").strip()
    raw_path = pipeline.STATE_DIR / raw_name
    if not raw_name or not raw_path.is_file():
        raise pipeline.PipelineError("Authoritative NotebookLM MP4 is missing; refusing evidence repair")
    expected_raw_sha = str(item.get("raw_sha256") or "").strip()
    if not expected_raw_sha or pipeline.sha256_file(raw_path) != expected_raw_sha:
        raise pipeline.PipelineError("Authoritative NotebookLM MP4 hash mismatch")

    item.setdefault("evidence_history", []).append(
        {
            "recorded_at": pipeline.utc_now(),
            "status": item.get("status"),
            "final_mp4": item.get("final_mp4"),
            "final_sha256": item.get("final_sha256"),
            "manifest_path": item.get("manifest_path"),
            "manifest_sha256": item.get("manifest_sha256"),
            "visual_review_path": item.get("visual_review_path"),
            "visual_review_sha256": item.get("visual_review_sha256"),
            "frame_paths": item.get("frame_paths"),
            "frame_sha256": item.get("frame_sha256"),
            "review_notes": item.get("review_notes"),
            "reason": "immutable_evidence_repair",
        }
    )
    for field in IMMUTABLE_EVIDENCE_FIELDS:
        item.pop(field, None)
    item["status"] = "downloaded"
    item["technical_verified"] = False
    item["visual_review_status"] = "pending"
    item["semantic_review_status"] = "pending"
    item["metadata_review_status"] = "pending"
    item["review_notes"] = {"technical": "", "visual": "", "semantic": "", "metadata": ""}
    item["evidence_repair_started_at"] = pipeline.utc_now()
    pipeline.save_state(state)

    pipeline.validate_and_manifest(state, item, raw_path)
    print(f"VIDEO_EVIDENCE_REPAIRED item={item_id} status={item.get('status')}")
    return 0


def recover_missing_approved_media(item_id: str, slug: str, content_sha256: str) -> int:
    """Re-download the SAME native provider artifact when its approved files were lost.

    Never create a provider task, change the source, reset the attempt budget,
    overwrite conflicting bytes, or reuse an approval for newly rendered bytes.
    An existing/uncertain upload session is not eligible for this recovery.
    """
    import copy
    import re
    import tempfile
    from pathlib import Path

    from scripts import kesher_video_reconcile as reconcile
    from scripts.kesher_runtime.native_media import OVERVIEW_PIPELINE, native_render_requested

    if not all((item_id, slug, content_sha256)):
        return 0  # The normal exact-upload identity gate remains mandatory.
    if not re.fullmatch(r"[A-Za-z0-9_-]+", item_id):
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_UNSAFE_ITEM_ID")
    state = pipeline.load_state()
    matches = [row for row in state["items"] if row.get("id") == item_id]
    if len(matches) != 1:
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_ITEM_NOT_UNIQUE")
    item = matches[0]
    source = item.get("source") or {}
    if source.get("slug") != slug or source.get("content_sha256") != content_sha256:
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_SOURCE_MISMATCH")
    if (item.get("type") != "video_overview" or item.get("uploaded") is True
            or item.get("youtube_id") or item.get("status") not in {"approved", "pending_review"}
            or item.get("technical_verified") is not True):
        return 0
    root = pipeline.STATE_DIR.resolve()

    def safe_path(name):
        if not isinstance(name, str) or not name:
            raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_PATH_MISSING")
        path = root / name
        if Path(name).is_absolute() or path.is_symlink() or not path.resolve().is_relative_to(root):
            raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_UNSAFE_PATH")
        return path

    expected_paths = {
        "raw_mp4": f"{item_id}-notebooklm.mp4",
        "final_mp4": f"{item_id}-native-final.mp4",
        "manifest_path": f"{item_id}-remotion-manifest.json",
    }
    if item.get("visual_pipeline") != OVERVIEW_PIPELINE or not native_render_requested():
        return 0
    if any(item.get(key) != value for key, value in expected_paths.items()):
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_PATH_IDENTITY_MISMATCH")
    final = safe_path(item["final_mp4"])
    manifest = safe_path(item["manifest_path"])
    if final.is_file() and final.stat().st_size and manifest.is_file() and manifest.stat().st_size:
        return 0  # Normal upload verifies both hashes.
    if final.exists() or manifest.exists():
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_PARTIAL_EVIDENCE: preserve existing files")
    if (item.get("upload_session_uri") or item.get("youtube_verification")
            or item.get("final_attempt_fallback") or item.get("voice_gate_waived_after_attempt")
            or item.get("upload_eligible") is False):
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_NOT_AUTHORIZED")
    winner = state.get("fallback_winner") or {}
    if (winner.get("slug") == slug and winner.get("fallback_committed") is True
            and winner.get("winner_item_id") != item_id):
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_SUPERSEDED")
    if reconcile.current_source_snapshot(slug)["content_sha256"] != content_sha256:
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_SOURCE_CHANGED")
    for key in ("notebook_id", "source_id", "task_id", "artifact_id"):
        if not item.get(key):
            raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_PROVIDER_IDENTITY_MISSING")
    for key in ("raw_sha256", "final_sha256", "manifest_sha256"):
        if not re.fullmatch(r"[a-f0-9]{64}", str(item.get(key) or "")):
            raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_ORIGINAL_DIGEST_MISSING")
    # Prevent a fresh review from reading stale local transcript/frame evidence.
    for key in ("transcript_path", "source_path", "visual_review_path"):
        if item.get(key) and safe_path(item[key]).exists():
            raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_PARTIAL_EVIDENCE: preserve existing review files")
    for name in item.get("frame_paths") or []:
        if safe_path(name).exists():
            raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_PARTIAL_EVIDENCE: preserve existing frames")

    raw = safe_path(item["raw_mp4"])
    root.mkdir(parents=True, exist_ok=True)
    if not raw.exists():
        with tempfile.TemporaryDirectory(prefix="exact-native-recovery-", dir=root) as directory:
            candidate = Path(directory) / "original.mp4"
            # This is a download of an existing exact artifact, not generation.
            pipeline.run_notebooklm(
                ["download", "video", str(candidate), "--notebook", item["notebook_id"],
                 "--artifact", item["artifact_id"], "--force"], timeout=900,
            )
            if (not candidate.is_file() or candidate.stat().st_size < 1024
                    or pipeline.sha256_file(candidate) != item["raw_sha256"]):
                raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_RAW_HASH_MISMATCH")
            if raw.exists():
                raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_RAW_CONFLICT")
            candidate.replace(raw)
    if (not raw.is_file() or raw.stat().st_size < 1024
            or pipeline.sha256_file(raw) != item["raw_sha256"]):
        raise pipeline.PipelineError("EXACT_MEDIA_RECOVERY_RAW_HASH_MISMATCH")

    # Keep the old evidence as history, not as authority over the new render.
    fields = (*IMMUTABLE_EVIDENCE_FIELDS, "final_mp4", "final_sha256", "automated_qa",
              "automated_qa_failures", "narration_qa_status", "narration_screening",
              "review_notes", "visual_review_status", "semantic_review_status",
              "metadata_review_status", "technical_verified", "status")
    history = {key: copy.deepcopy(item.get(key)) for key in fields}
    history.update(recorded_at=pipeline.utc_now(), reason="exact_original_artifact_redownload")
    item.setdefault("evidence_history", []).append(history)
    for key in fields:
        item.pop(key, None)
    item.update(status="downloaded", technical_verified=False, narration_qa_status="QA_PENDING",
                visual_review_status="pending", semantic_review_status="pending",
                metadata_review_status="pending",
                review_notes={"technical": "", "visual": "", "semantic": "", "metadata": ""})
    pipeline.save_state(state)
    # Same native bytes, new render/manifest and fresh complete audio/visual QA.
    # Any error leaves the item downloaded/non-approved; no upload is attempted here.
    pipeline.validate_and_manifest(state, item, raw)
    print(f"EXACT_MEDIA_RECOVERY_REVALIDATED item={item_id} status={item.get('status')}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--item-id", required=True)
    parser.add_argument("--recover-missing-approved", action="store_true")
    parser.add_argument("--slug", default="")
    parser.add_argument("--content-sha256", default="")
    args = parser.parse_args()
    if args.recover_missing_approved:
        return recover_missing_approved_media(args.item_id, args.slug, args.content_sha256)
    return repair_pending_evidence(args.item_id)


if __name__ == "__main__":
    raise SystemExit(main())
