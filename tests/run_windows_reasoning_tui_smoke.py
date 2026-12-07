"""Exercise saved reasoning configuration through the Windows keyboard TUI."""

import argparse
import asyncio
from contextlib import contextmanager
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import api_pool_runtime
import api_pool_store
import api_protocols
from model_capability_store import (
    capability_registry_path,
    endpoint_fingerprint,
    find_capability,
    load_registry,
    native_reasoning_field,
    save_registry,
    unknown_reasoning_capability,
)
from pipeline import UnifiedAgent, validate_provider_base_url
from scripts import configure_api_pool


_GENERATION_PATHS = {
    "openai-compatible-chat": "/v1/chat/completions",
    "openai-responses": "/v1/responses",
    "anthropic-messages": "/v1/messages",
    "google-interactions": "/v1/interactions",
}


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        raw_body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        try:
            payload = json.loads(raw_body)
        except (TypeError, ValueError):
            self.send_error(400)
            return
        api_key = (
            self.headers.get("Authorization")
            or self.headers.get("x-api-key")
            or self.headers.get("x-goog-api-key")
        )
        self.server.requests.append((self.path, api_key, payload))
        responses = {
            "openai-compatible-chat": {
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": "synthetic reasoning response",
                        },
                    }
                ]
            },
            "openai-responses": {
                "status": "completed",
                "output_text": "synthetic reasoning response",
            },
            "anthropic-messages": {
                "content": [
                    {"type": "text", "text": "synthetic reasoning response"}
                ],
                "stop_reason": "end_turn",
            },
            "google-interactions": {
                "status": "completed",
                "output_text": "synthetic reasoning response",
            },
        }
        if self.path != _GENERATION_PATHS[self.server.protocol]:
            self.send_error(404)
            return
        body = json.dumps(responses[self.server.protocol]).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format, *_args):
        return


@contextmanager
def _loopback_server(protocol):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    server.protocol = protocol
    server.requests = []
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
        description="Run an isolated Windows reasoning profile TUI smoke."
    )
    parser.add_argument(
        "--protocol",
        choices=sorted(api_protocols.SUPPORTED_GENERATION_PROTOCOLS),
        default="openai-compatible-chat",
    )
    return parser.parse_args(argv)


def _assert_reasoning_value(protocol, payload, expected):
    field = native_reasoning_field(protocol)
    if protocol == "openai-compatible-chat":
        actual = payload.get(field)
    elif protocol == "openai-responses":
        actual = payload.get("reasoning", {}).get("effort")
    elif protocol == "anthropic-messages":
        actual = payload.get("output_config", {}).get("effort")
    else:
        actual = payload.get("generation_config", {}).get("thinking_level")
    if actual != expected:
        raise AssertionError(
            f"{protocol} native reasoning payload did not match the registry."
        )


def _assert_reasoning_absent(protocol, payload):
    field = native_reasoning_field(protocol)
    if protocol == "openai-compatible-chat":
        present = field in payload
    elif protocol == "openai-responses":
        present = "effort" in payload.get("reasoning", {})
    elif protocol == "anthropic-messages":
        present = "effort" in payload.get("output_config", {})
    else:
        present = "thinking_level" in payload.get("generation_config", {})
    if present:
        raise AssertionError(
            f"{protocol} sent native reasoning without a known capability."
        )


def _send_synthetic_request(runtime_environment):
    with patch.dict(os.environ, runtime_environment, clear=True):
        return asyncio.run(
            UnifiedAgent(
                "pool:main",
                "synthetic system",
                data_categories=[],
                reasoning_role="INITIAL_MODEL",
            )._call_primary(
                "synthetic prompt",
                "synthetic system",
                max_retries=0,
            )
        )


def _print_instructions(protocol, endpoint):
    protocols = [
        protocol_id
        for protocol_id, _ in configure_api_pool.GENERATION_PROTOCOLS
    ]
    target_index = protocols.index(protocol)
    default_index = protocols.index("openai-compatible-chat")
    distance = target_index - default_index
    movement = (
        "press Down"
        if distance >= 0
        else "press Up"
    )
    protocol_step = (
        "keep the default Chat Completions protocol"
        if distance == 0
        else f"{movement} {abs(distance)} time(s), then Enter"
    )
    extra_high_value = "xhigh" if protocol == "google-interactions" else "max"
    reasoning_intent = (
        "extra_high" if protocol == "google-interactions" else "high"
    )
    print(
        "\nThis smoke uses a temporary LOCALAPPDATA profile and a synthetic "
        "Credential Manager entry. Do not select any existing profile.\n"
        f"1. In the unified TUI choose /api. Create API `main` at {endpoint}; "
        f"{protocol_step}; enter model `synthetic-reasoning-model`.\n"
        "2. Keep `main` for every required role; leave optional reviewer, "
        "complex proofreading, final review, fallback and Embedding unset. "
        "Confirm the displayed grants, enter synthetic Key "
        "`synthetic-reasoning-key`, continue through the offline endpoint "
        "check, save, and continue to the workflow menu.\n"
        "3. Reopen /api, accept and manage the saved pool, choose "
        f"`配置职责推理意图`, set `初译` to {reasoning_intent}, leave other intents unset, "
        "and confirm the save. Return to the unified menu.\n"
        "4. Choose `/api-capabilities`, select `main`, leave tokenizer and "
        "token limits blank, select `user_supplied`, enter reference "
        "`synthetic loopback contract fixture` and today's date, then set "
        "reasoning to supported with evidence `local_contract_test`. Map "
        "Light to `low`, Medium to `medium`, High to `high`, and Extra High "
        f"to `{extra_high_value}`; save and exit the unified TUI.\n"
        "The script then checks a loopback request with the registered value "
        "and a second request after changing only the synthetic registry to "
        "unknown. No real provider is contacted."
    )


