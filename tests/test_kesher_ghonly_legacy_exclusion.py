"""Fail-closed regression: no old mutator may cross an activated GH-only owner."""
from __future__ import annotations
import base64
import os
import unittest
from pathlib import Path
from unittest import mock

from scripts.kesher_runtime import bridge_admission
from scripts.kesher_runtime.github_only_legacy_exclusion import (
    require_legacy_bridge_not_superseded,
)
from scripts.kesher_runtime.github_only_owner_store import _blob_sha
from scripts.kesher_runtime.identity import canonical_json
from scripts.kesher_runtime.state import StateInvalid

ROOT = Path(__file__).resolve().parents[1]


class FakeGitHub:
    def __init__(self, status="PREPARED_NOT_LIVE", commands=None):
        self.record = {
            "schema_version": 1,
            "owner": "github-only",
            "reviewed_main_sha": "a" * 40,
            "epoch": "kesher-ghonly-20261117-prepare1",
            "commands": {} if commands is None else commands,
            "activation": status,
            "inventory_complete": False,
            "migration_basis": {"legacy_blob_sha": "c" * 40, "legacy_cycle": None,
                                "approved_review_run": "123:1", "readiness_sha256": "d" * 64,
                                "quarantined_old_orphans": []},
        }
        self.calls = []
        self.bad_blob = False
        self.missing = False
        self.main = "a" * 40
        self.legacy_blob = "c" * 40
        self.moved = False

    def request(self, method, path, body=None, **kwargs):
        self.calls.append((method, path))
        assert method == "GET", "Legacy exclusion may never mutate GitHub"
        if path == "/repos/yanivsa/kesher-website/git/ref/heads/automation-state":
            return {"object": {"sha": "e" * 40 if self.moved and len(self.calls) > 1 else "b" * 40}}
        if path == "/repos/yanivsa/kesher-website/contents/.kesher-controller/github-only-owner.json?ref=" + "b" * 40:
            if self.missing:
                return None
            raw = (canonical_json(self.record) + "\n").encode("utf-8")
            return {"sha": "0" * 40 if self.bad_blob else _blob_sha(raw),
                    "encoding": "base64", "content": base64.b64encode(raw).decode("ascii")}
        if path == "/repos/yanivsa/kesher-website/git/ref/heads/main":
            return {"object": {"sha": self.main}}
        if path == "/repos/yanivsa/kesher-website/contents/.kesher-controller/state.json?ref=" + "b" * 40:
            return {"sha": self.legacy_blob}
        raise AssertionError(path)


