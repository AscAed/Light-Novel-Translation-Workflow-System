import copy
import unittest

from knowledge_evidence_diagnostics import (
    apply_evidence_review,
    apply_legacy_synthesis_review,
    create_legacy_synthesis_review_template,
    diagnose_synthesis_evidence,
    prepare_evidence_review,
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

    def test_legacy_review_receipt_restores_omission_and_excludes_extra_item(self):
        result = {
            "glossary": [
                {
                    "src": "Alpha",
                    "dst": "A",
                    "info": "",
                    "evidence_ids": ["C0001P00001"],
                },
                {
                    "src": "Unmapped",
                    "dst": "X",
                    "info": "",
                    "evidence_ids": ["C0001P00003"],
                },
            ],
            "summary_claims": [],
            "worldbuilding_claims": [],
            "narrative_voice_claims": [],
        }
        template = create_legacy_synthesis_review_template(
            result,
            self.candidates,
            self.paragraphs,
            run_id="legacy-run",
            request_id="synthesis-R001B0001-retry-0006",
            request_sha256="1" * 64,
            response_sha256="2" * 64,
            legacy_run_prompt_sha256="4" * 64,
            legacy_prompt_sha256="3" * 64,
        )
        receipt = copy.deepcopy(template)
        receipt["status"] = "approved"
        receipt["reviewer"] = {
            "reviewer_id": "local-reviewer",
            "review_id": "recovery-001",
        }
        receipt["reviewed_at_utc"] = "2026-12-01T09:00:00Z"
        receipt["item_decisions"][0].update(
            {
                "decision": "map",
                "candidate_ids": ["B0001-glossary-0001"],
                "evidence_ids": ["C0001P00001"],
                "rationale_code": "candidate_mapping_confirmed",
                "rationale": "The output matches the candidate and cited source.",
            }
        )
        receipt["item_decisions"][1].update(
            {
                "decision": "exclude",
                "rationale_code": "not_supported_by_candidate",
                "rationale": "No eligible candidate supports this output.",
            }
        )
        receipt["missing_glossary_decisions"][0].update(
            {
                "decision": "restore_candidate",
                "candidate_id": "B0001-glossary-0002",
                "evidence_ids": ["C0001P00002"],
                "rationale_code": "evidence_scope_confirmed",
                "rationale": "The selected source belongs to this candidate.",
            }
        )

        recovered = apply_legacy_synthesis_review(
            result,
            self.candidates,
            self.paragraphs,
            receipt,
            run_id="legacy-run",
            request_id="synthesis-R001B0001-retry-0006",
            request_sha256="1" * 64,
            response_sha256="2" * 64,
            legacy_run_prompt_sha256="4" * 64,
            legacy_prompt_sha256="3" * 64,
            synthesis_batch_id="R001B0001",
        )

        self.assertEqual(recovered["status"], "reviewed")
        self.assertEqual(
            [item["src"] for item in recovered["result"]["glossary"]],
            ["Alpha", "Beta"],
        )
        self.assertEqual(
            recovered["units"][1]["input_candidate_ids"],
            ["B0001-glossary-0002"],
        )
        self.assertEqual(len(recovered["excluded_items"]), 1)

    def test_legacy_review_receipt_rejects_stale_or_unmapped_evidence(self):
        template = create_legacy_synthesis_review_template(
            self.result,
            self.candidates,
            self.paragraphs,
            run_id="legacy-run",
            request_id="synthesis-R001B0001-retry-0006",
            request_sha256="1" * 64,
            response_sha256="2" * 64,
            legacy_run_prompt_sha256="4" * 64,
            legacy_prompt_sha256="3" * 64,
        )
        receipt = copy.deepcopy(template)
        receipt["status"] = "approved"
        receipt["reviewer"] = {
            "reviewer_id": "local-reviewer",
            "review_id": "recovery-001",
        }
        receipt["reviewed_at_utc"] = "2026-12-01T09:00:00Z"
        for index, candidate_id in enumerate(
            ("B0001-glossary-0001", "B0001-glossary-0002")
        ):
            receipt["item_decisions"][index].update(
                {
                    "decision": "map",
                    "candidate_ids": [candidate_id],
                    "evidence_ids": [self.candidates[index]["evidence_ids"][0]],
                    "rationale_code": "candidate_mapping_confirmed",
                    "rationale": "The output matches the selected candidate.",
                }
            )
        review_binding = {
            "run_id": "legacy-run",
            "request_id": "synthesis-R001B0001-retry-0006",
            "request_sha256": "1" * 64,
            "response_sha256": "2" * 64,
            "legacy_run_prompt_sha256": "4" * 64,
            "legacy_prompt_sha256": "3" * 64,
            "synthesis_batch_id": "R001B0001",
        }
        malformed_receipts = []
        bad_reason = copy.deepcopy(receipt)
        bad_reason["item_decisions"][0]["rationale_code"] = []
        malformed_receipts.append(bad_reason)
        missing_rationale = copy.deepcopy(receipt)
        missing_rationale["item_decisions"][0]["rationale"] = ""
        malformed_receipts.append(missing_rationale)
        oversized_rationale = copy.deepcopy(receipt)
        oversized_rationale["item_decisions"][0]["rationale"] = "x" * 2001
        malformed_receipts.append(oversized_rationale)
        bad_candidate = copy.deepcopy(receipt)
        bad_candidate["item_decisions"][0]["candidate_ids"] = [[]]
        malformed_receipts.append(bad_candidate)
        for malformed in malformed_receipts:
            with self.subTest(receipt=malformed), self.assertRaises(ValueError):
                apply_legacy_synthesis_review(
                    self.result,
                    self.candidates,
                    self.paragraphs,
                    malformed,
                    **review_binding,
                )
        receipt["binding"]["response_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "stale"):
            apply_legacy_synthesis_review(
                self.result,
                self.candidates,
                self.paragraphs,
                receipt,
                **review_binding,
            )


if __name__ == "__main__":
    unittest.main()
