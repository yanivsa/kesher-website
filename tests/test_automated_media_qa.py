"""Fail-closed automated media QA tests (owner 2026-12-03 retrospective review policy)."""
from __future__ import annotations

import copy
import hashlib
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from scripts.kesher_runtime.media_worker import (
    AUTOMATED_QA_POLICY,
    AUTOMATED_QA_REVIEWER,
    build_automated_media_qa,
    require_owner_media_quality,
    verify_automated_media_qa,
)
from scripts.kesher_runtime.state import StateInvalid


def _make_png(width: int, height: int, *, seed: int, solid: bool = False) -> bytes:
    """Create a valid minimal RGB PNG with optional distinct pixel variation."""
    rows = bytearray()
    for y in range(height):
        rows.append(0)  # filter type 0
        for x in range(width):
            if solid:
                r = g = b = seed % 256
            else:
                r = (x * 7 + y * 13 + seed * 29) % 256
                g = (x * 11 + y * 5 + seed * 17) % 256
                b = (x * 3 + y * 19 + seed * 41) % 256
            rows.extend((r, g, b))
    raw = zlib.compress(bytes(rows))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", raw) + chunk(b"IEND", b"")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class AutomatedMediaQATests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state_dir = Path(self.temp.name) / "state"
        self.approval_dir = Path(self.temp.name) / "approvals"
        self.state_dir.mkdir()
        self.approval_dir.mkdir()

    def _build_fixture(
        self,
        *,
        kind: str = "overview",
        pitch_hz: float | None = 198.5,
        pitch_passed: bool = True,
        transcript_text: str | None = None,
        frozen_frames: bool = False,
        solid_frame_index: int | None = None,
    ) -> tuple[dict, Path]:
        item_id = f"media-{'a' if kind == 'overview' else 'b'}" + "1" * 22
        slug = "family-gathering-conflict-children"
        canonical_url = f"https://kesher.saharoni.com/blog/{slug}"

        media_bytes = f"fake-mp4-{kind}-bytes".encode("utf-8")
        media_path = self.state_dir / f"{item_id}-final.mp4"
        media_path.write_bytes(media_bytes)

        manifest_bytes = b'{"schema_version":1}'
        manifest_path = self.state_dir / f"{item_id}-manifest.json"
        manifest_path.write_bytes(manifest_bytes)

        sheet_bytes = _make_png(32, 32, seed=99)
        sheet_path = self.state_dir / f"{item_id}-review.png"
        sheet_path.write_bytes(sheet_bytes)

        source_text = (
            "מפגש משפחתי עם ילדים יכול לעורר מתחים וגבולות רגשיים מול סבא וסבתא. "
            "כאשר הורים מתאמים ציפיות מראש ושומרים על תקשורת מכבדת ורגועה, "
            "הילדים מרגישים ביטחון ויציבות גם ברגעים מאתגרים של ויכוח משפחתי."
        )
        source_path = self.state_dir / f"{item_id}-source-he.txt"
        source_path.write_text(source_text + "\n", encoding="utf-8")

        if transcript_text is None:
            if kind == "overview":
                transcript_text = (
                    "שלום וברוכים הבאים לקשר. היום נדבר על מפגש משפחתי עם ילדים ועל האופן שבו "
                    "מתחים וגבולות רגשיים צפים מול סבא וסבתא או קרובי משפחה. "
                    "כאשר הורים מתאמים ציפיות מראש ושומרים על תקשורת מכבדת ורגועה, "
                    "הילדים חווים ביטחון ויציבות גם בתוך ויכוח משפחתי מורכב. "
                    "במדריך המלא באתר תמצאו כלים מעשיים לשיחה רגועה לפני המפגש ואחריו."
                )
            else:
                transcript_text = (
                    "איך מתמודדים עם מתחים וגבולות במפגש משפחתי ליד הילדים? "
                    "מתאמים ציפיות מראש ושומרים על תקשורת רגועה שמעניקה לילדים ביטחון."
                )
        transcript_path = self.state_dir / f"{item_id}-transcript-he.txt"
        transcript_path.write_text(transcript_text + "\n", encoding="utf-8")

        frames_dir = self.state_dir / f"{item_id}-frames"
        frames_dir.mkdir(exist_ok=True)
        frame_sha256: dict[str, str] = {}
        for idx in range(1, 9):
            seed = 1 if frozen_frames else idx * 7
            is_solid = solid_frame_index == idx
            png_bytes = _make_png(32, 32, seed=seed, solid=is_solid)
            frame_path = frames_dir / f"frame-{idx:02d}.png"
            frame_path.write_bytes(png_bytes)
            rel = str(frame_path.relative_to(self.state_dir))
            frame_sha256[rel] = _sha256(png_bytes)

        item = {
            "id": item_id,
            "type": "video_overview" if kind == "overview" else "article_short",
            "status": "pending_review",
            "technical_verified": True,
            "task_id": f"task-{kind}-exact-123",
            "source": {
                "slug": slug,
                "title": "מתחים במפגש משפחתי ליד הילדים",
                "content_sha256": "a" * 64,
                "canonical_url": canonical_url,
                "category": "הדרכת הורים",
            },
            "final_mp4": media_path.name,
            "final_sha256": _sha256(media_bytes),
            "manifest_path": manifest_path.name,
            "manifest_sha256": _sha256(manifest_bytes),
            "transcript_path": transcript_path.name,
            "transcript_sha256": _sha256(transcript_path.read_bytes()),
            "visual_review_path": sheet_path.name,
            "visual_review_sha256": _sha256(sheet_bytes),
            "source_path": source_path.name,
            "source_file_sha256": _sha256(source_path.read_bytes()),
            "frame_sha256": frame_sha256,
            "narration_screening": {
                "passed": pitch_passed,
                "pitch_hz": pitch_hz,
                "message": "ok" if pitch_passed else "failed",
            },
            "youtube_metadata": {
                "title": "מתחים במפגש משפחתי ליד הילדים | קשר",
                "description": f"המאמר המלא באתר קשר: {canonical_url}",
                "tags": ["הדרכת הורים", "משפחה", "גבולות"],
            },
        }
        return item, media_path

    def test_overview_and_short_pass_full_automated_qa_and_gate(self) -> None:
        for kind in ("overview", "short"):
            with self.subTest(kind=kind):
                item, media_path = self._build_fixture(kind=kind)
                receipt, failures = build_automated_media_qa(
                    item, kind, state_dir=self.state_dir, media_path=media_path
                )
                self.assertEqual(failures, [])
                self.assertIsNotNone(receipt)
                assert receipt is not None
                self.assertEqual(receipt["policy"], AUTOMATED_QA_POLICY)
                self.assertEqual(receipt["reviewed_by"], AUTOMATED_QA_REVIEWER)
                self.assertTrue(receipt["narration"]["female_only"])
                self.assertEqual(receipt["narration"]["language"], "he-IL")
                self.assertGreaterEqual(receipt["narration"]["source_keyword_overlap"], 2)

                item["automated_qa"] = receipt
                verified = require_owner_media_quality(item, kind, approval_root=self.approval_dir)
                self.assertEqual(verified["qa_evidence_sha256"], receipt["qa_evidence_sha256"])

    def test_rejects_male_or_inconclusive_voice_pitch(self) -> None:
        for pitch, passed in ((112.0, False), (None, False), (140.0, True)):
            with self.subTest(pitch=pitch, passed=passed):
                item, media_path = self._build_fixture(pitch_hz=pitch, pitch_passed=passed)
                receipt, failures = build_automated_media_qa(
                    item, "overview", state_dir=self.state_dir, media_path=media_path
                )
                self.assertIsNone(receipt)
                self.assertIn("AUTOMATED_QA_VOICE_SCREENING_FAILED", failures)

    def test_rejects_non_hebrew_or_unrelated_transcript(self) -> None:
        english_item, english_media = self._build_fixture(
            transcript_text="This is an English video transcript with almost no Hebrew words at all."
        )
        receipt, failures = build_automated_media_qa(
            english_item, "overview", state_dir=self.state_dir, media_path=english_media
        )
        self.assertIsNone(receipt)
        self.assertTrue(any("TRANSCRIPT" in f for f in failures))

        unrelated_item, unrelated_media = self._build_fixture(
            transcript_text=(
                "מתכון עוגת שוקולד ביתית עם קמח סוכר ביצים וחמאה רכה. "
                "מערבבים בקערה גדולה אופים בתנור חם עשרים דקות ומגישים חם לצד קפה. "
                "אפשר להוסיף אגוזים קצוצים ושוקולד מריר לקבלת מרקם עשיר וטעים במיוחד."
            )
        )
        receipt2, failures2 = build_automated_media_qa(
            unrelated_item, "overview", state_dir=self.state_dir, media_path=unrelated_media
        )
        self.assertIsNone(receipt2)
        self.assertTrue(any("SOURCE_TOPIC_OVERLAP_LOW" in f for f in failures2))

    def test_rejects_frozen_or_blank_frames(self) -> None:
        frozen_item, frozen_media = self._build_fixture(frozen_frames=True)
        receipt, failures = build_automated_media_qa(
            frozen_item, "overview", state_dir=self.state_dir, media_path=frozen_media
        )
        self.assertIsNone(receipt)
        self.assertTrue(any("FROZEN_FRAMES" in f for f in failures))

        blank_item, blank_media = self._build_fixture(solid_frame_index=3)
        receipt2, failures2 = build_automated_media_qa(
            blank_item, "overview", state_dir=self.state_dir, media_path=blank_media
        )
        self.assertIsNone(receipt2)
        self.assertTrue(any("BLANK_FRAME" in f for f in failures2))

    def test_tampered_seal_or_media_hash_fails_closed(self) -> None:
        item, media_path = self._build_fixture(kind="overview")
        receipt, failures = build_automated_media_qa(
            item, "overview", state_dir=self.state_dir, media_path=media_path
        )
        self.assertEqual(failures, [])
        assert receipt is not None
        item["automated_qa"] = receipt

        # Tamper with pitch inside receipt without re-sealing
        tampered = copy.deepcopy(item)
        tampered["automated_qa"]["narration"]["pitch_hz"] = 210.0
        with self.assertRaisesRegex(StateInvalid, "AUTOMATED_QA_SEAL_MISMATCH"):
            verify_automated_media_qa(tampered, "overview")

        # Tamper with final_sha256 on item
        changed_media = copy.deepcopy(item)
        changed_media["final_sha256"] = "f" * 64
        with self.assertRaisesRegex(StateInvalid, "EDITORIAL_QA_EXACT_IDENTITY_MISMATCH"):
            require_owner_media_quality(changed_media, "overview", approval_root=self.approval_dir)

        # Fallback flag must still fail closed
        fallback_item = copy.deepcopy(item)
        fallback_item["final_attempt_fallback"] = True
        with self.assertRaisesRegex(StateInvalid, "FEMALE_NARRATION_QA_PENDING"):
            verify_automated_media_qa(fallback_item, "overview")

    def test_missing_automated_qa_and_owner_file_still_fails_closed(self) -> None:
        item, _ = self._build_fixture(kind="overview")
        with self.assertRaisesRegex(StateInvalid, "EDITORIAL_QA_PENDING"):
            require_owner_media_quality(item, "overview", approval_root=self.approval_dir)


if __name__ == "__main__":
    unittest.main()
