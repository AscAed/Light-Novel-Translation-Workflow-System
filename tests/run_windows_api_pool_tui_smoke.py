"""Run isolated API pool configuration smokes in a Windows terminal."""

import argparse
from contextlib import contextmanager, nullcontext
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import json
import re
import subprocess
import sys
import tempfile
import threading
from types import ModuleType
from unittest.mock import patch
from urllib.request import ProxyHandler, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import api_pool_store
import api_protocols
import credential_store
from model_capability_store import capability_registry_path, load_registry
from official_model_catalog import catalog_cache_path
from public_model_binding_store import (
    load_public_model_bindings,
    public_model_bindings_path,
)
from pipeline import validate_provider_base_url
from scripts import configure_api_pool


class _LoopbackProbeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._respond()

    def do_POST(self):
        self._respond()

    def _respond(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        request_payload = json.loads(body) if body else None
        api_key = (
            self.headers.get("Authorization")
            or self.headers.get("x-api-key")
            or self.headers.get("x-goog-api-key")
        )
        self.server.requests.append(
            (
                self.command,
                self.path,
                api_key,
                body,
                self.headers.get("anthropic-version"),
            )
        )
        gemini_probe_service = getattr(
            self.server,
            "gemini_probe_service",
            None,
        )
        if gemini_probe_service is not None:
            expected_paths = {
                "decision": {"/v1beta/decisions"},
                "embedding": {
                    "/v1beta/models/gemini-embedding-2:countTokens",
                    "/v1beta/models/gemini-embedding-2:batchEmbedContents",
                },
            }
            if (
                self.command != "POST"
                or self.path not in expected_paths[gemini_probe_service]
            ):
                self.send_error(404)
                return
            token_preflight = (
                gemini_probe_service == "embedding"
                and self.path.endswith(":countTokens")
            )
            status = (
                getattr(self.server, "gemini_count_tokens_status", 200)
                if token_preflight
                else getattr(self.server, "gemini_probe_status", 200)
            )
            self.server.responses.append(status)
            if status != 200:
                payload = {
                    "error": {
                        "code": status,
                        "message": "synthetic provider error",
                    }
                }
            elif token_preflight:
                payload = {"totalTokens": 8}
            elif gemini_probe_service == "decision":
                payload = {
                    "usage": {
                        "total_input_tokens": 37,
                        "total_cached_tokens": 7,
                    },
                    "answers": {
                        "synthetic_noul": {
                            "type": "noul",
                            "noul": 0.95,
                            "confidence": 0.95,
                        },
                        "synthetic_choice": {
                            "type": "choice",
                            "choice": "correct",
                            "probabilities": {
                                "correct": 0.95,
                                "incorrect": 0.05,
                            },
                            "confidence": 0.95,
                        },
                        "synthetic_score": {
                            "type": "score",
                            "legend": {
                                "0": "The arithmetic statement is incorrect.",
                                "1": "The arithmetic statement is uncertain.",
                                "2": "The arithmetic statement is correct.",
                            },
                            "probabilities": {
                                "0": 0.01,
                                "1": 0.04,
                                "2": 0.95,
                            },
                            "score": 1.94,
                            "confidence": 0.95,
                        }
                    }
                }
            else:
                requests = request_payload.get("requests", [])
                output_dimensions = (
                    requests[0].get(
                        "outputDimensionality",
                        requests[0].get("output_dimensionality", 768),
                    )
                    if requests
                    else 768
                )
                payload = {
                    "embeddings": [
                        {"values": [0.25] * output_dimensions}
                        for _ in requests
                    ]
                }
            response = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)
            return

        protocol = self.server.protocol
        models_path = (
            "/v1beta/models"
            if protocol == "google-interactions"
            else "/v1/models"
        )
        generation_paths = {
            "openai-compatible-chat": "/v1/chat/completions",
            "openai-responses": "/v1/responses",
            "anthropic-messages": "/v1/messages",
            "google-interactions": "/v1/interactions",
        }
        if self.command == "GET" and self.path == models_path:
            model_ids = (
                []
                if getattr(self.server, "empty_catalog", False)
                else (
                    [
                        {"name": "models/synthetic-configured-model"},
                        {"name": "models/synthetic-selected-model"},
                    ]
                    if protocol == "google-interactions"
                    else [
                        {"id": "synthetic-configured-model"},
                        {"id": "synthetic-selected-model"},
                    ]
                )
            )
            payload = (
                {"models": model_ids}
                if protocol == "google-interactions"
                else {"data": model_ids}
            )
        elif (
            self.command == "POST"
            and self.path == generation_paths.get(protocol)
        ):
            generation_status = getattr(self.server, "generation_status", None)
            if generation_status is not None:
                self.server.responses.append(generation_status)
                response = json.dumps(
                    {
                        "error": {
                            "code": generation_status,
                            "message": "synthetic rate limit",
                        }
                    }
                ).encode("utf-8")
                self.send_response(generation_status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response)))
                self.send_header("X-Request-ID", "synthetic-request-id")
                self.end_headers()
                self.wfile.write(response)
                return
            self.server.responses.append(200)
            response_text = "synthetic response body not for display"
            payloads = {
                "openai-compatible-chat": {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": response_text,
                            },
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 8,
                        "completion_tokens": 1,
                    },
                },
                "openai-responses": {
                    "status": "completed",
                    "output_text": response_text,
                    "usage": {"input_tokens": 8, "output_tokens": 1},
                },
                "anthropic-messages": {
                    "content": [{"type": "text", "text": response_text}],
                    "stop_reason": "end_turn",
                    "usage": {"input_tokens": 8, "output_tokens": 1},
                },
                "google-interactions": {
                    "status": "completed",
                    "output_text": response_text,
                    "usage": {"input_tokens": 8, "output_tokens": 1},
                },
            }
            payload = {
                "id": "synthetic-response",
                "model": "synthetic-selected-model",
                **payloads[protocol],
            }
        else:
            self.send_error(404)
            return
        response = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.send_header("X-Request-ID", "synthetic-request-id")
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, _format, *_args):
        return


@contextmanager
def _loopback_probe_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _LoopbackProbeHandler)
    server.requests = []
    server.responses = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Run one isolated Windows API pool TUI smoke scenario."
    )
    scenarios = parser.add_mutually_exclusive_group()
    scenario_flags = {
        "--endpoint-edit": "endpoint_edit",
        "--capabilities": "capabilities",
        "--capabilities-line-mode": "capabilities_line_mode",
        "--catalog-import": "catalog_import",
        "--profile-catalog-scan": "profile_catalog_scan",
        "--decision-catalog-import": "decision_catalog_import",
        "--embedding-catalog-import": "embedding_catalog_import",
        "--new-profile": "new_profile",
        "--new-profile-complex": "new_profile_complex",
        "--new-profile-google": "new_profile_google",
        "--new-profile-responses": "new_profile_responses",
        "--new-profile-anthropic": "new_profile_anthropic",
        "--add-api": "add_api",
        "--decision-binding": "decision_binding",
        "--decision-reject": "decision_reject",
        "--decision-rotation": "decision_rotation",
        "--decision-disable": "decision_disable",
        "--embedding-binding": "embedding_binding",
        "--embedding-disable": "embedding_disable",
        "--loopback-decision-probe": "loopback_decision_probe",
        "--loopback-decision-probe-429": "loopback_decision_probe_429",
        "--loopback-embedding-probe": "loopback_embedding_probe",
        "--loopback-embedding-probe-429": "loopback_embedding_probe_429",
        "--loopback-embedding-count-tokens-429": "loopback_embedding_count_tokens_429",
        "--loopback-probe": "loopback_probe",
        "--loopback-probe-responses": "loopback_probe_responses",
        "--loopback-probe-anthropic": "loopback_probe_anthropic",
        "--loopback-probe-google": "loopback_probe_google",
        "--loopback-catalog-empty-google": "loopback_catalog_empty_google",
        "--loopback-generation-429-google": "loopback_generation_429_google",
        "--unified-temporary-probe": "unified_temporary_probe",
        "--unified-keyboard-temporary-probe": "unified_keyboard_temporary_probe",
        "--unified-keyboard-save-profile": "unified_keyboard_save_profile",
        "--unified-keyboard-reasoning-intents": "unified_keyboard_reasoning_intents",
        "--unified-keyboard-api-diagnose": "unified_keyboard_api_diagnose",
        "--migrate-v5": "migrate_v5",
        "--remove-api": "remove_api",
        "--clear-all": "clear_all",
    }
    for flag, destination in scenario_flags.items():
        scenarios.add_argument(flag, dest=destination, action="store_true")
    scenarios.add_argument(
        "--protocol-edit",
        nargs="?",
        const="openai-responses",
        choices=sorted(api_protocols.SUPPORTED_GENERATION_PROTOCOLS),
        help="Edit the saved API protocol; defaults to openai-responses.",
    )
    return parser.parse_args(argv)


@contextmanager
def _deny_workflow_handoff():
    translator_cli_stub = ModuleType("translator_cli")

    def reject_workflow_handoff(*_args, **_kwargs):
        raise RuntimeError(
            "The API pool TUI smoke must not enter the workflow menu."
        )

    translator_cli_stub.run_session = reject_workflow_handoff
    with patch.dict(sys.modules, {"translator_cli": translator_cli_stub}):
        yield


def _run_api_pool_wizard(*args):
    with _deny_workflow_handoff():
        return configure_api_pool.main(list(args))


def _seed_official_model_catalog_cache(profile_path):
    fetched_at = "2026-11-29T08:00:00+00:00"
    documents = (
        (
            "index",
            "https://developers.openai.com/api/docs/models/all.md",
            "# All models\n## Flagship models\n"
            "- [GPT-4.1](/api/docs/models/gpt-4.1.md): Synthetic model fixture.\n",
        ),
        (
            "detail",
            "https://developers.openai.com/api/docs/models/gpt-4.1.md",
            "# GPT-4.1\nModel ID: `gpt-4.1`\n\n## Model details\n"
            "- Input modalities: text, image\n"
            "- Output modalities: text\n"
            "- 1,047,576 context window\n"
            "- Maximum input tokens: 1,000,000\n"
            "- 32,768 max output tokens\n",
        ),
    )
    snapshot = {
        "version": 1,
        "refreshed_at": fetched_at,
        "documents": [
            {
                "provider": "openai",
                "kind": kind,
                "url": url,
                "fetched_at": fetched_at,
                "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                "content": content,
            }
            for kind, url, content in documents
        ],
    }
    cache_path = catalog_cache_path(profile_path)
    cache_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return cache_path


def _seed_google_model_catalog_cache(profile_path, model_id):
    fetched_at = "2026-11-29T08:00:00+00:00"
    detail_pages = {
        "gemini-decision-1": """# Gemini Decision 1
Returns calibrated outcomes with zero output tokens for shared input up to 262,144 tokens.

## Model code
`gemini-decision-1`
""",
        "gemini-embedding-2": """# Gemini Embedding 2
## gemini-embedding-2
* **Model code**
  `gemini-embedding-2`
* **Inputs** Text, image, video, audio, PDF
  **Output** Text embeddings
* **Input token limit** 8,192
* **Output dimension size** Flexible, supports: 128 - 3072, Recommended: 768, 1536, 3072
""",
    }
    index_url = "https://aistudio.google.com/docs/models.md"
    detail_url = f"https://aistudio.google.com/docs/models/{model_id}.md"
    index = (
        "# Gemini models\n"
        "* [Gemini Decision 1](/docs/models/gemini-decision-1)\n"
        "* Calibrated decisions.\n"
        "* `gemini-decision-1`\n"
        "* [Gemini Embedding 2](/docs/models/gemini-embedding-2)\n"
        "* Multimodal embeddings.\n"
        "* `gemini-embedding-2`\n"
    )
    documents = (
        ("index", index_url, index),
        ("detail", detail_url, detail_pages[model_id]),
    )
    snapshot = {
        "version": 1,
        "refreshed_at": fetched_at,
        "documents": [
            {
                "provider": "google",
                "kind": kind,
                "url": url,
                "fetched_at": fetched_at,
                "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                "content": content,
            }
            for kind, url, content in documents
        ],
    }
    cache_path = catalog_cache_path(profile_path)
    cache_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return cache_path


