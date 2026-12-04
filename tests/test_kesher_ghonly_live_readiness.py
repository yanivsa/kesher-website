"""Regression tests for the non-authorizing GitHub-only LIVE diagnostic."""
from __future__ import annotations

import base64
import json
import unittest
from unittest.mock import patch

from scripts.kesher_runtime.github_only_live_readiness import (
    WORKFLOW_REF, _ledger, diagnose,
)
from scripts.kesher_runtime.github_only_owner_store import _blob_sha
from scripts.kesher_runtime.identity import canonical_json
from scripts.kesher_runtime.state import StateInvalid


class FakeGithub:
    def __init__(self):
        self.main = "a" * 40
        self.ref = "b" * 40
        self.tree = "c" * 40
        self.data = {
            "schema_version": 1,
            "owner": "github-only",
            "epoch": "owner-reviewed-prepare-1",
            "reviewed_main_sha": self.main,
            "activation": "PREPARED_NOT_LIVE",
            "inventory_complete": False,
            "commands": {},
            "migration_basis": {
                "legacy_blob_sha": "d" * 40,
                "legacy_cycle": "2026-11-08",
            },
        }
        self.calls = []
        self.set_document(self.data)

    def set_document(self, document):
        self.raw = (canonical_json(document) + "\n").encode()
        self.sha = _blob_sha(self.raw)

    def request(self, method, path, body=None, **kwargs):
        self.calls.append((method, path))
        if method != "GET":
            raise AssertionError("Non-read request in LIVE diagnostic")
        if path.endswith("/git/ref/heads/automation-state"):
            return {"object": {"sha": self.ref}}
        if path.endswith("/git/commits/" + self.ref):
            return {"sha": self.ref, "tree": {"sha": self.tree}}
        if "/contents/.kesher-controller/github-only-owner.json?ref=" in path:
            return {
                "encoding": "base64",
                "content": base64.b64encode(self.raw).decode(),
                "sha": self.sha,
            }
        raise AssertionError(path)


