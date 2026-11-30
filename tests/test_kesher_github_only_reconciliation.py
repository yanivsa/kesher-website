import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.kesher_runtime.github_only_reconciliation import (
    LEGACY, OWNER, verify_history, assert_review_snapshot,
)


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.state = {"schema_version": 5, "cycle": "2026-11-08", "status": "pending",
                      "article": {}, "history": [], "updated_at": "a"}
        self.write(LEGACY, self.state)
        self.git("add", LEGACY)
        blob = self.git("rev-parse", ":"+LEGACY)
        self.owner = {"schema_version": 1, "owner": "github-only",
                      "activation": "PROTECTED_VERIFIED", "inventory_complete": True,
                      "epoch": "test", "reviewed_main_sha": "a"*40,
                      "commands": {"x": {"phase": "QA_HOLD"}},
                      "migration_basis": {"legacy_blob_sha": blob, "legacy_cycle": "2026-11-08"},
                      "protected_live": {"legacy_blob_sha": blob, "source_publication_authorized": False,
                                         "single_writer": "github-only", "media_qa_required": True}}
        self.write(OWNER,self.owner)
        self.base = self.commit()

    def git(self,*args):
        return subprocess.check_output(["git","-C",str(self.root),*args],
                                       text=True,stderr=subprocess.PIPE).strip()

    def write(self,path,doc):
        p=self.root/path
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps(doc)+"\n")

    def commit(self):
        self.git("add","-A")
        self.git("commit","-qm","snapshot")
        return self.git("rev-parse","HEAD")

    def report(self,head):
        return verify_history(self.root,baseline_commit=self.base,state_ref=head)

    def test_preserves_intermediate_effect_even_if_endpoint_identical(self):
        change=copy.deepcopy(self.state)
        change["article"]={"status":"complete"}
        self.write(LEGACY,change)
        middle=self.commit()
        self.write(LEGACY,self.state)
        head=self.commit()
        report=self.report(head)
        self.assertEqual(report["transition_count"],2)
        self.assertEqual(report["baseline_blobs"],report["current_blobs"])
        self.assertIn(middle,report["effect_review_commit_ids"])
        self.assertTrue(report["owner_journal_unchanged"])
        self.assertFalse(report["publication_authorized"])
        self.assertFalse(report["rollback"]["reset_ref_allowed"])
        assert_review_snapshot(report,state_ref=head,
            legacy_blob=report["current_blobs"][LEGACY],owner_blob=report["current_blobs"][OWNER])
        with self.assertRaisesRegex(ValueError,"SNAPSHOT_MOVED"):
            assert_review_snapshot(report,state_ref=middle,
                legacy_blob=report["current_blobs"][LEGACY],owner_blob=report["current_blobs"][OWNER])

    def test_owner_intermediate_journal_change_not_hidden(self):
        changed=copy.deepcopy(self.owner)
        changed["commands"]["x"]["phase"]="CLAIMED"
        self.write(OWNER,changed)
        self.commit()
        self.write(OWNER,self.owner)
        report=self.report(self.commit())
        self.assertEqual(report["owner_journal_changes"],2)
        self.assertFalse(report["owner_journal_unchanged"])

    def test_changed_original_basis_and_cycle_refused(self):
        changed=copy.deepcopy(self.owner)
        changed["migration_basis"]["legacy_blob_sha"]="f"*40
        changed["protected_live"]["legacy_blob_sha"]="f"*40
        self.write(OWNER,changed)
        with self.assertRaisesRegex(ValueError,"ORIGINAL_BASIS_CHANGED"):
            self.report(self.commit())

    def test_deleted_state_not_reconstructed(self):
        (self.root/LEGACY).unlink()
        with self.assertRaises((ValueError,subprocess.CalledProcessError)):
            self.report(self.commit())


if __name__=="__main__":
    unittest.main()
