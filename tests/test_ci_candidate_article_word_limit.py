from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
import yaml

from scripts import ci_candidate_article_word_limit as gate


ROOT = Path(__file__).resolve().parents[1]


def candidate(slug: str, count: int, *, date: str = "2026-11-29", managed: bool = True) -> dict:
    return dict(slug=slug, id=slug, date=date, controllerManaged=managed,
                content="<p>" + " ".join(["דוגמה"] * count) + "</p>")


class CandidateArticleWordLimitTests(unittest.TestCase):
    def test_new_article_accepts_exact_contract_endpoints(self):
        for count in (700, 1100):
            with self.subTest(count=count):
                checked, errors = gate.validate_candidates([], [candidate("new-article", count)])
                self.assertEqual((checked, errors), (1, []))

    def test_rejects_new_article_one_word_above_and_below(self):
        for count in (699, 1101):
            with self.subTest(count=count):
                checked, errors = gate.validate_candidates([], [candidate("new-article", count)])
                self.assertEqual(checked, 1)
                self.assertIn(f"{count} words", errors[0])

    def test_historical_main_and_nonmanaged_posts_do_not_block_new_article(self):
        prior = candidate("existing-short", 567, date="2026-11-28")
        prior2 = candidate("old-short", 300, date="2025-10-01")
        legacy = candidate("legacy-unmanaged", 250, managed=False)
        checked, errors = gate.validate_candidates(
            [prior, prior2, legacy], [prior, prior2, legacy, candidate("new-compliant", 950)])
        self.assertEqual((checked, errors), (1, []))

    def test_new_unmanaged_article_cannot_opt_out_of_contract(self):
        checked, errors = gate.validate_candidates([], [candidate("new-unmanaged", 1101, managed=False)])
        self.assertEqual(checked, 1)
        self.assertIn("1101 words", errors[0])

    def test_existing_unmanaged_article_cannot_opt_out_via_two_pr_sequence(self):
        original = candidate("previously-managed", 950)
        metadata_only = dict(original, controllerManaged=False)
        self.assertEqual(gate.validate_candidates([original], [metadata_only]), (0, []))
        edited_later = dict(metadata_only, content=candidate("previously-managed", 1101)["content"])
        checked, errors = gate.validate_candidates([metadata_only], [edited_later])
        self.assertEqual(checked, 1)
        self.assertIn("1101 words", errors[0])

    def test_existing_unmanaged_article_rewrite_is_checked(self):
        existing = candidate("old-unmanaged", 567, managed=False, date="2025-01-01")
        rewritten = candidate("old-unmanaged", 1101, managed=False, date="2025-01-01")
        checked, errors = gate.validate_candidates([existing], [rewritten])
        self.assertEqual(checked, 1)
        self.assertIn("1101 words", errors[0])

    def test_manual_dispatch_of_pr_branch_cannot_certify_verify(self):
        data = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        job = data["jobs"]["verify"]
        self.assertNotIn("if", job, "Skipping whole job can report workflow success")
        refusal = job["steps"][0]
        self.assertEqual(refusal["name"], "Refuse untrusted manual verification of PR branch")
        self.assertEqual(
            refusal["if"],
            "${{ github.event_name == 'workflow_dispatch' && github.ref != 'refs/heads/main' }}",
        )
        self.assertIn("exit 1", refusal["run"])
        status_steps = [step for step in job["steps"]
                        if step.get("name") == "Publish protected verify status for dispatched CI"]
        self.assertEqual(len(status_steps), 1)
        self.assertEqual(
            status_steps[0]["if"],
            "${{ github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main' }}",
        )

    def test_modified_old_managed_post_is_checked_but_untouched_legacy_is_not(self):
        old = candidate("older-managed", 567, date="2026-09-05")
        edited = candidate("older-managed", 1101, date="2026-09-05")
        self.assertEqual(gate.validate_candidates([old], [old]), (0, []))
        checked, errors = gate.validate_candidates([old], [edited])
        self.assertEqual(checked, 1)
        self.assertIn("1101 words", errors[0])

    def test_cannot_bypass_by_stripping_marker_or_backdating(self):
        previously_managed = candidate("previous", 950)
        stripped = candidate("previous", 1101, managed=False, date="2025-01-01")
        checked, errors = gate.validate_candidates([previously_managed], [stripped])
        self.assertEqual(checked, 1)
        self.assertIn("1101 words", errors[0])
        backdated_new = candidate("new-backdated", 1101, date="2020-01-01")
        checked, errors = gate.validate_candidates([], [backdated_new])
        self.assertEqual(checked, 1)
        self.assertIn("1101 words", errors[0])

    def test_edited_content_fails_but_metadata_only_edits_do_not(self):
        base = candidate("prior", 990)
        new = candidate("prior", 1102)
        self.assertEqual(gate.validate_candidates([base], [new])[0], 1)
        self.assertIn("1102 words", gate.validate_candidates([base], [new])[1][0])
        metadata = dict(base, imageAlt="new photo description")
        self.assertEqual(gate.validate_candidates([base], [metadata]), (0, []))

    def test_checks_all_new_articles_not_just_latest_slot(self):
        rows = [candidate("one", 901, date="2026-11-28"),
                candidate("two", 1101, date="2026-11-29")]
        checked, errors = gate.validate_candidates([], rows)
        self.assertEqual(checked, 2)
        self.assertEqual(len(errors), 1)
        self.assertIn("two", errors[0])

    def test_duplicate_identity_rejected(self):
        with self.assertRaisesRegex(ValueError, "DUPLICATED"):
            gate.validate_candidates([], [candidate("same", 800), candidate("same", 850)])

    def test_different_slugs_cannot_claim_same_id(self):
        first = candidate("slug-a", 800)
        second = dict(candidate("slug-b", 800), id="slug-a")
        with self.assertRaisesRegex(ValueError, "DUPLICATED"):
            gate.validate_candidates([], [first, second])

    def test_invalid_new_article_body_fails_closed(self):
        invalid = dict(candidate("invalid", 800), content=None)
        checked, errors = gate.validate_candidates([], [invalid])
        self.assertEqual(checked, 1)
        self.assertIn("must be an HTML string", errors[0])

    def test_word_count_matches_protected_article_validator(self):
        spec = importlib.util.spec_from_file_location(
            "kesher_protected_article_validator",
            ROOT / ".github/scripts/validate-article-pr.py")
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for html in ("<p>שלום &amp; עולם</p>", "<h3>דוגמה</h3><p>טקסט  שני</p>", ""):
            self.assertEqual(gate.protected_word_count(html), module.word_count(html))

    def test_bad_sha_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "INVALID_GIT_SHA"):
            gate.read_posts_at("not-a-sha")


if __name__ == "__main__":
    unittest.main()
