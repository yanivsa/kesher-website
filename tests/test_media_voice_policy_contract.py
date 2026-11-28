from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import kesher_short_pipeline_v4 as short_pipeline
from tests.test_media_provenance_contract import bound_short
from tests.test_kesher_owner_vantage_voice_license import VoiceLicenseGateTests  # Run with existing CI voice-policy suite.


ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "config" / "kesher-production-contract.json"


class MediaVoicePolicyContractTests(unittest.TestCase):
    def test_controller_contract_requires_three_attempts_and_never_male_fallback_for_both_products(self) -> None:
        contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
        policy = contract["video"]["voice_policy"]

        self.assertEqual(policy["preferred_voice"], "female")
        self.assertEqual(policy["female_attempts_before_fallback"], 3)
        self.assertEqual(policy["fallback_voice_after_failed_female_attempts"], "none")
        self.assertEqual(policy["applies_to"], ["video_overview", "short"])
        self.assertTrue(policy["retry_on_detected_male_before_fallback"])
        self.assertFalse(policy["accept_male_on_final_female_attempt"])
        self.assertEqual(policy["final_attempt_failure_action"], "quality_hold_no_upload")
        self.assertTrue(policy["require_full_audio_review"])
        self.assertTrue(policy["stop_voice_retries_after_fallback"])

    def test_fallback_cannot_be_enabled_by_environment(self) -> None:
        from scripts import kesher_final_attempt_fallback as fallback
        import os
        with mock.patch.dict(os.environ, {"KESHER_ENABLE_FALLBACK_PROMOTION": "true"}):
            self.assertFalse(fallback.is_fallback_promotion_enabled())

    def test_inconclusive_short_pitch_preserves_candidate_for_full_audio_review(self) -> None:
        item = bound_short(120.0)
        with tempfile.NamedTemporaryFile(suffix=".mp4") as handle:
            with mock.patch.object(short_pipeline.core, "validate_female_voice",
                                   return_value=(False, None, "Voice pitch analysis inconclusive")):
                failures = short_pipeline.short_technical_failures(item["media"], Path(handle.name), item)
        self.assertNotIn("Voice pitch analysis inconclusive", failures)
        self.assertEqual(item["narration_qa_status"], "QA_PENDING")
        self.assertFalse(item["narration_screening"]["passed"])

    def test_short_runtime_passes_generation_attempt_to_voice_validator(self) -> None:
        item = bound_short(120.0)
        item['fresh_generation_attempt'] = 3
        media = item['media']
        with tempfile.NamedTemporaryFile(suffix=".mp4") as handle:
            video_path = Path(handle.name)
            with mock.patch.object(
                short_pipeline.core,
                "validate_female_voice",
                return_value=(False, 129.0, "male voice rejected"),
            ) as validator:
                failures = short_pipeline.short_technical_failures(media, video_path, item)

        validator.assert_called_once_with(video_path, item)
        self.assertIn("male voice rejected", failures)
        self.assertEqual(item["failure_signature"], "wrong_narrator_gender")


if __name__ == "__main__":
    unittest.main()
