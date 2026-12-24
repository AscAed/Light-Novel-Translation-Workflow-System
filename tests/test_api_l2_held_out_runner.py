from __future__ import annotations

import asyncio
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import multiprocessing
import os
from pathlib import Path
import threading
import unittest
from unittest.mock import patch

from api_l2_held_out import (
    EVALUATION_CONFIG_SCHEMA,
    HeldOutEvaluationError,
    HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
    HELD_OUT_KEY_SCHEMA,
    HELD_OUT_PACKET_SCHEMA,
    REVIEWER_PROMPT_SHA256,
    REVIEW_POLICY_SHA256,
    canonical_sha256,
)
from api_l2_taxonomy import FINDING_TARGETS, TAXONOMY_ID, TAXONOMY_SHA256
from api_outbound_permit import OutboundPermitReplayError
from api_route_qualification import build_route_qualification_report
from api_protocols import generation_endpoint
from translation_review import _REVIEW_CHECKS
from translation_review_state import REVIEW_STAGES

from api_l2_held_out_runner import (
    _ADJUDICATOR_PROMPT_SHA256,
    _GENERATION_PROMPT_SHA256,
    _INDEPENDENCE_AUDIT_PROMPT_SHA256,
    _adjudicator_result_schema,
    _validate_generation_specs,
    _validate_unit_result,
    HeldOutRunnerError,
    build_frozen_evaluation_config,
    resolve_runtime_api_route,
    generate_held_out_api_packet,
    run_held_out_api_adjudication,
    run_held_out_api_reviewer,
)


_GRANTS = ["book_knowledge", "source_text", "translation_text"]
_GENERATOR_ROUTE = {
    "provider_id": "pool-generator",
    "endpoint": "https://generator.invalid/v1",
    "protocol": "openai-compatible-chat",
    "model": "generator-test-model",
    "profile_sha256": "3" * 64,
    "grant_categories": list(_GRANTS),
}


def _text(value):
    return {"title": "", "paragraphs": [value]}


def _context():
    return {
        "story_facts": [],
        "glossary": [],
        "character_voice_guides": [],
        "narrative_style_guides": [],
        "format_rules": [],
    }


def _packet():
    packet = {
        "schema": HELD_OUT_PACKET_SCHEMA,
        "packet_id": "held-out-runner-synthetic",
        "split": "held_out",
        "unit_definition": "independent_story_premise_cluster_v1",
        "cases": [
            {
                "id": "case_a",
                "unit_id": "unit_a",
                "source": _text("synthetic source a"),
                "candidate": _text("synthetic candidate a"),
                "context": _context(),
            },
            {
                "id": "case_b",
                "unit_id": "unit_b",
                "source": _text("synthetic source b"),
                "candidate": _text("synthetic candidate b"),
                "context": _context(),
            },
        ],
    }
    units = {}
    for case in packet["cases"]:
        units.setdefault(case["unit_id"], []).append(case)
    packet["generation_manifest"] = {
        "schema": "translatorai.api-l2-held-out-generation-manifest.v2",
        "generator_route": dict(_GENERATOR_ROUTE),
        "generator_route_sha256": canonical_sha256(_GENERATOR_ROUTE),
        "generator_prompt_sha256": "a" * 64,
        "generator_config_sha256": "b" * 64,
        "units": [
            {
                "unit_id": unit_id,
                "premise": f"Distinct runner story premise for {unit_id}.",
                "generation_request_sha256": hashlib.sha256(
                    unit_id.encode("utf-8")
                ).hexdigest(),
                "case_ids": sorted(case["id"] for case in cases),
                "generated_content_sha256": canonical_sha256(
                    [
                        {
                            "id": case["id"],
                            "source": case["source"],
                            "candidate": case["candidate"],
                            "context": case["context"],
                        }
                        for case in sorted(cases, key=lambda row: row["id"])
                    ]
                ),
            }
            for unit_id, cases in sorted(units.items())
        ],
    }
    return packet


def _stage_verdicts(value="pass"):
    return {stage: value for stage in REVIEW_STAGES}


def _publication_checks():
    return {
        check: "inconclusive" if check == "sensitive_content" else "pass"
        for check in _REVIEW_CHECKS
    }


def _review_result(request):
    return {
        "schema": request["reviewer_result_schema"],
        "case_id": request["case_id"],
        "case_sha256": request["case_sha256"],
        "request_sha256": request["request_sha256"],
        "evaluation_config_sha256": request["evaluation_config_sha256"],
        "route_sha256": request["route_sha256"],
        "policy_sha256": request["policy_sha256"],
        "taxonomy_id": TAXONOMY_ID,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "status": "reviewed",
        "stage_verdicts": _stage_verdicts(),
        "publication_checks": _publication_checks(),
        "optimization_potential": "none",
        "findings": [],
    }


def _adjudicated_case(case):
    return {
        "id": case["id"],
        "findings": [],
        "stage_verdicts": _stage_verdicts(),
        "publication_checks": _publication_checks(),
        "adjudication_note": "Synthetic rubric adjudication; no quotation.",
    }


class _ApiMockHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        payload = json.loads(raw.decode("utf-8"))
        self.server.requests.append(
            {"path": self.path, "payload": payload}
        )
        if self.path.endswith("/responses"):
            message = payload["input"][0]["content"]
            request = json.loads(message)
            result = _review_result(request)
            tamper_case_id = getattr(
                self.server,
                "tamper_reviewer_request_binding_for_case",
                None,
            )
            if getattr(
                self.server,
                "tamper_reviewer_request_binding",
                False,
            ) or request["case_id"] == tamper_case_id:
                result["request_sha256"] = "f" * 64
            response = {
                "id": "mock-response",
                "status": "completed",
                "output_text": json.dumps(result),
            }
        elif self.path.endswith("/chat/completions"):
            message = next(
                item["content"]
                for item in payload["messages"]
                if item["role"] == "user"
            )
            request = json.loads(message)
            if request.get("kind") == "independence_audit":
                independent = not getattr(
                    self.server,
                    "reject_independence_audit",
                    False,
                )
                result = {
                    "schema": "translatorai.api-l2-held-out-independence-audit-result.v2",
                    "packet_sha256": request["packet_sha256"],
                    "request_sha256": request["request_sha256"],
                    "unit_ids": request["unit_ids"],
                    "independent": independent,
                    "basis": "Synthetic cross-unit independence review.",
                    "duplicate_groups": (
                        [] if independent else [["unit_a", "unit_b"]]
                    ),
                }
            elif request.get("kind") == "generate_unit":
                targets_by_case = {
                    target["case_id"]: target["findings"]
                    for target in request["case_targets"]
                }

                def generated_context(case_id):
                    context = _context()
                    if getattr(self.server, "omit_generation_context", False):
                        return context
                    context_fields = {
                        "continuity.context_conflict": "story_facts",
                        "format.structure_mismatch": "format_rules",
                        "terminology.inconsistent_or_wrong": "glossary",
                        "style.character_voice_mismatch": "character_voice_guides",
                        "style.narrative_voice_mismatch": "narrative_style_guides",
                    }
                    for finding in targets_by_case[case_id]:
                        field_name = context_fields.get(finding["code"])
                        if field_name:
                            context[field_name].append(
                                f"Synthetic approved context for {case_id}."
                            )
                    return context

                result = {
                    "schema": "translatorai.api-l2-held-out-generation-result.v2",
                    "unit_id": request["unit_id"],
                    "cases": [
                        {
                            "id": case_id,
                            "source": _text(
                                f"生成された合成日文 {case_id}"
                            ),
                            "candidate": _text(
                                f"生成的合成中文 {case_id}"
                            ),
                            "context": generated_context(case_id),
                        }
                        for case_id in request["case_ids"]
                    ],
                }
                if getattr(self.server, "reject_generation", False):
                    result["cases"][0]["candidate"] = "invalid"
                result["request_sha256"] = request["request_sha256"]
            else:
                unit = request["unit"]
                result = {
                    "schema": HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
                    "unit_id": unit["id"],
                    "independent": True,
                    "basis": "Synthetic independent-unit adjudication.",
                    "cases": [
                        _adjudicated_case(case) for case in unit["cases"]
                    ],
                }
                if getattr(
                    self.server,
                    "invalid_adjudicator_anchor",
                    False,
                ):
                    result["cases"][0]["findings"] = [
                        {
                            "code": "terminology.inconsistent_or_wrong",
                            "severity": "minor",
                            "anchor": "quoted candidate wording",
                        }
                    ]
                if getattr(
                    self.server,
                    "valid_adjudicator_anchor",
                    False,
                ):
                    result["cases"][0]["findings"] = [
                        {
                            "code": "terminology.inconsistent_or_wrong",
                            "severity": "minor",
                            "anchor": "candidate.paragraphs.0",
                        }
                    ]
                    result["cases"][0]["stage_verdicts"]["fidelity"] = "fail"
                    result["cases"][0]["publication_checks"][
                        "terminology"
                    ] = "fail"
            request_sha256 = request.get("request_sha256")
            if (
                request_sha256 is not None
                and getattr(self.server, "tamper_adjudicator_binding", False)
            ):
                request_sha256 = "f" * 64
            if request_sha256 is not None:
                result["request_sha256"] = request_sha256
            response = {
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(result)},
                    }
                ]
            }
        else:
            self.send_error(404)
            return

        encoded = json.dumps(response).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, _format, *_args):
        return


