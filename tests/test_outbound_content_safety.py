from __future__ import annotations

import asyncio
import ast
import builtins
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import httpx2

from outbound_content_safety import (
    ContentSafetyReviewRequired,
    PROVIDER_SEND_ROUTE_MANIFEST,
    PUBLICATION_ROUTE_MANIFEST,
    check_httpx2_sync_request,
    guarded_httpx2_async_event_hooks,
    guarded_httpx2_sync_client,
    require_content_safety_for_publication,
    require_outbound_content_safety,
    require_outbound_network_safety,
    require_qualified_api_l2,
)


ROOT = Path(__file__).resolve().parents[1]
TEST_LOOPBACK_ENV = "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK"
TEST_CONTENT_ENV = "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT"
PROVIDER_RESOURCES = {
    "batches",
    "chat",
    "completions",
    "decisions",
    "embeddings",
    "files",
    "messages",
    "models",
    "operations",
    "responses",
}
PROVIDER_METHODS = {
    "create",
    "create_embeddings",
    "count_tokens",
    "embed",
    "embed_content",
    "generate",
    "generate_content",
    "get",
}


def _provider_call_name(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name) and node.func.id == "count_tokens":
        return "count_tokens"
    attributes = []
    current = node.func
    while isinstance(current, ast.Attribute):
        attributes.append(current.attr)
        current = current.value
    ordered = list(reversed(attributes))
    if (
        ordered
        and ordered[-1] in PROVIDER_METHODS
        and any(item in PROVIDER_RESOURCES for item in ordered[:-1])
    ):
        return ".".join(ordered[-3:])
    return None


