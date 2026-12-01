"""Run isolated Gemini Decision trials through the Windows keyboard TTY."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import api_pool_store  # noqa: E402
import credential_store  # noqa: E402
from pipeline import validate_provider_base_url  # noqa: E402
from scripts import configure_api_pool  # noqa: E402
from tm_decision_trial import TRIAL_SCHEMA, load_trial_input  # noqa: E402
from tm_reusability_rubric import TM_REUSABILITY_SCORE_CRITERIA  # noqa: E402

_DECISION_KEY = "synthetic-windows-decision-key"
_DECISION_CONFIG = {
    "provider": "gemini-decision",
    "protocol": "google-decisions",
    "model": "gemini-decision-1",
    "google_data_tier": "paid",
    "model_origin_class": "overseas",
    "model_producer": "Synthetic Google",
    "model_origin_evidence": "local loopback fixture",
    "model_origin_verified_at": "2026-11-26",
    "grants": ["source_text", "translation_text"],
}

def _write_trial(path: Path) -> bytes:
    trial = {
        "schema": TRIAL_SCHEMA,
        "experiment": {
            "dataset_id": "synthetic-windows-trial-tui",
            "cosine_index_id": "synthetic-cosine",
        },
        "split": "development",
        "labels_reviewed": True,
        "labeling_protocol_id": "synthetic-label-protocol",
        "records": [
            {
                "query_id": "synthetic-query-001",
                "query": "Synthetic harbor query.",
                "candidate_ids": ["synthetic-a", "synthetic-b"],
                "cosine_order": ["synthetic-a", "synthetic-b"],
                "candidates": {
                    "synthetic-a": {
                        "raw": "Synthetic source about a harbor.",
                        "translated": "Synthetic translation about a harbor.",
                    },
                    "synthetic-b": {
                        "raw": "Synthetic source about a mountain.",
                        "translated": "Synthetic translation about a mountain.",
                    },
                },
                "judgments": {
                    "synthetic-a": {
                        "relevant": True,
                        "translation_faithful": True,
                    },
                    "synthetic-b": {
                        "relevant": False,
                        "translation_faithful": True,
                    },
                },
            }
        ],
    }
    path.write_text(
        json.dumps(trial, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return hashlib.sha256(path.read_bytes()).digest()


def _write_loopback_sitecustomize(directory: Path) -> None:
    (directory / "sitecustomize.py").write_text(
        """import ipaddress
import os
from urllib.parse import urlsplit

endpoint = os.environ["TRANSLATORAI_TEST_GEMINI_BASE_URL"]
parsed = urlsplit(endpoint)
if (
    parsed.scheme != "http"
    or parsed.hostname is None
    or not ipaddress.ip_address(parsed.hostname).is_loopback
):
    os._exit(79)

from google import genai
from google.genai import types
import gemini_decision

def create_loopback_client(api_key, timeout):
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            base_url=endpoint,
            api_version="v1beta",
            timeout=int(timeout * 1000),
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    if os.environ.get("TRANSLATORAI_TEST_GEMINI_CRASH_AFTER_RESPONSE") != "1":
        return client

    class Decisions:
        def create(self, *args, **kwargs):
            client.decisions.create(*args, **kwargs)
            os._exit(86)

    class ClientProxy:
        decisions = Decisions()

        def close(self):
            client.close()

    return ClientProxy()