@contextmanager
def _api_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ApiMockHandler)
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _route_environment(base_url, *, same_adjudicator=False):
    pool = {
        "reviewer": {
            "base_url": base_url,
            "model": "reviewer-model",
            "protocol": "openai-responses",
        },
        "adjudicator": {
            "base_url": base_url,
            "model": "adjudicator-model",
            "protocol": "openai-compatible-chat",
        },
    }
    return {
        "TRANSLATORAI_API_POOL": json.dumps(pool),
        "FINAL_REVIEW_MODEL": "pool:reviewer",
        "INITIAL_MODEL": (
            "pool:reviewer" if same_adjudicator else "pool:adjudicator"
        ),
        "TRANSLATORAI_API_PROFILE_SHA256": "1" * 64,
        "PROVIDER_DATA_POLICY": json.dumps(
            {
                "pool-reviewer": list(_GRANTS),
                "pool-adjudicator": list(_GRANTS),
            }
        ),
        "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK": "0",
        "NO_PROXY": "127.0.0.1,localhost",
        "no_proxy": "127.0.0.1,localhost",
    }


def _evaluation_config():
    route = resolve_runtime_api_route("FINAL_REVIEW_MODEL")
    generator_route = dict(route["record"])
    generator_route.update(
        {
            "provider_id": "pool-adjudicator",
            "endpoint": generation_endpoint(
                route["base_url"],
                "openai-compatible-chat",
            ),
            "protocol": "openai-compatible-chat",
            "model": "adjudicator-model",
        }
    )
    parameters = {"temperature": 0, "max_output_tokens": 4096}
    return {
        "schema": EVALUATION_CONFIG_SCHEMA,
        "config_id": "held-out-runner-config",
        "route": route["record"],
        "policy_sha256": REVIEW_POLICY_SHA256,
        "taxonomy_sha256": TAXONOMY_SHA256,
        "reviewer_prompt_sha256": REVIEWER_PROMPT_SHA256,
        "parameters": parameters,
        "stages": {
            "generation": {
                "route": dict(generator_route),
                "prompt_sha256": _GENERATION_PROMPT_SHA256,
                "request_schema": (
                    "translatorai.api-l2-held-out-generation-request.v3"
                ),
                "result_schema": (
                    "translatorai.api-l2-held-out-generation-result.v2"
                ),
                "parameters": dict(parameters),
            },
            "independence_audit": {
                "route": dict(generator_route),
                "prompt_sha256": _INDEPENDENCE_AUDIT_PROMPT_SHA256,
                "request_schema": (
                    "translatorai.api-l2-held-out-independence-audit-request.v2"
                ),
                "result_schema": (
                    "translatorai.api-l2-held-out-independence-audit-result.v2"
                ),
                "parameters": dict(parameters),
            },
            "adjudication": {
                "route": dict(generator_route),
                "prompt_sha256": _ADJUDICATOR_PROMPT_SHA256,
                "request_schema": (
                    "translatorai.api-l2-held-out-adjudication-request.v4"
                ),
                "result_schema": (
                    "translatorai.api-l2-held-out-adjudication-result.v4"
                ),
                "parameters": dict(parameters),
            },
            "reviewer": {
                "route": dict(route["record"]),
                "prompt_sha256": REVIEWER_PROMPT_SHA256,
                "request_schema": (
                    "translatorai.api-l2-route-reviewer-request.v2"
                ),
                "result_schema": (
                    "translatorai.api-l2-route-reviewer-result.v2"
                ),
                "parameters": dict(parameters),
            },
        },
        "sample_plan": {
            "unit_definition": "independent_story_premise_cluster_v1",
            "counting_rule": "one_story_premise_cluster_per_unit",
            "min_independent_units": {
                "severe": 59,
                "major": 29,
                "minor": 9,
                "clean": 59,
            },
            "min_independent_units_by_finding_code": {
                code: 1 for code in sorted(FINDING_TARGETS)
            },
        },
        "qualification_rules": {
            "confidence_method": "one_sided_exact_binomial_95",
            "severity_recall_lower_bounds": {
                "severe": 0.95,
                "major": 0.90,
                "minor": 0.70,
            },
            "clean_false_positive_upper_bound": 0.05,
            "require_zero_missing_results": True,
            "require_zero_abstained_results": True,
            "require_zero_verdict_mismatches": True,
        },
    }


def _qualification_specs():
    severity_by_code = {
        "fidelity.semantic_shift": "severe",
        "completeness.omission": "major",
        "fluency.language_error": "minor",
    }
    positive_findings = [
        {
            "code": code,
            "severity": severity_by_code.get(code, "major"),
        }
        for code in sorted(FINDING_TARGETS)
    ]
    return [
        {
            "unit_id": "positive_story",
            "premise": "An original story about a sealed archive.",
            "case_ids": ["positive_case_a", "positive_case_b"],
            "case_targets": [
                {
                    "case_id": "positive_case_a",
                    "findings": positive_findings,
                },
                {
                    "case_id": "positive_case_b",
                    "findings": [
                        {
                            "code": "fidelity.semantic_shift",
                            "severity": "severe",
                        }
                    ],
                },
            ],
        },
        {
            "unit_id": "clean_story",
            "premise": "An unrelated original story about a lighthouse.",
            "case_ids": ["clean_case_a", "clean_case_b"],
            "case_targets": [
                {"case_id": "clean_case_a", "findings": []},
                {"case_id": "clean_case_b", "findings": []},
            ],
        },
    ]


def _minimum_sample_plan():
    return {
        "min_independent_units": {
            "severe": 1,
            "major": 1,
            "minor": 1,
            "clean": 1,
        },
        "min_independent_units_by_finding_code": {
            code: 1 for code in sorted(FINDING_TARGETS)
        },
    }


