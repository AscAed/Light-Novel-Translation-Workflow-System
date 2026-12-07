import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from knowledge_evidence_scope import (
    synthesis_contract_record,
    validate_synthesis_scope,
    verify_synthesis_recovery_receipt,
)
from knowledge_evidence_diagnostics import (
    apply_legacy_synthesis_review,
    create_legacy_synthesis_review_template,
)
from scripts.auto_extract_knowledge import (
    SourceParagraph,
    _FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT,
    _FULL_BOOK_SYSTEM_PROMPT,
    _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT,
)


class EvidenceScopeTests(unittest.TestCase):
    def setUp(self):
        self.paragraphs = {
            f"C0001P{index:05d}": SourceParagraph(
                f"C0001P{index:05d}", "chapter.md", index, text
            )
            for index, text in enumerate(("Alpha", "Alpha again", "Other"), 1)
        }
        self.candidates = [
            {"candidate_id": "B0001-glossary-0001", "kind": "glossary",
             "src": "Alpha", "dst": "A", "info": "",
             "evidence_ids": ["C0001P00001"]},
            {"candidate_id": "B0002-glossary-0001", "kind": "glossary",
             "src": "Alpha", "dst": "A", "info": "",
             "evidence_ids": ["C0001P00002"]},
            {"candidate_id": "B0001-summary-0001", "kind": "claim",
             "category": "summary", "text": "summary",
             "evidence_ids": ["C0001P00003"]},
        ]
        self.result = {
            "glossary": [{"src": "Alpha", "dst": "A", "info": "",
                          "evidence_ids": ["C1P1", "C1P2"],
                          "candidate_ids": ["B0001-glossary-0001", "B0002-glossary-0001"]}],
            "summary_claims": [{"text": "summary", "evidence_ids": ["C1P3"],
                                "candidate_ids": ["B0001-summary-0001"]}],
            "worldbuilding_claims": [], "narrative_voice_claims": [],
        }

    def validate(self, result=None, candidates=None):
        return validate_synthesis_scope(
            result if result is not None else self.result,
            candidates if candidates is not None else self.candidates,
            self.paragraphs, "R001B0001"
        )

    def test_multiple_referenced_candidates_and_canonical_ids(self):
        original = copy.deepcopy(self.result)
        units = self.validate()
        self.assertEqual(units[0]["evidence_ids"], ["C0001P00001", "C0001P00002"])
        self.assertEqual(units[0]["input_candidate_ids"], original["glossary"][0]["candidate_ids"])
        self.assertEqual(self.result, original)

    def test_missing_or_ambiguous_candidate_references_rejected(self):
        for refs in ([], ["unknown"], ["B0001-glossary-0001"] * 2):
            result = copy.deepcopy(self.result)
            result["glossary"][0]["candidate_ids"] = refs
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                self.validate(result)
        result = copy.deepcopy(self.result)
        del result["glossary"][0]["candidate_ids"]
        with self.assertRaisesRegex(ValueError, "explicit candidate"):
            self.validate(result)

    def test_evidence_from_unselected_candidate_is_not_allowed(self):
        result = copy.deepcopy(self.result)
        result["glossary"][0]["candidate_ids"] = ["B0001-glossary-0001"]
        with self.assertRaisesRegex(ValueError, "outside referenced"):
            self.validate(result)
        result = copy.deepcopy(self.result)
        result["glossary"][0]["evidence_ids"] = ["C1P1", "C1P3"]
        with self.assertRaisesRegex(ValueError, "outside referenced"):
            self.validate(result)

    def test_candidate_must_match_term_translation_and_category(self):
        result = copy.deepcopy(self.result)
        result["glossary"][0]["candidate_ids"] = ["B0001-summary-0001"]
        with self.assertRaisesRegex(ValueError, "Glossary candidate"):
            self.validate(result)
        result = copy.deepcopy(self.result)
        result["summary_claims"][0]["candidate_ids"] = ["B0001-glossary-0001"]
        with self.assertRaisesRegex(ValueError, "Claim candidate"):
            self.validate(result)

    def test_duplicate_candidates_and_unknown_source_fail(self):
        with self.assertRaisesRegex(ValueError, "unique"):
            self.validate(candidates=self.candidates + [self.candidates[0]])
        result = copy.deepcopy(self.result)
        result["summary_claims"][0]["evidence_ids"] = ["C9999P1"]
        with self.assertRaises(ValueError):
            self.validate(result)

    def test_every_selected_candidate_must_contribute_evidence(self):
        result = copy.deepcopy(self.result)
        result["glossary"][0]["evidence_ids"] = ["C1P1"]
        with self.assertRaisesRegex(ValueError, "outside referenced"):
            self.validate(result)

    def test_candidate_ids_must_belong_to_this_batch(self):
        candidates = self.candidates[1:]
        with self.assertRaisesRegex(ValueError, "candidate references"):
            self.validate(candidates=candidates)

    def test_legacy_shape_and_duplicate_evidence_are_rejected(self):
        result = copy.deepcopy(self.result)
        del result["summary_claims"][0]["candidate_ids"]
        with self.assertRaisesRegex(ValueError, "explicit candidate"):
            self.validate(result)
        result = copy.deepcopy(self.result)
        result["glossary"][0]["evidence_ids"] = ["C1P1", "C0001P00001"]
        with self.assertRaises(ValueError):
            self.validate(result)

    def test_candidate_source_evidence_must_be_canonical(self):
        candidates = copy.deepcopy(self.candidates)
        candidates[0]["evidence_ids"] = ["C1P1"]
        with self.assertRaisesRegex(ValueError, "canonical"):
            self.validate(candidates=candidates)

    def _legacy_receipt_fixture(
        self,
        receipt_mutator=None,
        *,
        legacy_glossary_candidate_ids=False,
    ):
        paragraphs = {
            **self.paragraphs,
            "C0001P00002": SourceParagraph(
                "C0001P00002", "chapter.md", 2, "Beta"
            ),
            "C0001P00004": SourceParagraph(
                "C0001P00004", "chapter.md", 4, "Gamma"
            ),
        }
        result = {
            "glossary": [
                {"src": "Alpha", "dst": "A", "info": "",
                 "evidence_ids": ["C0001P00001"]},
                {"src": "Beta", "dst": "B", "info": "",
                 "evidence_ids": ["C0001P00002"]},
            ],
            "summary_claims": [
                {"text": "Summary", "evidence_ids": ["C0001P00003"]},
            ],
            "worldbuilding_claims": [],
            "narrative_voice_claims": [],
        }
        alpha_candidate_id = (
            "C0001P00001-glossary-0001"
            if legacy_glossary_candidate_ids
            else "B0001-glossary-0001"
        )
        alpha_alternate_candidate_id = (
            "C0001P00002-glossary-0004"
            if legacy_glossary_candidate_ids
            else "B0002-glossary-0001"
        )
        beta_candidate_id = (
            "C0001P00002-glossary-0002"
            if legacy_glossary_candidate_ids
            else "B0001-glossary-0002"
        )
        gamma_candidate_id = (
            "C0001P00004-glossary-0003"
            if legacy_glossary_candidate_ids
            else "B0001-glossary-0003"
        )
        candidates = [
            {"candidate_id": alpha_candidate_id, "kind": "glossary",
             "src": "Alpha", "dst": "A", "info": "",
             "evidence_ids": ["C0001P00001"]},
            {"candidate_id": alpha_alternate_candidate_id, "kind": "glossary",
             "src": "Alpha", "dst": "A", "info": "",
             "evidence_ids": ["C0001P00002"]},
            {"candidate_id": beta_candidate_id, "kind": "glossary",
             "src": "Beta", "dst": "B", "info": "",
             "evidence_ids": ["C0001P00002"]},
            {"candidate_id": gamma_candidate_id, "kind": "glossary",
             "src": "Gamma", "dst": "G", "info": "",
             "evidence_ids": ["C0001P00004"]},
            {"candidate_id": "B0001-summary-0001", "kind": "claim",
             "category": "summary", "text": "Summary",
             "evidence_ids": ["C0001P00003"]},
        ]
        request_id = "synthesis-R001B0001-retry-0006"
        request_sha256 = "1" * 64
        response_sha256 = "2" * 64
        legacy_run_prompt_sha256 = hashlib.sha256(
            (
                _FULL_BOOK_SYSTEM_PROMPT
                + _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT
            ).encode("utf-8")
        ).hexdigest()
        legacy_prompt_sha256 = hashlib.sha256(
            _LEGACY_FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT.encode("utf-8")
        ).hexdigest()
        receipt = create_legacy_synthesis_review_template(
            result,
            candidates,
            paragraphs,
            run_id="legacy-run",
            request_id=request_id,
            request_sha256=request_sha256,
            response_sha256=response_sha256,
            legacy_run_prompt_sha256=legacy_run_prompt_sha256,
            legacy_prompt_sha256=legacy_prompt_sha256,
        )
        receipt["status"] = "approved"
        receipt["reviewer"] = {
            "reviewer_id": "local-reviewer",
            "review_id": "recovery-001",
        }
        receipt["reviewed_at_utc"] = "2026-12-01T09:00:00Z"
        for decision, candidate_id, evidence_id in zip(
            receipt["item_decisions"],
            (
                alpha_candidate_id,
                beta_candidate_id,
                "B0001-summary-0001",
            ),
            ("C0001P00001", "C0001P00002", "C0001P00003"),
        ):
            decision.update(
                {
                    "decision": "map",
                    "candidate_ids": [candidate_id],
                    "evidence_ids": [evidence_id],
                    "rationale_code": "candidate_mapping_confirmed",
                    "rationale": "The output matches the candidate and source.",
                }
            )
        receipt["missing_glossary_decisions"][0].update(
            {
                "decision": "restore_candidate",
                "candidate_id": gamma_candidate_id,
                "evidence_ids": ["C0001P00004"],
                "rationale_code": "evidence_scope_confirmed",
                "rationale": "The source evidence belongs to this candidate.",
            }
        )
        recovery = apply_legacy_synthesis_review(
            result,
            candidates,
            paragraphs,
            receipt,
            run_id="legacy-run",
            request_id=request_id,
            request_sha256=request_sha256,
            response_sha256=response_sha256,
            legacy_run_prompt_sha256=legacy_run_prompt_sha256,
            legacy_prompt_sha256=legacy_prompt_sha256,
            synthesis_batch_id="R001B0001",
        )
        if receipt_mutator is not None:
            receipt_mutator(receipt)
        raw_receipt = json.dumps(
            receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        receipt_sha256 = hashlib.sha256(raw_receipt).hexdigest()
        request_record = {
            "request_id": request_id,
            "request_sha256": request_sha256,
            "response_sha256": response_sha256,
            "contract_version": 1,
            "prompt_version": "candidate-lineage-v1",
        }
        output_lineage = [
            {
                "candidate_id": item["candidate_id"],
                "input_candidate_ids": item["input_candidate_ids"],
                "source_candidate_ids": sorted(
                    set(item["input_candidate_ids"])
                ),
                "evidence_ids": item["evidence_ids"],
            }
            for item in recovery["units"]
        ]
        batch = {
            "batch_id": "R001B0001",
            "request_id": request_id,
            "supersedes_request_id": "synthesis-R001B0001-retry-0005",
            "request_sha256": request_sha256,
            "response_sha256": response_sha256,
            "synthesis_evidence_contract_version": 1,
            "synthesis_prompt_version": "candidate-lineage-v1",
            "input_candidate_ids": [
                item["candidate_id"] for item in candidates
            ],
            "output_candidate_ids": [
                item["candidate_id"] for item in recovery["units"]
            ],
            "output_candidate_lineage": output_lineage,
            "estimated_input_tokens": 100,
            "reported_prompt_tokens": 100,
            "user_message_characters": 100,
            "user_message_sha256": "3" * 64,
        }
        prompt_sha256 = hashlib.sha256(
            _FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT.encode("utf-8")
        ).hexdigest()
        provenance = {
            "batch_candidate_evidence": [
                {
                    "candidate_id": item["candidate_id"],
                    "evidence_ids": item["evidence_ids"],
                }
                for item in candidates
            ],
            "token_budget": {
                "synthesis_status": "completed",
                "synthesis_provider_call_count": 1,
                "synthesis_rounds": [
                    {
                        "round": 1,
                        "input_candidate_count": len(candidates),
                        "output_candidate_count": len(recovery["units"]),
                        "provider_call_count": 1,
                        "batches": [batch],
                    }
                ],
            },
        }
        provenance["synthesis_evidence_contract"] = synthesis_contract_record(
            status="legacy_response_reviewed",
            prompt_sha256=prompt_sha256,
            request_records=[request_record],
            candidate_lineage=output_lineage,
            recovery_receipt_sha256=receipt_sha256,
            recovery_receipt_filename="recovery-receipt.json",
            recovery_result_sha256=receipt["binding"]["result_sha256"],
            recovery_candidates_sha256=receipt["binding"]["candidates_sha256"],
            recovery_sources_sha256=receipt["binding"]["sources_sha256"],
            legacy_run_id="legacy-run",
            legacy_run_prompt_sha256=legacy_run_prompt_sha256,
            legacy_prompt_sha256=legacy_prompt_sha256,
            legacy_request_sha256=request_sha256,
            legacy_response_sha256=response_sha256,
        )
        temp_dir = tempfile.TemporaryDirectory()
        Path(temp_dir.name, "recovery-receipt.json").write_bytes(raw_receipt)
        return temp_dir, provenance, receipt, raw_receipt

    def test_legacy_recovery_receipt_accepts_category_local_indexes(self):
        temp_dir, provenance, _, _ = self._legacy_receipt_fixture()
        self.addCleanup(temp_dir.cleanup)
        self.assertIsNotNone(
            verify_synthesis_recovery_receipt(temp_dir.name, provenance)
        )

    def test_legacy_recovery_receipt_accepts_source_derived_glossary_ids(self):
        temp_dir, provenance, _, _ = self._legacy_receipt_fixture(
            legacy_glossary_candidate_ids=True
        )
        self.addCleanup(temp_dir.cleanup)
        self.assertIsNotNone(
            verify_synthesis_recovery_receipt(temp_dir.name, provenance)
        )

    def test_legacy_recovery_receipt_allows_omitted_unique_suggestion(self):
        temp_dir, provenance, _, _ = self._legacy_receipt_fixture(
            lambda value: value["item_decisions"][1].update(
                {"suggested_candidate_ids": []}
            )
        )
        self.addCleanup(temp_dir.cleanup)
        self.assertIsNotNone(
            verify_synthesis_recovery_receipt(temp_dir.name, provenance)
        )

    def test_legacy_recovery_receipt_rejects_false_suggestion(self):
        temp_dir, provenance, _, _ = self._legacy_receipt_fixture(
            lambda value: value["item_decisions"][0].update(
                {
                    "suggested_candidate_ids": [
                        value["item_decisions"][0]["eligible_candidate_ids"][1]
                    ]
                }
            )
        )
        self.addCleanup(temp_dir.cleanup)
        with self.assertRaisesRegex(ValueError, "suggestion is inconsistent"):
            verify_synthesis_recovery_receipt(temp_dir.name, provenance)

    def test_legacy_recovery_receipt_rejects_evidence_outside_selected_candidate(self):
        temp_dir, provenance, receipt, _ = self._legacy_receipt_fixture(
            lambda value: value["item_decisions"][0].update(
                {"evidence_ids": ["C0001P00002"]}
            )
        )
        self.addCleanup(temp_dir.cleanup)
        raw_receipt = json.dumps(
            receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        Path(temp_dir.name, "recovery-receipt.json").write_bytes(raw_receipt)
        provenance["synthesis_evidence_contract"][
            "recovery_receipt_sha256"
        ] = hashlib.sha256(raw_receipt).hexdigest()
        with self.assertRaisesRegex(ValueError, "outside candidates"):
            verify_synthesis_recovery_receipt(temp_dir.name, provenance)

    def test_legacy_recovery_receipt_requires_decision_rationale(self):
        temp_dir, provenance, receipt, _ = self._legacy_receipt_fixture(
            lambda value: value["item_decisions"][0].update({"rationale": ""})
        )
        self.addCleanup(temp_dir.cleanup)
        raw_receipt = json.dumps(
            receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        Path(temp_dir.name, "recovery-receipt.json").write_bytes(raw_receipt)
        provenance["synthesis_evidence_contract"][
            "recovery_receipt_sha256"
        ] = hashlib.sha256(raw_receipt).hexdigest()
        with self.assertRaisesRegex(ValueError, "decision is invalid"):
            verify_synthesis_recovery_receipt(temp_dir.name, provenance)


if __name__ == "__main__":
    unittest.main()