def _load_tracked_python_sources() -> dict[str, str]:
    result = subprocess.run(
        ["git", "ls-files", "-z", "--", "*.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    paths = [
        value.decode("utf-8")
        for value in result.stdout.split(b"\0")
        if value and not value.replace(b"\\", b"/").startswith(b"tests/")
    ]
    return {
        path.replace("\\", "/"): (ROOT / path).read_text(encoding="utf-8")
        for path in paths
        if (ROOT / path).is_file()
    }

class OutboundContentSafetyTests(unittest.TestCase):
    def test_environment_markers_alone_do_not_authorize_content_or_publication(
        self,
    ):
        with (
            patch.object(
                builtins,
                "_TRANSLATORAI_SYNTHETIC_TEST_MODE",
                False,
                create=True,
            ),
            patch.dict(
                os.environ,
                {
                    TEST_CONTENT_ENV: "1",
                    TEST_LOOPBACK_ENV: "1",
                },
            ),
        ):
            with self.assertRaises(ContentSafetyReviewRequired):
                require_outbound_content_safety(
                    "synthetic-only",
                    operation="translation_request",
                )
            with self.assertRaises(ContentSafetyReviewRequired):
                require_content_safety_for_publication(
                    "synthetic-only",
                    operation="translation_publication",
                )
            with self.assertRaises(ContentSafetyReviewRequired):
                require_outbound_network_safety(
                    "synthetic-only",
                    endpoint="http://127.0.0.1:8765/mock",
                    operation="synthetic_loopback_request",
                )

    def test_synthetic_mode_runner_propagates_markers_without_overriding_denials(
        self,
    ):
        probe_source = (
            "import os\n"
            "import unittest\n"
            "class SyntheticModeProbe(unittest.TestCase):\n"
            "    def test_markers(self):\n"
            f"        self.assertEqual(os.environ.get({TEST_CONTENT_ENV!r}), "
            "os.environ['EXPECTED_CONTENT'])\n"
            f"        self.assertEqual(os.environ.get({TEST_LOOPBACK_ENV!r}), "
            "os.environ['EXPECTED_LOOPBACK'])\n"
        )
        runner = ROOT / "scripts" / "_run_unittest_with_synthetic_mode.py"
        with tempfile.TemporaryDirectory() as temporary:
            probe_path = Path(temporary) / "synthetic_mode_probe.py"
            probe_path.write_text(probe_source, encoding="utf-8")
            for overrides, expected_content, expected_loopback in (
                ({}, "1", "1"),
                ({TEST_CONTENT_ENV: "0", TEST_LOOPBACK_ENV: ""}, "0", ""),
            ):
                with self.subTest(
                    content=expected_content,
                    loopback=expected_loopback,
                ):
                    environment = os.environ.copy()
                    environment.pop(TEST_CONTENT_ENV, None)
                    environment.pop(TEST_LOOPBACK_ENV, None)
                    environment.update(overrides)
                    environment["EXPECTED_CONTENT"] = expected_content
                    environment["EXPECTED_LOOPBACK"] = expected_loopback
                    existing_pythonpath = environment.get("PYTHONPATH", "")
                    environment["PYTHONPATH"] = os.pathsep.join(
                        part
                        for part in (temporary, existing_pythonpath)
                        if part
                    )
                    result = subprocess.run(
                        [
                            sys.executable,
                            str(runner),
                            "synthetic_mode_probe",
                            "-q",
                        ],
                        cwd=ROOT,
                        env=environment,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)

    def test_provider_preflight_fails_closed_without_api_content_permit(self):
        payload = "synthetic-private-marker-4821"
        with patch.dict(
            os.environ,
            {TEST_CONTENT_ENV: "", TEST_LOOPBACK_ENV: ""},
        ):
            with self.assertRaises(ContentSafetyReviewRequired) as raised:
                require_outbound_content_safety(
                    payload,
                    operation="synthetic_provider_request",
                )

        error = raised.exception
        self.assertEqual(
            error.payload_sha256,
            hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(error.reason_code, "api_content_safety_permit_unavailable")
        self.assertNotIn(payload, str(error))

    def test_external_http_request_is_stopped_before_transport_send(self):
        payload = b'{"text":"synthetic-only"}'
        request = type(
            "SyntheticRequest",
            (),
            {
                "url": "https://provider.invalid/v1",
                "read": lambda _self: payload,
            },
        )()
        sent = []
        with patch.dict(os.environ, {TEST_LOOPBACK_ENV: "1"}):
            with self.assertRaises(ContentSafetyReviewRequired):
                check_httpx2_sync_request(request)
                sent.append(True)

        self.assertEqual(sent, [])

    def test_confirmed_gemini_probe_allowance_is_opt_in_and_exact(self):
        decision_url = "https://generativelanguage.googleapis.com/v1beta/decisions"
        decision_payload = {
            "input": (
                "TranslatorAI synthetic API probe. Statement: 2 + 2 = 4."
            ),
            "model": "gemini-decision-1",
            "questions": {
                "synthetic_noul": {
                    "instructions": (
                        "Evaluate only whether the fixed arithmetic "
                        "statement is correct."
                    ),
                    "criteria": {
                        "false_description": (
                            "The arithmetic statement is incorrect."
                        ),
                        "true_description": (
                            "The arithmetic statement is correct."
                        ),
                    },
                    "type": "noul",
                },
                "synthetic_choice": {
                    "criteria": {
                        "correct": "The arithmetic statement is correct.",
                        "incorrect": "The arithmetic statement is incorrect.",
                    },
                    "instructions": (
                        "Choose the description that best matches the fixed "
                        "arithmetic statement."
                    ),
                    "type": "choice",
                },
                "synthetic_score": {
                    "criteria": [
                        "The arithmetic statement is incorrect.",
                        "The arithmetic statement is uncertain.",
                        "The arithmetic statement is correct.",
                    ],
                    "instructions": (
                        "Score only the correctness of the fixed arithmetic "
                        "statement using the ordered criteria."
                    ),
                    "type": "score",
                },
            },
        }
        embedding_url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            "models/gemini-embedding-2:batchEmbedContents"
        )
        embedding_payload = {
            "requests": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": (
                                    "title: none | text: "
                                    "TranslatorAI synthetic embedding probe."
                                )
                            }
                        ],
                        "role": "user",
                    },
                    "model": "models/gemini-embedding-2",
                    "outputDimensionality": 1024,
                }
            ]
        }
        transport_calls = []

        def transport_handler(request):
            transport_calls.append(request)
            return httpx2.Response(200, json={"ok": True})

        real_client = httpx2.Client

        def client_with_mock_transport(**kwargs):
            return real_client(
                transport=httpx2.MockTransport(transport_handler),
                **kwargs,
            )

        with patch.object(
            httpx2,
            "Client",
            side_effect=client_with_mock_transport,
        ):
            confirmed_client = guarded_httpx2_sync_client(
                timeout=1.0,
                allow_confirmed_synthetic_probe=True,
            )
            default_client = guarded_httpx2_sync_client(timeout=1.0)

        with confirmed_client:
            confirmed_client.post(
                decision_url,
                content=json.dumps(decision_payload).encode("utf-8"),
            )
            confirmed_client.post(
                embedding_url,
                content=json.dumps(embedding_payload).encode("utf-8"),
            )
            modified_payload = dict(decision_payload)
            modified_payload["input"] = "modified"
            with self.assertRaises(ContentSafetyReviewRequired):
                confirmed_client.post(
                    decision_url,
                    content=json.dumps(modified_payload).encode("utf-8"),
                )

        with default_client:
            with self.assertRaises(ContentSafetyReviewRequired):
                default_client.post(
                    decision_url,
                    content=json.dumps(decision_payload).encode("utf-8"),
                )

        self.assertEqual(len(transport_calls), 2)

    def test_synthetic_content_marker_does_not_authorize_external_send(self):
        payload = b'{"text":"synthetic-only"}'
        transport_calls = []

        def transport_handler(request):
            transport_calls.append(request)
            return httpx2.Response(200, json={"ok": True})

        transport = httpx2.MockTransport(transport_handler)
        real_client = httpx2.Client

        def client_with_mock_transport(**kwargs):
            return real_client(transport=transport, **kwargs)

        with patch.object(
            httpx2,
            "Client",
            side_effect=client_with_mock_transport,
        ):
            client = guarded_httpx2_sync_client(timeout=1.0)

        with patch.dict(
            os.environ,
            {TEST_CONTENT_ENV: "1", TEST_LOOPBACK_ENV: ""},
        ):
            digest = require_outbound_content_safety(
                payload,
                operation="synthetic_provider_request",
            )
            with client:
                with self.assertRaises(ContentSafetyReviewRequired) as raised:
                    client.post(
                        "https://provider.invalid/v1/responses",
                        content=payload,
                    )

        self.assertEqual(digest, hashlib.sha256(payload).hexdigest())
        self.assertEqual(transport_calls, [])
        self.assertEqual(
            raised.exception.reason_code,
            "api_content_safety_permit_unavailable",
        )

    def test_synthetic_content_marker_does_not_authorize_async_external_send(self):
        payload = b'{"text":"synthetic-only"}'
        transport_calls = []

        def transport_handler(request):
            transport_calls.append(request)
            return httpx2.Response(200, json={"ok": True})

        async def exercise_request():
            async with httpx2.AsyncClient(
                transport=httpx2.MockTransport(transport_handler),
                event_hooks=guarded_httpx2_async_event_hooks(),
            ) as client:
                digest = require_outbound_content_safety(
                    payload,
                    operation="synthetic_provider_request",
                )
                with self.assertRaises(ContentSafetyReviewRequired) as raised:
                    await client.post(
                        "https://provider.invalid/v1/responses",
                        content=payload,
                    )
            return digest, raised.exception.reason_code

        with patch.dict(
            os.environ,
            {TEST_CONTENT_ENV: "1", TEST_LOOPBACK_ENV: ""},
        ):
            digest, reason_code = asyncio.run(exercise_request())

        self.assertEqual(digest, hashlib.sha256(payload).hexdigest())
        self.assertEqual(transport_calls, [])
        self.assertEqual(
            reason_code,
            "api_content_safety_permit_unavailable",
        )

    def test_loopback_is_the_only_network_exception_in_test_mode(self):
        payload = b'{"text":"synthetic-only"}'
        with patch.dict(os.environ, {TEST_LOOPBACK_ENV: "1"}):
            digest = require_outbound_network_safety(
                payload,
                endpoint="http://127.0.0.1:8765/mock",
                operation="synthetic_loopback_request",
            )
            with self.assertRaises(ContentSafetyReviewRequired):
                require_outbound_network_safety(
                    payload,
                    endpoint="http://192.0.2.10:8765/mock",
                    operation="synthetic_remote_request",
                )

        self.assertEqual(digest, hashlib.sha256(payload).hexdigest())

    def test_publication_and_ai_l2_fail_closed_outside_test_mode(self):
        with patch.dict(
            os.environ,
            {TEST_CONTENT_ENV: "", TEST_LOOPBACK_ENV: ""},
        ):
            with self.assertRaises(ContentSafetyReviewRequired):
                require_content_safety_for_publication(
                    "synthetic artifact",
                    operation="synthetic_publication",
                )
            with self.assertRaises(ContentSafetyReviewRequired) as raised:
                require_qualified_api_l2(
                    "synthetic candidate identity",
                    operation="synthetic_l2_review",
                )

        self.assertEqual(
            raised.exception.reason_code,
            "qualified_api_l2_reviewer_unavailable",
        )

    def test_explicit_environment_denial_overrides_runner_test_mode(self):
        with (
            patch(
                "builtins._TRANSLATORAI_SYNTHETIC_TEST_MODE",
                True,
                create=True,
            ),
            patch.dict(os.environ, {TEST_CONTENT_ENV: ""}),
        ):
            with self.assertRaises(ContentSafetyReviewRequired):
                require_content_safety_for_publication(
                    "synthetic artifact",
                    operation="synthetic_publication",
                )

    def test_provider_send_route_manifest_matches_all_tracked_call_sites(self):
        self.maxDiff = None
        sources = _load_tracked_python_sources()
        actual = {}
        for path, source in sources.items():
            tree = ast.parse(source, filename=path)
            counts = Counter(
                name
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                for name in [_provider_call_name(node)]
                if name is not None
            )
            if counts:
                actual[path] = dict(sorted(counts.items()))

        expected = {
            path: dict(sorted(calls.items()))
            for path, calls in PROVIDER_SEND_ROUTE_MANIFEST.items()
        }
        self.assertEqual(actual, expected)

    def test_every_registered_publisher_has_a_content_gate(self):
        sources = _load_tracked_python_sources()
        mutation_names = {
            "_create_new_bytes_atomically",
            "_demote_published_run_if_needed",
            "_write_new_bytes_atomically",
            "_write_output",
            "rename",
            "write_new_child_bytes_atomically",
            "write_new_child_text",
        }
        for path, function_name in PUBLICATION_ROUTE_MANIFEST:
            with self.subTest(path=path, function=function_name):
                tree = ast.parse(sources[path], filename=path)
                function = next(
                    node
                    for node in ast.walk(tree)
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == function_name
                )
                gate_calls = [
                    node
                    for node in ast.walk(function)
                    if isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Name)
                    and node.func.id == "require_content_safety_for_publication"
                ]
                self.assertEqual(len(gate_calls), 1)
                mutation_lines = [
                    node.lineno
                    for node in ast.walk(function)
                    if isinstance(node, ast.Call)
                    and (
                        (
                            isinstance(node.func, ast.Name)
                            and node.func.id in mutation_names
                        )
                        or (
                            isinstance(node.func, ast.Attribute)
                            and node.func.attr in mutation_names
                        )
                    )
                ]
                self.assertTrue(mutation_lines)
                self.assertLess(gate_calls[0].lineno, min(mutation_lines))

    def test_provider_client_factories_install_transport_hooks(self):
        sources = _load_tracked_python_sources()
        expected_factories = {
            "genai.Client": ("guarded_httpx2_sync_client", 4),
            "OpenAI": ("guarded_httpx2_sync_client", 1),
            "AsyncOpenAI": ("guarded_httpx2_async_event_hooks", 1),
        }
        found = Counter()
        for path, source in sources.items():
            tree = ast.parse(source, filename=path)
            functions = [
                node
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            for call in (
                node
                for node in ast.walk(tree)
                if isinstance(node, ast.Call)
            ):
                if isinstance(call.func, ast.Attribute):
                    factory = call.func.attr
                    if (
                        factory != "Client"
                        or not isinstance(call.func.value, ast.Name)
                        or call.func.value.id != "genai"
                    ):
                        continue
                    factory = "genai.Client"
                elif isinstance(call.func, ast.Name):
                    factory = call.func.id
                else:
                    continue
                if factory not in expected_factories:
                    continue
                found[factory] += 1
                owner = next(
                    (
                        node
                        for node in sorted(
                            functions,
                            key=lambda item: item.lineno,
                            reverse=True,
                        )
                        if node.lineno <= call.lineno <= node.end_lineno
                    ),
                    None,
                )
                self.assertIsNotNone(owner, f"{path}:{call.lineno}")
                required_hook, _ = expected_factories[factory]
                owner_names = {
                    node.id for node in ast.walk(owner) if isinstance(node, ast.Name)
                }
                self.assertIn(required_hook, owner_names, f"{path}:{call.lineno}")
        self.assertEqual(
            found,
            Counter(
                {
                    name: count
                    for name, (_, count) in expected_factories.items()
                }
            ),
        )

    def test_protocol_and_probe_transports_gate_before_send(self):
        sources = _load_tracked_python_sources()
        for path, function_name, send_name in (
            ("api_protocol_client.py", "_request_json", "post"),
            ("api_pool_probe.py", "_request_json", "open"),
        ):
            tree = ast.parse(sources[path], filename=path)
            function = next(
                node
                for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name == function_name
            )
            gate_line = next(
                node.lineno
                for node in ast.walk(function)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "require_outbound_network_safety"
            )
            send_lines = [
                node.lineno
                for node in ast.walk(function)
                if isinstance(node, ast.Call)
                and (
                    (
                        isinstance(node.func, ast.Attribute)
                        and node.func.attr == send_name
                    )
                    or (
                        isinstance(node.func, ast.Name)
                        and node.func.id == send_name
                    )
                )
            ]
            self.assertTrue(send_lines, path)
            self.assertLess(gate_line, min(send_lines), path)

    def test_ai_l2_gate_runs_before_loading_run_or_candidate(self):
        source = _load_tracked_python_sources()["ai_translation_review.py"]
        tree = ast.parse(source, filename="ai_translation_review.py")
        function = next(
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.AsyncFunctionDef)
            and node.name == "review_translation_candidate"
        )
        gate_line = next(
            node.lineno
            for node in ast.walk(function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
                and node.func.id == "require_qualified_api_l2"
        )
        load_line = next(
            node.lineno
            for node in ast.walk(function)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "_load_run"
        )
        self.assertLess(gate_line, load_line)


if __name__ == "__main__":
    unittest.main()