def _seed_profile_route_catalog_cache(profile_path):
    fetched_at = "2026-11-29T08:00:00+00:00"
    documents = (
        (
            "openai",
            "index",
            "https://developers.openai.com/api/docs/models/all.md",
            "# All models\n## Flagship models\n"
            "- [GPT-4.1](/api/docs/models/gpt-4.1.md): Synthetic model fixture.\n",
        ),
        (
            "openai",
            "detail",
            "https://developers.openai.com/api/docs/models/gpt-4.1.md",
            "# GPT-4.1\nModel ID: `gpt-4.1`\n\n## Model details\n"
            "- Input modalities: text, image\n"
            "- Output modalities: text\n"
            "- 1,047,576 context window\n"
            "- Maximum input tokens: 1,000,000\n"
            "- 32,768 max output tokens\n",
        ),
        (
            "anthropic",
            "index",
            "https://platform.claude.com/docs/en/models/overview.md",
            "| Feature | Claude Sonnet 5.5 |\n"
            "| :---- | :---- |\n"
            "| Description | Synthetic model fixture |\n"
            "| Model page | [Sonnet](https://platform.claude.com/docs/en/models/sonnet-5-5/overview) |\n"
            "| Claude API ID | `claude-sonnet-5-5-20251101` |\n",
        ),
        (
            "google",
            "index",
            "https://aistudio.google.com/docs/models.md",
            "# Gemini models\n"
            "* [Gemini Decision 1](/docs/models/gemini-decision-1)\n"
            "* Calibrated decisions.\n"
            "* `gemini-decision-1`\n"
            "* [Gemini Embedding 2](/docs/models/gemini-embedding-2)\n"
            "* Multimodal embeddings.\n"
            "* `gemini-embedding-2`\n",
        ),
        (
            "google",
            "detail",
            "https://aistudio.google.com/docs/models/gemini-decision-1.md",
            """# Gemini Decision 1
Returns calibrated outcomes with zero output tokens for shared input up to 262,144 tokens.

## Model code
`gemini-decision-1`
""",
        ),
        (
            "google",
            "detail",
            "https://aistudio.google.com/docs/models/gemini-embedding-2.md",
            """# Gemini Embedding 2
## gemini-embedding-2
* **Model code**
  `gemini-embedding-2`
* **Inputs** Text, image, video, audio, PDF
  **Output** Text embeddings
* **Input token limit** 8,192
* **Output dimension size** Flexible, supports: 128 - 3072, Recommended: 768, 1536, 3072
""",
        ),
    )
    snapshot = {
        "version": 1,
        "refreshed_at": fetched_at,
        "documents": [
            {
                "provider": provider,
                "kind": kind,
                "url": url,
                "fetched_at": fetched_at,
                "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                "content": content,
            }
            for provider, kind, url, content in documents
        ],
    }
    cache_path = catalog_cache_path(profile_path)
    cache_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return cache_path


