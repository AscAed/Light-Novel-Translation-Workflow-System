"""Run one synthetic Gemini Decision translation-shadow send through Windows TTY."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import api_pool_store  # noqa: E402
from pipeline import validate_provider_base_url  # noqa: E402
from scripts import configure_api_pool  # noqa: E402
from source_editions import prepare_source_editions  # noqa: E402
from source_ingestion import (  # noqa: E402
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
)
from translation_review import build_translation_run_manifest  # noqa: E402

_EPISODE_ID = "67890"
_RUN_ID = "b" * 32
_DECISION_KEY = "synthetic-windows-shadow-key"
_MAIN_KEY = "synthetic-windows-main-key"
_DECISION_SECRET_PREFIX = "TranslatorAI/Decision/"


def _create_fixture(root: Path) -> dict[str, object]:
    input_root = root / "input"
    source_root = root / "archive"
    human_root = root / "human"
    ai_root = root / "ai"
    published_root = root / "published"
    run_root = root / "Workflow" / "Runs" / _RUN_ID
    for directory in (
        input_root,
        source_root,
        human_root,
        ai_root,
        published_root,
        run_root / "Drafts",
    ):
        directory.mkdir(parents=True)

    source_text = (
        "Synthetic source paragraph one.\n\n"
        "Synthetic source paragraph two.\n"
    )
    translation_text = (
        "Synthetic translation paragraph one.\n\n"
        "Synthetic translation paragraph two.\n"
    )
    (input_root / "episode.txt").write_text(source_text, encoding="utf-8")
    episode = LocalEpisodeFile(
        EpisodeMetadata(
            _EPISODE_ID,
            "Synthetic episode",
            1,
            "https://kakuyomu.jp/works/12345/episodes/67890",
        ),
        "episode.txt",
    )
    work_metadata = {
        "source_url": "https://kakuyomu.jp/works/12345",
        "title": "Synthetic work",
        "author_name": "Synthetic author",
        "author_screen_name": "synthetic",
        "catchphrase": "",
        "introduction": "",
        "genre": "fantasy",
        "tags": [],
        "serial_status": "ongoing",
        "published_at": None,
        "last_episode_published_at": None,
        "public_episode_count": 1,
    }
    collect_source(
        LocalFileAdapter(input_root, [episode]),
        root=source_root,
        work_id="12345",
        work_metadata=work_metadata,
    )
    catalog = {
        "schema_version": 3,
        "work_id": "12345",
        "work_metadata": work_metadata,
        "episodes": [
            {
                "episode_id": _EPISODE_ID,
                "title": "Synthetic episode",
                "position": 1,
                "page_url": episode.metadata.source_ref,
            }
        ],
        "chapters": [
            {
                "group_id": "chapter-1",
                "chapter_id": "chapter-1",
                "title": "Synthetic chapter",
                "level": 1,
                "position_start": 1,
                "position_end": 1,
                "episode_ids": [_EPISODE_ID],
            }
        ],
    }
    (source_root / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )
    materialize_episode_markdown(
        source_root,
        work_id="12345",
        episode_id=_EPISODE_ID,
    )
    prepare_source_editions(
        source_root=str(source_root),
        catalog_relative_path="catalog.json",
        manifest_relative_path="source_manifest.json",
        human_root=str(human_root),
        ai_root=str(ai_root),
    )

    ai_index = json.loads(
        (ai_root / "catalog.json").read_text(encoding="utf-8")
    )
    indexed = ai_index["episodes"][0]
    plan = {
        "work_id": "12345",
        "plan_sha256": "a" * 64,
        "episodes": [
            {
                "episode_id": _EPISODE_ID,
                "position": 1,
                "title": indexed["title"],
                "source_file": indexed["ai_archive_relative_path"],
                "source_version_id": indexed["ai_edition_version_id"],
                "source_input_version_id": indexed["raw_source_version_id"],
                "source_input_file": indexed["ai_relative_path"],
                "source_sha256": indexed["output_sha256"],
                "translation_file": "episode-0001.md",
                "tm_key": f"source-edition:12345:{_EPISODE_ID}",
            }
        ],
    }
    translation_path = run_root / "Drafts" / "episode-0001.md"
    translation_path.write_text(translation_text, encoding="utf-8")
    run_manifest = build_translation_run_manifest(
        run_id=_RUN_ID,
        plan=plan,
        source_root=str(source_root),
        source_manifest="source_manifest.json",
        edition_manifest="source_editions_manifest.json",
        catalog="catalog.json",
        ai_root=str(ai_root),
        draft_root=str(run_root / "Drafts"),
        translation_root=str(published_root),
    )
    run_path = run_root / "run.json"
    run_path.write_text(
        json.dumps(run_manifest, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )
    run_state_path = run_root / "run_state.json"
    run_state_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "status": "running",
                "run_id": _RUN_ID,
                "work_id": "12345",
                "plan_sha256": plan["plan_sha256"],
            },
            ensure_ascii=True,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    policy_path = root / "review-policy.json"
    policy_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "policy_id": "synthetic-shadow-policy",
                "revision": 1,
                "issue_codes": [
                    {
                        "code": "omission",
                        "stages": ["fidelity"],
                        "definition": "Synthetic fidelity issue.",
                    }
                ],
            },
            ensure_ascii=True,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return {
        "ai_root": ai_root,
        "draft_path": translation_path,
        "policy_path": policy_path,
        "published_root": published_root,
        "run_path": run_path,
        "run_state_path": run_state_path,
        "run_root": run_root,
        "source_text": (
            ai_root / indexed["ai_relative_path"]
        ).read_bytes(),
        "translation_text": translation_path.read_bytes(),
        "policy_bytes": policy_path.read_bytes(),
        "run_bytes": run_path.read_bytes(),
        "run_state_bytes": run_state_path.read_bytes(),
        "source_manifest_bytes": (
            source_root / "source_manifest.json"
        ).read_bytes(),
        "edition_manifest_bytes": (
            source_root / "source_editions_manifest.json"
        ).read_bytes(),
    }


def _create_profile(local_app_data: Path) -> tuple[Path, str, str]:
    profile_path = (
        local_app_data / "TranslatorAI" / "api-pool.json"
    )
    roles = tuple(role for role, _, _ in configure_api_pool.ROLES)
    assignments = {role: "main" for role in roles}
    pool = {
        "main": {
            "base_url": "https://synthetic-provider.invalid/v1",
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
        version=12,
    )
    decision = {
        "provider": "gemini-decision",
        "protocol": "google-decisions",
        "model": "gemini-decision-1",
        "google_data_tier": "paid",
        "model_origin_class": "overseas",
        "model_producer": "Synthetic Google",
        "model_origin_evidence": "local loopback fixture",
        "model_origin_verified_at": "2026-11-27",
        "grants": ["source_text", "translation_text"],
        "api_key": _DECISION_KEY,
    }
    vault = {}
    with patch.object(
        api_pool_store,
        "write_secret",
        side_effect=lambda reference, secret: vault.__setitem__(
            reference,
            secret,
        ),
    ):
        api_pool_store.save_profile(
            pool,
            assignments,
            "",
            grants,
            {"main": _MAIN_KEY},
            validate_provider_base_url,
            decision=decision,
            path=profile_path,
            profile_version=api_pool_store.CURRENT_PROFILE_VERSION,
        )

    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    decision_ref = profile["decision"]["credential_ref"]
    decision_secret = vault[decision_ref]
    profile_text = profile_path.read_text(encoding="utf-8")
    if any(key in profile_text for key in (_DECISION_KEY, _MAIN_KEY)):
        raise AssertionError("A synthetic API Key leaked into the profile.")
    if not decision_ref.startswith(_DECISION_SECRET_PREFIX):
        raise AssertionError("The profile has an unexpected Decision reference.")
    return profile_path, decision_ref, decision_secret


def _write_sitecustomize(
    directory: Path,
    *,
    endpoint: str,
    decision_ref: str,
    decision_secret: str,
    credential_guard: Path,
) -> None:
    code = f"""import ipaddress