class LiveReadinessTest(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGithub()
        self.audit = {
            "status": "READY_FOR_REVIEWED_MIGRATION_ONLY",
            "legacy_blob_sha": "d" * 40,
            "legacy_cycle": "2026-11-08",
            "pending": [],
            "production_activated": False,
            "provider_dispatch": False,
        }

    def diagnose(self):
        with patch(
            "scripts.kesher_runtime.github_only_live_readiness.inventory",
            return_value=self.audit,
        ):
            return diagnose(
                self.gh, expected_main=self.gh.main,
                workflow_ref=WORKFLOW_REF,
                event_name="workflow_dispatch",
                repo="yanivsa/kesher-website",
            )

    def test_existing_prepare_is_still_not_live_and_never_dispatches(self):
        report = self.diagnose()
        self.assertEqual(report["status"], "BLOCKED_PRODUCTION_LIVE")
        self.assertTrue(report["read_only"])
        self.assertFalse(report["production_activated"])
        self.assertFalse(report["provider_dispatch"])
        self.assertTrue(report["reviewed_main_matches"])
        self.assertTrue(report["legacy_state_matches"])
        self.assertIn("PROTECTED_LIVE_TRANSITION_NOT_IMPLEMENTED", report["blockers"])
        self.assertIn("SINGLE_WRITER_MEDIA_WORKER_NOT_ATTESTED", report["blockers"])
        self.assertFalse(any(method != "GET" for method, _ in self.gh.calls))

    def test_stale_main_and_changed_legacy_state_report_blockers(self):
        self.gh.data["reviewed_main_sha"] = "f" * 40
        self.gh.set_document(self.gh.data)
        self.audit["legacy_blob_sha"] = "0" * 40
        report = self.diagnose()
        self.assertIn("PREPARE_MAIN_REVISION_STALE", report["blockers"])
        self.assertIn("LEGACY_STATE_CHANGED_SINCE_PREPARE", report["blockers"])

    def test_pending_controller_and_unreconciled_commands_block(self):
        self.audit["status"] = "BLOCKED_EXISTING_OWNER_OR_TASK"
        self.gh.data["commands"]["already-created"] = {"phase": "WAITING_PROVIDER"}
        self.gh.set_document(self.gh.data)
        report = self.diagnose()
        self.assertIn("EXISTING_GITHUB_OWNER_OR_RUN_NOT_DRAINED", report["blockers"])
        self.assertIn("EXISTING_COMMAND_JOURNAL_REQUIRES_RECONCILIATION",
                      report["blockers"])

    def test_fake_live_marker_is_not_positive_authority(self):
        self.gh.data["activation"] = "PROTECTED_VERIFIED"
        self.gh.data["inventory_complete"] = True
        self.gh.set_document(self.gh.data)
        report = self.diagnose()
        self.assertEqual(report["status"], "BLOCKED_PRODUCTION_LIVE")
        self.assertIn("EXISTING_LIVE_CLAIM_REQUIRES_INDEPENDENT_VERIFICATION",
                      report["blockers"])
        self.assertIn("PREPARE_INVENTORY_FLAG_UNEXPECTED", report["blockers"])

    def test_bad_blob_or_duplicate_keys_fail_closed(self):
        self.gh.sha = "f" * 40
        with self.assertRaisesRegex(StateInvalid, "BLOB_INTEGRITY"):
            _ledger(self.gh)
        raw = (b'{"schema_version":1,"schema_version":1,"owner":"github-only"}')
        self.gh.raw = raw
        self.gh.sha = _blob_sha(raw)
        with self.assertRaises(ValueError):
            _ledger(self.gh)

    def test_untrusted_workflow_or_revision_fails_before_api_call(self):
        for kwargs in (
            {"workflow_ref": "forged@main"},
            {"event_name": "push"},
            {"repo": "other/repo"},
            {"expected_main": "injected"},
        ):
            data = dict(
                expected_main=self.gh.main, workflow_ref=WORKFLOW_REF,
                event_name="workflow_dispatch", repo="yanivsa/kesher-website",
            )
            data.update(kwargs)
            with self.assertRaises(StateInvalid):
                diagnose(self.gh, **data)
        self.assertEqual(self.gh.calls, [])


class CloudAuthProbeTests(unittest.TestCase):
    def test_read_only_exact_two_notebooks(self):
        from scripts.kesher_runtime.github_only_live_inventory import inspect_auth_probe, NOTEBOOK
        from unittest.mock import Mock
        command = Mock(side_effect=[{"status": "ok", "checks": {"token_fetch": True}}, {"sources": [{}]}, {"artifacts": [{}]}, {"sources": []}, {"artifacts": []}])
        result = inspect_auth_probe(command=command)
        self.assertEqual(result["notebooks"], {"legacy": {"sources": 1, "videos": 1}, "new_source": {"sources": 0, "videos": 0}})
        self.assertFalse(result["provider_mutations"])
        self.assertFalse(result["video_publication_authorized"])
        self.assertFalse(result["exclusive_ownership_verified"])
        ids = [NOTEBOOK, "cb535ed5-e750-4a24-841d-4d225d1be9f3"]
        self.assertEqual([x.args[0] for x in command.call_args_list], [["auth", "check", "--test"], *[args for n in ids for args in (["source", "list", "--notebook", n], ["artifact", "list", "--type", "video", "--notebook", n])]])

    def test_bad_auth_stops_before_inventory(self):
        from scripts.kesher_runtime.github_only_live_inventory import inspect_auth_probe
        from unittest.mock import Mock
        for bad in ({"status": "ok", "checks": {"token_fetch": False}}, {"status": "ok", "checks": []}, []):
            command = Mock(return_value=bad)
            with self.assertRaises(ValueError):
                inspect_auth_probe(command=command)
            command.assert_called_once_with(["auth", "check", "--test"])

    def test_distinguishes_failed_inventory_after_successful_auth(self):
        from scripts.kesher_runtime.github_only_live_inventory import inspect_auth_probe
        from unittest.mock import Mock
        command = Mock(side_effect=[{"status": "ok", "checks": {"token_fetch": True}}, RuntimeError("private sentinel")])
        with self.assertRaisesRegex(ValueError, "INVENTORY_UNVERIFIED_AFTER_AUTH"):
            inspect_auth_probe(command=command)
        self.assertEqual(command.call_count, 2)

    def test_exact_invocation_and_sanitized_failure(self):
        from scripts.kesher_runtime.github_only_live_inventory import auth_probe_main
        from unittest.mock import Mock, patch
        env = {"GITHUB_REPOSITORY": "yanivsa/kesher-website", "GITHUB_REF": "refs/heads/main", "GITHUB_EVENT_NAME": "workflow_dispatch", "GITHUB_WORKFLOW_REF": "yanivsa/kesher-website/.github/workflows/kesher-controller-liveness.yml@refs/heads/main", "GITHUB_JOB": "github_owner_live_inventory", "GITHUB_SHA": "a"*40, "REVIEWED_REVISION": "a"*40}
        command = Mock(side_effect=RuntimeError("private sentinel"))
        with patch("builtins.print") as emit:
            self.assertEqual(auth_probe_main(environ={**env, "REVIEWED_REVISION": "b"*40}, command=command), 2)
            command.assert_not_called()
            self.assertEqual(auth_probe_main(environ=env, command=command), 2)
            self.assertNotIn("private sentinel", str(emit.call_args_list))

    def test_workflow_route_does_not_activate_or_wake(self):
        import yaml
        from pathlib import Path
        wf = yaml.safe_load((Path(__file__).resolve().parents[1]/".github/workflows/kesher-controller-liveness.yml").read_text())
        jobs = wf["jobs"]
        self.assertIn("inputs.route != 'github_only_auth_probe'", jobs["watchdog"]["if"])
        probe = jobs["github_owner_live_inventory"]
        self.assertEqual(probe["permissions"], {"contents": "read", "actions": "read"})
        self.assertNotIn("environment", probe)
        self.assertIn("inputs.reviewed_revision == github.sha", probe["if"])
        steps = {x["name"]: x for x in probe["steps"]}
        self.assertEqual(steps["Diagnose cloud NotebookLM authentication without production effects"]["if"], "${{ inputs.route == 'github_only_auth_probe' }}")
        self.assertEqual(steps["Read-only full external task inventory and existing owner"]["if"], "${{ inputs.route == 'github_only_live' }}")
        self.assertIn("inputs.route == 'github_only_live'", jobs["github_owner_live"]["if"])
        for name, job in jobs.items():
            if name not in ("watchdog", "github_owner_live_inventory"):
                self.assertNotIn("github_only_auth_probe", job["if"])



class PrivateBacklogCloudReadbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_shared_prompt_source_binding_and_fail_closed(self):
        from types import SimpleNamespace as N
        from unittest.mock import AsyncMock
        from scripts.kesher_runtime import private_backlog_cloud_readback as m
        ids=["00000000-0000-0000-0000-%012d" % i for i in range(1,8)]
        body="source body"
        digest=m.sha(body)
        targets=[{"pr":pr,"slug":slug,"slot":"2026-11-30","sha":digest,"normalized":digest,
                  "prompts":{"overview":m.sha("same prompt"),"short":m.sha("short")}}
                 for pr,slug in [(1545,"family"),(1509,"infidelity")]]
        sources=[N(id=ids[i+1],title="private:"+t["slug"]+":"+digest) for i,t in enumerate(targets)]
        async def full(_,sid):
            return N(source_id=sid,title=next(s.title for s in sources if s.id==sid),content=body)
        def video(i,sid,prompt="same prompt"):
            return N(id=ids[i],kind="video",source_ids=(sid,),generation_prompt=prompt,status_str="completed")
        records=[video(3,sources[0].id),video(4,sources[1].id),video(5,sources[0].id,"short")]
        client=N(notebooks=N(list=AsyncMock(return_value=[N(id=ids[0],title=m.TITLE,role=1)])),
                 sources=N(list=AsyncMock(return_value=sources),get_fulltext=AsyncMock(side_effect=full)),
                 artifacts=N(list_with_status=AsyncMock(return_value=N(items=records,is_complete=True,failures=()))))
        current=lambda slug:{"slug":slug,"date":"2026-11-30","content_sha256":digest,"body":body}
        report=await m.inspect(client,targets,current)
        self.assertEqual([x["status"] for x in report["rows"]],["EXACT_COMPLETED_QA_PENDING"]*3+["NO_MATCH_HOLD"])
        self.assertTrue(report["rows"][-1]["prior_uncertain"])
        self.assertEqual(report["rows"][-1]["provider_source_reason"],"PROVIDER_SOURCE_EXACT")
        self.assertEqual(report["rows"][-1]["singleton_source_task_count"],1)
        self.assertEqual(report["rows"][-1]["current_source_reason"],"CURRENT_SOURCE_EXACT")
        self.assertEqual(report["rows"][0]["task_fingerprint"],m.sha(ids[3]))
        self.assertEqual(report["rows"][2]["task_fingerprint"],m.sha(ids[4]))
        self.assertFalse(any(x["generation_authorized"] or x["upload_authorized"] for x in report["rows"]))
        self.assertNotIn(ids[0],str(report))
        records.append(video(6,sources[0].id))
        report=await m.inspect(client,targets,current)
        self.assertEqual(report["rows"][0]["status"],"DUPLICATE_MATCH_HOLD")
        report=await m.inspect(client,targets,lambda slug:{**current(slug),"body":"changed"})
        self.assertTrue(all(x["status"]=="SOURCE_CHANGED_HOLD" for x in report["rows"]))
        self.assertTrue(all(x["current_source_reason"]=="CURRENT_CONTENT_SHA_MISMATCH" for x in report["rows"]))
        client.sources.list.return_value=sources[:1]
        report=await m.inspect(client,targets,current)
        self.assertEqual(report["rows"][-1]["provider_source_reason"],"EXPECTED_TITLE_ABSENT")
        self.assertEqual(report["rows"][-1]["expected_title_count"],0)
        self.assertEqual(report["rows"][-1]["status"],"SOURCE_UNVERIFIED_HOLD")
        client.sources.list.return_value=sources
        client.artifacts.list_with_status.return_value=N(items=records,is_complete=False,failures=())
        with self.assertRaisesRegex(ValueError,"INCOMPLETE_LIST"):
            await m.inspect(client,targets,current)

    def test_full_decode_and_duration_reject_exact_held_bytes(self):
        import json
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace as N
        from unittest.mock import patch
        from scripts.kesher_runtime import private_backlog_cloud_readback as m
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"video.mp4"
            path.write_bytes(b"x"*2048)
            expected=hashlib.sha256(path.read_bytes()).hexdigest()
            probe={"streams":[{"codec_type":"video","codec_name":"h264","width":1080,"height":1920},
                              {"codec_type":"audio","codec_name":"aac"}],"format":{"duration":"75"}}
            with patch.object(m.subprocess,"run",side_effect=[N(stdout=json.dumps(probe)),N(returncode=0)]) as run:
                report=m.technical_media_report(path,"short",expected)
                self.assertNotIn("DURATION_OUTSIDE_TARGET",report["reasons"])
                self.assertIn("DURATION_OUTSIDE_TARGET",report["advisories"])
                self.assertEqual(report["duration_target_seconds"],[45,60])
                self.assertFalse(report["duration_target_met"])
                self.assertFalse(report["duration_within_target"])
                self.assertEqual(report["duration_review_range_seconds"],[45,90])
                self.assertTrue(report["duration_within_review_range"])
                self.assertNotIn("DURATION_OUTSIDE_REVIEW_RANGE",report["reasons"])
                self.assertEqual(report["disposition"],"QUALITY_HOLD")
                self.assertIn("PREVIOUS_EXACT_FILE_QUALITY_HOLD",report["reasons"])
                self.assertTrue(report["full_stream_decode_pass"])
                self.assertFalse(report["publication_authorized"])
                self.assertFalse(report["female_narration_verified"])
                self.assertIn("-xerror",run.call_args_list[1].args[0])
        self.assertEqual(len(m.HELD_BYTES),11)

    def test_overview_duration_review_range_consistent_with_delivery_guard(self):
        from scripts.kesher_e2e_delivery_guard import overview_edit_verified, CANONICAL_NATIVE_OVERVIEW_PIPELINE
        stage={"overview_evidence_required":True,"technical_verified":True,
               "visual_pipeline":CANONICAL_NATIVE_OVERVIEW_PIPELINE,"codec":"h264",
               "width":1280,"height":720,"signature_duration_seconds":3.0,
               "signature_overlay":True,"signature_asset_sha256":"a"*64}
        for duration,expected in [(89.9,False),(90.0,True),(180.0,True),(254.816,True),(300.0,True),(300.1,False)]:
            with self.subTest(duration=duration):
                self.assertEqual(overview_edit_verified({**stage,"content_duration_seconds":duration,
                                                        "duration":duration}),expected)
        self.assertFalse(overview_edit_verified({**stage,"content_duration_seconds":254.816,"duration":250.0}))
        self.assertFalse(overview_edit_verified({**stage,"content_duration_seconds":254.816,"duration":254.816,
                                                 "signature_overlay":False}))

    def test_review_duration_boundary_preserves_all_holds(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace as N
        from scripts.kesher_runtime import private_backlog_cloud_readback as m
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"video.mp4"
            path.write_bytes(b"x"*2048)
            for duration,valid,in_range in [("90",True,True),("90.1",True,False),("0",False,False),("nan",False,False)]:
                with self.subTest(duration=duration):
                    probe={"streams":[{"codec_type":"video","codec_name":"h264","width":720,"height":1280},
                                      {"codec_type":"audio","codec_name":"aac"}],"format":{"duration":duration}}
                    with patch.object(m.subprocess,"run",side_effect=[N(stdout=json.dumps(probe)),N(returncode=0)]):
                        report=m.technical_media_report(path,"short","a"*64)
                    self.assertEqual(report["duration_within_review_range"],in_range)
                    self.assertEqual("INVALID_DURATION" in report["reasons"],not valid)
                    self.assertEqual("DURATION_OUTSIDE_REVIEW_RANGE" in report["reasons"],valid and not in_range)
                    self.assertEqual(report["disposition"],"QUALITY_HOLD")
                    self.assertFalse(report["publication_authorized"])

    def test_original_scope_and_uncertain_prompt(self):
        from scripts.kesher_runtime import private_backlog_cloud_readback as m
        self.assertEqual(len(m.TARGETS),11)
        self.assertEqual(len({t["slug"] for t in m.TARGETS}),11)
        self.assertEqual(next(t for t in m.TARGETS if t["pr"]==1509)["prompts"]["short"],
                         "c48f03f175ddd239351b5d1a26c5fc9b1a63448d309c60d38986b780016a5034")
        self.assertEqual(m.main({}),2)

if __name__ == "__main__":
    unittest.main()