create_loopback_client._translatorai_test_loopback = True
gemini_decision._create_client = create_loopback_client
os.environ["TRANSLATORAI_TEST_GEMINI_LOOPBACK_ACTIVE"] = "1"
""",
        encoding="utf-8",
    )


def _decision_response() -> bytes:
    answers = {
        "candidate_0_relevance": {
            "type": "noul",
            "noul": 0.95,
            "confidence": 0.95,
        },
        "candidate_0_fidelity": {
            "type": "noul",
            "noul": 0.06,
            "confidence": 0.94,
        },
        "candidate_1_relevance": {
            "type": "noul",
            "noul": 0.92,
            "confidence": 0.92,
        },
        "candidate_1_fidelity": {
            "type": "noul",
            "noul": 0.9,
            "confidence": 0.9,
        },
        "best_candidate": {
            "type": "choice",
            "choice": "candidate_1",
            "probabilities": {
                "candidate_0": 0.05,
                "candidate_1": 0.9,
                "none_usable": 0.05,
            },
            "confidence": 0.9,
        },
    }
    for candidate_id, score, probabilities, confidence in (
        (
            "candidate_0",
            1.2,
            {"0": 0.0, "1": 0.8, "2": 0.2, "3": 0.0, "4": 0.0},
            0.63,
        ),
        (
            "candidate_1",
            3.0,
            {"0": 0.0, "1": 0.0, "2": 0.1, "3": 0.8, "4": 0.1},
            0.57,
        ),
    ):
        answers[f"{candidate_id}_reusability_score"] = {
            "type": "score",
            "score": score,
            "probabilities": probabilities,
            "confidence": confidence,
            "legend": {
                str(index): description
                for index, description in enumerate(
                    TM_REUSABILITY_SCORE_CRITERIA
                )
            },
        }
    return json.dumps(
        {
            "answers": answers,
            "usage": {
                "total_input_tokens": 61,
                "total_cached_tokens": 17,
            },
        }
    ).encode("utf-8")


def _run_loopback_send(
    *,
    freeze_after_send=False,
    resolve_unknown=False,
    configure_decision=False,
) -> int:
    if os.name != "nt" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows keyboard TTY.")
        return 2

    requests = []
    response_body = _decision_response()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            requests.append(
                {
                    "path": self.path,
                    "key": self.headers.get("x-goog-api-key"),
                    "body": json.loads(body.decode("utf-8")),
                }
            )
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)

        def log_message(self, *_):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    endpoint = f"http://127.0.0.1:{server.server_port}"
    credential_refs = []

    try:
        with tempfile.TemporaryDirectory(
            prefix="translatorai-d1-loopback-tty-"
        ) as temp:
            root = Path(temp)
            trial_path = root / "trial.json"
            output_directory = root / "results"
            local_app_data = root / "local-app-data"
            startup_directory = root / "test-startup"
            output_directory.mkdir()
            local_app_data.mkdir()
            startup_directory.mkdir()
            trial_digest = _write_trial(trial_path)

            profile_path = local_app_data / "TranslatorAI" / "api-pool.json"
            roles = tuple(role for role, _, _ in configure_api_pool.ROLES)
            assignments = {role: "main" for role in roles}
            pool = {
                "main": {
                    "base_url": "https://synthetic-provider.test/v1",
                    "model": "synthetic-main-model",
                    "protocol": "openai-compatible-chat",
                    "model_origin_class": "unknown",
                    "model_producer": "",
                    "model_origin_evidence": "",
                    "model_origin_verified_at": "",
                }
            }
            grants = configure_api_pool._minimum_grants(
                assignments,
                "",
                version=6,
            )
            api_pool_store.save_profile(
                pool,
                assignments,
                "",
                grants,
                {"main": "synthetic-main-key"},
                validate_provider_base_url,
                decision=(
                    None
                    if configure_decision
                    else {
                        **_DECISION_CONFIG,
                        "api_key": _DECISION_KEY,
                    }
                ),
                path=profile_path,
                profile_version=6 if configure_decision else 8,
            )
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            credential_refs = [
                entry["credential_ref"]
                for entry in profile["pool"].values()
            ]
            if isinstance(profile.get("decision"), dict):
                credential_refs.append(
                    profile["decision"]["credential_ref"]
                )

            def capture_credential_refs():
                if not profile_path.is_file():
                    return
                saved_profile = json.loads(
                    profile_path.read_text(encoding="utf-8")
                )
                references = [
                    entry["credential_ref"]
                    for entry in saved_profile.get("pool", {}).values()
                ]
                for binding_name in ("embedding", "decision"):
                    binding = saved_profile.get(binding_name)
                    if isinstance(binding, dict):
                        references.append(binding["credential_ref"])
                for reference in references:
                    if reference not in credential_refs:
                        credential_refs.append(reference)

            profile_text = profile_path.read_text(encoding="utf-8")
            if any(
                secret in profile_text
                for secret in (_DECISION_KEY, "synthetic-main-key")
            ):
                raise AssertionError("Synthetic API Keys leaked into the profile.")

            _write_loopback_sitecustomize(startup_directory)
            child_environment = os.environ.copy()
            child_environment["LOCALAPPDATA"] = str(local_app_data)
            child_environment["TRANSLATORAI_TEST_GEMINI_BASE_URL"] = endpoint
            if resolve_unknown:
                child_environment[
                    "TRANSLATORAI_TEST_GEMINI_CRASH_AFTER_RESPONSE"
                ] = "1"
            child_environment["NO_PROXY"] = "127.0.0.1,localhost"
            child_environment["no_proxy"] = "127.0.0.1,localhost"
            child_environment["PYTHONPATH"] = os.pathsep.join(
                (str(startup_directory), str(ROOT))
            )
            for name in (
                "HTTP_PROXY",
                "HTTPS_PROXY",
                "ALL_PROXY",
                "http_proxy",
                "https_proxy",
                "all_proxy",
                "TRANSLATORAI_DECISION_CONFIG",
                "TRANSLATORAI_DECISION_KEY",
                "PROVIDER_DATA_POLICY",
                "GEMINI_API_KEY",
            ):
                child_environment.pop(name, None)

            probe = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import gemini_decision, os; "
                        "raise SystemExit(0 if "
                        "os.environ.get('TRANSLATORAI_TEST_GEMINI_LOOPBACK_ACTIVE') "
                        "== '1' and getattr(gemini_decision._create_client, "
                        "'_translatorai_test_loopback', False) else 79)"
                    ),
                ],
                cwd=ROOT,
                env=child_environment,
                check=False,
                shell=False,
            )
            if probe.returncode:
                raise AssertionError(
                    "The child-process SDK loopback guard did not activate."
                )

            if configure_decision:
                instructions = (
                    "Use the unified keyboard menu. Enter 'command' then "
                    "'/api'; accept and manage the saved pool; in API pool "
                    "management choose Gemini Decision 1 (seven Down keys), "
                    "configure it, confirm both grants, enter Google tier "
                    "'paid' and confirm, then enter origin 'overseas', "
                    "producer 'Synthetic Google', evidence 'local loopback "
                    "fixture', date '2026-11-26', and the hidden Decision "
                    "Key shown below. Use the current pool, decline opening "
                    "the nested workflow menu, then return to the outer "
                    "menu. Run '/tm-decision-trial' with the paths below, "
                    "keep Development, choose Send (one Down key), confirm "
                    "with yes and type SEND. Finally enter '/quit'."
                )
            elif resolve_unknown:
                instructions = (
                    "Use the unified keyboard menu to run "
                    "'/tm-decision-trial' with the paths shown below. Keep "
                    "Development selected; choose Send (one Down key), "
                    "confirm with yes, then type SEND. The child will exit "
                    "after the loopback server responds, leaving an unknown "
                    "intent. Run '/tm-decision-trial' again with the same "
                    "paths; choose Resolve unknown (three Down keys), enter "
                    "synthetic-query-001, choose Record as error (one Down "
                    "key), confirm with yes, and type RECORD ERROR. Then "
                    "return to the menu and enter '/quit'."
                )
            elif freeze_after_send:
                instructions = (
                    "Use the unified keyboard menu to run "
                    "'/tm-decision-trial' with the paths shown below. Keep "
                    "Development selected; choose Send (one Down key), "
                    "confirm with yes, then type SEND. After it returns, run "
                    "'/tm-decision-trial' again with the same paths; choose "
                    "Freeze development (two Down keys) and confirm with "
                    "yes. Then enter '/quit'."
                )
            else:
                instructions = (
                    "Use the unified keyboard menu to run "
                    "'/tm-decision-trial' with the paths shown below. Keep "
                    "Development selected; choose Send (one Down key), "
                    "confirm with yes, then type SEND. After returning to "
                    "the menu, enter '/quit'."
                )
            print(
                "\nSynthetic trial and isolated API profile are ready. Enter "
                "'command' before each slash command. " + instructions
            )
            print(f"Trial: {trial_path}")
            print(f"Existing results directory: {output_directory}")
            print("Provider endpoint: local 127.0.0.1 loopback only.")
            if configure_decision:
                print(f"Decision Key: {_DECISION_KEY}")

            try:
                result = subprocess.run(
                    [sys.executable, str(ROOT / "run_translator.py")],
                    cwd=ROOT,
                    env=child_environment,
                    check=False,
                    shell=False,
                )
            finally:
                capture_credential_refs()
            if result.returncode:
                print(f"Unified CLI exited with code {result.returncode}.")
                return 1
            if configure_decision:
                configured_profile = json.loads(
                    profile_path.read_text(encoding="utf-8")
                )
                configured_decision = configured_profile.get("decision")
                if (
                    configured_profile.get("version")
                    != api_pool_store.CURRENT_PROFILE_VERSION
                    or not isinstance(configured_decision, dict)
                    or configured_decision.get("provider")
                    != "gemini-decision"
                    or configured_decision.get("protocol")
                    != "google-decisions"
                    or configured_decision.get("model")
                    != "gemini-decision-1"
                    or configured_decision.get("google_data_tier") != "paid"
                    or configured_decision.get("grants")
                    != ["source_text", "translation_text"]
                    or configured_decision.get("model_origin_class")
                    != "overseas"
                    or configured_decision.get("model_producer")
                    != "Synthetic Google"
                    or configured_decision.get("model_origin_evidence")
                    != "local loopback fixture"
                    or configured_decision.get("model_origin_verified_at")
                    != "2026-11-26"
                ):
                    raise AssertionError(
                        "The unified API wizard did not save the expected "
                        "Gemini Decision binding."
                    )
            if hashlib.sha256(trial_path.read_bytes()).digest() != trial_digest:
                raise AssertionError("The unified TUI changed its trial input.")
            if len(requests) != 1:
                raise AssertionError(
                    f"Expected exactly one loopback request, got {len(requests)}."
                )
            request = requests[0]
            if (
                request["path"] != "/v1beta/decisions"
                or request["key"] != _DECISION_KEY
                or request["body"].get("model") != "gemini-decision-1"
            ):
                raise AssertionError(
                    "The SDK request did not match the synthetic Decision binding."
                )
            request_text = json.dumps(request["body"], ensure_ascii=True)
            if not all(
                value in request_text
                for value in (
                    "Synthetic harbor query.",
                    "Synthetic source about a harbor.",
                    "Synthetic translation about a harbor.",
                )
            ):
                raise AssertionError(
                    "The Decision request omitted the synthetic trial content."
                )
            if configure_decision and any(
                secret in profile_path.read_text(encoding="utf-8")
                for secret in ("synthetic-main-key", _DECISION_KEY)
            ):
                raise AssertionError(
                    "A synthetic API Key leaked into the configured profile."
                )

            result_path = output_directory / "tm-decision-gold-v6.json"
            result_bytes = result_path.read_bytes()
            captured = json.loads(result_bytes.decode("utf-8"))
            record = captured["records"][0]
            if captured.get("schema") != "translatorai.tm-decision-gold.v6":
                raise AssertionError(
                    "The TUI did not write the cached-usage v6 dataset."
                )
            expected_cached_tokens = None if resolve_unknown else 17
            if (
                record.get("provider_cached_input_tokens")
                != expected_cached_tokens
            ):
                raise AssertionError(
                    "The TUI did not preserve cached-token usage correctly."
                )
            if resolve_unknown:
                expected_result = (
                    record["decision_status"] == "request_error"
                    and record["decision_order"] is None
                    and record["choice_status"] == "request_error"
                    and record["score_status"] == "request_error"
                    and record["request_count"] == 1
                )
            else:
                expected_result = (
                    record["decision_status"] == "promoted"
                    and record["decision_order"]
                    == ["synthetic-b", "synthetic-a"]
                    and record["choice_status"] == "promoted"
                    and record["score_status"] == "valid"
                    and record["request_count"] == 1
                )
            if not expected_result:
                raise AssertionError(
                    "The loopback Decision output failed trial validation."
                )
            if any(
                text.encode("utf-8") in result_bytes
                for text in (
                    "Synthetic harbor query.",
                    "Synthetic source about a harbor.",
                    "Synthetic translation about a harbor.",
                    _DECISION_KEY,
                )
            ):
                raise AssertionError(
                    "Captured Decision artifacts contain text or credentials."
                )
            if list(output_directory.glob(".d1-trial-v5-*.intent.json")):
                raise AssertionError(
                    "A completed Decision request left a sent_unknown intent."
                )
            freeze_markers = list(
                output_directory.glob("*.development-freeze.json")
            )
            if freeze_after_send and len(freeze_markers) != 1:
                raise AssertionError(
                    "The TUI did not write exactly one development freeze marker."
                )
            if not freeze_after_send and freeze_markers:
                raise AssertionError(
                    "The TUI unexpectedly froze development results."
                )

            if resolve_unknown:
                outcome = (
                    "recovered a post-response interruption as request_error"
                )
            elif configure_decision:
                outcome = (
                    "configured Decision in the API wizard and captured a trial"
                )
            elif freeze_after_send:
                outcome = "captured and froze development results"
            else:
                outcome = "captured a Decision result"
            print(
                "PASS: Windows keyboard TTY " + outcome + " through the "
                "guarded local SDK endpoint; protocol, checkpoint, and "
                "content-free artifact checks passed."
            )
            print("External provider requests: 0.")
            return 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        cleanup_errors = []
        for reference in credential_refs:
            try:
                credential_store.delete_secret(reference)
            except credential_store.CredentialStoreError:
                cleanup_errors.append(reference)
        if cleanup_errors:
            raise RuntimeError(
                "Synthetic Credential Manager entries could not be removed."
            )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Run an isolated Gemini Decision Windows TTY smoke."
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--loopback-send",
        action="store_true",
        help="Exercise confirmed send through the SDK against local loopback.",
    )
    modes.add_argument(
        "--loopback-send-freeze",
        action="store_true",
        help="Exercise confirmed send and development freeze through the TUI.",
    )
    modes.add_argument(
        "--loopback-resolve-unknown",
        action="store_true",
        help="Exercise sent_unknown recovery after a synthetic process exit.",
    )
    modes.add_argument(
        "--loopback-configure-and-send",
        action="store_true",
        help=(
            "Configure Decision through the unified API TUI, then send a "
            "synthetic trial."
        ),
    )
    args = parser.parse_args(argv)
    if args.loopback_send:
        return _run_loopback_send()
    if args.loopback_send_freeze:
        return _run_loopback_send(freeze_after_send=True)
    if args.loopback_resolve_unknown:
        return _run_loopback_send(resolve_unknown=True)
    if args.loopback_configure_and_send:
        return _run_loopback_send(configure_decision=True)
    if os.name != "nt" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows keyboard TTY.")
        return 2

    with tempfile.TemporaryDirectory(prefix="translatorai-d1-trial-tty-") as temp:
        root = Path(temp)
        trial_path = root / "trial.json"
        output_directory = root / "results"
        local_app_data = root / "local-app-data"
        output_directory.mkdir()
        local_app_data.mkdir()
        trial_digest = _write_trial(trial_path)

        child_environment = os.environ.copy()
        child_environment["LOCALAPPDATA"] = str(local_app_data)
        for key in (
            "TRANSLATORAI_DECISION_CONFIG",
            "TRANSLATORAI_DECISION_KEY",
            "PROVIDER_DATA_POLICY",
            "GEMINI_API_KEY",
        ):
            child_environment.pop(key, None)

        print(
            "\nSynthetic trial is ready. In the unified keyboard menu, type "
            "'command' and press Enter, then enter '/tm-decision-trial'. "
            "Enter the trial and results paths shown below. Keep Development "
            "and the default local dry-run selected, then confirm with yes. "
            "After returning to the menu, enter 'command' and '/quit'."
        )
        print(f"Trial: {trial_path}")
        print(f"Existing results directory: {output_directory}")

        result = subprocess.run(
            [sys.executable, str(ROOT / "run_translator.py")],
            cwd=ROOT,
            env=child_environment,
            check=False,
            shell=False,
        )
        if result.returncode:
            print(f"Unified CLI exited with code {result.returncode}.")
            return 1
        if hashlib.sha256(trial_path.read_bytes()).digest() != trial_digest:
            print("The unified TUI changed its synthetic trial input.")
            return 1
        trial, _ = load_trial_input(trial_path)
        if trial["experiment"]["dataset_id"] != "synthetic-windows-trial-tui":
            print("The unified TUI trial identity changed.")
            return 1
        if any(output_directory.iterdir()):
            print("The local dry-run unexpectedly wrote trial state.")
            return 1
        profile_path = local_app_data / "TranslatorAI" / "api-pool.json"
        if profile_path.exists():
            print("The local dry-run unexpectedly created or loaded an API profile.")
            return 1

        print(
            "PASS: unified Windows keyboard TTY completed the local Decision "
            "trial path without changing the input, writing checkpoints, or "
            "creating an API profile."
        )
        print("Provider requests: 0.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