import os
from pathlib import Path
from urllib.parse import urlsplit

endpoint = os.environ["TRANSLATORAI_TEST_GEMINI_BASE_URL"]
parsed = urlsplit(endpoint)
if parsed.scheme != "http" or not ipaddress.ip_address(parsed.hostname).is_loopback:
    os._exit(79)

def deny_credential_access(*_args, **_kwargs):
    Path(os.environ["TRANSLATORAI_TEST_CREDENTIAL_GUARD"]).write_text(
        "unexpected credential-store access", encoding="ascii"
    )
    raise RuntimeError("OS credential store access is disabled in this smoke")

import credential_store
credential_store.read_secret = deny_credential_access
credential_store.write_secret = deny_credential_access
credential_store.delete_secret = deny_credential_access

import api_pool_store
expected_ref = {decision_ref!r}
expected_secret = {decision_secret!r}
def read_synthetic_decision(reference):
    if reference != expected_ref:
        deny_credential_access(reference)
    return expected_secret
api_pool_store.read_secret = read_synthetic_decision
api_pool_store.write_secret = deny_credential_access
api_pool_store.delete_secret = deny_credential_access

from google import genai
from google.genai import types
import gemini_decision

expected_key = {_DECISION_KEY!r}
def create_loopback_client(api_key, timeout):
    if api_key != expected_key:
        os._exit(79)
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            base_url=endpoint,
            api_version="v1beta",
            timeout=int(timeout * 1000),
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    return client
create_loopback_client._translatorai_test_loopback = True
gemini_decision._create_client = create_loopback_client
os.environ["TRANSLATORAI_TEST_GEMINI_LOOPBACK_ACTIVE"] = "1"
"""
    (directory / "sitecustomize.py").write_text(code, encoding="utf-8")


def _decision_response() -> bytes:
    answers = {
        "semantic_distortion": {
            "type": "noul",
            "noul": 0.05,
            "confidence": 0.95,
        },
        "material_omission": {
            "type": "noul",
            "noul": 0.08,
            "confidence": 0.92,
        },
        "unsupported_addition": {
            "type": "noul",
            "noul": 0.04,
            "confidence": 0.96,
        },
    }
    return json.dumps(
        {"answers": answers, "usage": {"total_input_tokens": 61}}
    ).encode("utf-8")


def _verify_shadow_result(fixture, requests, credential_guard):
    run_root = fixture["run_root"]
    shadow_root = (
        run_root / "AIReviews" / _EPISODE_ID / "DecisionShadow"
    )
    records = list(shadow_root.glob("risk-*-attempt-*.json"))
    if len(records) != 1:
        raise AssertionError(
            f"Expected one create-only shadow attempt, found {len(records)}."
        )
    record_bytes = records[0].read_bytes()
    record = json.loads(record_bytes.decode("utf-8"))
    if (
        record["status"] != "completed"
        or record["advisory_only"] is not True
        or record["publication_effect"] != "none"
        or record["result"]["request_count"] != 1
        or set(record["result"]["risk_checks"])
        != {
            "semantic_distortion",
            "material_omission",
            "unsupported_addition",
        }
    ):
        raise AssertionError("The shadow record has an unexpected result.")
    if any(
        value in record_bytes
        for value in (
            fixture["source_text"],
            fixture["translation_text"],
            _DECISION_KEY.encode("utf-8"),
            _MAIN_KEY.encode("utf-8"),
        )
    ):
        raise AssertionError(
            "The shadow ledger contains source, translation, or a credential."
        )
    if fixture["run_path"].read_bytes() != fixture["run_bytes"]:
        raise AssertionError("The smoke changed run.json.")
    if fixture["run_state_path"].read_bytes() != fixture["run_state_bytes"]:
        raise AssertionError("The smoke changed run_state.json.")
    if fixture["draft_path"].read_bytes() != fixture["translation_text"]:
        raise AssertionError("The smoke changed the translation candidate.")
    if fixture["policy_path"].read_bytes() != fixture["policy_bytes"]:
        raise AssertionError("The smoke changed the review policy.")
    if (
        (fixture["ai_root"].parent / "archive" / "source_manifest.json").read_bytes()
        != fixture["source_manifest_bytes"]
        or (
            fixture["ai_root"].parent
            / "archive"
            / "source_editions_manifest.json"
        ).read_bytes()
        != fixture["edition_manifest_bytes"]
    ):
        raise AssertionError("The smoke changed a source manifest.")
    if fixture["published_root"].exists() and any(
        fixture["published_root"].iterdir()
    ):
        raise AssertionError("The shadow action unexpectedly published output.")
    if credential_guard.exists():
        raise AssertionError(
            "The child process attempted OS credential-store access."
        )
    if len(requests) != 1:
        raise AssertionError(
            f"Expected one loopback request, received {len(requests)}."
        )
    request = requests[0]
    if (
        request["path"] != "/v1beta/decisions"
        or request["key"] != _DECISION_KEY
        or request["payload"].get("model") != "gemini-decision-1"
        or set(request["payload"].get("questions", {}))
        != {
            "semantic_distortion",
            "material_omission",
            "unsupported_addition",
        }
    ):
        raise AssertionError(
            "The local SDK request did not match the Decision shadow contract."
        )
    shared_input = request["payload"].get("input")
    if not isinstance(shared_input, str):
        raise AssertionError("The Decision request input is not serialized JSON.")
    try:
        decoded_input = json.loads(shared_input)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            "The Decision request input is not valid serialized JSON."
        ) from exc
    if decoded_input != {
        "source_text": fixture["source_text"].decode("utf-8"),
        "translation": fixture["translation_text"].decode("utf-8"),
    }:
        raise AssertionError(
            "The Decision request did not contain the exact synthetic "
            "source and translation."
        )


def main() -> int:
    if os.name != "nt" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows keyboard TTY.")
        return 2

    requests = []
    response_body = _decision_response()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            payload = json.loads(body.decode("utf-8"))
            requests.append(
                {
                    "path": self.path,
                    "key": self.headers.get("x-goog-api-key"),
                    "payload": payload,
                }
            )
            status = (
                200
                if self.path == "/v1beta/decisions"
                and self.headers.get("x-goog-api-key") == _DECISION_KEY
                else 404
            )
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory(
            prefix="translatorai-d1-shadow-tty-"
        ) as temp:
            root = Path(temp)
            fixture = _create_fixture(root)
            local_app_data = root / "local-app-data"
            startup = root / "test-startup"
            credential_guard = root / "credential-access-guard.txt"
            local_app_data.mkdir()
            startup.mkdir()
            endpoint = f"http://127.0.0.1:{server.server_port}"
            _profile_path, decision_ref, decision_secret = _create_profile(
                local_app_data
            )
            _write_sitecustomize(
                startup,
                endpoint=endpoint,
                decision_ref=decision_ref,
                decision_secret=decision_secret,
                credential_guard=credential_guard,
            )

            child_environment = os.environ.copy()
            child_environment["LOCALAPPDATA"] = str(local_app_data)
            child_environment["TRANSLATORAI_TEST_GEMINI_BASE_URL"] = endpoint
            child_environment["TRANSLATORAI_TEST_CREDENTIAL_GUARD"] = str(
                credential_guard
            )
            child_environment["TRANSLATORAI_TEST_DECISION_REF"] = decision_ref
            child_environment["NO_PROXY"] = "127.0.0.1,localhost"
            child_environment["no_proxy"] = "127.0.0.1,localhost"
            child_environment["PYTHONPATH"] = os.pathsep.join(
                (str(startup), str(ROOT))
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
                "TRANSLATORAI_EMBEDDING_CONFIG",
                "TRANSLATORAI_EMBEDDING_KEY",
                "GEMINI_API_KEY",
                "GOOGLE_API_KEY",
                "PROVIDER_DATA_POLICY",
            ):
                child_environment.pop(name, None)

            print(
                "\nSynthetic source, translation, review policy, and API "
                "profile are isolated in a temporary directory."
            )
            print(
                "In the unified keyboard menu, select '输入 / 命令', enter "
                "'/translation-decision-shadow', then enter the paths below."
            )
            print(f"Run directory: {fixture['run_root']}")
            print(f"Episode ID: {_EPISODE_ID}")
            print(f"Review policy: {fixture['policy_path']}")
            print("Candidate: press Enter to use the initial draft.")
            print(
                "Confirm the outer local action with yes, then confirm the "
                "Google send with exact SEND; finally enter /quit."
            )
            print("D1 SDK base URL: local 127.0.0.1 loopback only.")

            result = subprocess.run(
                [sys.executable, str(ROOT / "run_translator.py")],
                cwd=ROOT,
                env=child_environment,
                check=False,
                shell=False,
            )
            if result.returncode:
                print(
                    "Unified CLI exited before completing the shadow smoke "
                    f"(code {result.returncode})."
                )
                return 1

            if child_environment.get(
                "TRANSLATORAI_TEST_GEMINI_LOOPBACK_ACTIVE"
            ):
                raise AssertionError(
                    "Loopback activation marker unexpectedly changed in parent."
                )
            _verify_shadow_result(fixture, requests, credential_guard)
            print(
                "PASS: Windows keyboard TTY completed one confirmed "
                "Gemini Decision translation-risk shadow request."
            )
            print(
                "The ledger is hash-bound and content-free; review/publish "
                "state stayed unchanged."
            )
            print("External Provider requests: 0.")
            return 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


if __name__ == "__main__":
    raise SystemExit(main())
