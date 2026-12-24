from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import httpx2

from api_outbound_permit import (
    OutboundPermitBindingError,
    OutboundPermitReplayError,
    OutboundPermitBinding,
    bind_api_outbound_permit,
    bind_logical_api_call_intent,
    issue_api_outbound_permit,
    logical_api_call_intent_id,
)
from outbound_content_safety import (
    ContentSafetyReviewRequired,
    check_httpx2_async_request,
    check_httpx2_sync_request,
    require_content_safety_for_publication,
    require_outbound_content_safety,
    require_outbound_network_safety,
    require_qualified_api_l2,
)


ROOT = Path(__file__).resolve().parents[1]
TEST_CONTENT_ENV = "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT"
TEST_LOOPBACK_ENV = "TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK"


def _binding(
    *,
    intent_id: str = "run-001-translation-ep01",
    payload: bytes = b'{"text":"synthetic-only"}',
    expires_at: datetime | None = None,
) -> OutboundPermitBinding:
    import hashlib

    return OutboundPermitBinding(
        intent_id=intent_id,
        run_id="run-001",
        bundle_sha256="1" * 64,
        approval_sha256="2" * 64,
        policy_sha256="3" * 64,
        profile_sha256="4" * 64,
        provider_id="provider-test",
        endpoint="https://provider.invalid/v1/responses",
        protocol="openai-responses",
        model="model-test",
        grant_categories=("source_text", "translation_text"),
        operation="translation_request",
        payload_sha256=hashlib.sha256(payload).hexdigest(),
        expires_at=expires_at or datetime.now(timezone.utc) + timedelta(minutes=5),
    )


