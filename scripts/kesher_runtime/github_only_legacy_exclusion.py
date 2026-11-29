"""Before any legacy bridge credentials, refuse a protected GitHub-only LIVE owner.

This read-only check does NOT grant provider dispatch to any new path.
It runs in the old workflow admission; the old disabled controller stays disabled.
All active/waiting legacy runs still require independent inventory at cutover.
"""
from __future__ import annotations

import base64
import json
import re

from .github import _unique_object
from .github_only_owner_store import PATH, REF, REPOSITORY, _blob_sha
from .state import StateInvalid


def require_legacy_bridge_not_superseded(github) -> None:
    """Inspect exact GitHub state ref and immutable ledger bytes, fail closed.

    PREPARED_NOT_LIVE is *not* live authority; leave historical bridge policy
    unchanged during reviewed migration. A protected live activation excludes
    every old manual media/article worker. A missing, forged, or unknown state
    is not evidence permitting legacy execution.
    """
    api = "/repos/" + REPOSITORY
    sha = github.request("GET", api + "/git/ref/heads/" + REF)["object"]["sha"]
    if not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise StateInvalid("GHONLY_LEGACY_REF_IDENTITY_INVALID")
    row = github.request("GET", api + "/contents/" + PATH + "?ref=" + sha,
                         allow_404=True)
    if (not isinstance(row, dict) or row.get("encoding") != "base64"
            or not isinstance(row.get("content"), str)
            or not isinstance(row.get("sha"), str)):
        raise StateInvalid("GHONLY_LEDGER_REQUIRED_FOR_LEGACY_BRIDGE")
    raw = base64.b64decode("".join(row["content"].split()), validate=True)
    if not 0 < len(raw) <= 1_000_000 or _blob_sha(raw) != row["sha"]:
        raise StateInvalid("GHONLY_LEGACY_LEDGER_BLOB_INVALID")
    data = json.loads(raw, object_pairs_hook=_unique_object)
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int or data.get("schema_version") != 1
            or data.get("owner") != "github-only"
            or not isinstance(data.get("commands"), dict)
            or not isinstance(data.get("reviewed_main_sha"), str)
            or not isinstance(data.get("epoch"), str)
            or not re.fullmatch(r"[0-9a-f]{40}", data["reviewed_main_sha"])
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", data["epoch"])):
        raise StateInvalid("GHONLY_LEGACY_LEDGER_INVALID")
    if data.get("activation") == "PROTECTED_VERIFIED":
        raise StateInvalid("GHONLY_LIVE_OWNER_EXCLUDES_LEGACY_BRIDGE")
    if data.get("activation") != "PREPARED_NOT_LIVE" or data["commands"]:
        raise StateInvalid("GHONLY_LEGACY_UNRECONCILED_OWNER")
    # A prepared record has the exact shape emitted by protected preparation.
    # A stale main or changed legacy snapshot cannot be silently treated as
    # permission. This is observation, not a fence on already admitted work.
    basis = data.get("migration_basis")
    if (set(data) != {"schema_version", "owner", "reviewed_main_sha", "epoch",
                     "activation", "inventory_complete", "commands", "migration_basis"}
            or data.get("inventory_complete") is not False
            or not isinstance(basis, dict)
            or set(basis) != {"legacy_blob_sha", "legacy_cycle", "approved_review_run",
                              "readiness_sha256", "quarantined_old_orphans"}
            or not isinstance(basis.get("legacy_blob_sha"), str)
            or not re.fullmatch(r"[0-9a-f]{40}", basis["legacy_blob_sha"])
            or not isinstance(basis.get("readiness_sha256"), str)
            or not re.fullmatch(r"[0-9a-f]{64}", basis["readiness_sha256"])
            or not isinstance(basis.get("approved_review_run"), str)
            or not re.fullmatch(r"[1-9][0-9]*:[1-9][0-9]*", basis["approved_review_run"])
            or basis.get("quarantined_old_orphans") not in ([], [{
                "workflow": 337960554, "run": 42522546178,
                "reason": "ORPHAN_ZERO_JOBS_DISABLED_PREDECESSOR"}])):
        raise StateInvalid("GHONLY_LEGACY_PREPARED_SCHEMA_INVALID")
    main = github.request("GET", api + "/git/ref/heads/main")["object"]["sha"]
    legacy = github.request("GET", api + "/contents/.kesher-controller/state.json?ref=" + sha)
    if (main != data["reviewed_main_sha"] or not isinstance(legacy, dict)
            or legacy.get("sha") != basis["legacy_blob_sha"]):
        raise StateInvalid("GHONLY_LEGACY_PREPARED_STALE")
    if github.request("GET", api + "/git/ref/heads/" + REF)["object"]["sha"] != sha:
        raise StateInvalid("GHONLY_LEGACY_STATE_MOVED")
    # Does not grant an old worker new authority; the existing bridge guard
    # must separately approve its Schema-5 state and exact workflow event.
