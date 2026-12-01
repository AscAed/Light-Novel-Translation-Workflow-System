from __future__ import annotations

import csv
import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = ROOT / "tests" / "fixtures" / "gemini_quality_calibration"
PACKET_SCHEMA = "translatorai.synthetic-translation-review-packet.v1"


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class GeminiQualityCalibrationFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.packets = {
            "development": _read_json(FIXTURE_DIR / "development.packet.json"),
            "held_out": _read_json(FIXTURE_DIR / "held-out.packet.json"),
        }
        cls.key = _read_json(FIXTURE_DIR / "answer-key.json")
        cls.development_key = _read_json(
            FIXTURE_DIR / "development.answer-key.json"
        )

    def test_packets_have_disjoint_story_level_splits(self) -> None:
        story_ids = {}
        case_ids = set()
        for split, packet in self.packets.items():
            self.assertEqual(PACKET_SCHEMA, packet["schema"])
            self.assertEqual(split, packet["split"])
            self.assertEqual({"ja", "zh-CN"}, {
                packet["source_language"],
                packet["target_language"],
            })
            self.assertEqual(2, len(packet["cases"]))
            self.assertEqual(
                {"schema", "packet_id", "split", "source_language", "target_language", "cases"},
                set(packet),
            )

            split_stories = {case["story_id"] for case in packet["cases"]}
            self.assertEqual(1, len(split_stories))
            for story_id in split_stories:
                self.assertNotIn(story_id, story_ids)
                story_ids[story_id] = split

            chapter_numbers = []
            for case in packet["cases"]:
                self.assertEqual(
                    {"case_id", "story_id", "chapter_number", "context_ja", "source_ja", "candidate_zh"},
                    set(case),
                )
                self.assertNotIn(case["case_id"], case_ids)
                case_ids.add(case["case_id"])
                chapter_numbers.append(case["chapter_number"])
                self.assertTrue(case["source_ja"].strip())
                self.assertTrue(case["candidate_zh"].strip())
            self.assertEqual([1, 2], chapter_numbers)

        self.assertEqual({"development", "held_out"}, set(story_ids.values()))
    def test_answer_key_anchors_match_packets_and_seed_severe_findings(self) -> None:
        self.assertEqual("translatorai.synthetic-translation-review-key.v1", self.key["schema"])
        self.assertEqual(
            "Synthetic seeded defects for reviewer calibration only; these labels have not been validated by independent reviewers.",
            self.key["notice"],
        )
        self.assertEqual({"schema", "key_id", "notice", "items", "controls"}, set(self.key))

        cases = {
            case["case_id"]: case
            for packet in self.packets.values()
            for case in packet["cases"]
        }
        severities_by_split = {split: [] for split in self.packets}
        for item in self.key["items"]:
            self.assertIn(item["case_id"], cases)
            case = cases[item["case_id"]]
            self.assertIn(item["source_anchor"], case["source_ja"])
            self.assertIn(item["candidate_anchor"], case["candidate_zh"])
            self.assertIn(item["severity"], {"severe", "major", "minor"})
            split = next(
                split for split, packet in self.packets.items()
                if any(row["case_id"] == item["case_id"] for row in packet["cases"])
            )
            severities_by_split[split].append(item["severity"])

        self.assertTrue(all("severe" in severities for severities in severities_by_split.values()))

        for control in self.key["controls"]:
            self.assertIn(control["case_id"], cases)
            case = cases[control["case_id"]]
            self.assertIn(control["source_anchor"], case["source_ja"])
            self.assertIn(control["candidate_anchor"], case["candidate_zh"])

    def test_reviewer_packets_do_not_contain_gold_labels(self) -> None:
        forbidden_fields = {"answer_key", "expected_finding", "severity", "category", "controls"}
        for packet in self.packets.values():
            self.assertTrue(forbidden_fields.isdisjoint(packet))
            for case in packet["cases"]:
                self.assertTrue(forbidden_fields.isdisjoint(case))

    def test_calibration_evaluator_key_contains_development_only_labels(self) -> None:
        self.assertEqual(
            "translatorai.synthetic-translation-review-key.development.v1",
            self.development_key["schema"],
        )
        self.assertEqual("development", self.development_key["split"])
        self.assertTrue(self.development_key["items"])
        development_case_ids = {
            case["case_id"] for case in self.packets["development"]["cases"]
        }
        self.assertTrue(
            all(
                item["case_id"] in development_case_ids
                for item in (
                    self.development_key["items"]
                    + self.development_key["controls"]
                )
            )
        )
        serialized = json.dumps(self.development_key, ensure_ascii=False)
        self.assertNotIn("held-b-", serialized)
        self.assertEqual(
            {
                item["case_id"]
                for item in self.key["items"]
                if item["case_id"].startswith("dev-")
            },
            {item["case_id"] for item in self.development_key["items"]},
        )

    def test_reviewer_form_has_one_blank_row_with_stable_columns(self) -> None:
        with (FIXTURE_DIR / "reviewer-form.csv").open(
            encoding="utf-8", newline=""
        ) as stream:
            rows = list(csv.reader(stream))

        self.assertEqual(2, len(rows))
        self.assertEqual(
            [
                "case_id",
                "reviewer_id",
                "finding_type",
                "category",
                "severity",
                "source_anchor",
                "candidate_anchor",
                "rationale",
                "confidence",
                "adequacy_1_to_5",
                "fluency_1_to_5",
                "voice_1_to_5",
            ],
            rows[0],
        )
        self.assertEqual(len(rows[0]), len(rows[1]))
        self.assertTrue(all(not value for value in rows[1]))


if __name__ == "__main__":
    unittest.main()
