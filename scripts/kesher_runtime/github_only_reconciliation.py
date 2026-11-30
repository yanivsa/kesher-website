"""Read-only immutable legacy/owner history reconciliation.

This does not authorize drift, clear a journal, or permit rollback by resetting
a ref. Retained Git commits are the recovery source, not a copy of credentials.
Run again against the frozen state ref after a separately authorized drain.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

from .github import _unique_object
from .github_only_owner_store import PATH as OWNER, _blob_sha
from .identity import digest, require_sha
from .state import StateInvalid

LEGACY = ".kesher-controller/state.json"
MAX_COMMITS = 20000
MAX_BLOB = 5_000_000
ZERO = "0" * 40


def _git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   timeout=90, stderr=subprocess.PIPE)


def _read_blob(stream, sha):
    require_sha(sha, 40)
    stream.stdin.write(sha.encode() + b"\n")
    stream.stdin.flush()
    header = stream.stdout.readline().split()
    if (len(header) != 3 or header[0] != sha.encode() or header[1] != b"blob"
            or not header[2].isdigit() or not 0 < int(header[2]) <= MAX_BLOB):
        raise StateInvalid("GHONLY_RECONCILIATION_BLOB_INVALID")
    raw = stream.stdout.read(int(header[2]))
    if stream.stdout.read(1) != b"\n" or _blob_sha(raw) != sha:
        raise StateInvalid("GHONLY_RECONCILIATION_BLOB_CORRUPT")
    doc = json.loads(raw, object_pairs_hook=_unique_object)
    if not isinstance(doc, dict):
        raise StateInvalid("GHONLY_RECONCILIATION_JSON_INVALID")
    return doc, hashlib.sha256(raw).hexdigest()


def _changes(before, after):
    # Keep field identities and digests only; do not publish private state
    # contents, provider tokens, raw journal records or user material.
    return sorted(k for k in set(before) | set(after)
                  if k not in before or k not in after or before[k] != after[k])


def _owner_basis(owner):
    basis = owner.get("migration_basis")
    protected = owner.get("protected_live")
    if (type(owner.get("schema_version")) is not int or owner["schema_version"] != 1
            or owner.get("owner") != "github-only"
            or owner.get("activation") != "PROTECTED_VERIFIED"
            or owner.get("inventory_complete") is not True
            or not isinstance(owner.get("commands"), dict)
            or not isinstance(basis, dict) or not isinstance(protected, dict)
            or protected.get("source_publication_authorized") is not False
            or protected.get("single_writer") != "github-only"
            or protected.get("media_qa_required") is not True
            or basis.get("legacy_blob_sha") != protected.get("legacy_blob_sha")):
        raise StateInvalid("GHONLY_RECONCILIATION_OWNER_INVALID")
    require_sha(basis["legacy_blob_sha"], 40)
    require_sha(owner.get("reviewed_main_sha"), 40)
    return basis


def verify_history(root, *, baseline_commit, state_ref):
    """Verify every first-parent legacy/owner blob transition, without writes.

    The caller supplies exact Git commit OIDs, not a movable ref. Any state
    transition remains in the chain even when the final bytes repeat an earlier
    snapshot. All non-bookkeeping changes and journal changes require review.
    """
    require_sha(baseline_commit, 40)
    require_sha(state_ref, 40)
    if _git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise StateInvalid("GHONLY_RECONCILIATION_SHALLOW_HISTORY")
    parents = _git(root, "rev-list", "--reverse", "--first-parent", "--parents",
                   f"{baseline_commit}..{state_ref}").decode().splitlines()
    if len(parents) > MAX_COMMITS:
        raise StateInvalid("GHONLY_RECONCILIATION_HISTORY_BUDGET")
    prior = baseline_commit
    chain = []
    for row in parents:
        parts = row.split()
        if len(parts) != 2 or parts[1] != prior:
            raise StateInvalid("GHONLY_RECONCILIATION_NONLINEAR_OR_MISSING_HISTORY")
        require_sha(parts[0], 40)
        prior = parts[0]
        chain.append(prior)
    if prior != state_ref:
        raise StateInvalid("GHONLY_RECONCILIATION_NOT_DESCENDANT")
    start_blobs = {p: _git(root, "rev-parse", f"{baseline_commit}:{p}").decode().strip()
                   for p in (LEGACY, OWNER)}
    end_blobs = {p: _git(root, "rev-parse", f"{state_ref}:{p}").decode().strip()
                 for p in (LEGACY, OWNER)}
    # Full raw Git diff for each relevant commit. Check each old OID and exact
    # final tree OID; no reliance on truncated API compare results.
    raw = _git(root, "log", "--reverse", "--first-parent", "--raw",
               "--no-abbrev", "--no-renames", "--format=%x00%H",
               f"{baseline_commit}..{state_ref}", "--", LEGACY, OWNER)
    order = {commit: i for i, commit in enumerate(chain)}
    transitions = []
    last_order = -1
    blobs = dict(start_blobs)
    counts = Counter()
    journal_changes = 0
    chain_digest = digest({"baseline_commit": baseline_commit, "start_blobs": start_blobs})
    with subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as stream:
        try:
            documents = {p: _read_blob(stream, sha)[0] for p, sha in blobs.items()}
            original_owner = documents[OWNER]
            basis = _owner_basis(original_owner)
            if (basis["legacy_blob_sha"] != blobs[LEGACY]
                    or basis.get("legacy_cycle") != documents[LEGACY].get("cycle")):
                raise StateInvalid("GHONLY_RECONCILIATION_BASELINE_NOT_PROTECTED")
            for block in raw.split(b"\0"):
                if not block.strip():
                    continue
                lines = block.decode().strip().splitlines()
                commit = lines[0].strip()
                if commit not in order or order[commit] <= last_order:
                    raise StateInvalid("GHONLY_RECONCILIATION_DIFF_ORDER")
                last_order = order[commit]
                touched = set()
                for line in lines[1:]:
                    if not line.strip():
                        continue
                    m = re.fullmatch(r":100644 100644 ([0-9a-f]{40}) ([0-9a-f]{40}) M\t(.+)", line)
                    if not m:
                        raise StateInvalid("GHONLY_RECONCILIATION_PATH_OR_MODE_CHANGED")
                    old, new, path = m.groups()
                    if path not in blobs or path in touched or blobs[path] != old or new == old or new == ZERO:
                        raise StateInvalid("GHONLY_RECONCILIATION_BLOB_CHAIN_BROKEN")
                    touched.add(path)
                    doc, sha256 = _read_blob(stream, new)
                    keys = _changes(documents[path], doc)
                    if path == LEGACY:
                        if doc.get("schema_version") != 5 or doc.get("cycle") != basis.get("legacy_cycle"):
                            raise StateInvalid("GHONLY_RECONCILIATION_LEGACY_SCHEMA_OR_CYCLE_CHANGED")
                        counts.update(keys)
                    else:
                        _owner_basis(doc)
                        if doc.get("commands") != documents[path].get("commands"):
                            journal_changes += 1
                    entry = {"commit": commit, "path": path, "before": old,
                             "after": new, "after_sha256": sha256, "changed_fields": keys}
                    chain_digest = digest([chain_digest, entry])
                    transitions.append(entry)
                    documents[path], blobs[path] = doc, new
                if not touched:
                    raise StateInvalid("GHONLY_RECONCILIATION_EMPTY_DIFF")
            if blobs != end_blobs:
                raise StateInvalid("GHONLY_RECONCILIATION_FINAL_TREE_MISMATCH")
            current_owner = documents[OWNER]
            if _owner_basis(current_owner) != basis:
                raise StateInvalid("GHONLY_RECONCILIATION_ORIGINAL_BASIS_CHANGED")
            if current_owner.get("epoch") != original_owner.get("epoch"):
                raise StateInvalid("GHONLY_RECONCILIATION_EPOCH_CHANGED")
            result = {
                "status": "HISTORY_VERIFIED_RECONCILIATION_REVIEW_REQUIRED",
                "review_only": True, "publication_authorized": False,
                "provider_dispatch": False, "legacy_mutation_authorized": False,
                "baseline_commit": baseline_commit, "state_ref": state_ref,
                "baseline_blobs": start_blobs, "current_blobs": end_blobs,
                "protected_legacy_baseline": basis["legacy_blob_sha"],
                "owner_reviewed_main": current_owner["reviewed_main_sha"],
                "commit_count": len(chain), "commit_chain_sha256": digest(chain),
                "transition_count": len(transitions), "transition_chain_sha256": chain_digest,
                "legacy_changed_field_counts": dict(sorted(counts.items())),
                "owner_journal_changes": journal_changes,
                "owner_journal_unchanged": journal_changes == 0 and
                    current_owner["commands"] == original_owner["commands"],
                "effect_review_commit_ids": sorted({x["commit"] for x in transitions
                    if x["path"] == OWNER or set(x["changed_fields"]) - {"history", "updated_at"}}),
                "transitions": transitions,
                "rollback": {
                    "before_new_effects": "HOLD_SUCCESSOR_PRESERVE_BOTH_SNAPSHOTS",
                    "after_any_effect_or_uncertainty": "RECONCILE_EXACT_JOURNAL_AND_PROVIDER_READBACK",
                    "reset_ref_allowed": False, "reactivate_legacy_allowed": False,
                },
            }
            return result
        finally:
            stream.stdin.close()


def assert_review_snapshot(report, *, state_ref, legacy_blob, owner_blob):
    """A review snapshot never authorizes consuming a later state ref."""
    for sha in (state_ref, legacy_blob, owner_blob):
        require_sha(sha, 40)
    if (not isinstance(report, dict) or report.get("review_only") is not True
            or report.get("publication_authorized") is not False
            or report.get("state_ref") != state_ref
            or report.get("current_blobs") != {LEGACY: legacy_blob, OWNER: owner_blob}):
        raise StateInvalid("GHONLY_RECONCILIATION_SNAPSHOT_MOVED")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", default=".")
    p.add_argument("--baseline-commit", required=True)
    p.add_argument("--state-ref", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)
    report = verify_history(Path(args.root), baseline_commit=args.baseline_commit,
                            state_ref=args.state_ref)
    path = Path(args.output)
    # Refuse accidental replacement of previously preserved evidence.
    with path.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({k: v for k, v in report.items() if k not in
                      {"transitions", "effect_review_commit_ids"}}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