def main(argv=None):
    args = _parse_args(argv)
    if os.name != "nt":
        print("This smoke requires Windows Credential Manager.")
        return 2

    protocol = args.protocol
    reasoning_intent = (
        "extra_high" if protocol == "google-interactions" else "high"
    )
    with tempfile.TemporaryDirectory(
        prefix="translatorai-reasoning-tui-"
    ) as directory, _loopback_server(protocol) as server:
        local_app_data = Path(directory) / "LOCALAPPDATA"
        local_app_data.mkdir(parents=True, exist_ok=True)
        endpoint = f"http://127.0.0.1:{server.server_port}/v1"
        environment = os.environ.copy()
        environment["LOCALAPPDATA"] = str(local_app_data)
        environment["NO_PROXY"] = "127.0.0.1,localhost"
        environment["no_proxy"] = "127.0.0.1,localhost"
        for name in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
        ):
            environment.pop(name, None)

        profile_path = (
            local_app_data / "TranslatorAI" / "api-pool.json"
        )
        registry_path = capability_registry_path(profile_path)
        _print_instructions(protocol, endpoint)
        command = [sys.executable, str(ROOT / "run_translator.py")]
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=environment,
            check=False,
            shell=False,
        )
        if result.returncode:
            print(f"Unified TUI exited with code {result.returncode}.")
            return result.returncode

        try:
            if not profile_path.is_file():
                raise AssertionError("The temporary API profile was not saved.")
            profile_bytes = profile_path.read_bytes()
            profile = json.loads(profile_bytes.decode("utf-8"))
            route = profile["pool"]["main"]
            if (
                profile.get("version") != 15
                or route.get("base_url") != endpoint
                or route.get("model") != "synthetic-reasoning-model"
                or route.get("protocol") != protocol
                or profile["assignments"].get("INITIAL_MODEL") != "main"
                or api_pool_store.get_profile_reasoning_intents(
                    path=profile_path
                )
                != {"INITIAL_MODEL": reasoning_intent}
            ):
                raise AssertionError(
                    "The TUI profile did not match the requested synthetic route."
                )
            if (
                "synthetic-reasoning-key" in profile_bytes.decode("utf-8")
                or server.requests
            ):
                raise AssertionError(
                    "A secret leaked or an endpoint request happened before "
                    "the runtime smoke."
                )

            records = load_registry(registry_path)
            record = find_capability(
                records,
                "pool-main",
                "synthetic-reasoning-model",
                endpoint_fingerprint(endpoint),
                protocol,
            )
            if (
                record is None
                or record["source_kind"] != "user_supplied"
                or record["source_reference"]
                != "synthetic loopback contract fixture"
                or record["reasoning"]["status"] != "supported"
                or record["reasoning"]["evidence_level"]
                != "local_contract_test"
                or record["reasoning"]["intent_values"]["high"] != "high"
            ):
                raise AssertionError(
                    "The TUI capability registry did not save the expected "
                    "synthetic declaration."
                )
            registry_text = registry_path.read_text(encoding="utf-8")
            if "synthetic-reasoning-key" in registry_text:
                raise AssertionError("The synthetic Key leaked into the registry.")

            runtime_environment = api_pool_runtime.load_saved_provider_environment(
                path=profile_path,
                base_environment={
                    "NO_PROXY": "127.0.0.1,localhost",
                    "no_proxy": "127.0.0.1,localhost",
                },
                include_embedding_credentials=False,
                include_decision_credentials=False,
            )
            if _send_synthetic_request(runtime_environment) != (
                "synthetic reasoning response"
            ):
                raise AssertionError("The supported loopback request failed.")
            if len(server.requests) != 1:
                raise AssertionError(
                    "The supported reasoning call did not make one request."
                )
            request_path, api_key, payload = server.requests[0]
            path_matches = request_path == _GENERATION_PATHS[protocol]
            credential_matches = api_key in {
                "Bearer synthetic-reasoning-key",
                "synthetic-reasoning-key",
            }
            if (
                not path_matches
                or not credential_matches
            ):
                raise AssertionError(
                    "The loopback request contract did not match "
                    f"(path_matches={path_matches}, "
                    f"credential_present={api_key is not None}, "
                    f"credential_matches={credential_matches})."
                )
            expected_reasoning_value = (
                "xhigh" if protocol == "google-interactions" else "high"
            )
            _assert_reasoning_value(
                protocol,
                payload,
                expected_reasoning_value,
            )

            unknown_record = dict(record)
            unknown_record["reasoning"] = unknown_reasoning_capability()
            save_registry([unknown_record], registry_path)
            server.requests.clear()
            if _send_synthetic_request(runtime_environment) != (
                "synthetic reasoning response"
            ):
                raise AssertionError("The unknown-capability request failed.")
            if len(server.requests) != 1:
                raise AssertionError(
                    "The unknown-capability call did not make one request."
                )
            _assert_reasoning_absent(protocol, server.requests[0][2])
            if profile_path.read_bytes() != profile_bytes:
                raise AssertionError(
                    "The runtime request changed the saved API profile."
                )
            print(
                f"PASS: {protocol}; TTY profile and registry saved; "
                "supported and unknown loopback payloads verified."
            )
            return 0
        finally:
            if profile_path.is_file():
                api_pool_store.clear_profile(path=profile_path)


if __name__ == "__main__":
    raise SystemExit(main())