def main():
    args = _parse_args()
    vault = {}
    credential_reads = []
    api_pool_store.write_secret = lambda ref, value: vault.update(
        {ref: value}
    )

    def read_synthetic_secret(reference):
        credential_reads.append(reference)
        return vault[reference]

    api_pool_store.read_secret = read_synthetic_secret
    api_pool_store.delete_secret = lambda ref: vault.pop(ref, None)

    protocol_edit_protocol = args.protocol_edit or "openai-responses"
    scenarios = {
        destination: getattr(args, destination)
        for destination in (
            "endpoint_edit",
            "capabilities",
            "capabilities_line_mode",
            "catalog_import",
            "profile_catalog_scan",
            "decision_catalog_import",
            "embedding_catalog_import",
            "new_profile",
            "new_profile_complex",
            "new_profile_google",
            "new_profile_responses",
            "new_profile_anthropic",
            "add_api",
            "decision_binding",
            "decision_reject",
            "decision_rotation",
            "decision_disable",
            "embedding_binding",
            "embedding_disable",
            "loopback_decision_probe",
            "loopback_decision_probe_429",
            "loopback_embedding_probe",
            "loopback_embedding_probe_429",
            "loopback_embedding_count_tokens_429",
            "loopback_probe",
            "loopback_probe_responses",
            "loopback_probe_anthropic",
            "loopback_probe_google",
            "loopback_catalog_empty_google",
            "loopback_generation_429_google",
            "unified_temporary_probe",
            "unified_keyboard_temporary_probe",
            "unified_keyboard_save_profile",
            "unified_keyboard_reasoning_intents",
            "unified_keyboard_api_diagnose",
            "migrate_v5",
            "remove_api",
            "clear_all",
        )
    }
    scenarios["protocol_edit"] = args.protocol_edit is not None
    endpoint_edit = scenarios["endpoint_edit"]
    protocol_edit = scenarios["protocol_edit"]
    protocol_edit_initial_protocol = (
        "openai-responses"
        if protocol_edit_protocol == "openai-compatible-chat"
        else "openai-compatible-chat"
    )
    capabilities = (
        scenarios["capabilities"]
        or scenarios["capabilities_line_mode"]
        or scenarios["catalog_import"]
        or scenarios["profile_catalog_scan"]
        or scenarios["decision_catalog_import"]
        or scenarios["embedding_catalog_import"]
    )
    capabilities_line_mode = scenarios["capabilities_line_mode"]
    new_profile_protocols = {
        "new_profile_responses": "openai-responses",
        "new_profile_anthropic": "anthropic-messages",
        "new_profile_google": "google-interactions",
    }
    selected_new_profile_protocol = next(
        (
            protocol
            for scenario, protocol in new_profile_protocols.items()
            if scenarios[scenario]
        ),
        None,
    )
    new_profile = scenarios["new_profile"] or scenarios[
        "new_profile_complex"
    ] or (
        selected_new_profile_protocol is not None
    )
    loopback_probe_protocols = {
        "loopback_probe": "openai-compatible-chat",
        "loopback_probe_responses": "openai-responses",
        "loopback_probe_anthropic": "anthropic-messages",
        "loopback_probe_google": "google-interactions",
        "loopback_catalog_empty_google": "google-interactions",
        "loopback_generation_429_google": "google-interactions",
    }
    selected_loopback_protocol = next(
        (
            protocol
            for scenario, protocol in loopback_probe_protocols.items()
            if scenarios[scenario]
        ),
        None,
    )
    loopback_probe = selected_loopback_protocol is not None
    gemini_probe_service = (
        "decision"
        if (
            scenarios["loopback_decision_probe"]
            or scenarios["loopback_decision_probe_429"]
        )
        else "embedding"
        if (
            scenarios["loopback_embedding_probe"]
            or scenarios["loopback_embedding_probe_429"]
            or scenarios["loopback_embedding_count_tokens_429"]
        )
        else None
    )
    gemini_probe_count_tokens_failure = scenarios[
        "loopback_embedding_count_tokens_429"
    ]
    gemini_probe_failure = (
        scenarios["loopback_decision_probe_429"]
        or scenarios["loopback_embedding_probe_429"]
    )
    gemini_probe_has_failure = (
        gemini_probe_failure or gemini_probe_count_tokens_failure
    )
    unified_keyboard_temporary_probe = scenarios[
        "unified_keyboard_temporary_probe"
    ]
    unified_keyboard_save_profile = scenarios[
        "unified_keyboard_save_profile"
    ]
    unified_keyboard_reasoning_intents = scenarios[
        "unified_keyboard_reasoning_intents"
    ]
    unified_keyboard_api_diagnose = scenarios[
        "unified_keyboard_api_diagnose"
    ]
    unified_temporary_probe = (
        scenarios["unified_temporary_probe"]
        or unified_keyboard_temporary_probe
    )
    unified_dispatch = (
        unified_temporary_probe
        or unified_keyboard_save_profile
        or unified_keyboard_reasoning_intents
        or unified_keyboard_api_diagnose
    )
    if (
        unified_keyboard_save_profile
        or unified_keyboard_reasoning_intents
    ) and os.name != "nt":
        print("The selected keyboard profile scenario requires Windows Credential Manager.")
        return 2
    migrate_v5 = scenarios["migrate_v5"]
    remove_api = scenarios["remove_api"]
    clear_all = scenarios["clear_all"]
    roles = tuple(role for role, _, _ in configure_api_pool.ROLES)
    saved_profile_roles = tuple(
        role
        for role in roles
        if role
        not in {
            "REWORK_MODEL",
            "KNOWLEDGE_REVIEW_MODEL",
            "METADATA_TRANSLATION_MODEL",
        }
    )
    slots = (
        ("main",)
        if (
            endpoint_edit
            or protocol_edit
            or migrate_v5
            or capabilities
            or scenarios["decision_binding"]
            or scenarios["decision_reject"]
            or scenarios["decision_rotation"]
            or scenarios["decision_disable"]
            or scenarios["embedding_binding"]
            or scenarios["embedding_disable"]
            or gemini_probe_service is not None
            or loopback_probe
            or unified_dispatch
        )
        else ("main", "secondary")
    )
    pool = {}
    for slot in slots:
        pool[slot] = {
            "base_url": f"https://{slot}.test/v1",
            "model": (
                "gpt-4.1"
                if (
                    scenarios["catalog_import"]
                    or scenarios["profile_catalog_scan"]
                )
                and slot == "main"
                else f"synthetic-{slot}-model"
            ),
            "protocol": (
                protocol_edit_initial_protocol
                if protocol_edit
                else "openai-compatible-chat"
            ),
            "model_origin_class": (
                "domestic" if endpoint_edit or protocol_edit else "unknown"
            ),
            "model_producer": (
                "Synthetic Producer" if endpoint_edit or protocol_edit else ""
            ),
            "model_origin_evidence": (
                "synthetic fixture" if endpoint_edit or protocol_edit else ""
            ),
            "model_origin_verified_at": (
                "2026-11-24" if endpoint_edit or protocol_edit else ""
            ),
        }
    assignments = {role: "main" for role in saved_profile_roles}
    grants = configure_api_pool._minimum_grants(
        assignments,
        "",
        version=6,
    )
    keys = {slot: f"synthetic-{slot}-key" for slot in slots}
    initial_decision = None
    if (
        unified_keyboard_api_diagnose
        or scenarios["decision_rotation"]
        or scenarios["decision_disable"]
        or scenarios["decision_catalog_import"]
        or scenarios["profile_catalog_scan"]
        or scenarios["loopback_decision_probe"]
        or scenarios["loopback_decision_probe_429"]
        or scenarios["embedding_disable"]
    ):
        initial_decision = {
            "provider": "gemini-decision",
            "protocol": "google-decisions",
            "model": "gemini-decision-1",
            "google_data_tier": "paid",
            "grants": ["source_text", "translation_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic fixture",
            "model_origin_verified_at": "2026-11-25",
            "api_key": "synthetic-decision-key",
        }
    initial_embedding = None
    if (
        unified_keyboard_api_diagnose
        or scenarios["embedding_disable"]
        or scenarios["embedding_catalog_import"]
        or scenarios["profile_catalog_scan"]
        or scenarios["loopback_embedding_probe"]
        or scenarios["loopback_embedding_probe_429"]
        or scenarios["loopback_embedding_count_tokens_429"]
    ):
        initial_embedding = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "output_dimensionality": 768,
            "google_data_tier": "paid",
            "grants": ["source_text"],
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Google",
            "model_origin_evidence": "synthetic fixture",
            "model_origin_verified_at": "2026-11-25",
            "api_key": "synthetic-embedding-key",
        }

    probe_context = (
        _loopback_probe_server()
        if (
            loopback_probe
            or unified_temporary_probe
            or gemini_probe_service is not None
        )
        else nullcontext(None)
    )
    with tempfile.TemporaryDirectory(
        prefix="translatorai-api-tui-smoke-"
    ) as directory, probe_context as probe_server:
        if loopback_probe:
            pool["main"]["base_url"] = (
                f"http://127.0.0.1:{probe_server.server_port}/v1"
            )
            pool["main"]["model"] = "synthetic-configured-model"
            pool["main"]["protocol"] = selected_loopback_protocol
            probe_server.protocol = selected_loopback_protocol
            probe_server.empty_catalog = scenarios[
                "loopback_catalog_empty_google"
            ]
            if scenarios["loopback_generation_429_google"]:
                probe_server.generation_status = 429
        if gemini_probe_service is not None:
            probe_server.gemini_probe_service = gemini_probe_service
            if gemini_probe_failure:
                probe_server.gemini_probe_status = 429
            if gemini_probe_count_tokens_failure:
                probe_server.gemini_count_tokens_status = 429
        profile_path = (
            Path(directory) / "TranslatorAI" / "api-pool.json"
            if capabilities or unified_dispatch
            else Path(directory) / "api-pool.json"
        )
        local_app_data = (
            Path(directory) / "local-app-data"
            if unified_dispatch
            else None
        )
        if local_app_data is not None:
            local_app_data.mkdir(parents=True, exist_ok=True)
            profile_path = local_app_data / "TranslatorAI" / "api-pool.json"
        profile_path.parent.mkdir(parents=True, exist_ok=True)
        configure_api_pool._persistent_profile_path = lambda: profile_path
        original_profile_bytes = None
        registry_path = capability_registry_path(profile_path)
        registry_bytes = b'{"version":1,"records":[]}\n'
        if migrate_v5:
            api_pool_store.save_profile(
                pool,
                assignments,
                "",
                grants,
                keys,
                validate_provider_base_url,
                path=profile_path,
                profile_version=5,
            )
            original_profile_bytes = profile_path.read_bytes()
        elif not new_profile and not unified_dispatch:
            api_pool_store.save_profile(
                pool,
                assignments,
                "",
                grants,
                keys,
                validate_provider_base_url,
                embedding=initial_embedding,
                decision=initial_decision,
                path=profile_path,
                profile_version=(
                    8
                    if initial_decision is not None
                    or (
                        initial_embedding is not None
                        and not scenarios["loopback_embedding_probe"]
                    )
                    else 9
                    if initial_embedding is not None
                    else 6
                ),
            )
            original_profile_bytes = profile_path.read_bytes()
        elif unified_keyboard_api_diagnose:
            grants = configure_api_pool._minimum_grants(
                assignments,
                "",
                version=api_pool_store.CURRENT_PROFILE_VERSION,
            )
            api_pool_store.save_profile(
                pool,
                assignments,
                "",
                grants,
                keys,
                validate_provider_base_url,
                embedding=initial_embedding,
                decision=initial_decision,
                path=profile_path,
                profile_version=api_pool_store.CURRENT_PROFILE_VERSION,
            )
            original_profile_bytes = profile_path.read_bytes()
            decision_binding = api_pool_store.load_decision_binding(
                validate_provider_base_url,
                path=profile_path,
                include_credential=False,
            )
            embedding_binding = api_pool_store.load_embedding_binding(
                validate_provider_base_url,
                path=profile_path,
                include_credential=False,
            )
            if (
                decision_binding is None
                or decision_binding.get("google_data_tier") != "paid"
                or embedding_binding is None
                or embedding_binding.get("google_data_tier") != "paid"
                or embedding_binding.get("output_dimensionality") != 768
                or credential_reads
            ):
                raise AssertionError(
                    "The synthetic diagnostic profile is missing a Google "
                    "binding."
                )
            if initial_decision is not None:
                initial_profile = json.loads(
                    profile_path.read_text(encoding="utf-8")
                )
                initial_decision_ref = initial_profile["decision"][
                    "credential_ref"
                ]
            if initial_embedding is not None:
                initial_profile = json.loads(
                    profile_path.read_text(encoding="utf-8")
                )
                initial_embedding_ref = initial_profile["embedding"][
                    "credential_ref"
                ]
            if (
                loopback_probe
                or gemini_probe_service is not None
                or scenarios["decision_reject"]
                or scenarios["embedding_disable"]
            ):
                original_profile_bytes = profile_path.read_bytes()
        catalog_path = None
        catalog_cache_bytes = None
        if scenarios["catalog_import"]:
            catalog_path = _seed_official_model_catalog_cache(profile_path)
            catalog_cache_bytes = catalog_path.read_bytes()
        elif scenarios["decision_catalog_import"]:
            catalog_path = _seed_google_model_catalog_cache(
                profile_path,
                "gemini-decision-1",
            )
            catalog_cache_bytes = catalog_path.read_bytes()
        elif scenarios["embedding_catalog_import"]:
            catalog_path = _seed_google_model_catalog_cache(
                profile_path,
                "gemini-embedding-2",
            )
            catalog_cache_bytes = catalog_path.read_bytes()
        elif scenarios["profile_catalog_scan"]:
            catalog_path = _seed_profile_route_catalog_cache(profile_path)
            catalog_cache_bytes = catalog_path.read_bytes()
        if (
            scenarios["decision_catalog_import"]
            or scenarios["embedding_catalog_import"]
            or scenarios["profile_catalog_scan"]
        ):
            registry_path.write_bytes(registry_bytes)
        if clear_all:
            registry_path.write_bytes(registry_bytes)

        if capabilities:
            if scenarios["catalog_import"]:
                print(
                    "A synthetic gpt-4.1 profile and official-document cache "
                    "are ready. In the capability TUI, select main, choose "
                    "the local cache, review the exact official match, enter "
                    "`yes`, then return. No network request should be made."
                )
            elif scenarios["decision_catalog_import"]:
                print(
                    "A synthetic Gemini Decision 1 profile and Google "
                    "official-document cache are ready. In the capability "
                    "TUI, select `@decision`, choose the local cache, review "
                    "the exact Decision match, enter `yes`, then return. "
                    "No network request should be made."
                )
            elif scenarios["embedding_catalog_import"]:
                print(
                    "A synthetic Gemini Embedding 2 profile and Google "
                    "official-document cache are ready. In the capability "
                    "TUI, select `@embedding`, choose the local cache, review "
                    "the exact Embedding match, enter `yes`, then return. "
                    "No network request should be made."
                )
            elif scenarios["profile_catalog_scan"]:
                print(
                    "A synthetic API pool with generation, Decision, and "
                    "Embedding routes plus a validated public-doc cache are "
                    "ready. In the capability TUI, scan all configured route "
                    "IDs using the cache, review the full route preview, "
                    "confirm the batch once, then return. No network request "
                    "should be made."
                )
            elif capabilities_line_mode:
                print(
                    "Synthetic profile and in-memory credentials are ready. "
                    "The unified CLI dispatch will force numbered line mode "
                    "for capability registration."
                )
            else:
                print(
                    "Synthetic profile and in-memory credentials are ready. "
                    "The unified CLI dispatch will open keyboard TUI "
                    "selectors for API and source type."
                )
            if not (
                scenarios["catalog_import"]
                or scenarios["profile_catalog_scan"]
                or scenarios["decision_catalog_import"]
                or scenarios["embedding_catalog_import"]
            ):
                print(
                    "Select main and unknown source, leave tokenizer/context "
                    "blank, enter output limit 1024, confirm the non-secret "
                    "declaration, then verify the profile is unchanged."
                )
        elif unified_keyboard_api_diagnose:
            print(
                "An isolated synthetic v"
                f"{api_pool_store.CURRENT_PROFILE_VERSION} profile is ready "
                "with Gemini Decision 1 and Gemini Embedding 2 paid-tier "
                "bindings. In the unified keyboard menu, select "
                "`诊断本地 API 配置`, verify both Google bindings and the "
                "768 output dimension are displayed, then press Ctrl-C at "
                "the returned menu. The profile must remain byte-for-byte "
                "unchanged; no endpoint request or credential read is expected."
            )
        elif new_profile:
            if scenarios["new_profile_complex"]:
                print(
                    "No profile is preloaded. Create `main` at "
                    "https://main.test/v1 and `secondary` at "
                    "https://secondary.test/v1 using the default Chat "
                    "Completions protocol. Enter their synthetic model IDs. "
                    "Keep `main` for every normal role except "
                    "`INITIAL_MODEL`: choose `secondary` there. Leave "
                    "reviewer unset, answer `yes` to configure complex "
                    "proofreading, select `secondary`, and enter source "
                    "metadata `overseas`, `Synthetic Provider`, "
                    "`synthetic fixture`, `2026-11-27`. Leave fallback and "
                    "embedding unset. Confirm both displayed grants, enter "
                    "`synthetic-first-save-main-key` and "
                    "`synthetic-first-save-secondary-key` at the hidden "
                    "Key prompts, continue through the offline probe menu, "
                    "save, and return without starting the workflow menu."
                )
            elif selected_new_profile_protocol is not None:
                protocol_label = dict(
                    configure_api_pool.GENERATION_PROTOCOLS
                )[selected_new_profile_protocol]
                protocol_index = next(
                    index
                    for index, (protocol, _) in enumerate(
                        configure_api_pool.GENERATION_PROTOCOLS
                    )
                    if protocol == selected_new_profile_protocol
                )
                down_count = protocol_index
                print(
                    "No profile is preloaded. Create `main` at "
                    "https://main.test/v1 using the default Chat Completions "
                    "protocol and model `synthetic-main-model`, then create "
                    f"`secondary` at https://secondary.test/v1 with model "
                    f"`synthetic-secondary-model` and choose {protocol_label} "
                    f"in the protocol selector by pressing Down {down_count} "
                    "time(s), then Enter. Keep the default `main` choice for "
                    "each role except `INITIAL_MODEL`: press Down then Enter "
                    "to select `secondary`. Leave reviewer, fallback, and "
                    "embedding unset; answer `no` to optional complex "
                    "proofreading so both API origins remain unknown. Confirm "
                    "both grants, enter "
                    "`synthetic-first-save-main-key` for main and "
                    "`synthetic-first-save-secondary-key` for secondary "
                    "when prompted, continue "
                    "through the offline probe menu, save, and return without "
                    "starting the workflow menu."
                )
            else:
                print(
                    "No profile is preloaded. In the TUI, create `main` at "
                    "https://main.test/v1 and `secondary` at "
                    "https://secondary.test/v1. After each Base URL, press "
                    "Enter to keep the default Chat Completions protocol, "
                    "then enter the corresponding synthetic model ID. Keep "
                    "the default `main` choice for each role except "
                    "`INITIAL_MODEL`: press Down then Enter to select "
                    "`secondary`. Leave reviewer, fallback, and embedding "
                    "unset; answer `no` to optional complex proofreading so "
                    "both API origins remain unknown without source-entry "
                    "prompts. Confirm both grants, enter "
                    "`synthetic-first-save-main-key` for main and "
                    "`synthetic-first-save-secondary-key` for secondary "
                    "when prompted, continue through the offline probe menu, "
                    "save, and return without starting the workflow menu."
                )
        elif scenarios["add_api"]:
            print(
                "A synthetic saved profile is ready. At the first two "
                "prompts accept the profile and choose to manage it. In the "
                "numbered menu choose add API. Enter `new` at "
                "https://new.test/v1, press Enter to keep Chat Completions, "
                "then enter model `synthetic-new-model`; enter "
                "no source fields; the new API origin should default to "
                "`unknown`. Keep `main` for all roles except "
                "knowledge extraction, where choose `new`. Leave reviewer "
                "and fallback empty. Confirm the new API's displayed data "
                "grant, confirm saving, enter `synthetic-new-key` at the "
                "hidden Key prompt, then choose use-current-pool and decline "
                "continuing to the workflow menu. No endpoint probe is needed."
            )
        elif scenarios["decision_binding"]:
            print(
                "A synthetic saved v6 profile with one API is ready. Accept "
                "the saved pool and choose to manage it. In the API pool menu, "
                "press Down 7 times and Enter to open Gemini Decision 1; "
                "press Enter to configure it. Confirm the source_text and "
                "translation_text grant, choose `paid` for the Google AI "
                "Studio project tier and confirm it, then enter model origin "
                "`overseas`, "
                "producer `Synthetic Google`, evidence `synthetic fixture`, "
                "date `2026-11-25`, and the hidden Key "
                "`synthetic-decision-key`. Back in API management, press "
                "Enter to use the pool, then answer `n` to avoid opening the "
                "workflow menu. No endpoint request should be made."
            )
        elif scenarios["decision_reject"]:
            print(
                "A synthetic saved v6 profile with one API is ready. Accept "
                "the saved pool and manage it. In the API pool menu, press "
                "Down 7 times and Enter to open Gemini Decision 1; press "
                "Enter to configure, then answer `no` to the "
                "source_text/translation_text authorization prompt. The "
                "wizard should exit without asking for a Key or changing the "
                "saved profile. No endpoint request."
            )
        elif scenarios["decision_rotation"]:
            print(
                "A synthetic saved v8 profile with Gemini Decision 1 is "
                "ready. Accept the saved pool and manage it. In the API "
                "pool menu, press Down 7 times and Enter; press Enter to "
                "rotate the Decision Key. Confirm source_text and "
                "translation_text, choose Google tier `paid` and confirm it, "
                "enter model origin `overseas`, producer "
                "`Synthetic Google`, evidence `synthetic fixture`, date "
                "`2026-11-25`, and hidden Key "
                "`synthetic-decision-rotated-key`. Return to API management, "
                "use the current pool, then answer `n`. No endpoint request."
            )
        elif scenarios["decision_disable"]:
            print(
                "A synthetic saved v8 profile with Gemini Decision 1 is "
                "ready. Accept the saved pool and manage it. In the API "
                "pool menu, press Down 7 times and Enter; in the Decision "
                "menu press Down then Enter to disable it, then type `yes` "
                "to confirm. Return to API management, use the current pool, "
                "then answer `n`. No endpoint request."
            )
        elif scenarios["embedding_binding"]:
            print(
                "A synthetic saved v6 profile with one API is ready. Accept "
                "the saved pool and manage it. In the API pool menu, press "
                "Down 8 times and Enter to open text embedding management; "
                "press Enter to configure Gemini Embedding 2. Keep protocol "
                "Gemini, model ID `gemini-embedding-2`, choose Google tier "
                "`paid` and confirm it, choose output-dimension option 3 "
                "(768) and "
                "confirm the vector-identity warning, "
                "authorize `source_text`, then enter "
                "model origin `overseas`, producer `Synthetic Google`, "
                "evidence `synthetic fixture`, date `2026-11-25`, and the "
                "hidden Key `synthetic-embedding-key`. Return to API "
                "management, use the current pool, then answer `n`. No "
                "endpoint request should be made."
            )
        elif scenarios["embedding_disable"]:
            print(
                "A synthetic saved v8 profile with Gemini Embedding 2 and "
                "Gemini Decision 1 is ready. Accept the saved pool and "
                "manage it. In the API pool menu, press Down 8 times and "
                "Enter; in the embedding menu press Down then Enter to "
                "disable it, then type `yes` to confirm. Return to API "
                "management, use the current pool, then answer `n`. No "
                "endpoint request."
            )
        elif (
            scenarios["loopback_decision_probe"]
            or scenarios["loopback_decision_probe_429"]
        ):
            expected_outcome = (
                "a fixed rate-limit failure with no retry"
                if gemini_probe_failure
                else "one successful synthetic response"
            )
            print(
                "A synthetic saved Gemini Decision 1 profile is ready. "
                "Accept the saved pool and manage it; open Gemini Decision 1, "
                "choose `测试当前 Decision API 连接` by pressing Down then "
                "Enter, type `yes` at the explicit send confirmation, then "
                "use the current pool and answer `n` to avoid opening the "
                f"workflow menu. Expect {expected_outcome}. The SDK is "
                "redirected to a local loopback server; the saved profile "
                "must remain byte-for-byte unchanged."
            )
        elif (
            scenarios["loopback_embedding_probe"]
            or scenarios["loopback_embedding_probe_429"]
            or scenarios["loopback_embedding_count_tokens_429"]
        ):
            if gemini_probe_count_tokens_failure:
                expected_outcome = (
                    "a countTokens HTTP 429 failure, reported as "
                    "`rate_limited`, with no embedding request"
                )
            elif gemini_probe_failure:
                expected_outcome = "a fixed embedding rate-limit failure with no retry"
            else:
                expected_outcome = "one successful synthetic vector"
            print(
                "A synthetic saved Gemini Embedding 2 profile is ready. "
                "Accept the saved pool and manage it; open text embedding "
                "management, choose `测试当前 Gemini Embedding 2 连接` by "
                "pressing Down then Enter, type `yes` at the explicit send "
                "confirmation, then use the current pool and answer `n` to "
                f"avoid opening the workflow menu. Expect {expected_outcome}. "
                "The SDK is redirected to a local loopback server; the saved "
                "profile must remain byte-for-byte unchanged."
            )
        elif scenarios["loopback_catalog_empty_google"]:
            print(
                "A synthetic Google profile uses a 127.0.0.1-only endpoint "
                "whose model catalog is empty. Accept the saved pool and "
                "manage it; choose model catalog, confirm the query, accept "
                "manual fallback, enter "
                "`synthetic-manual-fallback-model`, and confirm saving. "
                "Then use the current pool and decline continuing to the "
                "workflow menu. No generation request should be sent."
            )
        elif scenarios["loopback_generation_429_google"]:
            print(
                "A synthetic Google profile uses a 127.0.0.1-only endpoint "
                "that returns HTTP 429 to generation. Accept the saved pool "
                "and manage it; choose the one-shot test without querying "
                "models, confirm sending, then use the current pool and "
                "decline continuing to the workflow menu."
            )
        elif loopback_probe:
            protocol_label = dict(
                configure_api_pool.GENERATION_PROTOCOLS
            )[selected_loopback_protocol]
            print(
                "A synthetic profile uses a 127.0.0.1-only mock endpoint. "
                f"Accept the saved pool, manage it, query models using "
                f"{protocol_label}, select `synthetic-selected-model` with "
                "Down/Enter and confirm; then run one synthetic protocol "
                "test, use the pool and decline continuing to the workflow "
                "menu."
            )
        elif unified_temporary_probe:
            endpoint = (
                f"http://127.0.0.1:{probe_server.server_port}/v1"
            )
            menu_instructions = (
                "Use the keyboard TUI: Enter selects the first workflow item "
                "to open /api; after the setup probe, use End and Enter to "
                "exit each of the two workflow menus."
                if unified_keyboard_temporary_probe
                else "In line mode, choose /api and enter /quit in each of "
                "the two workflow menus."
            )
            print(
                "In the unified CLI, configure one API named "
                f"`main` at {endpoint}; press Enter to keep Chat "
                "Completions, then enter model `synthetic-selected-model`; "
                "choose main for each of the "
                "six required roles, leave optional reviewer and fallback "
                "empty; the API origin should default to unknown. Confirm "
                "the displayed grants, decline embedding, "
                "and enter `synthetic-unified-session-key` at the hidden "
                "Key prompt. In the endpoint check menu choose the one-shot "
                "Chat test, select main, confirm yes, then continue. Decline "
                "saving the profile and choose to continue to the workflow "
                "menu. "
                f"{menu_instructions} The endpoint is loopback-only."
            )
        elif unified_keyboard_save_profile:
            print(
                "Use the default keyboard TUI: Enter the first main-menu item "
                "to open /api. Configure one API named `main` at "
                "https://main.test/v1, press Enter to keep Chat Completions, "
                "then enter model `synthetic-unified-saved-model`; "
                "choose main for all six roles, leave optional reviewer and "
                "fallback empty; the API origin should default to unknown. "
                "Confirm the displayed grants, decline embedding, and enter "
                "`synthetic-unified-saved-key` at the hidden Key prompt. "
                "Choose Continue in the offline endpoint-check menu, save the "
                "profile, and continue to the workflow menu. Use End/Enter to "
                "exit that menu and End/Enter again to exit the outer menu. "
                "No endpoint request should be made."
            )
        elif unified_keyboard_reasoning_intents:
            print(
                "Use only this runner's isolated synthetic profile. In the "
                "keyboard TUI, create API `main` at https://main.test/v1 "
                "with model `synthetic-unified-reasoning-model`; keep the "
                "default API for every role, decline optional reviewer, "
                "complex review, fallback, and embedding, confirm the "
                "displayed grant, and enter "
                "`synthetic-unified-reasoning-key` at the hidden Key prompt. "
                "Continue through the offline endpoint-check menu, save, "
                "and continue to the workflow menu. Reopen `/api`, accept "
                "and manage the saved pool, select `配置职责推理意图`, set "
                "`初译` to High and leave every other role unset, then "
                "confirm. Reopen the same action and press Enter through "
                "each role to read back the saved defaults without changing "
                "them. Return to API management, choose use-current-pool, "
                "decline entering the workflow, and quit the unified menu. "
                "No endpoint request should be made."
            )
        elif migrate_v5:
            print(
                "A synthetic schema v5 profile and in-memory credential "
                "store are ready. In the TUI, accept the saved profile, "
                "choose to manage it, confirm the v6 Chat protocol migration, "
                "keep the current pool, then decline continuing to the workflow "
                "menu."
            )
        elif remove_api:
            print(
                "Synthetic profile and in-memory credentials are ready. "
                "In the TUI, accept the saved profile, choose to manage it, "
                "select `remove`, remove `main`, press Enter to reassign each "
                "role to the only remaining API, confirm removal, use the "
                "remaining pool, then decline continuing to the workflow menu."
            )
        elif clear_all:
            print(
                "Synthetic profile and in-memory credentials are ready. "
                "In the TUI, accept the saved profile, choose to manage it, "
                "select `clear`, type `CLEAR` at the confirmation prompt, "
                "and verify the configuration session exits."
            )
        elif endpoint_edit:
            print(
                "Synthetic profile and in-memory credentials are ready. "
                "In the TUI, edit main to https://new-main.test/v1, press "
                "Enter to keep Chat Completions at the protocol selector, "
                "keep the model ID, confirm the grant, enter a new synthetic Key, save, "
                "then select use-current-pool and decline continuing the session."
            )
        elif protocol_edit:
            protocol_label = dict(
                configure_api_pool.GENERATION_PROTOCOLS
            )[protocol_edit_protocol]
            protocol_index = api_protocols.SUPPORTED_GENERATION_PROTOCOLS.index(
                protocol_edit_protocol
            )
            initial_protocol_index = (
                api_protocols.SUPPORTED_GENERATION_PROTOCOLS.index(
                    protocol_edit_initial_protocol
                )
            )
            movement = protocol_index - initial_protocol_index
            movement_key = "Down" if movement >= 0 else "Up"
            print(
                "A synthetic saved v6 profile with one API is ready. Accept "
                "the saved pool and manage it. Choose API edit, select `main`, "
                "keep its Base URL, choose "
                f"{protocol_label} in the protocol selector by pressing "
                f"{movement_key} {abs(movement)} time(s), then Enter; "
                "keep the model ID, confirm saving, use the current "
                "pool, and decline continuing to the workflow menu. Verify "
                "that its existing Key, grants, and model-origin evidence "
                "remain unchanged. No endpoint request should be made."
            )
        else:
            print(
                "Synthetic profile and in-memory credential store are ready. "
                "Change INITIAL_MODEL to secondary during the API role reassignment."
            )
        if capabilities:
            from translator_cli import dispatch

            original_profile_bytes = profile_path.read_bytes()

            def run_isolated_process(arguments, **kwargs):
                environment = os.environ.copy()
                environment["LOCALAPPDATA"] = directory
                return subprocess.run(
                    arguments,
                    env=environment,
                    **kwargs,
                )

            dispatch(
                "api-capabilities",
                process_runner=run_isolated_process,
                line_mode=capabilities_line_mode,
            )
            if profile_path.read_bytes() != original_profile_bytes:
                raise AssertionError(
                    "Capability registration changed the API profile."
                )
            if (
                scenarios["decision_catalog_import"]
                or scenarios["embedding_catalog_import"]
            ):
                route_id = (
                    "decision"
                    if scenarios["decision_catalog_import"]
                    else "embedding"
                )
                model_id = (
                    "gemini-decision-1"
                    if route_id == "decision"
                    else "gemini-embedding-2"
                )
                binding_path = public_model_bindings_path(profile_path)
                binding_records = load_public_model_bindings(binding_path)
                if (
                    len(binding_records) != 1
                    or binding_records[0]["route_id"] != route_id
                    or binding_records[0]["request_model_id"] != model_id
                    or binding_records[0]["official_provider"] != "google"
                    or binding_records[0]["official_model_id"] != model_id
                    or binding_records[0]["model"]["model_kind"] != route_id
                    or credential_reads
                    or catalog_path.read_bytes() != catalog_cache_bytes
                    or registry_path.read_bytes() != registry_bytes
                ):
                    raise AssertionError(
                        "Dedicated public model import did not preserve its "
                        "route, cache, generation registry, or credential boundary."
                    )
                if route_id == "decision" and (
                    binding_records[0]["model"]["max_output_tokens"] != 0
                    or binding_records[0]["model"]["max_input_tokens"] != 262_144
                ):
                    raise AssertionError(
                        "Decision public model fields were not imported exactly."
                    )
                if route_id == "embedding" and (
                    binding_records[0]["model"]["max_input_tokens"] != 8192
                    or binding_records[0]["model"]["output_dimension_min"] != 128
                    or binding_records[0]["model"]["output_dimension_max"] != 3072
                ):
                    raise AssertionError(
                        "Embedding public model fields were not imported exactly."
                    )
                registry_text = binding_path.read_text(encoding="utf-8")
                if "credential_ref" in registry_text or any(
                    key in registry_text for key in keys.values()
                ):
                    raise AssertionError(
                        "Credential material leaked into the public model registry."
                    )
                print(
                    f"Windows API {route_id} public catalog TUI smoke passed."
                )
                return 0
            records = load_registry(registry_path)
            if len(records) != 1:
                raise AssertionError(
                    "Capability registration did not save exactly one record."
                )
            record = records[0]
            if scenarios["catalog_import"] or scenarios["profile_catalog_scan"]:
                if (
                    record["provider_id"] != "pool-main"
                    or record["request_model_id"] != "gpt-4.1"
                    or record["official_model_id"] != "gpt-4.1"
                    or record["context_window_tokens"] != 1_047_576
                    or record.get("max_input_tokens") != 1_000_000
                    or record["max_output_tokens"] != 32_768
                    or record["source_kind"] != "unknown"
                    or record["tokenizer_path"]
                    or record["tokenizer_sha256"]
                    or not record["field_sources"]["context_window_tokens"]
                    or not record["field_sources"]["max_input_tokens"]
                    or not record["field_sources"]["max_output_tokens"]
                    or credential_reads
                    or catalog_path.read_bytes() != catalog_cache_bytes
                ):
                    raise AssertionError(
                        "Official catalog import did not preserve its route, "
                        "field provenance, cache, or credential boundary."
                    )
                registry_text = registry_path.read_text(encoding="utf-8")
                if "credential_ref" in registry_text or any(
                    key in registry_text for key in keys.values()
                ):
                    raise AssertionError(
                        "Credential material leaked into the capability registry."
                    )
                if scenarios["profile_catalog_scan"]:
                    binding_path = public_model_bindings_path(profile_path)
                    binding_records = load_public_model_bindings(binding_path)
                    by_route = {
                        binding["route_id"]: binding
                        for binding in binding_records
                    }
                    if (
                        set(by_route) != {"main", "decision", "embedding"}
                        or by_route["main"]["official_model_id"] != "gpt-4.1"
                        or by_route["main"]["model"]["model_kind"]
                        != "generation"
                        or len(by_route["main"]["source_documents"]) < 2
                        or by_route["decision"]["official_model_id"]
                        != "gemini-decision-1"
                        or by_route["decision"]["model"]["max_output_tokens"]
                        != 0
                        or by_route["embedding"]["official_model_id"]
                        != "gemini-embedding-2"
                        or by_route["embedding"]["model"]["output_dimension_min"]
                        != 128
                        or by_route["embedding"]["model"]["output_dimension_max"]
                        != 3072
                    ):
                        raise AssertionError(
                            "Profile route scan did not register both "
                            "dedicated models with their separate model data."
                        )
                    binding_text = binding_path.read_text(encoding="utf-8")
                    if "credential_ref" in binding_text or any(
                        key in binding_text for key in keys.values()
                    ):
                        raise AssertionError(
                            "Credential material leaked into a public binding."
                        )
                    print(
                        "Windows API profile route catalog scan TUI smoke passed."
                    )
                else:
                    print(
                        "Windows API official catalog cache import TUI smoke passed."
                    )
                return 0
            if (
                record["provider_id"] != "pool-main"
                or record["request_model_id"] != "synthetic-main-model"
                or record["context_window_tokens"] is not None
                or record["max_output_tokens"] != 1024
                or record["source_kind"] != "unknown"
                or record["tokenizer_path"]
                or record["tokenizer_sha256"]
            ):
                raise AssertionError(
                    "Capability registration saved unexpected values."
                )
            registry_text = registry_path.read_text(encoding="utf-8")
            if "credential_ref" in registry_text or any(
                key in registry_text for key in keys.values()
            ):
                raise AssertionError(
                    "Credential material leaked into the capability registry."
                )
            print("Windows API capability registry TUI smoke passed.")
            return 0

        if unified_dispatch:
            environment = os.environ.copy()
            environment["LOCALAPPDATA"] = str(local_app_data)
            for name in (
                "HTTP_PROXY",
                "HTTPS_PROXY",
                "ALL_PROXY",
                "http_proxy",
                "https_proxy",
                "all_proxy",
            ):
                environment.pop(name, None)
            try:
                command = [
                    sys.executable,
                    str(Path(__file__).resolve().parents[1] / "run_translator.py"),
                ]
                if not (
                    unified_keyboard_temporary_probe
                    or unified_keyboard_save_profile
                    or unified_keyboard_reasoning_intents
                    or unified_keyboard_api_diagnose
                ):
                    command.append("--line-mode")
                result = subprocess.run(
                    command,
                    cwd=Path(__file__).resolve().parents[1],
                    env=environment,
                    check=False,
                    shell=False,
                )
                if result.returncode:
                    return result.returncode
                if unified_keyboard_save_profile:
                    api_pool_store.read_secret = credential_store.read_secret
                    updated = api_pool_store.load_profile(
                        validate_provider_base_url,
                        path=profile_path,
                    )
                    expected_pool = {
                        "main": {
                            "base_url": "https://main.test/v1",
                            "model": "synthetic-unified-saved-model",
                            "protocol": "openai-compatible-chat",
                            "model_origin_class": "unknown",
                            "model_producer": "",
                            "model_origin_evidence": "",
                            "model_origin_verified_at": "",
                        }
                    }
                    expected_assignments = {
                        role: "main" for role in roles
                    }
                    expected_grants = configure_api_pool._minimum_grants(
                        expected_assignments,
                        "",
                        version=api_pool_store.CURRENT_PROFILE_VERSION,
                    )
                    if (
                        api_pool_store.get_profile_version(path=profile_path)
                        != api_pool_store.CURRENT_PROFILE_VERSION
                        or updated[:4]
                        != (
                            expected_pool,
                            expected_assignments,
                            "",
                            expected_grants,
                        )
                        or updated[4] != {
                            "main": "synthetic-unified-saved-key"
                        }
                        or updated[5] is not None
                    ):
                        raise AssertionError(
                            "The unified keyboard TUI saved unexpected API "
                            "profile data."
                        )
                    profile_text = profile_path.read_text(encoding="utf-8")
                    if "synthetic-unified-saved-key" in profile_text:
                        raise AssertionError(
                            "The synthetic Key leaked into the saved profile."
                        )
                    if capability_registry_path(profile_path).exists():
                        raise AssertionError(
                            "API setup unexpectedly created a capability registry."
                        )
                    print(
                        "Windows unified keyboard API save TUI smoke passed: "
                        f"schema v{api_pool_store.CURRENT_PROFILE_VERSION} "
                        "profile and synthetic Credential Manager "
                        "Key reloaded; no endpoint request; temporary data "
                        "cleaned."
                    )
                    return 0
                if unified_keyboard_reasoning_intents:
                    api_pool_store.read_secret = credential_store.read_secret
                    updated = api_pool_store.load_profile(
                        validate_provider_base_url,
                        path=profile_path,
                    )
                    expected_assignments = {
                        role: "main" for role, _, _ in configure_api_pool.ROLES
                    }
                    expected_grants = configure_api_pool._minimum_grants(
                        expected_assignments,
                        "",
                        version=api_pool_store.CURRENT_PROFILE_VERSION,
                    )
                    expected_pool = {
                        "main": {
                            "base_url": "https://main.test/v1",
                            "model": "synthetic-unified-reasoning-model",
                            "protocol": "openai-compatible-chat",
                            "model_origin_class": "unknown",
                            "model_producer": "",
                            "model_origin_evidence": "",
                            "model_origin_verified_at": "",
                        }
                    }
                    if (
                        api_pool_store.get_profile_version(path=profile_path)
                        != 15
                        or updated[:4]
                        != (
                            expected_pool,
                            expected_assignments,
                            "",
                            expected_grants,
                        )
                        or updated[4]
                        != {"main": "synthetic-unified-reasoning-key"}
                        or updated[5] is not None
                        or api_pool_store.get_profile_reasoning_intents(
                            path=profile_path
                        )
                        != {"INITIAL_MODEL": "high"}
                        or probe_server is not None
                        or capability_registry_path(profile_path).exists()
                    ):
                        raise AssertionError(
                            "The unified keyboard reasoning TUI did not "
                            "persist the confirmed intent in the isolated "
                            "profile."
                        )
                    profile_text = profile_path.read_text(encoding="utf-8")
                    if "synthetic-unified-reasoning-key" in profile_text:
                        raise AssertionError(
                            "The synthetic Key leaked into the saved profile."
                        )
                    print(
                        "Windows unified keyboard reasoning-intent TUI "
                        "smoke passed: explicit v15 save, readback, "
                        "synthetic credential isolation, and no endpoint "
                        "request."
                    )
                    return 0
                if unified_keyboard_api_diagnose:
                    if (
                        not profile_path.is_file()
                        or profile_path.read_bytes() != original_profile_bytes
                        or capability_registry_path(profile_path).exists()
                        or probe_server is not None
                        or credential_reads
                    ):
                        raise AssertionError(
                            "The unified API diagnosis changed the synthetic "
                            "profile, created capability data, or enabled an "
                            "endpoint probe."
                        )
                    print(
                        "Windows unified keyboard API diagnosis TUI smoke "
                        "passed: Gemini Decision 1 and Embedding 2 were "
                        "diagnosed from an isolated profile; profile bytes "
                        "were unchanged and no endpoint probe was configured."
                    )
                    return 0
                if (
                    profile_path.exists()
                    or capability_registry_path(profile_path).exists()
                ):
                    raise AssertionError(
                        "The declined temporary API configuration persisted files."
                    )
                requests = probe_server.requests
                if len(requests) != 1:
                    raise AssertionError(
                        "The unified API setup did not make exactly one Chat request."
                    )
                chat_request = requests[0]
                if chat_request[:3] != (
                    "POST",
                    "/v1/chat/completions",
                    "Bearer synthetic-unified-session-key",
                ):
                    raise AssertionError(
                        "The unified temporary-session Chat request was unexpected."
                    )
                chat_payload = json.loads(chat_request[3])
                if (
                    chat_payload.get("model") != "synthetic-selected-model"
                    or chat_payload.get("max_tokens") != 4
                    or chat_payload.get("messages")
                    != [
                        {
                            "role": "user",
                            "content": (
                                "Reply with exactly: TRANSLATORAI_API_TEST_OK"
                            ),
                        }
                    ]
                ):
                    raise AssertionError(
                        "The unified temporary-session probe sent an unexpected "
                        "payload."
                    )
                print(
                    "Windows unified API TTY smoke passed: one loopback Chat "
                    "probe, no saved profile, workflow session resumed."
                )
                return 0
            finally:
                if (
                    profile_path.is_file()
                    and not unified_keyboard_api_diagnose
                ):
                    profile = json.loads(
                        profile_path.read_text(encoding="utf-8")
                    )
                    credential_entries = list(
                        profile.get("pool", {}).values()
                    )
                    if isinstance(profile.get("embedding"), dict):
                        credential_entries.append(profile["embedding"])
                    references = [
                        entry.get("credential_ref")
                        for entry in credential_entries
                        if isinstance(entry.get("credential_ref"), str)
                    ]
                    for reference in references:
                        if not re.fullmatch(
                            r"TranslatorAI/API/[0-9a-f]{32}",
                            reference,
                        ):
                            raise AssertionError(
                                "Refusing to clean a non-synthetic credential "
                                "reference."
                            )
                        credential_store.delete_secret(reference)
                    profile_path.unlink()
                    for reference in references:
                        try:
                            credential_store.read_secret(reference)
                        except credential_store.CredentialStoreError:
                            continue
                        raise AssertionError(
                            "A synthetic Credential Manager entry remains "
                            "after smoke cleanup."
                        )

        if gemini_probe_service is not None:
            from google import genai
            from google.genai import types

            real_client = genai.Client
            endpoint = f"http://127.0.0.1:{probe_server.server_port}"

            def create_loopback_client(api_key, http_options):
                return real_client(
                    api_key=api_key,
                    http_options=types.HttpOptions(
                        base_url=endpoint,
                        api_version=http_options.api_version,
                        timeout=http_options.timeout,
                        retry_options=http_options.retry_options,
                    ),
                )

            with patch(
                "google.genai.Client",
                side_effect=create_loopback_client,
            ):
                result = _run_api_pool_wizard("--interactive")
        elif loopback_probe:
            with patch(
                "api_pool_probe.build_opener",
                side_effect=lambda *handlers: build_opener(
                    ProxyHandler({}),
                    *handlers,
                ),
            ):
                result = _run_api_pool_wizard("--interactive")
        elif scenarios["add_api"]:
            result = _run_api_pool_wizard(
                "--interactive",
                "--line-mode",
            )
        elif protocol_edit:
            endpoint_requests = []

            def unexpected_endpoint_request(*_args, **_kwargs):
                endpoint_requests.append(True)
                raise AssertionError(
                    "Saved protocol editing must not call the endpoint."
                )

            with patch(
                "scripts.configure_api_pool.fetch_api_models",
                side_effect=unexpected_endpoint_request,
            ), patch(
                "scripts.configure_api_pool.probe_generation",
                side_effect=unexpected_endpoint_request,
            ):
                result = _run_api_pool_wizard("--interactive")
        else:
            result = _run_api_pool_wizard("--interactive")
        if scenarios["decision_reject"]:
            if result == 0:
                raise AssertionError(
                    "Rejecting Decision authorization unexpectedly succeeded."
                )
            updated = api_pool_store.load_profile(
                validate_provider_base_url,
                path=profile_path,
            )
            if (
                result != 1
                or profile_path.read_bytes() != original_profile_bytes
                or updated[:5] != (pool, assignments, "", grants, keys)
                or updated[5] is not None
                or api_pool_store.load_decision_binding(
                    validate_provider_base_url,
                    path=profile_path,
                )
                is not None
                or len(vault) != 1
                or {
                    json.loads(value).get("key")
                    for value in vault.values()
                }
                != {"synthetic-main-key"}
            ):
                raise AssertionError(
                    "Declining Decision grants changed the saved API profile "
                    "or credentials."
                )
            print(
                "Windows Gemini Decision authorization refusal TUI smoke "
                "passed: profile bytes and ordinary API credential unchanged; "
                "no Decision Key or endpoint request."
            )
            return 0
        if result != 0:
            return result

        if clear_all:
            if profile_path.exists():
                raise AssertionError("The API profile remains after clear-all.")
            if vault:
                raise AssertionError(
                    "The in-memory credential store was not fully cleared."
                )
            if (
                not registry_path.is_file()
                or registry_path.read_bytes() != registry_bytes
            ):
                raise AssertionError(
                    "Clearing the API pool changed the capability registry."
                )
            print("Windows API clear-all TUI smoke passed.")
            return 0

        updated = api_pool_store.load_profile(
            validate_provider_base_url,
            path=profile_path,
        )
        if gemini_probe_service is not None:
            expected_statuses = (
                [429]
                if (
                    gemini_probe_service == "embedding"
                    and gemini_probe_count_tokens_failure
                )
                else
                [200, 429]
                if gemini_probe_service == "embedding" and gemini_probe_failure
                else [200, 200]
                if gemini_probe_service == "embedding"
                else [429]
                if gemini_probe_failure
                else [200]
            )
            if (
                len(probe_server.requests) != len(expected_statuses)
                or probe_server.responses != expected_statuses
                or profile_path.read_bytes() != original_profile_bytes
                or updated[:5] != (pool, assignments, "", grants, keys)
            ):
                raise AssertionError(
                    "The Gemini TTY probe made an unexpected number/status "
                    "of loopback requests or changed the profile."
                )
            expected_key = (
                "synthetic-decision-key"
                if gemini_probe_service == "decision"
                else "synthetic-embedding-key"
            )
            if any(
                method != "POST" or api_key != expected_key
                for method, _path, api_key, _body, _version
                in probe_server.requests
            ):
                raise AssertionError(
                    "The Gemini TTY probe used an unexpected method or Key."
                )
            parsed_requests = [
                (path, json.loads(body))
                for _method, path, _api_key, body, _version
                in probe_server.requests
            ]
            profile_text = profile_path.read_text(encoding="utf-8")
            if any(
                secret in profile_text
                for secret in (
                    "synthetic-main-key",
                    "synthetic-decision-key",
                    "synthetic-embedding-key",
                )
            ):
                raise AssertionError("A synthetic Key leaked into the profile.")

            if gemini_probe_service == "decision":
                path, payload = parsed_requests[0]
                decision_binding = api_pool_store.load_decision_binding(
                    validate_provider_base_url,
                    path=profile_path,
                )
                if (
                    path != "/v1beta/decisions"
                    or payload.get("model") != "gemini-decision-1"
                    or payload.get("input")
                    != (
                        "TranslatorAI synthetic API probe. "
                        "Statement: 2 + 2 = 4."
                    )
                    or {
                        name: question.get("type")
                        for name, question in payload.get(
                            "questions",
                            {},
                        ).items()
                    }
                    != {
                        "synthetic_noul": "noul",
                        "synthetic_choice": "choice",
                        "synthetic_score": "score",
                    }
                    or decision_binding is None
                    or decision_binding.get("api_key") != expected_key
                ):
                    raise AssertionError(
                        "The Gemini Decision TTY probe did not preserve its "
                        "binding or send the fixed request."
                    )
                service_label = "Gemini Decision 1"
            else:
                embedding_binding = api_pool_store.load_embedding_binding(
                    validate_provider_base_url,
                    path=profile_path,
                )
                count_path, count_payload = parsed_requests[0]
                contents = count_payload.get("contents", [])
                content_text = json.dumps(contents)
                if (
                    count_path
                    != "/v1beta/models/gemini-embedding-2:countTokens"
                    or len(contents) != 1
                    or "TranslatorAI synthetic embedding probe."
                    not in content_text
                    or embedding_binding is None
                    or embedding_binding.get("api_key") != expected_key
                    or embedding_binding.get("output_dimensionality") != 768
                ):
                    raise AssertionError(
                        "The Gemini Embedding TTY probe did not preserve its "
                        "binding or send the fixed countTokens request."
                    )
                if gemini_probe_count_tokens_failure:
                    if len(parsed_requests) != 1:
                        raise AssertionError(
                            "The countTokens rate-limit path sent a request "
                            "after preflight failed."
                        )
                else:
                    embed_path, embed_payload = parsed_requests[1]
                    requests = embed_payload.get("requests", [])
                    embedding_text = json.dumps(
                        requests[0].get("content", {}) if requests else {}
                    )
                    if (
                        embed_path
                        != "/v1beta/models/gemini-embedding-2:batchEmbedContents"
                        or len(requests) != 1
                        or "TranslatorAI synthetic embedding probe."
                        not in embedding_text
                        or requests[0].get(
                            "outputDimensionality",
                            requests[0].get("output_dimensionality"),
                        )
                        != 768
                    ):
                        raise AssertionError(
                            "The Gemini Embedding TTY probe did not send the "
                            "fixed embedding request."
                        )
                service_label = "Gemini Embedding 2"

            print(
                f"Windows {service_label} saved-binding TTY probe "
                f"{'429 failure' if gemini_probe_has_failure else 'success'} "
                "passed: SDK request order verified on local loopback; saved profile "
                "unchanged; synthetic credentials isolated."
            )
            return 0

        if scenarios["decision_binding"]:
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            decision = api_pool_store.load_decision_binding(
                validate_provider_base_url,
                path=profile_path,
            )
            if (
                api_pool_store.get_profile_version(path=profile_path)
                != api_pool_store.CURRENT_PROFILE_VERSION
                or profile.get("decision", {}).get("provider")
                != "gemini-decision"
                or profile["decision"].get("protocol") != "google-decisions"
                or profile["decision"].get("model") != "gemini-decision-1"
                or profile["decision"].get("google_data_tier") != "paid"
                or profile["decision"].get("grants")
                != ["source_text", "translation_text"]
                or profile["decision"].get("model_origin_class") != "overseas"
                or profile["decision"].get("model_producer")
                != "Synthetic Google"
                or profile["decision"].get("model_origin_evidence")
                != "synthetic fixture"
                or profile["decision"].get("model_origin_verified_at")
                != "2026-11-25"
                or decision is None
                or decision.get("api_key") != "synthetic-decision-key"
                or decision.get("model") != "gemini-decision-1"
                or decision.get("google_data_tier") != "paid"
                or decision.get("grants")
                != ["source_text", "translation_text"]
            ):
                raise AssertionError(
                    "The Windows TTY did not save and reload the expected "
                    "Gemini Decision binding."
                )
            if (
                updated[:5]
                != (pool, assignments, "", grants, keys)
                or updated[5] is not None
            ):
                raise AssertionError(
                    "Adding Gemini Decision changed the ordinary API pool."
                )
            profile_text = profile_path.read_text(encoding="utf-8")
            if any(
                key in profile_text
                for key in (*keys.values(), "synthetic-decision-key")
            ):
                raise AssertionError(
                    "A synthetic API Key leaked into the saved profile."
                )
            credential_refs = [
                entry["credential_ref"]
                for entry in profile["pool"].values()
            ] + [profile["decision"]["credential_ref"]]
            if (
                len(credential_refs) != 2
                or len(set(credential_refs)) != 2
                or len(vault) != 2
                or {
                    json.loads(value).get("key")
                    for value in vault.values()
                }
                != {"synthetic-main-key", "synthetic-decision-key"}
            ):
                raise AssertionError(
                    "The Decision Key is not isolated in its own synthetic "
                    "credential binding."
                )
            print(
                f"Windows Gemini Decision profile "
                f"v{api_pool_store.CURRENT_PROFILE_VERSION} configuration "
                "TUI smoke passed: binding/grants/origin saved and reloaded; "
                "ordinary API route unchanged; no endpoint request."
            )
            return 0
        if scenarios["decision_rotation"] or scenarios["decision_disable"]:
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            profile_text = profile_path.read_text(encoding="utf-8")
            if (
                api_pool_store.get_profile_version(path=profile_path)
                != api_pool_store.CURRENT_PROFILE_VERSION
                or updated[:5] != (pool, assignments, "", grants, keys)
                or updated[5] is not None
            ):
                raise AssertionError(
                    "Decision lifecycle changed the ordinary API profile."
                )
            if any(
                key in profile_text
                for key in (
                    *keys.values(),
                    "synthetic-decision-key",
                    "synthetic-decision-rotated-key",
                )
            ):
                raise AssertionError(
                    "A synthetic API Key leaked into the saved profile."
                )
            if scenarios["decision_rotation"]:
                decision = api_pool_store.load_decision_binding(
                    validate_provider_base_url,
                    path=profile_path,
                )
                if (
                    profile.get("decision", {}).get("model")
                    != "gemini-decision-1"
                    or profile["decision"].get("grants")
                    != ["source_text", "translation_text"]
                    or profile["decision"].get("model_origin_class")
                    != "overseas"
                    or decision is None
                    or decision.get("api_key")
                    != "synthetic-decision-rotated-key"
                    or profile["decision"].get("credential_ref")
                    == initial_decision_ref
                    or initial_decision_ref in vault
                    or len(vault) != 2
                    or {
                        json.loads(value).get("key")
                        for value in vault.values()
                    }
                    != {
                        "synthetic-main-key",
                        "synthetic-decision-rotated-key",
                    }
                ):
                    raise AssertionError(
                        "Decision Key rotation did not replace and clean up "
                        "the prior credential."
                    )
                print(
                    "Windows Gemini Decision Key rotation TUI smoke passed: "
                    "new binding saved, prior Decision credential removed, "
                    "ordinary API route unchanged; no endpoint request."
                )
            else:
                if (
                    profile.get("decision") is not None
                    or api_pool_store.load_decision_binding(
                        validate_provider_base_url,
                        path=profile_path,
                    )
                    is not None
                    or initial_decision_ref in vault
                    or len(vault) != 1
                    or {
                        json.loads(value).get("key")
                        for value in vault.values()
                    }
                    != {"synthetic-main-key"}
                ):
                    raise AssertionError(
                        "Disabling Decision did not remove its binding and "
                        "credential while keeping the API credential."
                    )
                print(
                    "Windows Gemini Decision disable TUI smoke passed: "
                    "Decision binding/credential removed, ordinary API route "
                    "and credential retained; no endpoint request."
                )
            return 0
        if scenarios["embedding_binding"]:
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            embedding = api_pool_store.load_embedding_binding(
                validate_provider_base_url,
                path=profile_path,
            )
            if (
                api_pool_store.get_profile_version(path=profile_path)
                != api_pool_store.CURRENT_PROFILE_VERSION
                or profile.get("embedding", {}).get("provider") != "gemini"
                or profile["embedding"].get("protocol") != "google-genai"
                or profile["embedding"].get("model") != "gemini-embedding-2"
                or profile["embedding"].get("google_data_tier") != "paid"
                or profile["embedding"].get("output_dimensionality") != 768
                or profile["embedding"].get("grants") != ["source_text"]
                or profile["embedding"].get("model_origin_class") != "overseas"
                or profile["embedding"].get("model_producer")
                != "Synthetic Google"
                or profile["embedding"].get("model_origin_evidence")
                != "synthetic fixture"
                or profile["embedding"].get("model_origin_verified_at")
                != "2026-11-25"
                or embedding is None
                or embedding.get("api_key") != "synthetic-embedding-key"
                or embedding.get("model") != "gemini-embedding-2"
                or embedding.get("google_data_tier") != "paid"
                or embedding.get("output_dimensionality") != 768
                or embedding.get("grants") != ["source_text"]
            ):
                raise AssertionError(
                    "The Windows TTY did not save and reload the expected "
                    "Gemini Embedding 2 binding."
                )
            if updated[:5] != (pool, assignments, "", grants, keys):
                raise AssertionError(
                    "Adding Gemini Embedding changed the ordinary API pool."
                )
            profile_text = profile_path.read_text(encoding="utf-8")
            if any(
                key in profile_text
                for key in (*keys.values(), "synthetic-embedding-key")
            ):
                raise AssertionError(
                    "A synthetic API Key leaked into the saved profile."
                )
            credential_refs = [
                entry["credential_ref"]
                for entry in profile["pool"].values()
            ] + [profile["embedding"]["credential_ref"]]
            if (
                len(credential_refs) != 2
                or len(set(credential_refs)) != 2
                or len(vault) != 2
                or {
                    json.loads(value).get("key")
                    for value in vault.values()
                }
                != {"synthetic-main-key", "synthetic-embedding-key"}
            ):
                raise AssertionError(
                    "The Embedding Key is not isolated in its own synthetic "
                    "credential binding."
                )
            print(
                f"Windows Gemini Embedding 2 profile "
                f"v{api_pool_store.CURRENT_PROFILE_VERSION} configuration "
                "TUI smoke passed: binding/grants/origin/output dimensions "
                "saved and reloaded; ordinary API route unchanged; "
                "no endpoint request."
            )
            return 0
        if scenarios["embedding_disable"]:
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            profile_text = profile_path.read_text(encoding="utf-8")
            decision = api_pool_store.load_decision_binding(
                validate_provider_base_url,
                path=profile_path,
            )
            if (
                api_pool_store.get_profile_version(path=profile_path)
                != api_pool_store.CURRENT_PROFILE_VERSION
                or updated[:5] != (pool, assignments, "", grants, keys)
                or updated[5] is not None
                or profile.get("embedding") is not None
                or api_pool_store.load_embedding_binding(
                    validate_provider_base_url,
                    path=profile_path,
                )
                is not None
                or initial_embedding_ref in vault
                or decision is None
                or decision.get("api_key") != "synthetic-decision-key"
                or len(vault) != 2
                or {
                    json.loads(value).get("key")
                    for value in vault.values()
                }
                != {"synthetic-main-key", "synthetic-decision-key"}
            ):
                raise AssertionError(
                    "Disabling Embedding did not remove its credential while "
                    "retaining Gemini Decision and the ordinary API route."
                )
            if any(
                key in profile_text
                for key in (
                    *keys.values(),
                    "synthetic-embedding-key",
                    "synthetic-decision-key",
                )
            ):
                raise AssertionError(
                    "A synthetic API Key leaked into the saved profile."
                )
            print(
                "Windows Gemini Embedding 2 disable TUI smoke passed: "
                "Embedding binding/credential removed, Gemini Decision and "
                "ordinary API route retained; no endpoint request."
            )
            return 0
        if migrate_v5:
            backups = list(
                Path(directory).glob("api-pool.v5-protocol-*.backup.json")
            )
            if len(backups) != 1:
                raise AssertionError(
                    "The v5 migration did not create exactly one backup."
                )
            backup_path = backups[0]
            if backup_path.read_bytes() != original_profile_bytes:
                raise AssertionError(
                    "The v5 backup does not match the original profile bytes."
                )
            backup = api_pool_store.load_profile(
                validate_provider_base_url,
                path=backup_path,
            )
            original_profile_text = backup_path.read_text(encoding="utf-8")
            migrated_profile_text = profile_path.read_text(encoding="utf-8")
            original_profile = json.loads(original_profile_bytes)
            migrated_profile = json.loads(migrated_profile_text)
            if api_pool_store.get_profile_version(path=profile_path) != 6:
                raise AssertionError("The migrated profile is not schema v6.")
            if (updated[1], updated[2], updated[3]) != (
                assignments,
                "",
                grants,
            ):
                raise AssertionError(
                    "The v5 migration changed assignments, fallback, or grants."
                )
            if (
                updated[0]["main"]["base_url"],
                updated[0]["main"]["model"],
            ) != (pool["main"]["base_url"], pool["main"]["model"]):
                raise AssertionError(
                    "The v5 migration changed the endpoint or model ID."
                )
            if backup[:4] != (pool, assignments, "", grants):
                raise AssertionError(
                    "The v5 backup did not preserve the original API settings."
                )
            if original_profile["pool"]["main"]["credential_ref"] == (
                migrated_profile["pool"]["main"]["credential_ref"]
            ):
                raise AssertionError(
                    "The v5 backup and active profile share a credential reference."
                )
            if updated[0]["main"]["protocol"] != "openai-compatible-chat":
                raise AssertionError(
                    "The migrated API did not bind the supported Chat protocol."
                )
            if updated[0]["main"]["model_origin_class"] != "unknown":
                raise AssertionError(
                    "The v5 migration inferred an unverified model origin."
                )
            if updated[4] != keys or backup[4] != keys:
                raise AssertionError(
                    "The migration did not preserve the API credential."
                )
            if any(
                key in original_profile_text or key in migrated_profile_text
                for key in keys.values()
            ):
                raise AssertionError("A synthetic Key leaked into a profile.")
            if len(vault) != 2:
                raise AssertionError(
                    "The migration did not retain separate backup and active credentials."
                )
            stored_secrets = [json.loads(value) for value in vault.values()]
            if {secret.get("key") for secret in stored_secrets} != set(
                keys.values()
            ):
                raise AssertionError(
                    "The in-memory credential store lost the synthetic Key."
                )
            if original_profile_text == migrated_profile_text:
                raise AssertionError("The schema v6 profile was not written.")
            if json.loads(original_profile_text)["version"] != 5:
                raise AssertionError("The backup is not the original v5 profile.")
            if json.loads(migrated_profile_text)["version"] != 6:
                raise AssertionError("The active profile is not schema v6.")
            print("Windows v5-to-v6 profile migration TUI smoke passed.")
            return 0

        if remove_api:
            expected_assignments = {role: "secondary" for role in roles}
            expected_grants = configure_api_pool._minimum_grants(
                expected_assignments,
                "",
                version=12,
            )
            if set(updated[0]) != {"secondary"}:
                raise AssertionError("The removed API remains in the profile.")
            if updated[1] != expected_assignments:
                raise AssertionError(
                    "Removing main did not reassign every role to secondary."
                )
            if updated[2]:
                raise AssertionError(
                    "Removing main retained an unexpected fallback."
                )
            if updated[3] != expected_grants:
                raise AssertionError(
                    "Removing main did not persist the minimum grants."
                )
            if updated[4] != {"secondary": "synthetic-secondary-key"}:
                raise AssertionError(
                    "Removing main did not delete its credential reference."
                )
            profile_text = profile_path.read_text(encoding="utf-8")
            if "synthetic-main-key" in profile_text:
                raise AssertionError("The removed Key leaked into the profile.")
            if "synthetic-secondary-key" in profile_text:
                raise AssertionError("The remaining Key leaked into the profile.")
            if len(vault) != 1 or {
                json.loads(value).get("key") for value in vault.values()
            } != {"synthetic-secondary-key"}:
                raise AssertionError(
                    "The credential store did not retain only the remaining Key."
                )
            print("Windows API removal and role-rebinding TUI smoke passed.")
            return 0

        if scenarios["add_api"]:
            expected_assignments = {
                role: ("new" if role == "KNOWLEDGE_MODEL" else "main")
                for role, _, _ in configure_api_pool.ROLES
            }
            expected_grants = configure_api_pool._minimum_grants(
                expected_assignments,
                "",
                version=6,
            )
            entry = updated[0].get("new")
            if not isinstance(entry, dict) or (
                entry["base_url"],
                entry["model"],
                entry["protocol"],
                entry["model_origin_class"],
            ) != (
                "https://new.test/v1",
                "synthetic-new-model",
                "openai-compatible-chat",
                "unknown",
            ):
                raise AssertionError(
                    "The added API did not preserve its configured origin."
                )
            if updated[1] != expected_assignments:
                raise AssertionError(
                    "The added API did not receive the selected role."
                )
            if updated[2] or updated[3] != expected_grants:
                raise AssertionError(
                    "The added API saved unexpected fallback or grants."
                )
            if updated[4] != {
                "main": "synthetic-main-key",
                "secondary": "synthetic-secondary-key",
                "new": "synthetic-new-key",
            }:
                raise AssertionError(
                    "The added API did not persist its synthetic credential."
                )
            profile_text = profile_path.read_text(encoding="utf-8")
            if any(key in profile_text for key in updated[4].values()):
                raise AssertionError(
                    "A synthetic Key leaked into the saved profile."
                )
            stored_secrets = [json.loads(value) for value in vault.values()]
            if len(stored_secrets) != 3 or {
                secret.get("key") for secret in stored_secrets
            } != set(updated[4].values()):
                raise AssertionError(
                    "The credential store does not match the updated pool."
                )
            print("Windows saved-API add TUI smoke passed.")
            return 0

        if loopback_probe:
            requests = probe_server.requests
            if scenarios["loopback_catalog_empty_google"]:
                if len(requests) != 1:
                    raise AssertionError(
                        "The empty-catalog fallback did not make exactly "
                        "one model-catalog request."
                    )
                catalog_request = requests[0]
                if catalog_request[:3] != (
                    "GET",
                    "/v1beta/models",
                    "synthetic-main-key",
                ):
                    raise AssertionError(
                        "The empty Google catalog request did not match its "
                        "protocol."
                    )
                if (
                    updated[0]["main"]["protocol"] != "google-interactions"
                    or updated[0]["main"]["model"]
                    != "synthetic-manual-fallback-model"
                    or updated[4] != {"main": "synthetic-main-key"}
                    or updated[1] != assignments
                    or updated[2] != ""
                    or updated[3] != grants
                ):
                    raise AssertionError(
                        "The manual fallback changed unexpected API settings."
                    )
                profile_text = profile_path.read_text(encoding="utf-8")
                if "synthetic-main-key" in profile_text:
                    raise AssertionError(
                        "The synthetic Key leaked into the profile."
                    )
                print(
                    "Windows Google empty-catalog manual-fallback TUI "
                    "smoke passed."
                )
                return 0

            if scenarios["loopback_generation_429_google"]:
                if len(requests) != 1 or probe_server.responses != [429]:
                    raise AssertionError(
                        "The Google probe did not receive exactly one HTTP "
                        "429 response or retried."
                    )
                generation_request = requests[0]
                if generation_request[:3] != (
                    "POST",
                    "/v1/interactions",
                    "synthetic-main-key",
                ):
                    raise AssertionError(
                        "The Google 429 request did not match its protocol."
                    )
                payload = json.loads(generation_request[3])
                prompt = "Reply with exactly: TRANSLATORAI_API_TEST_OK"
                if (
                    payload.get("model") != "synthetic-configured-model"
                    or payload.get("input")
                    != [
                        {
                            "type": "user_input",
                            "content": [{"type": "text", "text": prompt}],
                        }
                    ]
                    or payload.get("store") is not False
                    or payload.get("generation_config")
                    != {
                        "temperature": 0,
                        "max_output_tokens": 4,
                    }
                    or generation_request[4] is not None
                    or updated[0]["main"]["protocol"]
                    != "google-interactions"
                    or updated[0]["main"]["model"]
                    != "synthetic-configured-model"
                    or updated[4] != {"main": "synthetic-main-key"}
                    or updated[1] != assignments
                    or updated[2] != ""
                    or updated[3] != grants
                ):
                    raise AssertionError(
                        "The failed Google probe changed settings or sent an "
                        "unexpected request."
                    )
                if profile_path.read_bytes() != original_profile_bytes:
                    raise AssertionError(
                        "The failed Google probe changed the saved profile bytes."
                    )
                profile_text = profile_path.read_text(encoding="utf-8")
                if "synthetic-main-key" in profile_text:
                    raise AssertionError(
                        "The synthetic Key leaked into the profile."
                    )
                print(
                    "Windows Google HTTP 429 single-attempt TUI smoke "
                    "passed."
                )
                return 0

            if len(requests) != 2:
                observed_paths = [
                    (request[0], request[1])
                    for request in requests
                ]
                raise AssertionError(
                    "The TUI probe did not make exactly one catalog and "
                    "one generation request; observed method/path pairs: "
                    f"{observed_paths!r}."
                )
            if probe_server.responses != [200]:
                raise AssertionError(
                    "The TUI generation request did not receive one "
                    "successful response."
                )
            catalog_request, generation_request = requests
            expected_auth = (
                "Bearer synthetic-main-key"
                if selected_loopback_protocol
                in {"openai-compatible-chat", "openai-responses"}
                else "synthetic-main-key"
            )
            expected_catalog_path = (
                "/v1beta/models"
                if selected_loopback_protocol == "google-interactions"
                else "/v1/models"
            )
            expected_generation_path = {
                "openai-compatible-chat": "/v1/chat/completions",
                "openai-responses": "/v1/responses",
                "anthropic-messages": "/v1/messages",
                "google-interactions": "/v1/interactions",
            }[selected_loopback_protocol]
            if catalog_request[:3] != (
                "GET",
                expected_catalog_path,
                expected_auth,
            ):
                raise AssertionError(
                    "The TUI model catalog request did not match its protocol."
                )
            if generation_request[:3] != (
                "POST",
                expected_generation_path,
                expected_auth,
            ):
                raise AssertionError(
                    "The TUI generation probe request did not match its protocol."
                )
            if (
                generation_request[4]
                != (
                    "2026-10-21"
                    if selected_loopback_protocol == "anthropic-messages"
                    else None
                )
            ):
                raise AssertionError(
                    "The generation request carried an unexpected protocol "
                    "version header."
                )
            generation_payload = json.loads(generation_request[3])
            prompt = "Reply with exactly: TRANSLATORAI_API_TEST_OK"
            expected_payload_fields = {
                "openai-compatible-chat": {
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 4,
                },
                "openai-responses": {
                    "input": [{"role": "user", "content": prompt}],
                    "max_output_tokens": 4,
                },
                "anthropic-messages": {
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 4,
                },
                "google-interactions": {
                    "input": [
                        {
                            "type": "user_input",
                            "content": [{"type": "text", "text": prompt}],
                        }
                    ],
                    "store": False,
                    "generation_config": {
                        "temperature": 0,
                        "max_output_tokens": 4,
                    },
                },
            }[selected_loopback_protocol]
            if (
                generation_payload.get("model")
                != "synthetic-selected-model"
                or any(
                    generation_payload.get(field) != expected_value
                    for field, expected_value in expected_payload_fields.items()
                )
            ):
                raise AssertionError(
                    "The TUI probe did not send its selected model and "
                    "fixed synthetic protocol payload."
                )
            if (
                updated[0]["main"]["protocol"]
                != selected_loopback_protocol
                or updated[0]["main"]["model"]
                != "synthetic-selected-model"
                or updated[4] != {"main": "synthetic-main-key"}
            ):
                raise AssertionError(
                    "The TUI probe did not preserve the selected protocol, "
                    "model, and Key."
                )
            profile_text = profile_path.read_text(encoding="utf-8")
            if "synthetic-main-key" in profile_text:
                raise AssertionError(
                    "The synthetic Key leaked into the profile."
                )
            print(
                "Windows API "
                f"{selected_loopback_protocol} model-catalog and generation "
                "TUI smoke passed."
            )
            return 0

        if new_profile:
            expected_assignments = {
                role: ("secondary" if role == "INITIAL_MODEL" else "main")
                for role, _, _ in configure_api_pool.ROLES
            }
            if scenarios["new_profile_complex"]:
                expected_assignments["COMPLEX_PROOFREAD_MODEL"] = "secondary"
            expected_grants = configure_api_pool._minimum_grants(
                expected_assignments,
                "",
                version=api_pool_store.CURRENT_PROFILE_VERSION,
            )
            expected_pool = {
                "main": (
                    "https://main.test/v1",
                    "synthetic-main-model",
                ),
                "secondary": (
                    "https://secondary.test/v1",
                    "synthetic-secondary-model",
                ),
            }
            for slot, (base_url, model) in expected_pool.items():
                entry = updated[0][slot]
                if (entry["base_url"], entry["model"]) != (base_url, model):
                    raise AssertionError(
                        f"The new profile did not persist API {slot}."
                    )
                expected_protocol = (
                    selected_new_profile_protocol
                    if selected_new_profile_protocol is not None
                    and slot == "secondary"
                    else "openai-compatible-chat"
                )
                if entry["protocol"] != expected_protocol:
                    raise AssertionError(
                        f"API {slot} did not preserve its selected protocol."
                    )
                expected_origin = (
                    "overseas"
                    if scenarios["new_profile_complex"]
                    and slot == "secondary"
                    else "unknown"
                )
                if entry["model_origin_class"] != expected_origin:
                    raise AssertionError(
                        f"API {slot} persisted an unexpected model origin."
                    )
            expected_version = api_pool_store.CURRENT_PROFILE_VERSION
            if (
                api_pool_store.get_profile_version(path=profile_path)
                != expected_version
            ):
                raise AssertionError(
                    f"The new profile is not schema v{expected_version}."
                )
            if updated[1] != expected_assignments:
                raise AssertionError(
                    "The new profile did not persist the configured roles."
                )
            if updated[2] or updated[3] != expected_grants:
                raise AssertionError(
                    "The new profile persisted unexpected fallback or grants."
                )
            expected_keys = {
                "main": "synthetic-first-save-main-key",
                "secondary": "synthetic-first-save-secondary-key",
            }
            if updated[4] != expected_keys:
                raise AssertionError(
                    "The new profile did not persist both synthetic Keys."
                )
            profile_text = profile_path.read_text(encoding="utf-8")
            if any(key in profile_text for key in expected_keys.values()):
                raise AssertionError("The synthetic Key leaked into the profile.")
            stored_secrets = [json.loads(value) for value in vault.values()]
            if len(stored_secrets) != len(expected_keys) or {
                secret.get("key") for secret in stored_secrets
            } != set(expected_keys.values()):
                raise AssertionError(
                    "The in-memory credential store did not retain both Keys."
                )
            print("Windows dual-API profile save TUI smoke passed.")
            return 0

        if protocol_edit:
            entry = updated[0]["main"]
            if (
                api_pool_store.get_profile_version(path=profile_path) != 6
                or entry["base_url"] != "https://main.test/v1"
                or entry["model"] != "synthetic-main-model"
                or entry["protocol"] != protocol_edit_protocol
                or entry["model_origin_class"] != "domestic"
                or entry["model_producer"] != "Synthetic Producer"
                or entry["model_origin_evidence"] != "synthetic fixture"
                or entry["model_origin_verified_at"] != "2026-11-24"
                or updated[1] != assignments
                or updated[2]
                or updated[3] != grants
                or updated[4] != {"main": "synthetic-main-key"}
                or updated[5] is not None
                or endpoint_requests
            ):
                raise AssertionError(
                    "Saved protocol edit changed unrelated API settings or "
                    "failed to persist the selected protocol."
                )
            print(
                "Windows saved API protocol edit TUI smoke passed: "
                f"{protocol_edit_protocol} persisted; endpoint, model "
                "origin, grants, assignments and Key retained; no endpoint "
                "request."
            )
            return 0

        if endpoint_edit:
            if updated[0]["main"]["base_url"] != "https://new-main.test/v1":
                raise AssertionError(
                    "The synthetic profile did not persist the new Base URL."
                )
            if updated[0]["main"]["model_origin_class"] != "unknown":
                raise AssertionError(
                    "The changed endpoint retained its previous model origin."
                )
            if updated[3] != grants:
                raise AssertionError(
                    "The endpoint edit changed its existing role grants."
                )
            if updated[4] != {"main": "synthetic-endpoint-new-key"}:
                raise AssertionError(
                    "The synthetic profile did not persist the replacement Key."
                )
            profile_text = profile_path.read_text(encoding="utf-8")
            if "synthetic-endpoint-new-key" in profile_text:
                raise AssertionError("The replacement Key leaked into the profile.")
            stored_secrets = [json.loads(value) for value in vault.values()]
            if len(stored_secrets) != 1 or {
                secret.get("key") for secret in stored_secrets
            } != {"synthetic-endpoint-new-key"}:
                raise AssertionError(
                    "The synthetic credential store did not retain only the new Key."
                )
            print("Windows API endpoint edit TUI smoke passed.")
            return 0

        if updated[1].get("INITIAL_MODEL") != "secondary":
            raise AssertionError(
                "The synthetic profile did not persist the reassigned route."
            )
        if len(vault) != len(pool):
            raise AssertionError(
                "The synthetic credential store has an unexpected entry count."
            )

    print("Windows API role reassignment TUI smoke passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