class ApiOutboundPermitTests(unittest.TestCase):
    def test_logical_call_intent_id_is_stable_across_processes_and_scopes(self):
        identity = {
            "run_id": "run-001",
            "scope_type": "episode",
            "scope_id": "chapter/日本語",
            "stage": "proofreading",
            "attempt": 2,
        }
        first = logical_api_call_intent_id(**identity)
        after_restart = logical_api_call_intent_id(**identity)
        child = subprocess.run(
            [
                sys.executable,
                "-c",
                "from api_outbound_permit import logical_api_call_intent_id; "
                "print(logical_api_call_intent_id("
                "run_id='run-001', scope_type='episode', "
                "scope_id='chapter/\\u65e5\\u672c\\u8a9e', "
                "stage='proofreading', attempt=2))",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(first, after_restart)
        self.assertEqual(child.returncode, 0, child.stderr)
        self.assertEqual(child.stdout.strip(), first)
        self.assertTrue(first.startswith("logical-call:"))
        self.assertEqual(len(first), len("logical-call:") + 64)
        for field, value in (
            ("run_id", "run-002"),
            ("scope_type", "evaluation_case"),
            ("scope_id", "case-002"),
            ("stage", "reflection"),
            ("attempt", 3),
        ):
            with self.subTest(field=field):
                self.assertNotEqual(
                    first,
                    logical_api_call_intent_id(
                        **{**identity, field: value}
                    ),
                )

    def test_logical_call_intent_id_rejects_invalid_identity_fields(self):
        identity = {
            "run_id": "run-001",
            "scope_type": "episode",
            "scope_id": "episode-1",
            "stage": "translation",
            "attempt": 1,
        }
        for field, value in (
            ("run_id", ""),
            ("scope_type", "episode_or_case"),
            ("scope_type", []),
            ("scope_id", ""),
            ("stage", "stage name"),
            ("attempt", True),
            ("attempt", 0),
        ):
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    logical_api_call_intent_id(
                        **{**identity, field: value}
                    )

    def test_external_send_without_permit_is_denied(self):
        body = b'{"text":"synthetic-only"}'
        with patch.dict(
            os.environ,
            {TEST_CONTENT_ENV: "", TEST_LOOPBACK_ENV: ""},
        ):
            with self.assertRaises(ContentSafetyReviewRequired):
                require_outbound_network_safety(
                    body,
                    endpoint="https://provider.invalid/v1/responses",
                    operation="translation_request",
                )

    def test_permit_requires_matching_logical_call_identity(self):
        body = b'{"text":"synthetic-only"}'
        binding = _binding(intent_id="logical-call:" + "5" * 64, payload=body)
        with tempfile.TemporaryDirectory() as temporary:
            permit = issue_api_outbound_permit(
                binding,
                intent_ledger=Path(temporary),
            )
            with patch.dict(
                os.environ,
                {TEST_CONTENT_ENV: "", TEST_LOOPBACK_ENV: ""},
            ):
                with bind_api_outbound_permit(permit, binding):
                    with self.assertRaises(ContentSafetyReviewRequired) as missing:
                        require_outbound_network_safety(
                            body,
                            endpoint=binding.endpoint,
                            operation=binding.operation,
                        )
                self.assertEqual(
                    missing.exception.reason_code,
                    "api_outbound_permit_binding_mismatch",
                )

                with (
                    bind_api_outbound_permit(permit, binding),
                    bind_logical_api_call_intent("logical-call:" + "6" * 64),
                ):
                    with self.assertRaises(ContentSafetyReviewRequired) as changed:
                        require_outbound_network_safety(
                            body,
                            endpoint=binding.endpoint,
                            operation=binding.operation,
                        )
                self.assertEqual(
                    changed.exception.reason_code,
                    "api_outbound_permit_binding_mismatch",
                )

                with (
                    bind_api_outbound_permit(permit, binding),
                    bind_logical_api_call_intent(binding.intent_id),
                ):
                    digest = require_outbound_network_safety(
                        body,
                        endpoint=binding.endpoint,
                        operation=binding.operation,
                    )

        self.assertEqual(digest, binding.payload_sha256)

    def test_payload_route_and_grant_changes_deny(self):
        with tempfile.TemporaryDirectory() as temporary:
            binding = _binding()
            permit = issue_api_outbound_permit(
                binding,
                intent_ledger=Path(temporary),
            )
            with (
                bind_api_outbound_permit(permit, binding),
                bind_logical_api_call_intent(binding.intent_id),
            ):
                with self.assertRaises(ContentSafetyReviewRequired):
                    require_outbound_network_safety(
                        b'{"text":"changed"}',
                        endpoint=binding.endpoint,
                        operation=binding.operation,
                    )

            route_binding = _binding(intent_id="run-001-route-change")
            route_permit = issue_api_outbound_permit(
                route_binding,
                intent_ledger=Path(temporary),
            )
            changed_route = replace(
                route_binding,
                endpoint="https://other.invalid/v1/responses",
            )
            with (
                bind_api_outbound_permit(route_permit, changed_route),
                bind_logical_api_call_intent(route_binding.intent_id),
            ):
                with self.assertRaises(ContentSafetyReviewRequired):
                    require_outbound_network_safety(
                        b'{"text":"synthetic-only"}',
                        endpoint=route_binding.endpoint,
                        operation=route_binding.operation,
                    )

            grant_binding = _binding(intent_id="run-001-grant-change")
            grant_permit = issue_api_outbound_permit(
                grant_binding,
                intent_ledger=Path(temporary),
            )
            changed_grants = replace(
                grant_binding,
                grant_categories=("source_text",),
            )
            with (
                bind_api_outbound_permit(grant_permit, changed_grants),
                bind_logical_api_call_intent(grant_binding.intent_id),
            ):
                with self.assertRaises(ContentSafetyReviewRequired):
                    require_outbound_network_safety(
                        b'{"text":"synthetic-only"}',
                        endpoint=grant_binding.endpoint,
                        operation=grant_binding.operation,
                    )

    def test_duplicate_intent_is_rejected_before_another_permit_is_issued(self):
        with tempfile.TemporaryDirectory() as temporary:
            binding = _binding()
            issue_api_outbound_permit(binding, intent_ledger=Path(temporary))

            with self.assertRaises(OutboundPermitReplayError):
                issue_api_outbound_permit(binding, intent_ledger=Path(temporary))

            intent_files = list(Path(temporary).glob("*.json"))
            self.assertEqual(len(intent_files), 1)
            intent = json.loads(intent_files[0].read_text(encoding="utf-8"))
            self.assertEqual(intent["status"], "sent_unknown")
            self.assertNotIn("synthetic-only", intent_files[0].read_text(encoding="utf-8"))

    def test_concurrent_issue_for_one_intent_returns_at_most_one_permit(self):
        with tempfile.TemporaryDirectory() as temporary:
            binding = _binding()
            barrier = threading.Barrier(8)

            def issue_once():
                barrier.wait()
                try:
                    return issue_api_outbound_permit(
                        binding,
                        intent_ledger=Path(temporary),
                    )
                except OutboundPermitReplayError:
                    return None

            with ThreadPoolExecutor(max_workers=8) as executor:
                permits = list(executor.map(lambda _index: issue_once(), range(8)))

            self.assertEqual(sum(permit is not None for permit in permits), 1)
            self.assertEqual(len(list(Path(temporary).glob("*.json"))), 1)

    def test_separate_processes_cannot_issue_the_same_intent_concurrently(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            ready_dir = root / "ready"
            ready_dir.mkdir()
            start_file = root / "start"
            child_code = """
import os
from pathlib import Path
import time
import hashlib
from datetime import datetime, timedelta, timezone
from api_outbound_permit import (
    OutboundPermitBinding,
    OutboundPermitReplayError,
    issue_api_outbound_permit,
)

root = Path(os.environ["PERMIT_TEST_ROOT"])
(root / "ready" / f"{os.getpid()}.ready").touch()
start_file = root / "start"
deadline = time.monotonic() + 15
while not start_file.exists():
    if time.monotonic() >= deadline:
        raise SystemExit(2)
    time.sleep(0.01)

body = b'{"text":"synthetic-only"}'
binding = OutboundPermitBinding(
    intent_id="run-001-cross-process",
    run_id="run-001",
    bundle_sha256="1" * 64,
    approval_sha256="2" * 64,
    policy_sha256="3" * 64,
    profile_sha256="4" * 64,
    provider_id="provider-test",
    endpoint="https://provider.invalid/v1/responses",
    protocol="openai-responses",
    model="model-test",
    grant_categories=("source_text", "translation_text"),
    operation="translation_request",
    payload_sha256=hashlib.sha256(body).hexdigest(),
    expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
)
try:
    issue_api_outbound_permit(
        binding,
        intent_ledger=root / "intents",
    )
except OutboundPermitReplayError:
    print("replay")
    raise SystemExit(17)
print("issued")
"""
            environment = os.environ.copy()
            environment["PERMIT_TEST_ROOT"] = str(root)
            processes = []
            outcomes = []
            try:
                for _ in range(8):
                    processes.append(
                        subprocess.Popen(
                            [sys.executable, "-c", child_code],
                            cwd=ROOT,
                            env=environment,
                            stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE,
                            text=True,
                        )
                    )

                deadline = time.monotonic() + 15
                while len(list(ready_dir.glob("*.ready"))) < len(processes):
                    if time.monotonic() >= deadline:
                        self.fail("Concurrent issuer processes did not become ready.")
                    time.sleep(0.01)
                start_file.touch()

                for process in processes:
                    stdout, stderr = process.communicate(timeout=15)
                    outcomes.append((process.returncode, stdout.strip(), stderr))
            finally:
                for process in processes:
                    if process.poll() is None:
                        process.kill()
                        process.wait()

            self.assertEqual(
                sum(returncode == 0 for returncode, _, _ in outcomes),
                1,
                outcomes,
            )
            self.assertEqual(
                sum(returncode == 17 for returncode, _, _ in outcomes),
                len(processes) - 1,
                outcomes,
            )
            self.assertTrue(all(stderr == "" for _, _, stderr in outcomes), outcomes)
            self.assertEqual(
                sum(stdout == "issued" for _, stdout, _ in outcomes),
                1,
                outcomes,
            )
            self.assertEqual(
                sum(stdout == "replay" for _, stdout, _ in outcomes),
                len(processes) - 1,
                outcomes,
            )
            self.assertEqual(
                len(list((root / "intents").glob("*.json"))),
                1,
            )

    def test_expired_permit_is_denied(self):
        issued_at = datetime.now(timezone.utc)
        binding = _binding(expires_at=issued_at + timedelta(seconds=1))
        with tempfile.TemporaryDirectory() as temporary:
            permit = issue_api_outbound_permit(
                binding,
                intent_ledger=Path(temporary),
                now=issued_at,
            )

        with self.assertRaises(OutboundPermitBindingError):
            permit.consume(
                b'{"text":"synthetic-only"}',
                endpoint=binding.endpoint,
                operation=binding.operation,
                current_binding=binding,
                now=binding.expires_at,
            )

    def test_permit_does_not_bypass_content_l2_or_publication_gates(self):
        with tempfile.TemporaryDirectory() as temporary:
            binding = _binding(intent_id="run-001-independent-gates")
            permit = issue_api_outbound_permit(
                binding,
                intent_ledger=Path(temporary),
            )
            with (
                patch.dict(
                    os.environ,
                    {TEST_CONTENT_ENV: "", TEST_LOOPBACK_ENV: ""},
                ),
                bind_api_outbound_permit(permit, binding),
            ):
                with self.assertRaises(ContentSafetyReviewRequired):
                    require_outbound_content_safety(
                        "synthetic-only",
                        operation="translation_request",
                    )
                with self.assertRaises(ContentSafetyReviewRequired):
                    require_qualified_api_l2(
                        "synthetic-candidate",
                        operation="api_l2_review",
                    )
                with self.assertRaises(ContentSafetyReviewRequired):
                    require_content_safety_for_publication(
                        "synthetic-artifact",
                        operation="translation_publication",
                    )

    def test_concurrent_consumption_allows_exactly_one_send(self):
        body = b'{"text":"synthetic-only"}'
        with tempfile.TemporaryDirectory() as temporary:
            binding = _binding()
            permit = issue_api_outbound_permit(
                binding,
                intent_ledger=Path(temporary),
            )
            barrier = threading.Barrier(8)

            def attempt_send():
                barrier.wait()
                with (
                    bind_api_outbound_permit(permit, binding),
                    bind_logical_api_call_intent(binding.intent_id),
                ):
                    try:
                        return require_outbound_network_safety(
                            body,
                            endpoint=binding.endpoint,
                            operation=binding.operation,
                        )
                    except ContentSafetyReviewRequired:
                        return None

            with ThreadPoolExecutor(max_workers=8) as executor:
                outcomes = list(executor.map(lambda _index: attempt_send(), range(8)))

        self.assertEqual(sum(outcome is not None for outcome in outcomes), 1)

    def test_retry_after_first_consumption_is_denied(self):
        body = b'{"text":"synthetic-only"}'
        with tempfile.TemporaryDirectory() as temporary:
            binding = _binding(intent_id="run-001-retry")
            permit = issue_api_outbound_permit(
                binding,
                intent_ledger=Path(temporary),
            )
            with (
                bind_api_outbound_permit(permit, binding),
                bind_logical_api_call_intent(binding.intent_id),
            ):
                digest = require_outbound_network_safety(
                    body,
                    endpoint=binding.endpoint,
                    operation=binding.operation,
                )
                with self.assertRaises(ContentSafetyReviewRequired):
                    require_outbound_network_safety(
                        body,
                        endpoint=binding.endpoint,
                        operation=binding.operation,
                    )

        self.assertEqual(digest, binding.payload_sha256)

    def test_httpx_sync_and_async_hooks_consume_the_bound_wire_body_once(self):
        from types import SimpleNamespace

        body = b'{"text":"synthetic-only"}'
        with tempfile.TemporaryDirectory() as temporary:
            sync_binding = replace(
                _binding(
                    intent_id="run-001-httpx-sync",
                    payload=body,
                ),
                operation="provider_http_request",
            )
            sync_permit = issue_api_outbound_permit(
                sync_binding,
                intent_ledger=Path(temporary),
            )
            sync_request = SimpleNamespace(
                read=lambda: body,
                url=sync_binding.endpoint,
            )
            async_binding = replace(
                _binding(
                    intent_id="run-001-httpx-async",
                    payload=body,
                ),
                operation="provider_http_request",
            )
            async_permit = issue_api_outbound_permit(
                async_binding,
                intent_ledger=Path(temporary),
            )

            async def read_body():
                return body

            async_request = SimpleNamespace(
                aread=read_body,
                url=async_binding.endpoint,
            )
            with patch.dict(
                os.environ,
                {TEST_CONTENT_ENV: "", TEST_LOOPBACK_ENV: ""},
            ):
                with (
                    bind_api_outbound_permit(sync_permit, sync_binding),
                    bind_logical_api_call_intent(sync_binding.intent_id),
                ):
                    check_httpx2_sync_request(sync_request)
                    with self.assertRaises(ContentSafetyReviewRequired):
                        check_httpx2_sync_request(sync_request)

                with (
                    bind_api_outbound_permit(async_permit, async_binding),
                    bind_logical_api_call_intent(async_binding.intent_id),
                ):
                    asyncio.run(check_httpx2_async_request(async_request))
                    with self.assertRaises(ContentSafetyReviewRequired):
                        asyncio.run(check_httpx2_async_request(async_request))

    def test_openai_sdk_retry_is_denied_after_first_permit_consumption(self):
        from pipeline import Config, get_openai_client

        successful_response = {
            "id": "chatcmpl-synthetic",
            "object": "chat.completion",
            "created": 0,
            "model": "model-test",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "synthetic response",
                    },
                    "finish_reason": "stop",
                }
            ],
        }
        captured_requests = []

        def capture_handler(request):
            captured_requests.append(request)
            return httpx2.Response(200, json=successful_response)

        async def exercise():
            provider_policy = {"provider-test": frozenset({"source_text"})}
            capture_transport = httpx2.MockTransport(capture_handler)

            def unguarded_client(**kwargs):
                kwargs.pop("event_hooks", None)
                return httpx2.AsyncClient(
                    transport=capture_transport,
                    **kwargs,
                )

            with (
                patch.object(Config, "PROVIDER_DATA_POLICY", provider_policy),
                patch(
                    "api_pool.model_origin_class_for_provider",
                    return_value="overseas",
                ),
            ):
                with patch(
                    "pipeline.DefaultAsyncHttpxClient",
                    side_effect=unguarded_client,
                ):
                    capture_client = get_openai_client(
                        "https://provider.invalid/v1",
                        "synthetic-key",
                        provider_id="provider-test",
                        data_categories={"source_text"},
                        model_id="model-test",
                        max_retries=0,
                    )
                    try:
                        await capture_client.chat.completions.create(
                            model="model-test",
                            messages=[
                                {"role": "user", "content": "synthetic prompt"}
                            ],
                        )
                    finally:
                        await capture_client.close()

                self.assertEqual(len(captured_requests), 1)
                first_request = captured_requests[0]
                binding = replace(
                    _binding(
                        intent_id="run-001-openai-sdk-retry",
                        payload=first_request.content,
                    ),
                    endpoint=str(first_request.url),
                    provider_id="provider-test",
                    protocol="openai-compatible-chat",
                    model="model-test",
                    grant_categories=("source_text",),
                    operation="provider_http_request",
                )

                with tempfile.TemporaryDirectory() as temporary:
                    permit = issue_api_outbound_permit(
                        binding,
                        intent_ledger=Path(temporary),
                    )
                    retry_requests = []

                    def retry_handler(request):
                        retry_requests.append(request)
                        return httpx2.Response(
                            503,
                            json={"error": {"message": "synthetic failure"}},
                            headers={"retry-after-ms": "1"},
                        )

                    retry_transport = httpx2.MockTransport(retry_handler)

                    def guarded_client(**kwargs):
                        return httpx2.AsyncClient(
                            transport=retry_transport,
                            **kwargs,
                        )

                    with patch(
                        "pipeline.DefaultAsyncHttpxClient",
                        side_effect=guarded_client,
                    ):
                        client = get_openai_client(
                            "https://provider.invalid/v1",
                            "synthetic-key",
                            provider_id="provider-test",
                            data_categories={"source_text"},
                            model_id="model-test",
                            max_retries=1,
                        )
                        try:
                            with (
                                bind_api_outbound_permit(permit, binding),
                                bind_logical_api_call_intent(binding.intent_id),
                            ):
                                with self.assertRaises(
                                    ContentSafetyReviewRequired
                                ) as raised:
                                    await client.chat.completions.create(
                                        model="model-test",
                                        messages=[
                                            {
                                                "role": "user",
                                                "content": "synthetic prompt",
                                            }
                                        ],
                                    )
                        finally:
                            await client.close()

                self.assertEqual(
                    raised.exception.reason_code,
                    "api_outbound_intent_replay",
                )
                self.assertEqual(len(retry_requests), 1)
                self.assertEqual(
                    retry_requests[0].content,
                    first_request.content,
                )

        asyncio.run(exercise())

    def test_restart_after_process_exit_keeps_unknown_intent_blocking_resend(self):
        with tempfile.TemporaryDirectory() as temporary:
            child_code = """
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
from api_outbound_permit import (
    OutboundPermitBinding,
    bind_api_outbound_permit,
    bind_logical_api_call_intent,
    issue_api_outbound_permit,
    logical_api_call_intent_id,
)
from outbound_content_safety import require_outbound_network_safety
body = b'{"text":"synthetic-only"}'
intent_id = logical_api_call_intent_id(
    run_id="crash-recovery-run",
    scope_type="episode",
    scope_id="episode-1",
    stage="translation",
    attempt=1,
)
binding = OutboundPermitBinding(
    intent_id=intent_id,
    run_id="crash-recovery-run",
    bundle_sha256="1" * 64,
    approval_sha256="2" * 64,
    policy_sha256="3" * 64,
    profile_sha256="4" * 64,
    provider_id="provider-test",
    endpoint="https://provider.invalid/v1/responses",
    protocol="openai-responses",
    model="model-test",
    grant_categories=("source_text",),
    operation="translation_request",
    payload_sha256=hashlib.sha256(body).hexdigest(),
    expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
)
permit = issue_api_outbound_permit(
    binding,
    intent_ledger=Path(os.environ["INTENT_DIR"]),
)
with (
    bind_api_outbound_permit(permit, binding),
    bind_logical_api_call_intent(intent_id),
):
    require_outbound_network_safety(
        body,
        endpoint=binding.endpoint,
        operation=binding.operation,
    )
os._exit(73)
"""
            environment = os.environ.copy()
            environment.pop(TEST_CONTENT_ENV, None)
            environment.pop(TEST_LOOPBACK_ENV, None)
            environment["INTENT_DIR"] = temporary
            child = subprocess.run(
                [sys.executable, "-c", child_code],
                cwd=ROOT,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(child.returncode, 73, child.stderr)

            replay_code = child_code.replace(
                'os._exit(73)',
                "raise SystemExit(0)",
            )
            replay = subprocess.run(
                [sys.executable, "-c", replay_code],
                cwd=ROOT,
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertNotEqual(replay.returncode, 0)
        self.assertIn("OutboundPermitReplayError", replay.stderr)


if __name__ == "__main__":
    unittest.main()
