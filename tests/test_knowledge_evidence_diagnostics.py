import copy
import unittest

from knowledge_evidence_diagnostics import (
    apply_evidence_review, diagnose_synthesis_evidence, prepare_evidence_review,
)
from scripts.auto_extract_knowledge import (
    SourceParagraph,
    _validate_full_book_synthesis_result,
)


class KnowledgeEvidenceDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.paragraphs = {
            "C0001P00001": SourceParagraph("C0001P00001", "chapter.md", 1, "Alpha"),
            "C0001P00002": SourceParagraph("C0001P00002", "chapter.md", 2, "Beta"),
            "C0001P00003": SourceParagraph("C0001P00003", "chapter.md", 3, "Gamma"),
        }
        self.candidates = [
            {"candidate_id": "B0001-glossary-0001", "kind": "glossary",
             "src": "Alpha", "dst": "A", "info": "", "evidence_ids": ["C0001P00001"]},
            {"candidate_id": "B0001-glossary-0002", "kind": "glossary",
             "src": "Beta", "dst": "B", "info": "", "evidence_ids": ["C0001P00002"]},
        ]
        self.result = {
            "glossary": [
                {"src": "Alpha", "dst": "A", "info": "", "evidence_ids": ["C1P1"]},
                {"src": "Beta", "dst": "B", "info": "", "evidence_ids": ["C1P2"]},
            ],
            "summary_claims": [], "worldbuilding_claims": [], "narrative_voice_claims": [],
        }

    def test_normalized_ids_are_checked_and_returned_canonically(self):
        units = _validate_full_book_synthesis_result(
            self.result, self.candidates, self.paragraphs, "R001B0001"
        )
        self.assertEqual(units[0]["evidence_ids"], ["C0001P00001"])
        self.assertEqual(diagnose_synthesis_evidence(
            self.result, self.candidates, self.paragraphs
        )["findings"], [])
        self.result["glossary"][0]["evidence_ids"] = ["C1P3"]
        with self.assertRaisesRegex(ValueError, "outside its candidate inputs"):
            _validate_full_book_synthesis_result(
                self.result, self.candidates, self.paragraphs, "R001B0001"
            )

    def test_diagnoses_missing_outside_and_cross_candidate_without_content(self):
        self.result["glossary"][0]["evidence_ids"] = ["C0001P00002"]
        self.result["glossary"][1]["evidence_ids"] = ["C0001P00003"]
        self.result["summary_claims"] = [
            {"text": "PRIVATE", "evidence_ids": []},
            {"text": "PRIVATE", "evidence_ids": ["C9999P99999"]},
        ]
        before = copy.deepcopy(self.result)
        report = diagnose_synthesis_evidence(self.result, self.candidates, self.paragraphs)
        self.assertEqual(self.result, before)
        self.assertEqual(
            {row["issue"] for row in report["findings"]},
            {"outside_related_candidates", "outside_synthesis_input",
             "missing_evidence", "invalid_or_missing_source"},
        )
        self.assertNotIn("PRIVATE", str(report))
        self.assertNotIn("Alpha", str(report))

    def test_hashes_bind_response_candidates_and_source_text(self):
        first = diagnose_synthesis_evidence(self.result, self.candidates, self.paragraphs)
        altered = copy.deepcopy(self.result)
        altered["glossary"][0]["info"] = "changed"
        second = diagnose_synthesis_evidence(altered, self.candidates, self.paragraphs)
        self.assertNotEqual(first["result_sha256"], second["result_sha256"])
        self.assertEqual(first["sources_sha256"], second["sources_sha256"])

    def test_review_mapping_binds_inputs_and_revalidates_without_mutation(self):
        self.result["glossary"][0]["evidence_ids"] = ["C9999P99999"]
        original = copy.deepcopy(self.result)
        packet = prepare_evidence_review(self.result, self.candidates, self.paragraphs)
        decisions = {
            "binding": packet["binding"],
            "items": [{
                "field": "glossary", "index": 0, "decision": "replace",
                "candidate_id": "B0001-glossary-0001",
                "evidence_ids": ["C0001P00001"], "rationale": "source supports term",
            }],
        }
        repaired = apply_evidence_review(
            self.result, self.candidates, self.paragraphs, decisions, "R001B0001"
        )
        self.assertEqual(self.result, original)
        self.assertEqual(repaired["result"]["glossary"][0]["evidence_ids"], ["C0001P00001"])
        changed = copy.deepcopy(self.result)
        changed["glossary"][0]["info"] = "changed"
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            apply_evidence_review(changed, self.candidates, self.paragraphs, decisions, "R001B0001")
        altered_paragraphs = dict(self.paragraphs)
        altered_paragraphs["C0001P00001"] = SourceParagraph(
            "C0001P00001", "chapter.md", 1, "Alpha changed"
        )
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            apply_evidence_review(
                self.result, self.candidates, altered_paragraphs, decisions, "R001B0001"
            )
        decisions["items"][0]["evidence_ids"] = ["C0001P00002"]
        with self.assertRaisesRegex(ValueError, "outside"):
            apply_evidence_review(self.result, self.candidates, self.paragraphs, decisions, "R001B0001")
        decisions["items"][0]["decision"] = "escalated"
        with self.assertRaisesRegex(ValueError, "escalated"):
            apply_evidence_review(self.result, self.candidates, self.paragraphs, decisions, "R001B0001")


if __name__ == "__main__":
    unittest.main()