class GHOnlyLegacyExclusionTests(unittest.TestCase):
    def test_prepared_does_not_claim_live_exclusion(self):
        github = FakeGitHub()
        require_legacy_bridge_not_superseded(github)
        self.assertEqual(len(github.calls), 5)
        self.assertTrue(all(method == "GET" for method, _ in github.calls))

    def test_malformed_prepared_fields_fail_closed(self):
        for key, value in (("schema_version", True), ("epoch", ""), ("reviewed_main_sha", "not-a-sha"),
                           ("inventory_complete", True), ("migration_basis", {}),
                           ("protected_live", None)):
            github = FakeGitHub()
            github.record[key] = value
            with self.subTest(key=key), self.assertRaises(StateInvalid):
                require_legacy_bridge_not_superseded(github)

    def test_prepared_stale_or_moved_state_fails_closed(self):
        for key, value in (("main", "f" * 40), ("legacy_blob", "0" * 40), ("moved", True)):
            github = FakeGitHub()
            setattr(github, key, value)
            with self.subTest(key=key), self.assertRaises(StateInvalid):
                require_legacy_bridge_not_superseded(github)

    def test_live_owner_blocks_legacy_dispatch_before_credentials(self):
        github = FakeGitHub("PROTECTED_VERIFIED")
        with self.assertRaisesRegex(StateInvalid, "EXCLUDES_LEGACY_BRIDGE"):
            require_legacy_bridge_not_superseded(github)
        self.assertEqual(len(github.calls), 2)

    def test_forged_or_ambiguous_ledger_does_not_grant_legacy_dispatch(self):
        for mode in ("unknown", "live-without-proof", "READY_FOR_REVIEWED_MIGRATION_ONLY"):
            with self.subTest(mode=mode):
                with self.assertRaises(StateInvalid):
                    require_legacy_bridge_not_superseded(FakeGitHub(mode))
        with self.assertRaisesRegex(StateInvalid, "UNRECONCILED_OWNER"):
            require_legacy_bridge_not_superseded(FakeGitHub(commands={"x": {}}))

    def test_missing_or_corrupted_ledger_is_not_silent_permission(self):
        for flag in ("missing", "bad_blob"):
            github = FakeGitHub()
            setattr(github, flag, True)
            with self.subTest(flag=flag), self.assertRaises(StateInvalid):
                require_legacy_bridge_not_superseded(github)

    def test_bridge_entry_refuses_unproven_owner_without_gateway(self):
        # A live ledger at an older reviewed main, even without an activation
        # receipt or pending command, is not evidence that legacy may execute.
        live = FakeGitHub("PROTECTED_VERIFIED")
        live.record.update(protected_live=None, reviewed_main_sha="c" * 40)
        missing = FakeGitHub()
        missing.missing = True
        corrupted = FakeGitHub()
        corrupted.bad_blob = True
        cases = (live, missing, corrupted, FakeGitHub("unknown"),
                 FakeGitHub(commands={"unreconciled": {}}))
        worker_paths = (".github/workflows/kesher-article-image.yml",
                        ".github/workflows/auto-merge-article-prs.yml")
        invocations = [(path, "workflow_dispatch", []) for path in worker_paths]
        invocations += [(bridge_admission.PRE_CUTOVER_CONTROLLER_WORKFLOW,
                         "schedule", ["--controller"]),
                        (".github/workflows/kesher-targeted-media-recovery-dispatch.yml",
                         "push", ["--dispatcher"])]
        for gateway in ({}, {"KESHER_CUTOVER_GATEWAY_URL": "https://example.invalid"}):
            for path, event, args in invocations:
                env = {"GITHUB_REPOSITORY": bridge_admission.REPOSITORY,
                       "GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": event,
                       "GITHUB_WORKFLOW_REF": f"{bridge_admission.REPOSITORY}/{path}@refs/heads/main",
                       "KESHER_PRE_CUTOVER_DAILY_AUTHORITY": "true", **gateway}
                for github in cases:
                    with self.subTest(path=path, gateway=bool(gateway),
                                      activation=github.record["activation"], missing=github.missing,
                                      bad_blob=github.bad_blob), mock.patch.dict(os.environ, env, clear=True), \
                            mock.patch.object(bridge_admission, "GitHub", return_value=github), \
                            mock.patch.object(bridge_admission, "GitHubHandover") as handover:
                        handover.return_value.read_snapshot.return_value.state = {"schema_version": 5}
                        self.assertEqual(bridge_admission.main(args), 1)
                        handover.assert_not_called()

    def test_bridge_entry_still_admits_prepared_empty_ledger_and_schema5(self):
        path = ".github/workflows/kesher-article-image.yml"
        env = {"GITHUB_REPOSITORY": bridge_admission.REPOSITORY,
               "GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "workflow_dispatch",
               "GITHUB_WORKFLOW_REF": f"{bridge_admission.REPOSITORY}/{path}@refs/heads/main"}
        with mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(bridge_admission, "GitHub", return_value=FakeGitHub()), \
                mock.patch.object(bridge_admission, "GitHubHandover") as handover:
            handover.return_value.read_snapshot.return_value.state = {"schema_version": 5}
            self.assertEqual(bridge_admission.main([]), 0)
            handover.return_value.read_snapshot.assert_called_once()

    def test_existing_worker_admission_calls_exclusion_first(self):
        source = (ROOT / "scripts/kesher_runtime/bridge_admission.py").read_text()
        self.assertIn("require_legacy_bridge_not_superseded(github)", source)
        self.assertLess(source.index("require_legacy_bridge_not_superseded(github)"),
                        source.index("require_bridge(GitHubHandover(github"))
        # Never repurpose PREPARED as LIVE, and no new owner controller is created.
        text = (ROOT / "scripts/kesher_runtime/github_only_legacy_exclusion.py").read_text()
        self.assertIn('data.get("activation") == "PROTECTED_VERIFIED"', text)
        self.assertIn("PREPARED_NOT_LIVE", text)
        self.assertNotIn("workflow_dispatch", text)
        self.assertNotIn("/youtube/v3/", text)


if __name__ == "__main__":
    unittest.main()