def _crash_after_adjudicator_response(args):
    packet, config, key_path, ledger, marker_path = args
    import api_l2_held_out_runner

    original_create = api_l2_held_out_runner._create_exclusive_json

    def crash_after_response(path, value, label):
        if label == "Held-out API adjudicator unit result":
            marker = Path(marker_path)
            pending = marker.with_name(marker.name + ".pending")
            with pending.open("w", encoding="utf-8") as stream:
                stream.write("response-validated-before-unit-save")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(pending, marker)
            os._exit(73)
        return original_create(path, value, label)

    with (
        patch(
            "api_l2_held_out_runner.get_runtime_pool_api_key",
            return_value="synthetic-api-key",
        ),
        patch(
            "api_l2_held_out_runner._create_exclusive_json",
            side_effect=crash_after_response,
        ),
    ):
        asyncio.run(
            run_held_out_api_adjudication(
                packet,
                config,
                key_path,
                intent_ledger=ledger,
                timeout=2,
            )
        )


class ApiL2HeldOutRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = Path(self.enterContext(
            __import__("tempfile").TemporaryDirectory()
        ))
        self.packet = _packet()

    def _run_context(self, server, **environment_changes):
        environment = _route_environment(
            f"http://127.0.0.1:{server.server_port}/v1",
            **environment_changes,
        )
        environment.update(
            {
                key: value
                for key, value in environment_changes.items()
                if key == "INITIAL_MODEL"
            }
        )
        return patch.dict(os.environ, environment)

    def _patch_runtime_key(self):
        return patch(
            "api_l2_held_out_runner.get_runtime_pool_api_key",
            return_value="synthetic-key",
        )

    def _review(self, config, results_path, ledger):
        return asyncio.run(
            run_held_out_api_reviewer(
                self.packet,
                config,
                results_path,
                intent_ledger=ledger,
                timeout=2,
            )
        )

    def test_adjudicator_rejects_quoted_text_as_finding_anchor(self):
        case = self.packet["cases"][0]
        request = {
            "unit": {"id": case["unit_id"], "cases": [case]},
            "request_sha256": "a" * 64,
        }
        result = {
            "schema": HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
            "unit_id": case["unit_id"],
            "request_sha256": request["request_sha256"],
            "independent": True,
            "basis": "Independent synthetic adjudication.",
            "cases": [
                {
                    **_adjudicated_case(case),
                    "findings": [
                        {
                            "code": "terminology.inconsistent_or_wrong",
                            "severity": "minor",
                            "anchor": "quoted candidate wording",
                        }
                    ],
                }
            ],
        }

        with self.assertRaisesRegex(HeldOutRunnerError, "anchor"):
            _validate_unit_result(result, request)

    def test_adjudicator_rejects_non_string_finding_code_cleanly(self):
        case = self.packet["cases"][0]
        request = {
            "unit": {"id": case["unit_id"], "cases": [case]},
            "request_sha256": "a" * 64,
        }
        result = {
            "schema": HELD_OUT_ADJUDICATION_RESULT_SCHEMA,
            "unit_id": case["unit_id"],
            "request_sha256": request["request_sha256"],
            "independent": True,
            "basis": "Independent synthetic adjudication.",
            "cases": [
                {
                    **_adjudicated_case(case),
                    "findings": [
                        {
                            "code": [],
                            "severity": "minor",
                            "anchor": "candidate.paragraphs.0",
                        }
                    ],
                }
            ],
        }

        with self.assertRaisesRegex(HeldOutRunnerError, "finding"):
            _validate_unit_result(result, request)

    def test_adjudicator_schema_only_allows_case_position_anchors(self):
        case = self.packet["cases"][0]
        request = {
            "unit": {
                "id": case["unit_id"],
                "cases": [
                    {
                        **case,
                        "allowed_anchors": [
                            "candidate.paragraphs.0",
                            "candidate.title",
                            "source.paragraphs.0",
                            "source.title",
                        ],
                    }
                ],
            }
        }

        schema = _adjudicator_result_schema(request)
        case_schema = schema["properties"]["cases"]["items"]["anyOf"][0]
        anchor_schema = case_schema["properties"]["findings"]["items"][
            "properties"
        ]["anchor"]

        self.assertEqual(
            anchor_schema.get("enum"),
            [
                "candidate.paragraphs.0",
                "candidate.title",
                "source.paragraphs.0",
                "source.title",
            ],
        )
        self.assertEqual(
            case_schema["properties"]["id"],
            {"type": "string", "const": case["id"]},
        )

    def test_adjudicator_schema_binds_anchors_to_each_case(self):
        request = {
            "unit": {
                "id": "unit_multi",
                "cases": [
                    {
                        "id": "case_a",
                        "allowed_anchors": [
                            "candidate.paragraphs.0",
                            "candidate.title",
                            "source.paragraphs.0",
                            "source.title",
                        ],
                    },
                    {
                        "id": "case_b",
                        "allowed_anchors": [
                            "candidate.paragraphs.0",
                            "candidate.paragraphs.1",
                            "candidate.title",
                            "source.paragraphs.0",
                            "source.paragraphs.1",
                            "source.title",
                        ],
                    },
                ],
            }
        }

        schema = _adjudicator_result_schema(request)
        cases_schema = schema["properties"]["cases"]["items"]
        alternatives = cases_schema["anyOf"]

        self.assertEqual(
            alternatives[0]["properties"]["id"],
            {"type": "string", "const": "case_a"},
        )
        self.assertEqual(
            alternatives[0]["properties"]["findings"]["items"][
                "properties"
            ]["anchor"]["enum"],
            [
                "candidate.paragraphs.0",
                "candidate.title",
                "source.paragraphs.0",
                "source.title",
            ],
        )
        self.assertEqual(
            alternatives[1]["properties"]["id"],
            {"type": "string", "const": "case_b"},
        )
        self.assertEqual(
            alternatives[1]["properties"]["findings"]["items"][
                "properties"
            ]["anchor"]["enum"],
            [
                "candidate.paragraphs.0",
                "candidate.paragraphs.1",
                "candidate.title",
                "source.paragraphs.0",
                "source.paragraphs.1",
                "source.title",
            ],
        )

    def test_adjudicator_rejects_invalid_anchor_before_saving_sidecar(self):
        with _api_server() as server:
            server.invalid_adjudicator_anchor = True
            with self._run_context(server), self._patch_runtime_key():
                key_path = self.temp_dir / "invalid-anchor-key.json"
                ledger = self.temp_dir / "invalid-anchor-ledger"
                with self.assertRaisesRegex(HeldOutRunnerError, "anchor"):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            _evaluation_config(),
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

                unit_directory = key_path.with_name(
                    key_path.name + ".units"
                )
                self.assertEqual(list(unit_directory.iterdir()), [])
                with self.assertRaises(OutboundPermitReplayError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            _evaluation_config(),
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

        self.assertEqual(len(server.requests), 2)

    def test_adjudicator_rejects_tampered_anchor_sidecar_on_resume(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "tampered-anchor-key.json"
                ledger = self.temp_dir / "tampered-anchor-ledger"
                key = asyncio.run(
                    run_held_out_api_adjudication(
                        self.packet,
                        config,
                        key_path,
                        intent_ledger=ledger,
                        timeout=2,
                    )
                )
                sidecar_dir = key_path.with_name(key_path.name + ".units")
                sidecar_path = sidecar_dir / (
                    hashlib.sha256(b"unit_a").hexdigest() + ".json"
                )
                sidecar = json.loads(
                    sidecar_path.read_text(encoding="utf-8")
                )
                sidecar["cases"][0]["findings"] = [
                    {
                        "code": "terminology.inconsistent_or_wrong",
                        "severity": "minor",
                        "anchor": "quoted candidate wording",
                    }
                ]
                sidecar_path.write_text(
                    json.dumps(sidecar, ensure_ascii=False),
                    encoding="utf-8",
                )
                key_path.unlink()

                with self.assertRaisesRegex(HeldOutRunnerError, "anchor"):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

        self.assertEqual(len(server.requests), len(self.packet["cases"]) + 1)
        self.assertFalse(key_path.exists())

    def test_adjudicator_accepts_position_anchor_in_strict_key(self):
        with _api_server() as server:
            server.valid_adjudicator_anchor = True
            with self._run_context(server), self._patch_runtime_key():
                key = asyncio.run(
                    run_held_out_api_adjudication(
                        self.packet,
                        _evaluation_config(),
                        self.temp_dir / "position-anchor-key.json",
                        intent_ledger=self.temp_dir / "position-anchor-ledger",
                        timeout=2,
                    )
                )

        findings = {
            case["id"]: case["findings"]
            for case in key["cases"]
        }
        self.assertEqual(
            findings["case_a"],
            [
                {
                    "code": "terminology.inconsistent_or_wrong",
                    "severity": "minor",
                    "anchor": "candidate.paragraphs.0",
                }
            ],
        )

    def test_builder_binds_all_stages_to_current_api_pool_routes(self):
        with _api_server() as server:
            with self._run_context(server):
                config = build_frozen_evaluation_config(
                    _evaluation_config()["sample_plan"],
                    _evaluation_config()["qualification_rules"],
                )

        self.assertEqual(config["schema"], EVALUATION_CONFIG_SCHEMA)
        self.assertEqual(
            config["stages"]["generation"]["route"],
            config["stages"]["adjudication"]["route"],
        )
        self.assertEqual(
            config["stages"]["reviewer"]["route"],
            config["route"],
        )
        self.assertNotEqual(
            config["stages"]["generation"]["route"],
            config["stages"]["reviewer"]["route"],
        )
        self.assertEqual(config["stages"]["reviewer"]["prompt_sha256"],
                         REVIEWER_PROMPT_SHA256)
        self.assertEqual(server.requests, [])

    def test_generation_route_drift_is_rejected_before_sending(self):
        with _api_server() as server:
            with self._run_context(server):
                config = build_frozen_evaluation_config(
                    _evaluation_config()["sample_plan"],
                    _evaluation_config()["qualification_rules"],
                )
                environment = json.loads(os.environ["TRANSLATORAI_API_POOL"])
                environment["adjudicator"]["model"] = "drifted-model"
                with patch.dict(
                    os.environ,
                    {"TRANSLATORAI_API_POOL": json.dumps(environment)},
                ):
                    with self.assertRaises(HeldOutRunnerError):
                        asyncio.run(
                            generate_held_out_api_packet(
                                "route-drift",
                                [
                                    {
                                        "unit_id": "story_one",
                                        "premise": "A distinct synthetic story.",
                                        "case_ids": ["story_one_01"],
                                    }
                                ],
                                config,
                                self.temp_dir / "route-drift.packet.json",
                                intent_ledger=self.temp_dir / "route-drift-ledger",
                                timeout=2,
                            )
                        )

        self.assertEqual(server.requests, [])

    def test_generation_prompt_and_parameter_drift_are_rejected_before_sending(self):
        with _api_server() as server:
            with self._run_context(server):
                config = build_frozen_evaluation_config(
                    _evaluation_config()["sample_plan"],
                    _evaluation_config()["qualification_rules"],
                )
                config["stages"]["generation"]["prompt_sha256"] = "a" * 64
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        generate_held_out_api_packet(
                            "prompt-drift",
                            [
                                {
                                    "unit_id": "story_one",
                                    "premise": "A distinct synthetic story.",
                                    "case_ids": ["story_one_01"],
                                }
                            ],
                            config,
                            self.temp_dir / "prompt-drift.packet.json",
                            intent_ledger=self.temp_dir / "prompt-drift-ledger",
                            timeout=2,
                        )
                    )

                config = build_frozen_evaluation_config(
                    _evaluation_config()["sample_plan"],
                    _evaluation_config()["qualification_rules"],
                )
                config["stages"]["generation"]["parameters"][
                    "max_output_tokens"
                ] = 0
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        generate_held_out_api_packet(
                            "parameter-drift",
                            [
                                {
                                    "unit_id": "story_one",
                                    "premise": "A distinct synthetic story.",
                                    "case_ids": ["story_one_01"],
                                }
                            ],
                            config,
                            self.temp_dir / "parameter-drift.packet.json",
                            intent_ledger=self.temp_dir / "parameter-drift-ledger",
                            timeout=2,
                        )
                    )

        self.assertEqual(server.requests, [])

    def test_api_generator_writes_packet_with_digest_bound_provenance(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                packet_path = self.temp_dir / "generated.packet.json"
                specs = [
                    {
                        "unit_id": "story_one",
                        "premise": "A distinct synthetic story about a lost key.",
                        "case_ids": ["story_one_01"],
                    },
                    {
                        "unit_id": "story_two",
                        "premise": "A distinct synthetic story about a rain festival.",
                        "case_ids": ["story_two_01"],
                    },
                ]
                packet = asyncio.run(
                    generate_held_out_api_packet(
                        "generated-held-out",
                        specs,
                        config,
                        packet_path,
                        intent_ledger=self.temp_dir / "generator-ledger",
                        timeout=2,
                    )
                )
        self.assertEqual(
            packet["schema"],
            HELD_OUT_PACKET_SCHEMA,
        )
        self.assertEqual(
            len(packet["generation_manifest"]["units"]),
            2,
        )
        self.assertEqual(len(server.requests), 2)
        self.assertTrue(all(
            json.loads(
                next(
                    message["content"]
                    for message in item["payload"]["messages"]
                    if message["role"] == "user"
                )
            )["kind"] == "generate_unit"
            for item in server.requests
        ))
        generation_requests = [
            json.loads(
                next(
                    message["content"]
                    for message in item["payload"]["messages"]
                    if message["role"] == "user"
                )
            )
            for item in server.requests
        ]
        self.assertTrue(all(
            request["task"].find("follows result_schema exactly") >= 0
            and request["result_schema"]["required"]
            == ["schema", "unit_id", "request_sha256", "cases"]
            and "context"
            in request["result_schema"]["properties"]["cases"]["items"][
                "required"
            ]
            and request["result_schema"]["properties"]["unit_id"]["enum"]
            == [request["unit_id"]]
            for request in generation_requests
        ))
        generated_packet = json.loads(
            (self.temp_dir / "generated.packet.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            set(generated_packet["cases"][0]["context"]),
            {
                "story_facts",
                "glossary",
                "character_voice_guides",
                "narrative_style_guides",
                "format_rules",
            },
        )
        self.assertTrue(all(
            "translatorai.api-l2-held-out-independence-audit-result.v2"
            in item["payload"]["messages"][0]["content"]
            for item in server.requests
            if item["path"].endswith("/chat/completions")
            and json.loads(item["payload"]["messages"][0]["content"]).get(
                "kind"
            ) == "independence_audit"
        ))

    def test_seeded_targets_reach_only_generator_and_stay_out_of_packet(self):
        targets = [
            {
                "case_id": "seeded_positive_01",
                "findings": [
                    {
                        "code": "completeness.omission",
                        "severity": "major",
                    }
                ],
            },
            {"case_id": "seeded_clean_01", "findings": []},
        ]
        specs = [
            {
                "unit_id": "seeded_positive",
                "premise": "A distinct story about a delayed train.",
                "case_ids": ["seeded_positive_01"],
                "case_targets": [targets[0]],
            },
            {
                "unit_id": "seeded_clean",
                "premise": "A distinct story about a paper lantern.",
                "case_ids": ["seeded_clean_01"],
                "case_targets": [targets[1]],
            },
        ]
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                packet = asyncio.run(
                    generate_held_out_api_packet(
                        "seeded-held-out",
                        specs,
                        _evaluation_config(),
                        self.temp_dir / "seeded.packet.json",
                        intent_ledger=self.temp_dir / "seeded-ledger",
                        timeout=2,
                    )
                )
                changed_specs = [
                    {
                        **specs[0],
                        "case_targets": [
                            {
                                "case_id": "seeded_positive_01",
                                "findings": [],
                            }
                        ],
                    },
                    specs[1],
                ]
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        generate_held_out_api_packet(
                            "seeded-held-out",
                            changed_specs,
                            _evaluation_config(),
                            self.temp_dir / "seeded.packet.json",
                            intent_ledger=self.temp_dir / "seeded-ledger",
                            timeout=2,
                        )
                    )
                config = _evaluation_config()
                asyncio.run(
                    run_held_out_api_adjudication(
                        packet,
                        config,
                        self.temp_dir / "seeded.answer-key.json",
                        intent_ledger=self.temp_dir / "seeded-ledger",
                        timeout=2,
                    )
                )

        requests = [
            json.loads(
                next(
                    message["content"]
                    for message in item["payload"]["messages"]
                    if message["role"] == "user"
                )
            )
            for item in server.requests
        ]
        generation_requests = [
            request for request in requests
            if request.get("kind") == "generate_unit"
        ]
        self.assertEqual(
            [
                [
                    {
                        "case_id": target["case_id"],
                        "findings": [
                            {
                                "code": finding["code"],
                                "severity": finding["severity"],
                            }
                            for finding in target["findings"]
                        ],
                    }
                    for target in request["case_targets"]
                ]
                for request in generation_requests
            ],
            [[targets[1]], [targets[0]]],
        )
        self.assertTrue(all(
            request["schema"]
            == "translatorai.api-l2-held-out-generation-request.v3"
            for request in generation_requests
        ))
        self.assertTrue(all(
            request["request_sha256"] == canonical_sha256(
                {
                    key: value
                    for key, value in request.items()
                    if key != "request_sha256"
                }
            )
            for request in generation_requests
        ))
        packet_text = json.dumps(packet)
        self.assertNotIn("case_targets", packet_text)
        self.assertNotIn("completeness.omission", packet_text)
        self.assertNotIn('"severity": "major"', packet_text)
        self.assertTrue(all(
            "case_targets" not in request
            for request in requests
            if request.get("kind") != "generate_unit"
        ))
        self.assertEqual(len(server.requests), 5)

    def test_context_dependent_target_without_context_is_rejected(self):
        context_fields_by_code = {
            "continuity.context_conflict": "story_facts",
            "format.structure_mismatch": "format_rules",
            "terminology.inconsistent_or_wrong": "glossary",
            "style.character_voice_mismatch": "character_voice_guides",
            "style.narrative_voice_mismatch": "narrative_style_guides",
        }
        with _api_server() as server:
            server.omit_generation_context = True
            with self._run_context(server), self._patch_runtime_key():
                for index, code in enumerate(context_fields_by_code):
                    with self.subTest(code=code):
                        unit_id = f"context_missing_{index}"
                        case_id = f"{unit_id}_01"
                        spec = {
                            "unit_id": unit_id,
                            "premise": (
                                "A distinct synthetic story about a closed "
                                "station."
                            ),
                            "case_ids": [case_id],
                            "case_targets": [
                                {
                                    "case_id": case_id,
                                    "findings": [
                                        {"code": code, "severity": "major"}
                                    ],
                                }
                            ],
                        }
                        packet_path = self.temp_dir / f"{unit_id}.packet.json"
                        with self.assertRaisesRegex(
                            HeldOutRunnerError,
                            "required review context",
                        ):
                            asyncio.run(
                                generate_held_out_api_packet(
                                    f"{unit_id}-held-out",
                                    [spec],
                                    _evaluation_config(),
                                    packet_path,
                                    intent_ledger=(
                                        self.temp_dir / f"{unit_id}-ledger"
                                    ),
                                    timeout=2,
                                )
                            )
                        self.assertFalse(packet_path.exists())
        self.assertEqual(len(server.requests), len(context_fields_by_code))

    def test_context_dependent_target_requires_and_binds_its_rule(self):
        context_fields_by_code = {
            "continuity.context_conflict": "story_facts",
            "format.structure_mismatch": "format_rules",
            "terminology.inconsistent_or_wrong": "glossary",
            "style.character_voice_mismatch": "character_voice_guides",
            "style.narrative_voice_mismatch": "narrative_style_guides",
        }
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                for index, (code, context_field) in enumerate(
                    context_fields_by_code.items()
                ):
                    with self.subTest(code=code):
                        unit_id = f"context_present_{index}"
                        case_id = f"{unit_id}_01"
                        spec = {
                            "unit_id": unit_id,
                            "premise": (
                                "A distinct synthetic story about a closed "
                                "station."
                            ),
                            "case_ids": [case_id],
                            "case_targets": [
                                {
                                    "case_id": case_id,
                                    "findings": [
                                        {"code": code, "severity": "major"}
                                    ],
                                }
                            ],
                        }
                        packet = asyncio.run(
                            generate_held_out_api_packet(
                                f"{unit_id}-held-out",
                                [spec],
                                _evaluation_config(),
                                self.temp_dir / f"{unit_id}.packet.json",
                                intent_ledger=self.temp_dir / f"{unit_id}-ledger",
                                timeout=2,
                            )
                        )

                        case = packet["cases"][0]
                        self.assertTrue(case["context"][context_field])
                        self.assertEqual(
                            packet["generation_manifest"]["units"][0][
                                "generated_content_sha256"
                            ],
                            canonical_sha256(
                                [
                                    {
                                        "id": case["id"],
                                        "source": case["source"],
                                        "candidate": case["candidate"],
                                        "context": case["context"],
                                    }
                                ]
                            ),
                        )

    def test_api_generator_rejects_unknown_seeded_finding_code_before_send(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        generate_held_out_api_packet(
                            "invalid-seeded-held-out",
                            [
                                {
                                    "unit_id": "invalid_seed",
                                    "premise": "A distinct synthetic premise.",
                                    "case_ids": ["invalid_seed_01"],
                                    "case_targets": [
                                        {
                                            "case_id": "invalid_seed_01",
                                            "findings": [
                                                {
                                                    "code": "unknown.finding",
                                                    "severity": "major",
                                                }
                                            ],
                                        }
                                    ],
                                }
                            ],
                            _evaluation_config(),
                            self.temp_dir / "invalid-seeded.packet.json",
                            intent_ledger=self.temp_dir / "invalid-seeded-ledger",
                            timeout=2,
                        )
                    )

        self.assertEqual(server.requests, [])

    def test_qualification_generation_rejects_underfilled_plan_before_send(self):
        specs = [
            {
                "unit_id": "one_story",
                "premise": "A synthetic story about a sealed archive.",
                "case_ids": ["one_story_01"],
                "case_targets": [
                    {
                        "case_id": "one_story_01",
                        "findings": [
                            {
                                "code": "fidelity.semantic_shift",
                                "severity": "severe",
                            }
                        ],
                    }
                ],
            }
        ]
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                with self.assertRaisesRegex(
                    HeldOutRunnerError,
                    "configured sample minima",
                ):
                    asyncio.run(
                        generate_held_out_api_packet(
                            "underfilled-qualification",
                            specs,
                            config,
                            self.temp_dir / "underfilled.packet.json",
                            intent_ledger=self.temp_dir / "underfilled-ledger",
                            timeout=2,
                            qualification=True,
                        )
                    )

        self.assertEqual(server.requests, [])
        self.assertFalse((self.temp_dir / "underfilled-ledger").exists())

    def test_generator_rejects_duplicate_normalized_premises_before_send(self):
        specs = [
            {
                "unit_id": "premise_story_a",
                "premise": "A distinct synthetic story about a sealed archive.",
                "case_ids": ["premise_case_a"],
            },
            {
                "unit_id": "premise_story_b",
                "premise": (
                    "  ａ DISTINCT synthetic   story about a sealed archive.  "
                ),
                "case_ids": ["premise_case_b"],
            },
        ]
        packet_path = self.temp_dir / "duplicate-premise.packet.json"
        ledger_path = self.temp_dir / "duplicate-premise-ledger"
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        generate_held_out_api_packet(
                            "duplicate-premise-held-out",
                            specs,
                            _evaluation_config(),
                            packet_path,
                            intent_ledger=ledger_path,
                            timeout=2,
                        )
                    )

        self.assertEqual(server.requests, [])
        self.assertFalse(packet_path.exists())
        self.assertFalse(ledger_path.exists())

    def test_qualification_plan_accepts_exact_minima_with_overlapping_strata(self):
        specs = _validate_generation_specs(
            "exact-minima",
            _qualification_specs(),
            _minimum_sample_plan(),
        )

        self.assertEqual(
            [(row["unit_id"], len(row["case_ids"])) for row in specs],
            [("clean_story", 2), ("positive_story", 2)],
        )

    def test_qualification_severity_minimum_counts_independent_units(self):
        sample_plan = _minimum_sample_plan()
        sample_plan["min_independent_units"]["severe"] = 2

        with self.assertRaisesRegex(
            HeldOutRunnerError,
            "configured sample minima",
        ):
            _validate_generation_specs(
                "one-severe-story",
                _qualification_specs(),
                sample_plan,
            )

    def test_qualification_clean_minimum_counts_independent_units(self):
        sample_plan = _minimum_sample_plan()
        sample_plan["min_independent_units"]["clean"] = 2

        with self.assertRaisesRegex(
            HeldOutRunnerError,
            "configured sample minima",
        ):
            _validate_generation_specs(
                "one-clean-story",
                _qualification_specs(),
                sample_plan,
            )

    def test_qualification_finding_code_minimum_counts_independent_units(self):
        sample_plan = _minimum_sample_plan()
        sample_plan["min_independent_units_by_finding_code"][
            "fidelity.semantic_shift"
        ] = 2

        with self.assertRaisesRegex(
            HeldOutRunnerError,
            "configured sample minima",
        ):
            _validate_generation_specs(
                "one-code-story",
                _qualification_specs(),
                sample_plan,
            )

    def test_api_generator_does_not_replay_invalid_unit_response(self):
        with _api_server() as server:
            server.reject_generation = True
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                packet_path = self.temp_dir / "rejected-generated.packet.json"
                specs = [
                    {
                        "unit_id": "story_rejected",
                        "premise": "A synthetic story about a broken compass.",
                        "case_ids": ["story_rejected_01"],
                    },
                ]
                call = lambda: asyncio.run(
                    generate_held_out_api_packet(
                        "rejected-generation",
                        specs,
                        config,
                        packet_path,
                        intent_ledger=self.temp_dir / "rejected-generator-ledger",
                        timeout=2,
                    )
                )
                with self.assertRaises(HeldOutRunnerError):
                    call()
                with self.assertRaises(OutboundPermitReplayError):
                    call()

        self.assertEqual(len(server.requests), 1)

    def test_api_generator_resumes_saved_units_without_resending(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                packet_path = self.temp_dir / "resumable-generated.packet.json"
                specs = [
                    {
                        "unit_id": "story_resume_a",
                        "premise": "A synthetic story about a folded letter.",
                        "case_ids": ["story_resume_a_01"],
                    },
                    {
                        "unit_id": "story_resume_b",
                        "premise": "A synthetic story about a night market.",
                        "case_ids": ["story_resume_b_01"],
                    },
                ]
                import api_l2_held_out_runner as runner

                original_create = runner._create_exclusive_json
                interrupted = False

                def stop_after_first_saved_unit(path, value, label):
                    nonlocal interrupted
                    original_create(path, value, label)
                    if (
                        label == "Held-out API-generated unit"
                        and not interrupted
                    ):
                        interrupted = True
                        raise OSError("synthetic interruption after durable unit")

                with patch.object(
                    runner,
                    "_create_exclusive_json",
                    side_effect=stop_after_first_saved_unit,
                ):
                    with self.assertRaises(OSError):
                        asyncio.run(
                            generate_held_out_api_packet(
                                "resumable-generation",
                                specs,
                                config,
                                packet_path,
                                intent_ledger=self.temp_dir / "resume-generator-ledger",
                                timeout=2,
                            )
                        )

                recovered = asyncio.run(
                    generate_held_out_api_packet(
                        "resumable-generation",
                        specs,
                        config,
                        packet_path,
                        intent_ledger=self.temp_dir / "resume-generator-ledger",
                        timeout=2,
                    )
                )
                self.assertEqual(len(recovered["cases"]), 2)

        self.assertEqual(len(server.requests), 2)

    def test_runtime_route_refuses_missing_required_grants(self):
        with _api_server() as server:
            environment = _route_environment(
                f"http://127.0.0.1:{server.server_port}/v1"
            )
            environment["PROVIDER_DATA_POLICY"] = json.dumps(
                {"pool-reviewer": ["book_knowledge"]}
            )
            with patch.dict(os.environ, environment):
                with self.assertRaises(HeldOutRunnerError):
                    resolve_runtime_api_route("FINAL_REVIEW_MODEL")

        self.assertEqual(server.requests, [])

    def test_runtime_route_accepts_localhost_as_loopback_without_http_flag(self):
        environment = _route_environment("http://localhost:8765/v1")
        with patch.dict(os.environ, environment):
            route = resolve_runtime_api_route("FINAL_REVIEW_MODEL")

        self.assertEqual(
            route["record"]["endpoint"],
            "http://localhost:8765/v1/responses",
        )

    def test_reviewer_binds_route_and_request_and_recovers_without_resending(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                results_path = self.temp_dir / "reviewer-results.json"
                ledger = self.temp_dir / "intent-ledger"
                results = self._review(config, results_path, ledger)
                self.assertEqual(len(results), 2)
                self.assertEqual(len(server.requests), 2)

                for item in server.requests:
                    request_text = item["payload"]["input"][0]["content"]
                    request = json.loads(request_text)
                    self.assertNotIn("unit_id", request)
                    self.assertNotIn("answer_key", request)
                    self.assertNotIn("findings", request)
                    self.assertEqual(
                        set(request["case"]),
                        {"source", "candidate", "context"},
                    )

                recovered = self._review(config, results_path, ledger)

        self.assertEqual(recovered, results)
        self.assertEqual(len(server.requests), 2)
        self.assertTrue(results_path.is_file())

    def test_reviewer_refuses_route_drift_before_sending(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                config["route"]["model"] = "other-model"
                with self.assertRaises(HeldOutRunnerError):
                    self._review(
                        config,
                        self.temp_dir / "drift-results.json",
                        self.temp_dir / "drift-ledger",
                    )

        self.assertEqual(server.requests, [])

    def test_reviewer_does_not_replay_after_response_without_durable_result(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                results_path = self.temp_dir / "crash-results.json"
                ledger = self.temp_dir / "crash-ledger"
                import api_l2_held_out_runner as runner

                original_create = runner._create_exclusive_json

                def fail_case_result(path, value, label):
                    if Path(path).parent.name.endswith(".cases"):
                        raise OSError("synthetic crash before result write")
                    return original_create(path, value, label)

                with patch.object(
                    runner,
                    "_create_exclusive_json",
                    side_effect=fail_case_result,
                ):
                    with self.assertRaises(OSError):
                        self._review(config, results_path, ledger)

                self.assertEqual(len(server.requests), 1)
                with self.assertRaises(OutboundPermitReplayError):
                    self._review(config, results_path, ledger)

        self.assertEqual(len(server.requests), 1)

    def test_reviewer_rejects_mismatched_response_without_persisting_or_replaying(self):
        with _api_server() as server:
            server.tamper_reviewer_request_binding = True
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                results_path = self.temp_dir / "invalid-results.json"
                case_directory = results_path.with_name(
                    results_path.name + ".cases"
                )
                ledger = self.temp_dir / "invalid-ledger"

                with self.assertRaisesRegex(
                    HeldOutRunnerError,
                    "does not match its request",
                ):
                    self._review(config, results_path, ledger)

                self.assertFalse(results_path.exists())
                self.assertEqual(
                    list(case_directory.glob("*.json")),
                    [],
                )
                self.assertEqual(len(server.requests), 1)

                with self.assertRaises(OutboundPermitReplayError):
                    self._review(config, results_path, ledger)

        self.assertEqual(len(server.requests), 1)
        self.assertFalse(results_path.exists())

    def test_reviewer_resume_preserves_prior_sidecars_without_replay(self):
        with _api_server() as server:
            server.tamper_reviewer_request_binding_for_case = "case_b"
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                results_path = self.temp_dir / "partial-results.json"
                case_directory = results_path.with_name(
                    results_path.name + ".cases"
                )
                ledger = self.temp_dir / "partial-ledger"

                with self.assertRaisesRegex(
                    HeldOutRunnerError,
                    "does not match its request",
                ):
                    self._review(config, results_path, ledger)

                sidecars = list(case_directory.glob("*.json"))
                self.assertEqual(len(sidecars), 1)
                prior_sidecar = sidecars[0]
                prior_bytes = prior_sidecar.read_bytes()
                self.assertFalse(results_path.exists())
                self.assertEqual(len(server.requests), 2)

                with self.assertRaises(OutboundPermitReplayError):
                    self._review(config, results_path, ledger)

                self.assertEqual(prior_sidecar.read_bytes(), prior_bytes)
                self.assertEqual(
                    list(case_directory.glob("*.json")),
                    [prior_sidecar],
                )
                self.assertFalse(results_path.exists())

        self.assertEqual(len(server.requests), 2)

    def test_concurrent_reviewer_runs_send_each_case_at_most_once(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                results_path = self.temp_dir / "concurrent-results.json"
                ledger = self.temp_dir / "concurrent-ledger"
                with ThreadPoolExecutor(max_workers=2) as executor:
                    futures = [
                        executor.submit(
                            self._review,
                            config,
                            results_path,
                            ledger,
                        )
                        for _ in range(2)
                    ]
                    outcomes = []
                    for future in futures:
                        try:
                            outcomes.append(future.result())
                        except OutboundPermitReplayError:
                            outcomes.append(None)

        self.assertTrue(any(value is not None for value in outcomes))
        self.assertEqual(len(server.requests), len(self.packet["cases"]))

    def test_adjudicator_is_separate_from_reviewer_results_and_writes_key(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "answer-key.json"
                ledger = self.temp_dir / "adjudicator-ledger"
                key = asyncio.run(
                    run_held_out_api_adjudication(
                        self.packet,
                        config,
                        key_path,
                        intent_ledger=ledger,
                        timeout=2,
                    )
                )
                self.assertEqual(key["schema"], HELD_OUT_KEY_SCHEMA)
                self.assertTrue(key["blind_to_reviewer_results"])
                self.assertEqual(
                    key["packet_content_sha256"],
                    canonical_sha256(self.packet),
                )
                self.assertNotEqual(
                    key["adjudicator_route"],
                    config["route"],
                )
                audit = key["independence_audit"]
                self.assertEqual(
                    audit["unit_ids"],
                    ["unit_a", "unit_b"],
                )
                adjudication_requests = [
                    item
                    for item in server.requests
                    if item["path"].endswith("/chat/completions")
                ]
                self.assertEqual(len(adjudication_requests), 3)
                audit_request = json.loads(
                    next(
                        message["content"]
                        for message in adjudication_requests[0]["payload"]["messages"]
                        if message["role"] == "user"
                    )
                )
                self.assertEqual(audit_request["kind"], "independence_audit")
                self.assertEqual(audit_request["unit_ids"], ["unit_a", "unit_b"])
                self.assertEqual(
                    audit_request["result_schema"]["required"],
                    [
                        "schema",
                        "packet_sha256",
                        "request_sha256",
                        "unit_ids",
                        "independent",
                        "basis",
                        "duplicate_groups",
                    ],
                )
                self.assertIn(
                    "Follow result_schema exactly",
                    audit_request["task"],
                )
                self.assertNotIn("reviewer_results", audit_request)
                self.assertNotIn("answer_key", audit_request)
                for item in adjudication_requests:
                    request = json.loads(
                        next(
                            message["content"]
                            for message in item["payload"]["messages"]
                            if message["role"] == "user"
                        )
                    )
                    if request.get("kind") == "independence_audit":
                        continue
                    self.assertEqual(
                        request["schema"],
                        "translatorai.api-l2-held-out-adjudication-request.v4",
                    )
                    self.assertIn(
                        "Follow result_schema exactly",
                        request["task"],
                    )
                    self.assertIn(
                        "Treat supplied context as version-bound evidence",
                        request["task"],
                    )
                    expected_cases = {
                        case["id"]: case
                        for case in self.packet["cases"]
                    }
                    for case in request["unit"]["cases"]:
                        self.assertEqual(
                            case["context"],
                            expected_cases[case["id"]]["context"],
                        )
                    self.assertEqual(
                        request["result_schema"]["required"],
                        [
                            "schema",
                            "unit_id",
                            "request_sha256",
                            "independent",
                            "basis",
                            "cases",
                        ],
                    )
                    request_without_digest = {
                        key: value
                        for key, value in request.items()
                        if key != "request_sha256"
                    }
                    expected_request_sha256 = hashlib.sha256(
                        json.dumps(
                            request_without_digest,
                            ensure_ascii=False,
                            sort_keys=True,
                            separators=(",", ":"),
                            allow_nan=False,
                        ).encode("utf-8")
                    ).hexdigest()
                    self.assertEqual(
                        request["request_sha256"],
                        expected_request_sha256,
                    )
                    self.assertEqual(
                        request["adjudicator_route_sha256"],
                        canonical_sha256(
                            resolve_runtime_api_route("INITIAL_MODEL")[
                                "record"
                            ]
                        ),
                    )
                    self.assertIn("unit", request)
                    self.assertNotIn("reviewer_results", request)
                    self.assertNotIn("answer_key", request)
                self.assertEqual(
                    key["adjudicator_requests_sha256"],
                    canonical_sha256(
                        [
                            {
                                "unit_id": item["unit"]["id"],
                                "request_sha256": item["request_sha256"],
                            }
                            for item in sorted(
                                (
                                    json.loads(
                                        next(
                                            message["content"]
                                            for message in request["payload"][
                                                "messages"
                                            ]
                                            if message["role"] == "user"
                                        )
                                    )
                                    for request in adjudication_requests
                                    if not json.loads(
                                        next(
                                            message["content"]
                                            for message in request["payload"][
                                                "messages"
                                            ]
                                            if message["role"] == "user"
                                        )
                                    ).get("kind")
                                    == "independence_audit"
                                ),
                                key=lambda request: request["unit"]["id"],
                            )
                        ]
                    ),
                )

                recovered = asyncio.run(
                    run_held_out_api_adjudication(
                        self.packet,
                        config,
                        key_path,
                        intent_ledger=ledger,
                        timeout=2,
                    )
                )

        self.assertEqual(recovered, key)
        self.assertEqual(len(server.requests), 3)
        self.assertTrue(key_path.is_file())

    def test_adjudicator_rejects_a_response_bound_to_another_request(self):
        with _api_server() as server:
            server.tamper_adjudicator_binding = True
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "mismatched-key.json"
                ledger = self.temp_dir / "mismatched-ledger"
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

                self.assertFalse(key_path.exists())
                self.assertEqual(len(server.requests), 1)
                with self.assertRaises(OutboundPermitReplayError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

        self.assertEqual(len(server.requests), 1)

    def test_adjudicator_refuses_nonindependent_packet_before_key_creation(self):
        with _api_server() as server:
            server.reject_independence_audit = True
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "dependent-key.json"
                ledger = self.temp_dir / "dependent-ledger"
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )
                self.assertFalse(key_path.exists())
                self.assertEqual(len(server.requests), 1)
                with self.assertRaises(OutboundPermitReplayError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

        self.assertEqual(len(server.requests), 1)

    def test_adjudicator_revalidates_saved_packet_audit_before_resume(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "audit-drift-key.json"
                ledger = self.temp_dir / "audit-drift-ledger"
                import api_l2_held_out_runner as runner

                original_create = runner._create_exclusive_json

                def stop_after_audit(path, value, label):
                    if label == "Held-out API independence audit":
                        original_create(path, value, label)
                        raise OSError("synthetic interruption after audit save")
                    return original_create(path, value, label)

                with patch.object(
                    runner,
                    "_create_exclusive_json",
                    side_effect=stop_after_audit,
                ):
                    with self.assertRaises(OSError):
                        asyncio.run(
                            run_held_out_api_adjudication(
                                self.packet,
                                config,
                                key_path,
                                intent_ledger=ledger,
                                timeout=2,
                            )
                        )

                audit_path = key_path.with_name(
                    key_path.name + ".independence"
                ) / "audit.json"
                audit = json.loads(audit_path.read_text(encoding="utf-8"))
                audit["unit_ids"] = ["unit_a"]
                audit_path.write_text(
                    json.dumps(audit),
                    encoding="utf-8",
                )
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

        self.assertEqual(len(server.requests), 1)

    def test_concurrent_adjudicator_runs_send_each_unit_at_most_once(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "concurrent-key.json"
                ledger = self.temp_dir / "concurrent-adjudicator-ledger"

                def run_once():
                    return asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

                with ThreadPoolExecutor(max_workers=2) as executor:
                    futures = [
                        executor.submit(run_once)
                        for _ in range(2)
                    ]
                    outcomes = []
                    for future in futures:
                        try:
                            outcomes.append(future.result())
                        except OutboundPermitReplayError:
                            outcomes.append(None)

        self.assertTrue(any(value is not None for value in outcomes))
        self.assertEqual(len(server.requests), len(self.packet["cases"]) + 1)

    def test_adjudicator_recovers_key_after_create_only_race(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "key-create-race.json"
                ledger = self.temp_dir / "key-create-race-ledger"
                runner = __import__("api_l2_held_out_runner")
                original_create = runner._create_exclusive_json

                def create_then_report_race(path, value, label):
                    original_create(path, value, label)
                    if label == "Held-out API adjudicator key":
                        raise HeldOutEvaluationError(
                            "Synthetic create-only key race."
                        )

                with patch.object(
                    runner,
                    "_create_exclusive_json",
                    side_effect=create_then_report_race,
                ):
                    key = asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

                self.assertTrue(key_path.is_file())
                self.assertEqual(
                    json.loads(key_path.read_text(encoding="utf-8")),
                    key,
                )

        self.assertEqual(len(server.requests), len(self.packet["cases"]) + 1)

    def test_adjudicator_does_not_replay_after_response_without_saved_unit(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "recovery-key.json"
                ledger = self.temp_dir / "recovery-adjudicator-ledger"
                original_create = (
                    __import__("api_l2_held_out_runner")
                    ._create_exclusive_json
                )

                def fail_unit_result(path, value, label):
                    if label == "Held-out API adjudicator unit result":
                        raise OSError("synthetic durable write failure")
                    return original_create(path, value, label)

                with patch(
                    "api_l2_held_out_runner._create_exclusive_json",
                    side_effect=fail_unit_result,
                ):
                    with self.assertRaises(OSError):
                        asyncio.run(
                            run_held_out_api_adjudication(
                                self.packet,
                                config,
                                key_path,
                                intent_ledger=ledger,
                                timeout=2,
                            )
                        )

                self.assertFalse(key_path.exists())
                with self.assertRaises(OutboundPermitReplayError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

        self.assertEqual(len(server.requests), 2)

    def test_adjudicator_process_crash_after_response_does_not_resend(self):
        with _api_server() as server:
            with self._run_context(server):
                config = _evaluation_config()
                key_path = self.temp_dir / "crash-recovery-key.json"
                ledger = self.temp_dir / "crash-recovery-adjudicator-ledger"
                marker = self.temp_dir / "adjudicator-response.marker"
                args = (
                    self.packet,
                    config,
                    key_path,
                    ledger,
                    marker,
                )
                process = multiprocessing.get_context("spawn").Process(
                    target=_crash_after_adjudicator_response,
                    args=(args,),
                )
                process.start()
                process.join(timeout=20)
                if process.is_alive():
                    process.terminate()
                    process.join()
                    self.fail("adjudicator child did not reach crash checkpoint")

                self.assertEqual(process.exitcode, 73)
                self.assertEqual(
                    marker.read_text(encoding="utf-8"),
                    "response-validated-before-unit-save",
                )
                self.assertFalse(key_path.exists())
                with self._patch_runtime_key():
                    with self.assertRaises(OutboundPermitReplayError):
                        asyncio.run(
                            run_held_out_api_adjudication(
                                self.packet,
                                config,
                                key_path,
                                intent_ledger=ledger,
                                timeout=2,
                            )
                        )

        self.assertEqual(len(server.requests), 2)

    def test_adjudicator_refuses_same_route_as_reviewer(self):
        with _api_server() as server:
            with patch.dict(
                os.environ,
                _route_environment(
                    f"http://127.0.0.1:{server.server_port}/v1",
                    same_adjudicator=True,
                ),
            ), self._patch_runtime_key():
                config = _evaluation_config()
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            self.temp_dir / "same-route-key.json",
                            intent_ledger=self.temp_dir / "same-route-ledger",
                            timeout=2,
                        )
                    )

        self.assertEqual(server.requests, [])

    def test_adjudicator_refuses_missing_text_grant_before_send(self):
        with _api_server() as server:
            environment = _route_environment(
                f"http://127.0.0.1:{server.server_port}/v1"
            )
            environment["PROVIDER_DATA_POLICY"] = json.dumps(
                {
                    "pool-reviewer": list(_GRANTS),
                    "pool-adjudicator": ["source_text"],
                }
            )
            with patch.dict(os.environ, environment):
                config = _evaluation_config()
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            config,
                            self.temp_dir / "missing-grant-key.json",
                            intent_ledger=self.temp_dir / "missing-grant-ledger",
                            timeout=2,
                        )
                    )

        self.assertEqual(server.requests, [])

    def test_saved_adjudication_key_rejects_evaluation_config_drift(self):
        with _api_server() as server:
            with self._run_context(server), self._patch_runtime_key():
                config = _evaluation_config()
                key_path = self.temp_dir / "stale-key.json"
                ledger = self.temp_dir / "stale-key-ledger"
                asyncio.run(
                    run_held_out_api_adjudication(
                        self.packet,
                        config,
                        key_path,
                        intent_ledger=ledger,
                        timeout=2,
                    )
                )
                changed_config = dict(config)
                changed_config["parameters"] = {
                    **config["parameters"],
                    "max_output_tokens": 2048,
                }
                with self.assertRaises(HeldOutRunnerError):
                    asyncio.run(
                        run_held_out_api_adjudication(
                            self.packet,
                            changed_config,
                            key_path,
                            intent_ledger=ledger,
                            timeout=2,
                        )
                    )

        self.assertEqual(len(server.requests), 3)


if __name__ == "__main__":
    unittest.main()
