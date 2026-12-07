import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.auto_extract_knowledge import _FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT
from knowledge_evidence_scope import synthesis_evidence_contract_sha256
from scripts.apply_story_summary_review import main
from source_ingestion import (
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
)
from knowledge_cost_budget import estimate_knowledge_cost_budget
from story_summary_review import (
    _validate_claim_evidence_records,
    _validate_claim_evidence_text,
    _validate_synthesis_batch_policy,
    _validate_summary_provenance,
    create_summary_review_template,
    load_reviewed_story_summary,
    publish_reviewed_summary,
    verify_summary_sources,
)
from utils import read_relative_text


class StorySummaryReviewTests(unittest.TestCase):
    def test_synthesis_batch_policy_requires_known_version_and_bounded_limit(self):
        self.assertFalse(_validate_synthesis_batch_policy({}))
        self.assertTrue(
            _validate_synthesis_batch_policy(
                {
                    "synthesis_batch_policy_version": "candidate-cap-v1",
                    "synthesis_max_candidates_per_request": 1,
                }
            )
        )
        for policy in (
            {
                "synthesis_batch_policy_version": "candidate-cap-v1",
            },
            {
                "synthesis_batch_policy_version": "unknown",
                "synthesis_max_candidates_per_request": 4,
            },
            {
                "synthesis_batch_policy_version": "candidate-cap-v1",
                "synthesis_max_candidates_per_request": True,
            },
            {
                "synthesis_batch_policy_version": "candidate-cap-v1",
                "synthesis_max_candidates_per_request": 33,
            },
        ):
            with self.subTest(policy=policy), self.assertRaisesRegex(
                ValueError, "batch policy"
            ):
                _validate_synthesis_batch_policy(policy)

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.knowledge_root = self.root / "Knowledge"
        self.source_root = self.root / "source"
        self.archive_root = self.root / "archive"
        self.knowledge_root.mkdir()
        self.source_root.mkdir()
        self.archive_root.mkdir()
        self.source_file = self.source_root / "chapter.txt"
        self.source_file.write_text(
            "Synthetic source text.\r\n\r\nSecond paragraph.\r\n",
            encoding="utf-8",
            newline="",
        )
        self.artifact = self._collect_and_materialize()
        self.summary_bytes = (
            "# Story Summary (Draft)\n\nSynthetic plot summary.\n"
        ).encode("utf-8")
        self.provenance = {
            "schema_version": 1,
            "artifact_status": "complete",
            "source_files": [
                {
                    "filename": self.artifact["relative_path"],
                    "source_sha256": hashlib.sha256(
                        read_relative_text(
                            str(self.archive_root),
                            self.artifact["relative_path"],
                        ).encode("utf-8")
                    ).hexdigest(),
                    "source_version_id": self.artifact["version_id"],
                }
            ],
            "summary_source_chapters": [self.artifact["relative_path"]],
        }
        self.provenance_bytes = json.dumps(
            self.provenance, ensure_ascii=False, indent=2
        ).encode("utf-8")
        (self.knowledge_root / "STORY_SUMMARY_draft.md").write_bytes(
            self.summary_bytes
        )
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_bytes(
            self.provenance_bytes
        )
        self.template_path = self.knowledge_root / "summary-review.json"
        self.output_path = self.knowledge_root / "STORY_SUMMARY_reviewed.json"

    def tearDown(self):
        self.temp_dir.cleanup()

    def _collect_and_materialize(self, checkpoint="checkpoint.json"):
        adapter = LocalFileAdapter(
            self.source_root,
            [
                LocalEpisodeFile(
                    EpisodeMetadata("episode-1", "Synthetic episode", 1),
                    "chapter.txt",
                )
            ],
        )
        collect_source(
            adapter,
            root=self.archive_root,
            work_id="synthetic-work",
            checkpoint_relative_path=checkpoint,
        )
        return materialize_episode_markdown(
            self.archive_root,
            work_id="synthetic-work",
            episode_id="episode-1",
        )

    def _create_template(self):
        return create_summary_review_template(
            str(self.knowledge_root),
            self.template_path.name,
        )

    def _complete_receipt(self, decision="approved"):
        template = json.loads(self.template_path.read_text(encoding="utf-8"))
        template["reviewer"] = {
            "provider_id": "synthetic-reviewer",
            "model_id": "fixture-v1",
            "review_id": "summary-review-001",
        }
        template["reviewed_at_utc"] = "2026-11-15T00:00:00Z"
        template["decision"] = decision
        template["rationale"] = f"Synthetic review decision: {decision}."
        self.template_path.write_text(
            json.dumps(template, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _publish(
        self,
        output_filename=None,
        *,
        source_input_root=None,
        source_input_map=None,
    ):
        return publish_reviewed_summary(
            str(self.knowledge_root),
            str(self.archive_root),
            "source_manifest.json",
            self.template_path.name,
            output_filename or self.output_path.name,
            source_input_root=source_input_root,
            source_input_map=source_input_map,
        )

    def _load(self, *, source_input_root=None):
        return load_reviewed_story_summary(
            str(self.output_path),
            str(self.archive_root),
            "source_manifest.json",
            source_input_root=source_input_root,
        )

    def test_template_binds_candidates_and_starts_pending(self):
        result = self._create_template()
        template = json.loads(self.template_path.read_text(encoding="utf-8"))

        self.assertEqual(result["source_count"], 1)
        self.assertEqual(
            template["candidate_summary_sha256"],
            hashlib.sha256(self.summary_bytes).hexdigest(),
        )
        self.assertEqual(
            template["candidate_provenance_sha256"],
            hashlib.sha256(self.provenance_bytes).hexdigest(),
        )
        self.assertEqual(
            result["output_sha256"],
            hashlib.sha256(self.template_path.read_bytes()).hexdigest(),
        )
        self.assertEqual(template["decision"], "pending")
        self.assertNotIn(
            "Synthetic source text.",
            json.dumps(template, ensure_ascii=False),
        )

    def test_claim_evidence_compares_crlf_and_lf_equivalently(self):
        _validate_claim_evidence_text(
            {"claim_evidence": [{"claim_text": "First\r\nSecond"}]},
            "First\nSecond",
        )

    def test_claim_evidence_record_limit_matches_shared_contract(self):
        paragraph_locations = {
            f"C0001P{index:05d}": ("chapter.md", index)
            for index in range(1, 102)
        }
        source_ids = list(paragraph_locations)
        record = {
            "claim_id": "B0001-summary-0001",
            "category": "summary",
            "batch_id": "B0001",
            "claim_text": "Synthetic summary claim.",
            "claim_sha256": hashlib.sha256(
                b"Synthetic summary claim."
            ).hexdigest(),
            "evidence": [
                {
                    "source_id": source_id,
                    "filename": "chapter.md",
                    "paragraph_index": index,
                }
                for index, source_id in enumerate(source_ids[:100], start=1)
            ],
        }

        validated = _validate_claim_evidence_records(
            [record],
            paragraph_locations=paragraph_locations,
            source_ids_by_batch={"B0001": set(source_ids)},
            allowed_batch_ids={"B0001"},
        )
        self.assertEqual(len(validated[0]["evidence"]), 100)

        record["evidence"].append(
            {
                "source_id": source_ids[100],
                "filename": "chapter.md",
                "paragraph_index": 101,
            }
        )
        with self.assertRaisesRegex(ValueError, "invalid claim locations"):
            _validate_claim_evidence_records(
                [record],
                paragraph_locations=paragraph_locations,
                source_ids_by_batch={"B0001": set(source_ids)},
                allowed_batch_ids={"B0001"},
            )

    def test_full_book_paragraph_count_must_match_source(self):
        source = {
            **self.provenance["source_files"][0],
            "included_paragraph_count": 1,
        }
        provenance = {
            "source_files": [source],
            "summary_source_chapters": [source["filename"]],
            "input_coverage": {
                "scope": "all_configured_chapters",
                "complete_for_configured_chapters": True,
                "configured_chapter_count": 1,
                "included_chapter_count": 1,
                "input_characters": 100,
                "input_character_limit": 500,
            },
        }

        with self.assertRaisesRegex(ValueError, "paragraph coverage"):
            verify_summary_sources(
                str(self.archive_root),
                "source_manifest.json",
                provenance,
            )

    def test_template_mode_does_not_require_current_source_files(self):
        self.source_file.unlink()

        self._create_template()

        self.assertTrue(self.template_path.is_file())

    def test_template_accepts_full_book_source_coverage(self):
        provenance = dict(self.provenance)
        provenance["source_files"] = [
            {
                **self.provenance["source_files"][0],
                "filename": f"chapter-{index}.md",
                "source_version_id": f"version-{index}",
            }
            for index in range(1, 89)
        ]
        provenance["summary_source_chapters"] = [
            item["filename"] for item in provenance["source_files"]
        ]
        provenance["input_coverage"] = {
            "scope": "all_configured_chapters",
            "complete_for_configured_chapters": True,
            "configured_chapter_count": 88,
            "included_chapter_count": 88,
            "input_characters": 100,
            "input_character_limit": 500,
        }
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False),
            encoding="utf-8",
        )

        result = self._create_template()

        self.assertEqual(result["source_count"], 88)

    def test_template_rejects_incomplete_full_book_coverage(self):
        provenance = dict(self.provenance)
        provenance["input_coverage"] = {
            "scope": "all_configured_chapters",
            "complete_for_configured_chapters": True,
            "configured_chapter_count": 2,
            "included_chapter_count": 1,
            "input_characters": 100,
            "input_character_limit": 500,
        }
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False),
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "incomplete full-book coverage"):
            self._create_template()

    def test_token_batch_claim_evidence_survives_summary_approval(self):
        provenance = json.loads(
            (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        source_filename = self.artifact["relative_path"]
        provenance["source_files"][0]["source_index"] = 1
        provenance["source_files"][0]["included_paragraph_count"] = 2
        provenance["input_coverage"] = {
            "scope": "all_configured_chapters",
            "complete_for_configured_chapters": True,
            "configured_chapter_count": 1,
            "included_chapter_count": 1,
            "input_characters": 100,
            "input_character_limit": 500,
        }
        provenance["producer"] = {
            "script": "scripts/auto_extract_knowledge.py",
            "provider_id": "pool-main",
            "model": "gemini-3.6-flash",
        }
        provenance["token_budget"] = {
            "tokenizer_sha256": "a" * 64,
            "tokenizer_compatibility": "approximate",
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_artifact_id": (
                "google/gemma-4-E4B-it@4ecc2ba63bcac23ba4a767fc87025b1450f84c9c/"
                "tokenizer.json#sha256=91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc"
            ),
            "tokenizer_approximation_opt_in": True,
            "context_window_tokens": 4096,
            "model_max_input_tokens": 1500,
            "max_output_tokens_per_request": 512,
            "safety_margin_tokens": 256,
            "message_overhead_tokens": 32,
            "max_input_tokens_per_request": 1244,
            "max_provider_calls": 10,
            "provider_cost_estimate": estimate_knowledge_cost_budget(
                cost_unit="USD",
                input_price_per_million_tokens=0.5,
                output_price_per_million_tokens=2,
                max_estimated_cost=1,
                max_input_tokens_per_request=1244,
                max_output_tokens_per_request=512,
                max_provider_calls=10,
            ),
            "provider_call_count": 1,
            "total_estimated_input_tokens": 100,
            "batches": [
                {
                    "batch_id": "B0001",
                    "source_ids": ["C0001P00001", "C0001P00002"],
                    "estimated_input_tokens": 100,
                    "reported_prompt_tokens": None,
                    "user_message_characters": 100,
                    "user_message_sha256": "b" * 64,
                    "response_sha256": "c" * 64,
                }
            ],
        }
        provenance["claim_evidence"] = [
            {
                "claim_id": "B0001-summary-0001",
                "category": "summary",
                "batch_id": "B0001",
                "claim_text": "Synthetic plot summary.",
                "claim_sha256": hashlib.sha256(
                    b"Synthetic plot summary."
                ).hexdigest(),
                "evidence": [
                    {
                        "source_id": "C0001P00001",
                        "filename": source_filename,
                        "paragraph_index": 1,
                    }
                ],
            }
        ]
        provenance["batch_excluded_candidates"] = [
            {
                "candidate_id": "B0001-glossary-rejected-0001",
                "batch_id": "B0001",
                "kind": "glossary",
                "rejection_code": "term_absent_from_cited_evidence",
                "src": "Absent synthetic term",
                "dst": "Absent synthetic translation",
                "info": "Synthetic rejected candidate",
                "evidence": [
                    {
                        "source_id": "C0001P00002",
                        "filename": source_filename,
                        "paragraph_index": 2,
                    }
                ],
            }
        ]
        input_only_provenance = copy.deepcopy(provenance)
        input_only_provenance["token_budget"].update(
            {
                "context_window_tokens": None,
                "model_max_input_tokens": 1500,
                "max_input_tokens_per_request": 1244,
            }
        )
        _validate_summary_provenance(input_only_provenance)
        tampered_cost_provenance = copy.deepcopy(input_only_provenance)
        tampered_cost_provenance["token_budget"]["provider_cost_estimate"][
            "estimated_cost_at_request_limits"
        ] += 1
        with self.assertRaisesRegex(ValueError, "provider cost"):
            _validate_summary_provenance(tampered_cost_provenance)
        refused_approximation = copy.deepcopy(input_only_provenance)
        refused_approximation["token_budget"][
            "tokenizer_approximation_opt_in"
        ] = False
        with self.assertRaisesRegex(ValueError, "Approximate tokenizer"):
            _validate_summary_provenance(refused_approximation)
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        self._create_template()
        self._complete_receipt()
        self._publish()

        loaded = load_reviewed_story_summary(
            str(self.output_path),
            str(self.archive_root),
            "source_manifest.json",
            require_full_book_coverage=True,
            expected_sources=[
                {
                    "filename": source_filename,
                    "source_version_id": self.artifact["version_id"],
                }
            ],
        )
        self.assertIn("Synthetic plot summary.", loaded)
        bundle = json.loads(self.output_path.read_text(encoding="utf-8"))
        self.assertEqual(
            bundle["source_provenance"]["claim_evidence"][0]["evidence"][0][
                "source_id"
            ],
            "C0001P00001",
        )
        self.assertEqual(
            bundle["source_provenance"]["token_budget"][
                "tokenizer_compatibility"
            ],
            "approximate",
        )
        self.assertEqual(
            bundle["source_provenance"]["batch_excluded_candidates"][0][
                "candidate_id"
            ],
            "B0001-glossary-rejected-0001",
        )
        rejected_term_in_citation = copy.deepcopy(provenance)
        rejected_term_in_citation["batch_excluded_candidates"][0]["src"] = (
            "Second paragraph."
        )
        with self.assertRaisesRegex(ValueError, "present in its cited evidence"):
            verify_summary_sources(
                str(self.archive_root),
                "source_manifest.json",
                rejected_term_in_citation,
            )

    def test_synthesized_claim_evidence_survives_summary_approval(self):
        provenance = json.loads(
            (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        source_filename = self.artifact["relative_path"]
        first_source_id = "C0001P00001"
        second_source_id = "C0001P00002"
        summary_text = "Synthetic cross-batch plot summary."
        self.summary_bytes = (
            f"# Story Summary (Draft)\n\n{summary_text}\n"
        ).encode("utf-8")
        (self.knowledge_root / "STORY_SUMMARY_draft.md").write_bytes(
            self.summary_bytes
        )
        provenance["source_files"][0]["source_index"] = 1
        provenance["source_files"][0]["included_paragraph_count"] = 2
        provenance["input_coverage"] = {
            "scope": "all_configured_chapters",
            "complete_for_configured_chapters": True,
            "configured_chapter_count": 1,
            "included_chapter_count": 1,
            "input_characters": 100,
            "input_character_limit": 500,
        }
        provenance["book_bundle"] = {
            "source_snapshot_id": "source-v1-" + "a" * 64,
            "ai_bundle_id": "ai-v1-" + "b" * 64,
            "bundle_set_relative_path": "collections/snapshot/bundle-set.json",
            "bundle_set_sha256": "c" * 64,
            "ai_bundle_relative_path": "collections/snapshot/ai/book.json",
            "ai_bundle_sha256": "d" * 64,
            "episode_count": 1,
        }
        provenance["token_budget"] = {
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 4096,
            "max_output_tokens_per_request": 512,
            "safety_margin_tokens": 256,
            "message_overhead_tokens": 32,
            "max_input_tokens_per_request": 3328,
            "max_provider_calls": 10,
            "provider_call_count": 3,
            "provider_attempt_count": 4,
            "total_estimated_input_tokens": 150,
            "extraction_provider_call_count": 2,
            "synthesis_provider_call_count": 1,
            "extraction_estimated_input_tokens": 100,
            "synthesis_estimated_input_tokens": 50,
            "synthesis_status": "completed",
            "batches": [
                {
                    "batch_id": "B0001",
                    "source_ids": [first_source_id],
                    "estimated_input_tokens": 50,
                    "reported_prompt_tokens": None,
                    "user_message_characters": 100,
                    "user_message_sha256": "b" * 64,
                    "response_sha256": "c" * 64,
                },
                {
                    "batch_id": "B0002",
                    "source_ids": [second_source_id],
                    "estimated_input_tokens": 50,
                    "reported_prompt_tokens": None,
                    "user_message_characters": 100,
                    "user_message_sha256": "d" * 64,
                    "response_sha256": "e" * 64,
                },
            ],
            "synthesis_rounds": [
                {
                    "round": 1,
                    "input_candidate_count": 2,
                    "output_candidate_count": 1,
                    "provider_call_count": 1,
                    "batches": [
                        {
                            "batch_id": "R001B0001",
                            "synthesis_batch_policy_version": (
                                "candidate-cap-v1"
                            ),
                            "synthesis_max_candidates_per_batch": 16,
                            "request_id": (
                                "synthesis-R001B0001-retry-0001"
                            ),
                            "request_sha256": "1" * 64,
                            "synthesis_evidence_contract_version": 2,
                            "synthesis_prompt_version": "candidate-lineage-v2",
                            "supersedes_request_id": (
                                "synthesis-R001B0001"
                            ),
                            "input_candidate_ids": [
                                "B0001-summary-0001",
                                "B0002-summary-0001",
                            ],
                            "output_candidate_ids": [
                                "R001B0001-summary-0001"
                            ],
                            "output_candidate_lineage": [
                                {
                                    "candidate_id": "R001B0001-summary-0001",
                                    "input_candidate_ids": [
                                        "B0001-summary-0001",
                                        "B0002-summary-0001",
                                    ],
                                    "source_candidate_ids": [
                                        "B0001-summary-0001",
                                        "B0002-summary-0001",
                                    ],
                                    "evidence_ids": [
                                        first_source_id,
                                        second_source_id,
                                    ],
                                }
                            ],
                            "estimated_input_tokens": 50,
                            "reported_prompt_tokens": None,
                            "user_message_characters": 100,
                            "user_message_sha256": "f" * 64,
                            "response_sha256": "0" * 64,
                        }
                    ],
                }
            ],
        }
        provenance["batch_candidate_evidence"] = [
            {
                "candidate_id": "B0001-summary-0001",
                "evidence_ids": [first_source_id],
            },
            {
                "candidate_id": "B0002-summary-0001",
                "evidence_ids": [second_source_id],
            },
        ]
        provenance["synthesis_evidence_contract"] = {
            "contract_version": 2,
            "prompt_version": "candidate-lineage-v2",
            "status": "provider_v2",
            "prompt_sha256": hashlib.sha256(
                _FULL_BOOK_SYNTHESIS_SYSTEM_PROMPT.encode("utf-8")
            ).hexdigest(),
            "requests": [
                {
                    "request_id": "synthesis-R001B0001-retry-0001",
                    "request_sha256": "1" * 64,
                    "response_sha256": "0" * 64,
                    "contract_version": 2,
                    "prompt_version": "candidate-lineage-v2",
                }
            ],
            "candidate_lineage": [
                {
                    "candidate_id": "R001B0001-summary-0001",
                    "input_candidate_ids": [
                        "B0001-summary-0001",
                        "B0002-summary-0001",
                    ],
                    "source_candidate_ids": [
                        "B0001-summary-0001",
                        "B0002-summary-0001",
                    ],
                    "evidence_ids": [first_source_id, second_source_id],
                }
            ],
        }
        provenance["batch_claim_evidence"] = [
            {
                "claim_id": f"{batch_id}-summary-0001",
                "category": "summary",
                "batch_id": batch_id,
                "claim_text": f"Synthetic batch {index} summary.",
                "claim_sha256": hashlib.sha256(
                    f"Synthetic batch {index} summary.".encode("utf-8")
                ).hexdigest(),
                "evidence": [
                    {
                        "source_id": source_id,
                        "filename": source_filename,
                        "paragraph_index": index,
                    }
                ],
            }
            for index, (batch_id, source_id) in enumerate(
                (
                    ("B0001", first_source_id),
                    ("B0002", second_source_id),
                ),
                start=1,
            )
        ]
        provenance["claim_evidence"] = [
            {
                "claim_id": "R001B0001-summary-0001",
                "category": "summary",
                "batch_id": "R001B0001",
                "claim_text": summary_text,
                "claim_sha256": hashlib.sha256(
                    summary_text.encode("utf-8")
                ).hexdigest(),
                "evidence": [
                    {
                        "source_id": first_source_id,
                        "filename": source_filename,
                        "paragraph_index": 1,
                    },
                    {
                        "source_id": second_source_id,
                        "filename": source_filename,
                        "paragraph_index": 2,
                    },
                ],
            }
        ]
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        for invalid_policy in (
            {
                "synthesis_batch_policy_version": "unknown",
                "synthesis_max_candidates_per_batch": 16,
            },
            {
                "synthesis_batch_policy_version": "candidate-cap-v1",
                "synthesis_max_candidates_per_batch": True,
            },
        ):
            invalid_provenance = copy.deepcopy(provenance)
            invalid_batch = invalid_provenance["token_budget"][
                "synthesis_rounds"
            ][0]["batches"][0]
            invalid_batch.update(invalid_policy)
            with self.subTest(policy=invalid_policy), self.assertRaisesRegex(
                ValueError, "synthesis batch policy"
            ):
                _validate_summary_provenance(invalid_provenance)

        self._create_template()
        self._complete_receipt()
        self._publish()

        bundle = json.loads(self.output_path.read_text(encoding="utf-8"))
        source_provenance = bundle["source_provenance"]
        self.assertEqual(
            source_provenance["token_budget"]["provider_call_count"], 3
        )
        self.assertEqual(
            source_provenance["token_budget"]["provider_attempt_count"], 4
        )
        self.assertEqual(
            source_provenance["claim_evidence"][0]["batch_id"],
            "R001B0001",
        )
        self.assertEqual(
            {
                item["source_id"]
                for item in source_provenance["claim_evidence"][0]["evidence"]
            },
            {first_source_id, second_source_id},
        )
        self.assertEqual(len(source_provenance["batch_claim_evidence"]), 2)
        contract_digest = synthesis_evidence_contract_sha256(
            source_provenance["synthesis_evidence_contract"]
        )
        self.assertEqual(
            bundle["review"]["synthesis_evidence_contract_sha256"],
            contract_digest,
        )
        expected_bundle = source_provenance["book_bundle"]
        self.assertEqual(
            load_reviewed_story_summary(
                str(self.output_path),
                str(self.archive_root),
                "source_manifest.json",
                require_full_book_coverage=True,
                require_book_bundle=True,
                expected_book_bundle=expected_bundle,
            ),
            self.summary_bytes.decode("utf-8"),
        )

        with self.assertRaisesRegex(ValueError, "different AI book bundle"):
            load_reviewed_story_summary(
                str(self.output_path),
                str(self.archive_root),
                "source_manifest.json",
                require_full_book_coverage=True,
                require_book_bundle=True,
                expected_book_bundle={
                    **expected_bundle,
                    "ai_bundle_sha256": "e" * 64,
                },
            )

        bundle["review"]["synthesis_evidence_contract_sha256"] = "e" * 64
        self.output_path.write_text(
            json.dumps(bundle, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "contract hash does not match"):
            load_reviewed_story_summary(
                str(self.output_path),
                str(self.archive_root),
                "source_manifest.json",
                require_full_book_coverage=True,
                require_book_bundle=True,
                expected_book_bundle=expected_bundle,
            )

    def test_token_batch_claim_cannot_cite_a_paragraph_outside_its_location(self):
        provenance = json.loads(
            (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        source_filename = self.artifact["relative_path"]
        provenance["source_files"][0]["source_index"] = 1
        provenance["source_files"][0]["included_paragraph_count"] = 2
        provenance["input_coverage"] = {
            "scope": "all_configured_chapters",
            "complete_for_configured_chapters": True,
            "configured_chapter_count": 1,
            "included_chapter_count": 1,
            "input_characters": 100,
            "input_character_limit": 500,
        }
        provenance["token_budget"] = {
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 4096,
            "max_output_tokens_per_request": 512,
            "safety_margin_tokens": 256,
            "message_overhead_tokens": 32,
            "max_input_tokens_per_request": 3328,
            "max_provider_calls": 10,
            "provider_call_count": 1,
            "total_estimated_input_tokens": 100,
            "batches": [
                {
                    "batch_id": "B0001",
                    "source_ids": ["C0001P00001", "C0001P00002"],
                    "estimated_input_tokens": 100,
                    "reported_prompt_tokens": None,
                    "user_message_characters": 100,
                    "user_message_sha256": "b" * 64,
                    "response_sha256": "c" * 64,
                }
            ],
        }
        provenance["claim_evidence"] = [
            {
                "claim_id": "B0001-summary-0001",
                "category": "summary",
                "batch_id": "B0001",
                "claim_text": "Synthetic plot summary.",
                "claim_sha256": hashlib.sha256(
                    b"Synthetic plot summary."
                ).hexdigest(),
                "evidence": [
                    {
                        "source_id": "C0001P00002",
                        "filename": source_filename,
                        "paragraph_index": 1,
                    }
                ],
            }
        ]
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "invalid claim locations"):
            self._create_template()

    def test_summary_source_size_limit_is_cumulative(self):
        self._create_template()
        self._complete_receipt()

        with patch("story_summary_review._MAX_TOTAL_SOURCE_BYTES", 1):
            with self.assertRaisesRegex(ValueError, "total size limit"):
                self._publish()

        self.assertFalse(self.output_path.exists())

    def test_full_book_bundle_must_match_current_chapter_map(self):
        provenance = json.loads(
            (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        provenance["input_coverage"] = {
            "scope": "all_configured_chapters",
            "complete_for_configured_chapters": True,
            "configured_chapter_count": 1,
            "included_chapter_count": 1,
            "input_characters": 100,
            "input_character_limit": 500,
        }
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._create_template()
        self._complete_receipt()
        self._publish()

        expected = [
            {
                "filename": self.artifact["relative_path"],
                "source_version_id": self.artifact["version_id"],
            }
        ]
        loaded = load_reviewed_story_summary(
            str(self.output_path),
            str(self.archive_root),
            "source_manifest.json",
            require_full_book_coverage=True,
            expected_sources=expected,
        )
        self.assertIn("Synthetic plot summary.", loaded)

        with self.assertRaisesRegex(ValueError, "do not match"):
            load_reviewed_story_summary(
                str(self.output_path),
                str(self.archive_root),
                "source_manifest.json",
                require_full_book_coverage=True,
                expected_sources=[
                    {
                        "filename": self.artifact["relative_path"],
                        "source_version_id": "stale-version",
                    }
                ],
            )

    def test_full_book_summary_with_bundle_requires_synthesis_contract(self):
        provenance = json.loads(
            (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        provenance["input_coverage"] = {
            "scope": "all_configured_chapters",
            "complete_for_configured_chapters": True,
            "configured_chapter_count": 1,
            "included_chapter_count": 1,
            "input_characters": 100,
            "input_character_limit": 500,
        }
        provenance["book_bundle"] = {
            "source_snapshot_id": "source-v1-" + "a" * 64,
            "ai_bundle_id": "ai-v1-" + "b" * 64,
            "bundle_set_relative_path": "collections/snapshot/bundle-set.json",
            "bundle_set_sha256": "c" * 64,
            "ai_bundle_relative_path": "collections/snapshot/ai/book.json",
            "ai_bundle_sha256": "d" * 64,
            "episode_count": 1,
        }
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        with self.assertRaisesRegex(
            ValueError, "requires synthesis evidence provenance"
        ):
            self._create_template()

    def test_publishes_approved_bundle_and_runtime_rechecks_sources(self):
        self._create_template()
        self._complete_receipt()

        result = self._publish()
        bundle = json.loads(self.output_path.read_text(encoding="utf-8"))

        self.assertEqual(result["source_count"], 1)
        self.assertEqual(
            result["output_sha256"],
            hashlib.sha256(self.output_path.read_bytes()).hexdigest(),
        )
        self.assertEqual(bundle["approval_status"], "approved")
        self.assertEqual(bundle["summary"], self.summary_bytes.decode("utf-8"))
        self.assertEqual(self._load(), self.summary_bytes.decode("utf-8"))

    def test_project_summary_verification_reads_ai_mirror_not_archive_body(self):
        provenance = json.loads(
            (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        ai_text = "Synthetic source paragraph.\n\nSecond paragraph cleaned.\n"
        ai_sha256 = hashlib.sha256(
            ai_text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
        ).hexdigest()
        provenance["input_coverage"] = {
            "scope": "all_configured_chapters",
            "complete_for_configured_chapters": True,
            "configured_chapter_count": 1,
            "included_chapter_count": 1,
            "input_characters": len(ai_text),
            "input_character_limit": len(ai_text),
        }
        provenance["source_files"][0].update(
            {
                "source_input_file": "episode.md",
                "source_sha256": ai_sha256,
                "raw_source_sha256": self.artifact["content_sha256"],
                "source_edition_sha256": hashlib.sha256(
                    ai_text.encode("utf-8")
                ).hexdigest(),
                "included_characters": len(ai_text),
                "included_sha256": ai_sha256,
                "included_paragraph_count": 2,
            }
        )
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False),
            encoding="utf-8",
        )
        ai_root = self.root / "RAWs_AI"
        ai_root.mkdir()
        ai_input = ai_root / "episode.md"
        ai_input.write_text(ai_text, encoding="utf-8")
        source_sha256 = hashlib.sha256(ai_input.read_bytes()).hexdigest()
        provenance["source_files"][0]["source_edition_sha256"] = source_sha256
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False),
            encoding="utf-8",
        )
        source_input_map = {
            self.artifact["relative_path"]: {
                "source_version_id": self.artifact["version_id"],
                "source_input_file": "episode.md",
                "source_sha256": source_sha256,
                "source_edition_sha256": source_sha256,
                "raw_source_sha256": self.artifact["content_sha256"],
            }
        }
        self._create_template()
        self._complete_receipt()

        with (
            patch(
                "source_manifest._verify_artifact_file",
                side_effect=AssertionError("archive body read during translation"),
            ),
            patch(
                "story_summary_review.verify_manifest_artifact",
                side_effect=AssertionError("archive body read during translation"),
            ),
        ):
            self._publish(
                source_input_root=str(ai_root),
                source_input_map=source_input_map,
            )
            summary = load_reviewed_story_summary(
                str(self.output_path),
                str(self.archive_root),
                "source_manifest.json",
                require_full_book_coverage=True,
                expected_sources=[
                    {
                        "filename": self.artifact["relative_path"],
                        "source_version_id": self.artifact["version_id"],
                        "source_input_file": "episode.md",
                        "source_sha256": source_sha256,
                    }
                ],
                source_input_root=str(ai_root),
                source_input_map=source_input_map,
            )

        self.assertEqual(summary, self.summary_bytes.decode("utf-8"))
        published = json.loads(self.output_path.read_text(encoding="utf-8"))
        published_source = published["source_provenance"]["source_files"][0]
        self.assertEqual(
            published_source["raw_source_sha256"],
            self.artifact["content_sha256"],
        )
        self.assertEqual(
            published_source["source_edition_sha256"],
            source_sha256,
        )

    def test_selected_chapter_summary_binds_position_source_and_book_bundle(self):
        provenance = json.loads(
            (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        source_text = read_relative_text(
            str(self.archive_root), self.artifact["relative_path"]
        )
        source_digest = hashlib.sha256(source_text.encode("utf-8")).hexdigest()
        provenance["source_files"][0].update(
            {
                "source_input_file": "episodes/episode-1.md",
                "chapter_position": 1,
            }
        )
        provenance["input_coverage"] = {
            "scope": "selected_chapter",
            "complete_for_configured_chapters": False,
            "configured_chapter_count": 1,
            "included_chapter_count": 1,
            "input_characters": len(source_text),
            "input_character_limit": max(1, len(source_text)),
        }
        provenance["chapter_local"] = {
            "episode_id": "episode-1",
            "position": 1,
            "source_file": self.artifact["relative_path"],
            "source_version_id": self.artifact["version_id"],
            "source_input_file": "episodes/episode-1.md",
            "source_sha256": source_digest,
        }
        provenance["book_bundle"] = {
            "source_snapshot_id": "source-v1-" + "a" * 64,
            "ai_bundle_id": "ai-v1-" + "b" * 64,
            "bundle_set_relative_path": "collections/set/bundle-set.json",
            "bundle_set_sha256": "c" * 64,
            "ai_bundle_relative_path": "collections/ai/book-ai.json",
            "ai_bundle_sha256": "d" * 64,
            "episode_count": 88,
        }
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        ai_root = self.root / "RAWs_AI"
        ai_input = ai_root / "episodes/episode-1.md"
        ai_input.parent.mkdir(parents=True)
        ai_input.write_bytes(
            (self.archive_root / self.artifact["relative_path"]).read_bytes()
        )
        ai_digest = hashlib.sha256(ai_input.read_bytes()).hexdigest()
        provenance["chapter_local"]["source_sha256"] = source_digest
        (self.knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json").write_text(
            json.dumps(provenance, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        source_input_map = {
            self.artifact["relative_path"]: {
                "source_version_id": self.artifact["version_id"],
                "source_input_file": "episodes/episode-1.md",
                "source_sha256": ai_digest,
            }
        }
        # The provenance digest is bound by the review template after the final
        # chapter-local identity has been written.
        self._create_template()
        self._complete_receipt()
        self._publish(
            source_input_root=str(ai_root),
            source_input_map=source_input_map,
        )

        expected_bundle = provenance["book_bundle"]
        expected_chapter = provenance["chapter_local"]
        loaded = load_reviewed_story_summary(
            str(self.output_path),
            str(self.archive_root),
            "source_manifest.json",
            expected_sources=[
                {
                    "filename": self.artifact["relative_path"],
                    "source_version_id": self.artifact["version_id"],
                    "source_input_file": "episodes/episode-1.md",
                }
            ],
            source_input_root=str(ai_root),
            source_input_map=source_input_map,
            require_book_bundle=True,
            expected_book_bundle=expected_bundle,
            expected_chapter_local={
                key: value
                for key, value in expected_chapter.items()
                if key != "episode_id"
            },
        )
        self.assertEqual(loaded, self.summary_bytes.decode("utf-8"))

        with self.assertRaisesRegex(ValueError, "different AI book bundle"):
            load_reviewed_story_summary(
                str(self.output_path),
                str(self.archive_root),
                "source_manifest.json",
                expected_sources=[
                    {
                        "filename": self.artifact["relative_path"],
                        "source_version_id": self.artifact["version_id"],
                        "source_input_file": "episodes/episode-1.md",
                    }
                ],
                source_input_root=str(ai_root),
                source_input_map=source_input_map,
                require_book_bundle=True,
                expected_book_bundle={
                    **expected_bundle,
                    "ai_bundle_sha256": "e" * 64,
                },
                expected_chapter_local={
                    key: value
                    for key, value in expected_chapter.items()
                    if key != "episode_id"
                },
            )

    def test_reviewed_summary_requires_json_output_name(self):
        self._create_template()
        self._complete_receipt()

        with self.assertRaisesRegex(ValueError, "must end with .json"):
            self._publish("reviewed-summary.md")

        self.assertFalse(
            (self.knowledge_root / "reviewed-summary.md").exists()
        )

    def test_pending_or_rejected_receipt_cannot_publish(self):
        self._create_template()

        with self.assertRaisesRegex(ValueError, "invalid decision"):
            self._publish()
        self.assertFalse(self.output_path.exists())

        self._complete_receipt("rejected")
        with self.assertRaisesRegex(ValueError, "Only an explicitly approved"):
            self._publish()
        self.assertFalse(self.output_path.exists())

    def test_changed_candidate_is_rejected_before_publication(self):
        self._create_template()
        self._complete_receipt()
        (self.knowledge_root / "STORY_SUMMARY_draft.md").write_bytes(
            self.summary_bytes + b"changed"
        )

        with self.assertRaisesRegex(ValueError, "does not match current candidates"):
            self._publish()
        self.assertFalse(self.output_path.exists())

    def test_stale_source_is_rejected_during_publication(self):
        self._create_template()
        self._complete_receipt()
        self.source_file.write_text("Changed source.\n", encoding="utf-8")
        self._collect_and_materialize("updated-checkpoint.json")

        with self.assertRaisesRegex(ValueError, "not current"):
            self._publish()
        self.assertFalse(self.output_path.exists())

    def test_raw_update_before_materialization_is_rejected_during_publication(self):
        self._create_template()
        self._complete_receipt()
        self.source_file.write_text(
            "Changed raw source before normalization.\n",
            encoding="utf-8",
        )
        adapter = LocalFileAdapter(
            self.source_root,
            [
                LocalEpisodeFile(
                    EpisodeMetadata("episode-1", "Synthetic episode", 1),
                    "chapter.txt",
                )
            ],
        )
        collect_source(
            adapter,
            root=self.archive_root,
            work_id="synthetic-work",
            checkpoint_relative_path="raw-only-checkpoint.json",
        )

        with self.assertRaisesRegex(ValueError, "not current"):
            self._publish()
        self.assertFalse(self.output_path.exists())

    def test_stale_source_is_rejected_when_runtime_loads_bundle(self):
        self._create_template()
        self._complete_receipt()
        self._publish()
        self.source_file.write_text("Changed source.\n", encoding="utf-8")
        self._collect_and_materialize("updated-checkpoint.json")

        with self.assertRaisesRegex(ValueError, "not current"):
            self._load()

    def test_tampered_bundle_summary_is_rejected(self):
        self._create_template()
        self._complete_receipt()
        self._publish()
        bundle = json.loads(self.output_path.read_text(encoding="utf-8"))
        bundle["summary"] += "tampered"
        self.output_path.write_text(
            json.dumps(bundle, ensure_ascii=False),
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "content hash does not match"):
            self._load()

    def test_tampered_bundle_source_provenance_is_rejected(self):
        self._create_template()
        self._complete_receipt()
        self._publish()
        bundle = json.loads(self.output_path.read_text(encoding="utf-8"))
        bundle["source_provenance"]["source_files"][0]["source_sha256"] = "0" * 64
        self.output_path.write_text(
            json.dumps(bundle, ensure_ascii=False),
            encoding="utf-8",
        )

        with self.assertRaisesRegex(ValueError, "source provenance hash"):
            self._load()

    def test_reviewed_bundle_requires_source_manifest(self):
        self._create_template()
        self._complete_receipt()
        self._publish()

        with self.assertRaisesRegex(ValueError, "requires a source manifest"):
            load_reviewed_story_summary(
                str(self.output_path),
                str(self.archive_root),
                None,
            )

    def test_existing_output_is_never_overwritten(self):
        self._create_template()
        self._complete_receipt()
        self.output_path.write_text("preserve", encoding="utf-8")

        with self.assertRaises(FileExistsError):
            self._publish()
        self.assertEqual(self.output_path.read_text(encoding="utf-8"), "preserve")

    def test_cli_creates_template_without_source_arguments(self):
        result = main(
            [
                "--knowledge-root",
                str(self.knowledge_root),
                "--create-template",
                self.template_path.name,
            ]
        )

        self.assertEqual(result, 0)
        self.assertTrue(self.template_path.is_file())

    def test_cli_publishes_approved_review(self):
        self._create_template()
        self._complete_receipt()

        result = main(
            [
                "--knowledge-root",
                str(self.knowledge_root),
                "--source-root",
                str(self.archive_root),
                "--manifest",
                "source_manifest.json",
                "--review",
                self.template_path.name,
                "--output",
                self.output_path.name,
            ]
        )

        self.assertEqual(result, 0)
        self.assertTrue(self.output_path.is_file())


if __name__ == "__main__":
    unittest.main()
