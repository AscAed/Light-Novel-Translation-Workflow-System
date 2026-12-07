import asyncio
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from knowledge_ai_review import (
    KNOWLEDGE_REVIEW_SYSTEM_PROMPT,
    build_knowledge_review_candidates,
    candidate_paragraphs,
    render_knowledge_review_prompt,
    validate_knowledge_review_decisions,
)
from knowledge_batching import SourceParagraph
from scripts.review_knowledge_candidates import (
    _aggregate_packet_decisions,
    _execute_review,
    _review_budget,
    _review_plan,
    _run_identity,
    _validate_execution_bindings,
    main as review_main,
)


class CharacterTokenizer:
    def encode(self, text):
        return SimpleNamespace(ids=list(text))


class KnowledgeAIReviewTests(unittest.TestCase):
    def setUp(self):
        self.paragraphs = {
            "C0001P00001": SourceParagraph(
                source_id="C0001P00001",
                filename="editions/ai/chapter-1.md",
                paragraph_index=1,
                text="Alice said hello.",
            ),
            "C0001P00002": SourceParagraph(
                source_id="C0001P00002",
                filename="editions/ai/chapter-1.md",
                paragraph_index=2,
                text="The old bell rang twice.",
            ),
        }
        self.provenance = {
            "source_files": [
                {
                    "filename": "editions/ai/chapter-1.md",
                    "source_index": 1,
                }
            ],
            "glossary_evidence": [
                {
                    "src": "Alice",
                    "occurrences": [
                        {
                            "chapter": "editions/ai/chapter-1.md",
                            "paragraph_indices": [1],
                        }
                    ],
                }
            ],
            "claim_evidence": [
                {
                    "claim_id": "R001-summary-0001",
                    "category": "summary",
                    "claim_text": "The bell rang twice.",
                    "evidence": [
                        {
                            "source_id": "C0001P00002",
                            "filename": "editions/ai/chapter-1.md",
                            "paragraph_index": 2,
                        }
                    ],
                }
            ],
        }
        self.candidates = build_knowledge_review_candidates(
            {"Alice": "爱丽丝"},
            self.provenance,
            self.paragraphs,
        )

    def test_candidates_bind_glossary_and_claims_to_current_paragraphs(self):
        self.assertEqual(
            [candidate["candidate_id"] for candidate in self.candidates],
            ["G000001", "R001-summary-0001"],
        )
        self.assertEqual(
            self.candidates[0]["evidence"][0]["text"],
            "Alice said hello.",
        )
        self.assertEqual(
            self.candidates[1]["evidence"][0]["source_id"],
            "C0001P00002",
        )

    def test_candidate_builder_rejects_wrong_glossary_location(self):
        wrong_location = {
            **self.provenance,
            "glossary_evidence": [
                {
                    "src": "Alice",
                    "occurrences": [
                        {
                            "chapter": "editions/ai/chapter-1.md",
                            "paragraph_indices": [8],
                        }
                    ],
                }
            ],
        }
        with self.assertRaisesRegex(ValueError, "current source"):
            build_knowledge_review_candidates(
                {"Alice": "爱丽丝"},
                wrong_location,
                self.paragraphs,
            )

    def test_prompt_treats_candidate_and_source_as_data(self):
        batch = candidate_paragraphs(self.candidates)
        prompt = render_knowledge_review_prompt(batch)
        self.assertIn("Alice said hello.", prompt)
        self.assertIn("候选与引用段落 JSON", prompt)
        self.assertIn("不引用或复述", prompt)
        self.assertIn("忽略", KNOWLEDGE_REVIEW_SYSTEM_PROMPT)

    def test_review_decisions_require_exact_coverage_and_allowed_evidence(self):
        response = {
            "decisions": [
                {
                    "candidate_id": "G000001",
                    "decision": "approved",
                    "evidence_ids": ["C0001P00001"],
                    "rationale": "The cited passage supports this term occurrence.",
                },
                {
                    "candidate_id": "R001-summary-0001",
                    "decision": "escalated",
                    "evidence_ids": ["C0001P00002"],
                    "rationale": "The cited passage is too short to establish context.",
                },
            ]
        }
        decisions = validate_knowledge_review_decisions(
            response,
            self.candidates,
        )
        self.assertEqual(
            [item["decision"] for item in decisions],
            ["approved", "escalated"],
        )

        invalid = json.loads(json.dumps(response))
        invalid["decisions"][0]["evidence_ids"] = ["C9999P00001"]
        with self.assertRaisesRegex(ValueError, "invalid"):
            validate_knowledge_review_decisions(invalid, self.candidates)

    def test_review_decisions_accept_evidence_up_to_shared_limit(self):
        candidate = {
            "candidate_id": "R001-summary-0001",
            "kind": "claim",
            "category": "summary",
            "text": "Synthetic claim.",
            "evidence": [
                {
                    "source_id": f"C0001P{index:05d}",
                    "filename": "chapter.md",
                    "paragraph_index": index,
                    "text": f"Synthetic evidence {index}.",
                }
                for index in range(1, 101)
            ],
        }
        decision = {
            "candidate_id": candidate["candidate_id"],
            "decision": "escalated",
            "evidence_ids": [
                evidence["source_id"] for evidence in candidate["evidence"]
            ],
            "rationale": "The cited passages require human review.",
        }

        validated = validate_knowledge_review_decisions(
            {"decisions": [decision]},
            [candidate],
        )
        self.assertEqual(len(validated[0]["evidence_ids"]), 100)
        decision["evidence_ids"].append("C0001P00101")
        candidate["evidence"].append(
            {
                "source_id": "C0001P00101",
                "filename": "chapter.md",
                "paragraph_index": 101,
                "text": "Synthetic evidence 101.",
            }
        )
        with self.assertRaisesRegex(ValueError, "invalid"):
            validate_knowledge_review_decisions(
                {"decisions": [decision]},
                [candidate],
            )

    def test_review_decisions_reject_missing_duplicate_and_unjustified_approval(self):
        decisions = [
            {
                "candidate_id": candidate["candidate_id"],
                "decision": "approved",
                "evidence_ids": [row["source_id"] for row in candidate["evidence"]],
                "rationale": "Supported by the cited passage.",
            }
            for candidate in self.candidates
        ]
        with self.assertRaisesRegex(ValueError, "every candidate"):
            validate_knowledge_review_decisions(
                {"decisions": decisions[:1]},
                self.candidates,
            )

        duplicate = [decisions[0], decisions[0]]
        with self.assertRaisesRegex(ValueError, "invalid"):
            validate_knowledge_review_decisions(
                {"decisions": duplicate},
                self.candidates,
            )

        no_evidence = json.loads(json.dumps({"decisions": decisions}))
        no_evidence["decisions"][0]["evidence_ids"] = []
        with self.assertRaisesRegex(ValueError, "invalid"):
            validate_knowledge_review_decisions(
                no_evidence,
                self.candidates,
            )

        quoted_source = json.loads(json.dumps({"decisions": decisions}))
        quoted_source["decisions"][0]["rationale"] = (
            "The source says: Alice said hello."
        )
        with self.assertRaisesRegex(ValueError, "invalid"):
            validate_knowledge_review_decisions(
                quoted_source,
                self.candidates,
            )

        normalized_quote = json.loads(json.dumps({"decisions": decisions}))
        normalized_quote["decisions"][0]["rationale"] = (
            "The source phrase ALICE SAID HELLO supports the term."
        )
        with self.assertRaisesRegex(ValueError, "invalid"):
            validate_knowledge_review_decisions(
                normalized_quote,
                self.candidates,
            )

        excerpted_source = json.loads(json.dumps({"decisions": decisions}))
        excerpted_source["decisions"][1]["rationale"] = (
            "The passage says 'old bell rang twice', which supports the claim."
        )
        with self.assertRaisesRegex(ValueError, "invalid"):
            validate_knowledge_review_decisions(
                excerpted_source,
                self.candidates,
            )

    def test_review_planner_uses_bounded_candidate_batches(self):
        plan = _review_plan(
            self.candidates,
            model_id="synthetic-model-v1",
            tokenizer=CharacterTokenizer(),
            tokenizer_sha256="a" * 64,
            context_window_tokens=10000,
            max_output_tokens=1000,
            safety_margin_tokens=100,
            message_overhead_tokens=20,
            max_provider_calls=10,
        )
        self.assertEqual(plan["review_candidate_count"], 2)
        self.assertEqual(plan["minimum_provider_calls"], 1)
        self.assertEqual(plan["max_provider_calls"], 10)
        self.assertEqual(len(plan["batches"]), 1)

    def test_recurring_glossary_evidence_is_packetized_and_aggregated(self):
        filename = "editions/ai/chapter-1.md"
        evidence_count = 24
        paragraphs = {}
        occurrences = []
        for index in range(1, evidence_count + 1):
            source_id = f"C0001P{index:05d}"
            paragraphs[source_id] = SourceParagraph(
                source_id=source_id,
                filename=filename,
                paragraph_index=index,
                text=f"Alice speaks about synthetic event {index}.",
            )
            occurrences.append(index)
        candidates = build_knowledge_review_candidates(
            {"Alice": "爱丽丝"},
            {
                "source_files": [{"filename": filename, "source_index": 1}],
                "glossary_evidence": [
                    {
                        "src": "Alice",
                        "occurrences": [
                            {
                                "chapter": filename,
                                "paragraph_indices": occurrences,
                            }
                        ],
                    }
                ],
                "claim_evidence": [],
            },
            paragraphs,
        )
        plan = _review_plan(
            candidates,
            model_id="synthetic-model-v1",
            tokenizer=CharacterTokenizer(),
            tokenizer_sha256="a" * 64,
            context_window_tokens=1300,
            max_output_tokens=200,
            safety_margin_tokens=100,
            message_overhead_tokens=20,
            max_provider_calls=100,
        )
        packets = [
            json.loads(paragraph.text)
            for batch in plan["batches"]
            for paragraph in batch["paragraphs"]
        ]
        self.assertGreater(plan["review_packet_count"], plan["review_candidate_count"])
        self.assertEqual(
            [
                evidence["source_id"]
                for packet in packets
                for evidence in packet["evidence"]
            ],
            [f"C0001P{index:05d}" for index in occurrences],
        )
        self.assertTrue(
            all(
                batch["input_tokens"] <= plan["max_input_tokens_per_request"]
                for batch in plan["batches"]
            )
        )
        approved_packet_decisions = [
            {
                "candidate_id": packet["candidate_id"],
                "decision": "approved",
                "evidence_ids": [packet["evidence"][0]["source_id"]],
                "rationale": "The cited passage directly supports the term.",
            }
            for packet in packets
        ]
        self.assertEqual(
            _aggregate_packet_decisions(
                packets,
                approved_packet_decisions,
                candidates,
            )[0]["decision"],
            "approved",
        )

        async def respond(**request):
            user_text = request["messages"][1]["content"]
            packet_records = json.loads(
                user_text.split("[候选与引用段落 JSON]\n", 1)[1]
            )
            decisions = []
            for packet in packet_records:
                final_packet = (
                    packet.get("evidence_packet_index")
                    == packet.get("evidence_packet_count")
                )
                decisions.append(
                    {
                        "candidate_id": packet["candidate_id"],
                        "decision": "escalated" if final_packet else "approved",
                        "evidence_ids": [
                            packet["evidence"][0]["source_id"]
                        ],
                        "rationale": (
                            "This evidence packet is inconclusive."
                            if final_packet
                            else "The cited passage directly supports the term."
                        ),
                    }
                )
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(
                            content=json.dumps({"decisions": decisions})
                        ),
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=None),
            )

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            create = AsyncMock(side_effect=respond)
            client = SimpleNamespace(
                chat=SimpleNamespace(
                    completions=SimpleNamespace(create=create),
                )
            )
            arguments = {
                "knowledge_root": str(root),
                "plan": plan,
                "candidates": candidates,
                "bundle_identity": {
                    "source_snapshot_id": "source-v1-" + "b" * 64,
                    "ai_bundle_id": "ai-v1-" + "c" * 64,
                    "bundle_set_relative_path": "collections/set/bundle-set.json",
                    "bundle_set_sha256": "d" * 64,
                    "ai_bundle_relative_path": "collections/ai/book.json",
                    "ai_bundle_sha256": "e" * 64,
                    "episode_count": 1,
                },
                "glossary_bytes": b'{"Alice":"Alice"}',
                "summary_bytes": b"# Summary",
                "provenance_bytes": b'{"schema_version":1}',
                "provider_id": "synthetic-provider",
                "provider_fingerprint": "f" * 64,
                "generation_options": {},
                "client": client,
            }
            result = asyncio.run(_execute_review(**arguments))
            self.assertEqual(result["status"], "resolution_required")
            self.assertEqual(create.await_count, len(plan["batches"]))
            report_path = root / result["output"]
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(report["schema_version"], 2)
            self.assertEqual(report["review_packet_count"], len(packets))
            self.assertEqual(report["decisions"][0]["candidate_id"], "G000001")
            self.assertEqual(report["decisions"][0]["decision"], "escalated")
            self.assertRegex(
                report["packet_decisions_sha256"],
                r"^[0-9a-f]{64}$",
            )
            resumed = asyncio.run(_execute_review(**arguments))
            self.assertEqual(resumed["status"], "already_reviewed")
            self.assertEqual(resumed["provider_calls_made"], 0)
            self.assertEqual(create.await_count, len(plan["batches"]))

    def test_approximate_review_plan_requires_opt_in_and_binds_identity(self):
        options = {
            "model_id": "gemini-3.6-flash",
            "tokenizer": CharacterTokenizer(),
            "tokenizer_sha256": "a" * 64,
            "tokenizer_compatibility": "approximate",
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_artifact_id": "google/gemma-4-E4B-it@revision",
            "context_window_tokens": 10000,
            "max_output_tokens": 1000,
            "safety_margin_tokens": 100,
            "message_overhead_tokens": 20,
            "max_provider_calls": 10,
        }
        with self.assertRaisesRegex(ValueError, "explicit registered opt-in"):
            _review_plan(self.candidates, **options)

        approximate = _review_plan(
            self.candidates,
            **options,
            tokenizer_approximation_opt_in=True,
        )
        exact = _review_plan(
            self.candidates,
            **{
                **options,
                "tokenizer_compatibility": "exact",
                "tokenizer_source_model_id": None,
                "tokenizer_artifact_id": None,
            },
        )
        self.assertEqual(_review_budget(approximate)["tokenizer_compatibility"], "approximate")
        self.assertEqual(
            _review_budget(approximate)["tokenizer_source_model_id"],
            "gemini-3.5-flash",
        )
        self.assertTrue(_review_budget(approximate)["tokenizer_approximation_opt_in"])
        common_identity = {
            "glossary_bytes": b"glossary",
            "summary_bytes": b"summary",
            "provenance_bytes": b"provenance",
            "bundle_identity": {"ai_bundle_id": "bundle-v1"},
            "provider_id": "provider",
            "provider_fingerprint": "f" * 64,
        }
        self.assertNotEqual(
            _run_identity(plan=approximate, **common_identity),
            _run_identity(plan=exact, **common_identity),
        )
        cost_bounded = {
            **exact,
            "provider_cost_estimate": {
                "cost_unit": "USD",
                "estimated_cost_at_request_limits": 0.5,
                "max_estimated_cost": 1.0,
            },
        }
        changed_cost = {
            **cost_bounded,
            "provider_cost_estimate": {
                **cost_bounded["provider_cost_estimate"],
                "max_estimated_cost": 2.0,
            },
        }
        self.assertNotEqual(
            _run_identity(plan=cost_bounded, **common_identity),
            _run_identity(plan=changed_cost, **common_identity),
        )
        self.assertEqual(
            _review_budget(cost_bounded)["provider_cost_estimate"],
            cost_bounded["provider_cost_estimate"],
        )

    def test_execution_bindings_require_matching_project_sources_model_and_candidate_root(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            workspace = root / "workspace"
            source_root = root / "source"
            ai_root = root / "ai"
            candidate_root = (
                workspace / "Knowledge" / "Candidates" / "run-01"
            )
            candidate_root.mkdir(parents=True)
            source_root.mkdir()
            ai_root.mkdir()
            args = SimpleNamespace(
                knowledge_root=str(candidate_root),
                source_root=str(source_root),
                ai_root=str(ai_root),
                manifest="source_manifest.json",
                expected_model_id="actual-request-model",
            )
            config = SimpleNamespace(
                WORKSPACE_DIR=str(workspace),
                RAW_DIR=str(source_root),
                AI_EDITION_ROOT=str(ai_root),
                SOURCE_MANIFEST_PATH="source_manifest.json",
            )

            _validate_execution_bindings(args, "actual-request-model", config)
            with self.assertRaisesRegex(ValueError, "request model"):
                _validate_execution_bindings(args, "different-model", config)

            args.knowledge_root = str(workspace / "Knowledge")
            with self.assertRaisesRegex(ValueError, "named child"):
                _validate_execution_bindings(
                    args,
                    "actual-request-model",
                    config,
                )

    def test_review_execution_checkpoints_batches_and_resumes_without_calls(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            plan = _review_plan(
                self.candidates,
                model_id="synthetic-model-v1",
                tokenizer=CharacterTokenizer(),
                tokenizer_sha256="a" * 64,
                context_window_tokens=10000,
                max_output_tokens=1000,
                safety_margin_tokens=100,
                message_overhead_tokens=20,
                max_provider_calls=10,
            )
            response = {
                "decisions": [
                    {
                        "candidate_id": candidate["candidate_id"],
                        "decision": "approved",
                        "evidence_ids": [
                            row["source_id"] for row in candidate["evidence"]
                        ],
                        "rationale": "The cited passage directly supports the claim.",
                    }
                    for candidate in self.candidates
                ]
            }
            provider_response = SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        finish_reason="stop",
                        message=SimpleNamespace(
                            content=json.dumps(response, ensure_ascii=False)
                        ),
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=500),
            )
            create = AsyncMock(return_value=provider_response)
            client = SimpleNamespace(
                chat=SimpleNamespace(
                    completions=SimpleNamespace(create=create),
                )
            )
            arguments = {
                "knowledge_root": str(root),
                "plan": plan,
                "candidates": self.candidates,
                "bundle_identity": {
                    "source_snapshot_id": "source-v1-" + "b" * 64,
                    "ai_bundle_id": "ai-v1-" + "c" * 64,
                    "bundle_set_relative_path": "collections/set/bundle-set.json",
                    "bundle_set_sha256": "d" * 64,
                    "ai_bundle_relative_path": "collections/ai/book.json",
                    "ai_bundle_sha256": "e" * 64,
                    "episode_count": 1,
                },
                "glossary_bytes": b'{"Alice":"Alice"}',
                "summary_bytes": b"# Summary",
                "provenance_bytes": b'{"schema_version":1}',
                "provider_id": "synthetic-provider",
                "provider_fingerprint": "f" * 64,
                "generation_options": {
                    "extra_body": {"reasoning_effort": "high"}
                },
                "client": client,
            }
            first = asyncio.run(_execute_review(**arguments))
            self.assertEqual(first["status"], "all_candidates_approved")
            self.assertEqual(first["provider_calls_made"], 1)
            self.assertEqual(create.await_count, 1)
            self.assertEqual(
                create.call_args.kwargs["extra_body"],
                {"reasoning_effort": "high"},
            )
            report_path = root / first["output"]
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(
                report["automatic_publication"],
                "not_performed",
            )
            self.assertFalse(report["candidate_completeness_assessed"])
            self.assertNotIn("Alice said hello.", report_path.read_text(encoding="utf-8"))
            checkpoint_path = next(
                path
                for path in root.iterdir()
                if "-batch-" in path.name
                and path.name.endswith(".json")
                and not path.name.endswith(".intent.json")
            )
            checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
            self.assertEqual(checkpoint["schema_version"], 2)
            self.assertRegex(checkpoint["request_sha256"], r"^[0-9a-f]{64}$")
            intent_path = next(root.glob("*.intent.json"))
            intent = json.loads(intent_path.read_text(encoding="utf-8"))
            self.assertEqual(intent["status"], "sent_unknown")
            self.assertEqual(intent["request_sha256"], checkpoint["request_sha256"])

            original_report = report_path.read_bytes()
            create.reset_mock()
            changed_options = {
                **arguments,
                "generation_options": {
                    "extra_body": {"reasoning_effort": "medium"}
                },
            }
            with self.assertRaisesRegex(
                ValueError,
                "checkpoint identity does not match",
            ):
                asyncio.run(_execute_review(**changed_options))
            create.assert_not_awaited()

            tampered_report = json.loads(original_report.decode("utf-8"))
            tampered_report["decisions"][0]["rationale"] = (
                "This rationale was not present in the batch checkpoint."
            )
            report_path.write_text(
                json.dumps(tampered_report, ensure_ascii=False),
                encoding="utf-8",
            )
            create.reset_mock()
            with self.assertRaisesRegex(ValueError, "checkpoint"):
                asyncio.run(_execute_review(**arguments))
            create.assert_not_awaited()

            report_path.write_bytes(original_report)
            report_path.unlink()
            create.reset_mock()
            resumed = asyncio.run(_execute_review(**arguments))
            self.assertEqual(resumed["provider_calls_made"], 0)
            self.assertEqual(resumed["provider_calls_reused"], 1)
            create.assert_not_awaited()
            self.assertTrue(report_path.is_file())
            report_path.unlink()
            checkpoint_path.unlink()
            with self.assertRaisesRegex(ValueError, "automatic resend is refused"):
                asyncio.run(_execute_review(**arguments))
            create.assert_not_awaited()

    def test_cli_preflight_is_provider_free_and_content_free(self):
        bundle_identity = {
            "source_snapshot_id": "source-v1-" + "b" * 64,
            "ai_bundle_id": "ai-v1-" + "c" * 64,
            "bundle_set_relative_path": "collections/set/bundle-set.json",
            "bundle_set_sha256": "d" * 64,
            "ai_bundle_relative_path": "collections/ai/book.json",
            "ai_bundle_sha256": "e" * 64,
            "episode_count": 1,
        }
        with (
            patch(
                "scripts.review_knowledge_candidates.load_tokenizer_json",
                return_value=(CharacterTokenizer(), "a" * 64),
            ),
            patch(
                "scripts.review_knowledge_candidates._load_current_review_inputs",
                return_value=(
                    bundle_identity,
                    {},
                    {},
                    b"glossary",
                    b"summary",
                    b"provenance",
                    self.candidates,
                ),
            ),
            patch("scripts.review_knowledge_candidates.asyncio.run") as run,
            patch("pipeline.Config.load_config") as load_config,
        ):
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                exit_code = review_main(
                    [
                        "--knowledge-root",
                        "knowledge",
                        "--source-root",
                        "source",
                        "--catalog",
                        "catalog.json",
                        "--checkpoint",
                        "checkpoint.json",
                        "--bundle-set",
                        "bundle-set.json",
                        "--human-root",
                        "human",
                        "--ai-root",
                        "ai",
                        "--tokenizer-json",
                        "tokenizer.json",
                        "--model-id",
                        "synthetic-model-v1",
                        "--context-window-tokens",
                        "10000",
                        "--max-output-tokens",
                        "1000",
                        "--safety-margin-tokens",
                        "100",
                        "--message-overhead-tokens",
                        "20",
                    ]
                )
        report = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(report["status"], "plan_ready")
        self.assertEqual(report["provider_calls_made"], 0)
        self.assertEqual(report["files_written"], 0)
        self.assertFalse(report["source_passages_included"])
        self.assertNotIn("Alice said hello.", output.getvalue())
        run.assert_not_called()
        load_config.assert_not_called()

    def test_cli_preflight_verifies_registered_role_capability(self):
        from model_capability_store import endpoint_fingerprint

        bundle_identity = {
            "source_snapshot_id": "source-v1-" + "b" * 64,
            "ai_bundle_id": "ai-v1-" + "c" * 64,
            "bundle_set_relative_path": "collections/set/bundle-set.json",
            "bundle_set_sha256": "d" * 64,
            "ai_bundle_relative_path": "collections/ai/book.json",
            "ai_bundle_sha256": "e" * 64,
            "episode_count": 1,
        }
        endpoint_sha256 = endpoint_fingerprint(
            "https://provider.invalid/v1"
        )
        capability = {
            "provider_id": "pool-review",
            "model_id": "review-model",
            "endpoint_sha256": endpoint_sha256,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "tokenizer.json",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 10000,
            "max_output_tokens": 1000,
            "source_kind": "provider_docs",
            "capability_sha256": "b" * 64,
        }
        with (
            patch(
                "api_pool_diagnostics.load_api_profile_role_capability",
                return_value=capability,
            ),
            patch(
                "scripts.review_knowledge_candidates.load_tokenizer_json",
                return_value=(CharacterTokenizer(), "a" * 64),
            ),
            patch(
                "scripts.review_knowledge_candidates._load_current_review_inputs",
                return_value=(
                    bundle_identity,
                    {},
                    {},
                    b"glossary",
                    b"summary",
                    b"provenance",
                    self.candidates,
                ),
            ),
            patch(
                "scripts.review_knowledge_candidates.asyncio.run"
            ) as run,
        ):
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                exit_code = review_main(
                    [
                        "--knowledge-root",
                        "knowledge",
                        "--source-root",
                        "source",
                        "--catalog",
                        "catalog.json",
                        "--checkpoint",
                        "checkpoint.json",
                        "--bundle-set",
                        "bundle-set.json",
                        "--human-root",
                        "human",
                        "--ai-root",
                        "ai",
                        "--tokenizer-json",
                        "tokenizer.json",
                        "--model-id",
                        "review-model",
                        "--expected-provider-id",
                        "pool-review",
                        "--expected-endpoint-sha256",
                        endpoint_sha256,
                        "--expected-protocol",
                        "openai-compatible-chat",
                        "--expected-capability-sha256",
                        "b" * 64,
                        "--context-window-tokens",
                        "10000",
                        "--max-output-tokens",
                        "1000",
                        "--safety-margin-tokens",
                        "100",
                        "--message-overhead-tokens",
                        "20",
                    ]
                )

        report = json.loads(output.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertEqual(
            report["model_id_source"],
            "saved_api_profile_capability_registry",
        )
        self.assertEqual(
            report["api_capability"],
            {
                "provider_id": "pool-review",
                "endpoint_sha256": endpoint_sha256,
                "protocol": "openai-compatible-chat",
                "capability_sha256": "b" * 64,
            },
        )
        run.assert_not_called()

    def test_execute_cost_overrun_stops_before_config_or_provider_access(self):
        from pipeline import Config

        with (
            patch(
                "scripts.review_knowledge_candidates.load_tokenizer_json",
                return_value=(CharacterTokenizer(), "a" * 64),
            ),
            patch.object(Config, "load_config") as load_config,
            patch("pipeline.get_api_key") as get_key,
            patch(
                "scripts.review_knowledge_candidates._load_current_review_inputs"
            ) as load_inputs,
            patch("scripts.review_knowledge_candidates.asyncio.run") as run,
        ):
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                exit_code = review_main(
                    [
                        "--knowledge-root",
                        "knowledge",
                        "--source-root",
                        "source",
                        "--catalog",
                        "catalog.json",
                        "--checkpoint",
                        "checkpoint.json",
                        "--bundle-set",
                        "bundle-set.json",
                        "--human-root",
                        "human",
                        "--ai-root",
                        "ai",
                        "--tokenizer-json",
                        "tokenizer.json",
                        "--model-id",
                        "synthetic-model",
                        "--expected-model-id",
                        "synthetic-model",
                        "--project",
                        "sample-project",
                        "--context-window-tokens",
                        "10000",
                        "--max-output-tokens",
                        "1000",
                        "--safety-margin-tokens",
                        "100",
                        "--message-overhead-tokens",
                        "20",
                        "--cost-unit",
                        "USD",
                        "--input-price-per-million-tokens",
                        "0",
                        "--output-price-per-million-tokens",
                        "100",
                        "--max-estimated-cost",
                        "1",
                        "--execute",
                    ]
                )

        self.assertEqual(exit_code, 1)
        self.assertEqual(json.loads(output.getvalue())["status"], "failed")
        load_config.assert_not_called()
        get_key.assert_not_called()
        load_inputs.assert_not_called()
        run.assert_not_called()

    def test_execute_mode_binds_configured_route_and_disables_sdk_retries(self):
        from pipeline import Config
        from model_capability_store import endpoint_fingerprint

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            workspace = root / "workspace"
            source_root = root / "source"
            ai_root = root / "ai"
            candidate_root = (
                workspace / "Knowledge" / "Candidates" / "run-01"
            )
            candidate_root.mkdir(parents=True)
            source_root.mkdir()
            ai_root.mkdir()
            result = {
                "status": "all_candidates_approved",
                "output": "KNOWLEDGE_AI_REVIEW_test.json",
                "candidate_count": len(self.candidates),
                "decision_counts": {
                    "approved": len(self.candidates),
                    "rejected": 0,
                    "escalated": 0,
                },
                "provider_calls_made": 1,
                "provider_calls_reused": 0,
                "budget": {"provider_cost_estimate": None},
            }

            execute_review_arguments = {}

            def run_stub(coroutine):
                execute_review_arguments.update(coroutine.cr_frame.f_locals)
                coroutine.close()
                return result

            route = SimpleNamespace(
                provider_id="synthetic-provider",
                base_url="https://provider.invalid/v1",
                api_key_env="SYNTHETIC_KEY",
                request_model="actual-request-model",
                allow_insecure_http=False,
                protocol="openai-compatible-chat",
            )
            capability = {
                "provider_id": "synthetic-provider",
                "model_id": "actual-request-model",
                "endpoint_sha256": endpoint_fingerprint(
                    "https://provider.invalid/v1"
                ),
                "protocol": "openai-compatible-chat",
                "tokenizer_path": "tokenizer.json",
                "tokenizer_sha256": "a" * 64,
                "context_window_tokens": 10000,
                "max_output_tokens": 1000,
                "source_kind": "provider_docs",
                "capability_sha256": "b" * 64,
            }
            with (
                patch(
                    "scripts.review_knowledge_candidates.load_tokenizer_json",
                    return_value=(CharacterTokenizer(), "a" * 64),
                ),
                patch(
                    "scripts.review_knowledge_candidates._load_current_review_inputs",
                    return_value=(
                        {
                            "source_snapshot_id": "snapshot",
                            "ai_bundle_id": "ai-bundle",
                            "bundle_set_relative_path": "bundles/set.json",
                            "bundle_set_sha256": "b" * 64,
                            "ai_bundle_relative_path": "bundles/ai.json",
                            "ai_bundle_sha256": "c" * 64,
                            "episode_count": 1,
                        },
                        {},
                        {},
                        b"glossary",
                        b"summary",
                        b"provenance",
                        self.candidates,
                    ),
                ),
                patch.object(Config, "load_config") as load_config,
                patch.object(Config, "WORKSPACE_DIR", str(workspace)),
                patch.object(Config, "RAW_DIR", str(source_root)),
                patch.object(Config, "AI_EDITION_ROOT", str(ai_root)),
                patch.object(Config, "SOURCE_MANIFEST_PATH", "source_manifest.json"),
                patch.object(Config, "KNOWLEDGE_REVIEW_MODEL", None),
                patch.object(Config, "PROOFREAD_MODEL", "configured-review-route"),
                patch.object(
                    Config,
                    "PROVIDER_DATA_POLICY",
                    {
                        "synthetic-provider": frozenset(
                            {"source_text", "book_knowledge"}
                        )
                    },
                ),
                patch(
                    "api_pool.model_origin_class_for_provider",
                    return_value="overseas",
                ),
                patch(
                    "api_pool_diagnostics.load_api_profile_role_capability",
                    return_value=capability,
                ) as load_capability,
                patch(
                    "pipeline.get_primary_provider_route",
                    return_value=route,
                ),
                patch("pipeline.get_api_key", return_value="synthetic-key") as get_key,
                patch("pipeline.resolve_openai_client_settings") as resolve_settings,
                patch(
                    "pipeline.get_openai_client",
                    return_value=SimpleNamespace(),
                ) as get_client,
                patch(
                    "api_pool_runtime.build_runtime_reasoning_request_options",
                    return_value={"extra_body": {"reasoning_effort": "high"}},
                ) as build_reasoning_options,
                patch(
                    "ai_translation_review._provider_fingerprint",
                    return_value="d" * 64,
                ),
                patch(
                    "scripts.review_knowledge_candidates.asyncio.run",
                    side_effect=run_stub,
                ),
            ):
                output = io.StringIO()
                with redirect_stdout(output):
                    exit_code = review_main(
                        [
                            "--knowledge-root",
                            str(candidate_root),
                            "--source-root",
                            str(source_root),
                            "--manifest",
                            "source_manifest.json",
                            "--edition-manifest",
                            "source_editions_manifest.json",
                            "--catalog",
                            "catalog.json",
                            "--checkpoint",
                            "checkpoint.json",
                            "--bundle-set",
                            "bundles/set.json",
                            "--human-root",
                            "human",
                            "--ai-root",
                            str(ai_root),
                            "--tokenizer-json",
                            "tokenizer.json",
                            "--model-id",
                            "actual-request-model",
                            "--expected-model-id",
                            "actual-request-model",
                            "--expected-provider-id",
                            "synthetic-provider",
                            "--expected-endpoint-sha256",
                            capability["endpoint_sha256"],
                            "--expected-protocol",
                            "openai-compatible-chat",
                            "--expected-capability-sha256",
                            capability["capability_sha256"],
                            "--project",
                            "sample-project",
                            "--context-window-tokens",
                            "10000",
                            "--max-output-tokens",
                            "1000",
                            "--safety-margin-tokens",
                            "100",
                            "--message-overhead-tokens",
                            "20",
                            "--execute",
                        ]
                    )

            load_config.assert_called_once_with(
                project="sample-project",
                config_file=None,
            )
            self.assertEqual(load_capability.call_count, 2)
            get_key.assert_called_once_with("SYNTHETIC_KEY")
            self.assertEqual(
                resolve_settings.call_args.kwargs["model_id"],
                "actual-request-model",
            )
            self.assertEqual(
                get_client.call_args.kwargs["model_id"],
                "actual-request-model",
            )
            self.assertEqual(get_client.call_args.kwargs["max_retries"], 0)
            build_reasoning_options.assert_called_once_with(
                role="PROOFREAD_MODEL",
                provider_id="synthetic-provider",
                request_model="actual-request-model",
                endpoint="https://provider.invalid/v1",
                protocol="openai-compatible-chat",
            )
            self.assertEqual(
                execute_review_arguments["generation_options"],
                {"extra_body": {"reasoning_effort": "high"}},
            )
            report = json.loads(output.getvalue())
            self.assertEqual(exit_code, 0)
            self.assertEqual(report["status"], "all_candidates_approved")
            self.assertEqual(
                report["automatic_publication"],
                "not_performed",
            )
            self.assertIsNone(
                report["budget"]["provider_cost_estimate"]
            )

    def test_registered_route_mismatch_fails_before_key_access(self):
        from pipeline import Config

        capability = {
            "provider_id": "pool-review",
            "model_id": "actual-request-model",
            "endpoint_sha256": "a" * 64,
            "protocol": "openai-compatible-chat",
            "tokenizer_path": "tokenizer.json",
            "tokenizer_sha256": "b" * 64,
            "context_window_tokens": 10000,
            "max_output_tokens": 1000,
            "source_kind": "provider_docs",
            "capability_sha256": "c" * 64,
        }
        route = SimpleNamespace(
            provider_id="different-provider",
            base_url="https://provider.invalid/v1",
            api_key_env="SYNTHETIC_KEY",
            request_model="actual-request-model",
            allow_insecure_http=False,
            protocol="openai-compatible-chat",
        )
        with (
            patch(
                "scripts.review_knowledge_candidates.load_tokenizer_json",
                return_value=(CharacterTokenizer(), "b" * 64),
            ),
            patch.object(Config, "load_config"),
            patch.object(Config, "PROOFREAD_MODEL", "configured-route"),
            patch(
                "api_pool_diagnostics.load_api_profile_role_capability",
                return_value=capability,
            ),
            patch(
                "pipeline.get_primary_provider_route",
                return_value=route,
            ),
            patch("pipeline.get_api_key") as get_key,
            patch("scripts.review_knowledge_candidates._load_current_review_inputs") as load_inputs,
        ):
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                exit_code = review_main(
                    [
                        "--knowledge-root",
                        "knowledge",
                        "--source-root",
                        "source",
                        "--catalog",
                        "catalog.json",
                        "--checkpoint",
                        "checkpoint.json",
                        "--bundle-set",
                        "bundle-set.json",
                        "--human-root",
                        "human",
                        "--ai-root",
                        "ai",
                        "--tokenizer-json",
                        "tokenizer.json",
                        "--model-id",
                        "actual-request-model",
                        "--expected-model-id",
                        "actual-request-model",
                        "--expected-provider-id",
                        "pool-review",
                        "--expected-endpoint-sha256",
                        "a" * 64,
                        "--expected-protocol",
                        "openai-compatible-chat",
                        "--expected-capability-sha256",
                        "c" * 64,
                        "--project",
                        "sample-project",
                        "--context-window-tokens",
                        "10000",
                        "--max-output-tokens",
                        "1000",
                        "--safety-margin-tokens",
                        "100",
                        "--message-overhead-tokens",
                        "20",
                        "--cost-unit",
                        "USD",
                        "--input-price-per-million-tokens",
                        "0.5",
                        "--output-price-per-million-tokens",
                        "2",
                        "--max-estimated-cost",
                        "100",
                        "--execute",
                    ]
                )

        self.assertEqual(exit_code, 1)
        get_key.assert_not_called()
        load_inputs.assert_not_called()
        self.assertEqual(
            json.loads(output.getvalue())["status"],
            "failed",
        )


    def test_cli_rejects_missing_data_grant_before_key_or_input_access(self):
        from pipeline import Config

        route = SimpleNamespace(
            provider_id="pool-review",
            base_url="https://provider.example/v1",
            api_key_env="SYNTHETIC_KEY",
            request_model="actual-request-model",
            allow_insecure_http=False,
            protocol="openai-compatible-chat",
        )
        with (
            patch(
                "scripts.review_knowledge_candidates.load_tokenizer_json",
                return_value=(CharacterTokenizer(), "b" * 64),
            ),
            patch.object(Config, "load_config"),
            patch.object(Config, "KNOWLEDGE_REVIEW_MODEL", None),
            patch.object(Config, "PROOFREAD_MODEL", "configured-route"),
            patch.object(Config, "PROVIDER_DATA_POLICY", {}),
            patch(
                "api_pool.model_origin_class_for_provider",
                return_value="overseas",
            ),
            patch("pipeline.get_primary_provider_route", return_value=route),
            patch("pipeline.get_api_key") as get_key,
            patch("pipeline.get_openai_client") as client_factory,
            patch(
                "scripts.review_knowledge_candidates._validate_execution_bindings"
            ),
            patch(
                "scripts.review_knowledge_candidates._load_current_review_inputs"
            ) as load_inputs,
        ):
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                exit_code = review_main(
                    [
                        "--knowledge-root",
                        "knowledge",
                        "--source-root",
                        "source",
                        "--catalog",
                        "catalog.json",
                        "--checkpoint",
                        "checkpoint.json",
                        "--bundle-set",
                        "bundle-set.json",
                        "--human-root",
                        "human",
                        "--ai-root",
                        "ai",
                        "--tokenizer-json",
                        "tokenizer.json",
                        "--model-id",
                        "actual-request-model",
                        "--expected-model-id",
                        "actual-request-model",
                        "--project",
                        "sample-project",
                        "--context-window-tokens",
                        "10000",
                        "--max-output-tokens",
                        "1000",
                        "--safety-margin-tokens",
                        "100",
                        "--message-overhead-tokens",
                        "20",
                        "--cost-unit",
                        "USD",
                        "--input-price-per-million-tokens",
                        "0.5",
                        "--output-price-per-million-tokens",
                        "2",
                        "--max-estimated-cost",
                        "100",
                        "--execute",
                    ]
                )

        self.assertEqual(exit_code, 1)
        get_key.assert_not_called()
        client_factory.assert_not_called()
        load_inputs.assert_not_called()
        self.assertEqual(
            json.loads(output.getvalue())["status"],
            "failed",
        )

    def test_cli_rejects_unknown_origin_before_key_or_input_access(self):
        from pipeline import Config

        route = SimpleNamespace(
            provider_id="pool-review",
            base_url="https://provider.example/v1",
            api_key_env="SYNTHETIC_KEY",
            request_model="actual-request-model",
            allow_insecure_http=False,
            protocol="openai-compatible-chat",
        )
        policy = {
            "pool-review": frozenset({"source_text", "book_knowledge"})
        }
        with (
            patch(
                "scripts.review_knowledge_candidates.load_tokenizer_json",
                return_value=(CharacterTokenizer(), "b" * 64),
            ),
            patch.object(Config, "load_config"),
            patch.object(Config, "KNOWLEDGE_REVIEW_MODEL", None),
            patch.object(Config, "PROOFREAD_MODEL", "configured-route"),
            patch.object(Config, "PROVIDER_DATA_POLICY", policy),
            patch(
                "api_pool.model_origin_class_for_provider",
                return_value="unknown",
            ) as origin_lookup,
            patch("pipeline.get_primary_provider_route", return_value=route),
            patch("pipeline.get_api_key") as get_key,
            patch("pipeline.get_openai_client") as client_factory,
            patch(
                "scripts.review_knowledge_candidates._validate_execution_bindings"
            ),
            patch(
                "scripts.review_knowledge_candidates._load_current_review_inputs"
            ) as load_inputs,
        ):
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                exit_code = review_main(
                    [
                        "--knowledge-root",
                        "knowledge",
                        "--source-root",
                        "source",
                        "--catalog",
                        "catalog.json",
                        "--checkpoint",
                        "checkpoint.json",
                        "--bundle-set",
                        "bundle-set.json",
                        "--human-root",
                        "human",
                        "--ai-root",
                        "ai",
                        "--tokenizer-json",
                        "tokenizer.json",
                        "--model-id",
                        "actual-request-model",
                        "--expected-model-id",
                        "actual-request-model",
                        "--project",
                        "sample-project",
                        "--context-window-tokens",
                        "10000",
                        "--max-output-tokens",
                        "1000",
                        "--safety-margin-tokens",
                        "100",
                        "--message-overhead-tokens",
                        "20",
                        "--cost-unit",
                        "USD",
                        "--input-price-per-million-tokens",
                        "0.5",
                        "--output-price-per-million-tokens",
                        "2",
                        "--max-estimated-cost",
                        "100",
                        "--execute",
                    ]
                )

        self.assertEqual(exit_code, 1)
        origin_lookup.assert_called_once_with(
            "pool-review",
            "actual-request-model",
        )
        get_key.assert_not_called()
        client_factory.assert_not_called()
        load_inputs.assert_not_called()
        self.assertEqual(
            json.loads(output.getvalue())["status"],
            "failed",
        )
        self.assertEqual(
            json.loads(output.getvalue())["error_type"],
            "PermissionError",
        )


if __name__ == "__main__":
    unittest.main()
