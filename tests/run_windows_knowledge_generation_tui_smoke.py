"""Run synthetic knowledge candidate generation through a Windows TTY."""

import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api_pool_runtime import build_provider_environment  # noqa: E402
from api_pool_store import save_profile  # noqa: E402
from book_bundles import (  # noqa: E402
    export_book_bundles,
    load_verified_ai_book_bundle,
)
from model_capability_store import (  # noqa: E402
    capability_registry_path,
    endpoint_fingerprint,
    save_registry,
    tokenizer_metadata,
    unknown_reasoning_capability,
)
from pipeline import validate_provider_base_url  # noqa: E402
from scripts.configure_api_pool import ROLES, _minimum_grants  # noqa: E402
from source_editions import prepare_source_editions  # noqa: E402
from source_ingestion import (  # noqa: E402
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
)

MODEL_ID = "gemini-3.6-flash"
TOKENIZER_SOURCE_MODEL_ID = "gemini-3.5-flash"
TOKENIZER_ARTIFACT_ID = "synthetic-test/gemma-4-tokenizer.json"
API_KEY = "synthetic-knowledge-key"
RUN_ID = f"windows-knowledge-generation-{uuid.uuid4().hex}"
SOURCE_TEXT = (
    "Synthetic chapter opens in Star Harbor. Aoi records the map.\n"
)
EXTRACTION_RESPONSE = {
    "glossary": [
        {
            "src": "Aoi",
            "dst": "Synthetic Aoi",
            "info": "Synthetic character",
            "evidence_ids": ["C0001P00001"],
        }
    ],
    "summary_claims": [
        {
            "text": "A synthetic chapter introduces Aoi in Star Harbor.",
            "evidence_ids": ["C0001P00001"],
        }
    ],
    "worldbuilding_claims": [],
    "narrative_voice_claims": [],
}


class _KnowledgeHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self._record_and_reject()

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.requests.append(
            (
                self.command,
                self.path,
                self.headers.get("Authorization"),
                body,
            )
        )
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        content = json.dumps(
            {
                "id": "synthetic-knowledge-response",
                "object": "chat.completion",
                "created": 1,
                "model": MODEL_ID,
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(
                                EXTRACTION_RESPONSE,
                                ensure_ascii=True,
                            ),
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 8,
                    "completion_tokens": 32,
                    "total_tokens": 40,
                },
            },
            ensure_ascii=True,
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _record_and_reject(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.server.requests.append(
            (
                self.command,
                self.path,
                self.headers.get("Authorization"),
                body,
            )
        )
        self.send_error(404)

    def log_message(self, _format, *_args):
        return


def _loopback_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _KnowledgeHandler)
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def _tree_hashes(*roots: Path) -> dict[str, str]:
    result = {}
    for root in roots:
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.is_symlink():
                relative = path.relative_to(root).as_posix()
                result[f"{root.name}/{relative}"] = hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
    return result


def _create_bundle(root: Path) -> dict[str, object]:
    input_root = root / "source-input"
    source_root = root / "SourceArchive"
    human_root = root / "SourceHuman"
    ai_root = root / "RAWs_AI"
    workspace = root / "workspace"
    translation_root = workspace / "translations"
    knowledge_root = workspace / "Knowledge"
    for directory in (
        input_root,
        source_root,
        human_root,
        ai_root,
        workspace,
        translation_root,
        knowledge_root,
    ):
        directory.mkdir(parents=True)

    (input_root / "episode-101.txt").write_text(
        SOURCE_TEXT,
        encoding="utf-8",
    )
    episode = LocalEpisodeFile(
        EpisodeMetadata(
            "101",
            "Synthetic chapter",
            1,
            "https://kakuyomu.jp/works/12345/episodes/101",
        ),
        "episode-101.txt",
    )
    work_metadata = {
        "source_url": "https://kakuyomu.jp/works/12345",
        "title": "Synthetic work",
        "author_name": "Synthetic author",
        "author_screen_name": "synthetic",
        "catchphrase": "A synthetic fixture",
        "introduction": "A synthetic introduction",
        "genre": "fantasy",
        "tags": ["synthetic"],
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
        checkpoint_relative_path="source_checkpoint.json",
    )
    catalog = {
        "schema_version": 3,
        "work_id": "12345",
        "work_metadata": work_metadata,
        "episodes": [
            {
                "episode_id": "101",
                "title": "Synthetic chapter",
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
                "episode_ids": ["101"],
            }
        ],
    }
    (source_root / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=True, indent=2),
        encoding="utf-8",
    )
    materialize_episode_markdown(
        source_root,
        work_id="12345",
        episode_id="101",
    )
    prepare_source_editions(
        source_root=str(source_root),
        catalog_relative_path="catalog.json",
        manifest_relative_path="source_manifest.json",
        human_root=str(human_root),
        ai_root=str(ai_root),
    )
    bundle_report = export_book_bundles(
        source_root=str(source_root),
        catalog_relative_path="catalog.json",
        human_root=str(human_root),
        ai_root=str(ai_root),
        checkpoint_relative_path="source_checkpoint.json",
    )
    verified = load_verified_ai_book_bundle(
        source_root=str(source_root),
        catalog_relative_path="catalog.json",
        checkpoint_relative_path="source_checkpoint.json",
        bundle_set_relative_path=bundle_report["bundle_set_relative_path"],
        human_root=str(human_root),
        ai_root=str(ai_root),
    )
    edition_manifest = json.loads(
        (source_root / "source_editions_manifest.json").read_text(
            encoding="utf-8"
        )
    )
    edition_artifacts = {
        artifact["version_id"]: artifact
        for artifact in edition_manifest["artifacts"]
    }
    chapter_map = [
        {
            "raw_file": edition_artifacts[
                item["source_edition_version_id"]
            ]["relative_path"],
            "translation_file": f"episode-{item['episode_id']}.md",
            "tm_key": item["episode_id"],
            "source_version_id": item["source_edition_version_id"],
            "chapter_position": item["position"],
            "source_input_file": source_input_file,
            "raw_source_sha256": item["raw_source_sha256"],
            "source_edition_sha256": item["source_edition_sha256"],
            "normalized_source_version_id": item["source_version_id"],
            "raw_source_version_id": item["raw_source_version_id"],
        }
        for source_input_file, item in verified[
            "episodes_by_source_input_file"
        ].items()
    ]
    config_path = root / "synthetic-project.json"
    config_path.write_text(
        json.dumps(
            {
                "WORKSPACE_DIR": str(workspace),
                "RAW_DIR": str(source_root),
                "OUTPUT_DIR": str(translation_root),
                "AI_EDITION_ROOT": str(ai_root),
                "SOURCE_MANIFEST_PATH": "source_editions_manifest.json",
                "CHAPTER_MAP": chapter_map,
            },
            ensure_ascii=True,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "root": root,
        "source_root": source_root,
        "human_root": human_root,
        "ai_root": ai_root,
        "workspace": workspace,
        "knowledge_root": knowledge_root,
        "config_path": config_path,
        "bundle_report": bundle_report,
        "verified_bundle": verified,
        "hashes_before": _tree_hashes(source_root, human_root, ai_root),
    }


def _create_tokenizer(root: Path) -> tuple[Path, str]:
    from tokenizers import Tokenizer, models, pre_tokenizers

    tokenizer_path = root / "synthetic-tokenizer.json"
    tokenizer = Tokenizer(
        models.WordLevel(
            {
                "[UNK]": 0,
                "Synthetic": 1,
                "chapter": 2,
                "opens": 3,
                "in": 4,
                "Star": 5,
                "Harbor": 6,
                "Aoi": 7,
                "records": 8,
                "the": 9,
                "map": 10,
            },
            unk_token="[UNK]",
        )
    )
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tokenizer.save(str(tokenizer_path))
    resolved_path, tokenizer_sha256 = tokenizer_metadata(tokenizer_path)
    return Path(resolved_path), tokenizer_sha256


def _create_temporary_api(
    root: Path,
    local_app_data: Path,
    endpoint: str,
    tokenizer_path: Path,
    tokenizer_sha256: str,
) -> tuple[Path, dict[str, str]]:
    secret_sink = {}
    pool = {
        "main": {
            "base_url": endpoint,
            "model": MODEL_ID,
            "protocol": "openai-compatible-chat",
            "model_origin_class": "overseas",
            "model_producer": "Synthetic loopback fixture",
            "model_origin_evidence": (
                "Test-only declaration; not evidence about a real model."
            ),
            "model_origin_verified_at": "2026-11-24",
        },
        "secondary": {
            "base_url": "https://secondary.invalid/v1",
            "model": "synthetic-unused-model",
            "protocol": "openai-compatible-chat",
            "model_origin_class": "unknown",
            "model_producer": "",
            "model_origin_evidence": "",
            "model_origin_verified_at": "",
        },
    }
    assignments = {
        role: "main" if role == "KNOWLEDGE_MODEL" else "secondary"
        for role, _, _ in ROLES
    }
    grants = _minimum_grants(assignments, "", version=6)
    keys = {
        "main": API_KEY,
        "secondary": "synthetic-unused-key",
    }
    local_app_data.mkdir()
    with patch.dict(os.environ, {"LOCALAPPDATA": str(local_app_data)}):
        from api_pool_store import default_profile_path

        profile_path = default_profile_path()
        with patch(
            "api_pool_store.write_secret",
            side_effect=lambda ref, value: secret_sink.update(
                {ref: value}
            ),
        ):
            save_profile(
                pool,
                assignments,
                "",
                grants,
                keys,
                validate_provider_base_url,
                path=profile_path,
                profile_version=6,
            )
        capability_source = {
            "kind": "user_supplied",
            "reference": "Synthetic TTY fixture; not model evidence.",
            "checked_at": "2026-11-30",
        }
        save_registry(
            [
                {
                    "provider_id": "pool-main",
                    "request_model_id": MODEL_ID,
                    "endpoint_sha256": endpoint_fingerprint(endpoint),
                    "protocol": "openai-compatible-chat",
                    "tokenizer_path": str(tokenizer_path),
                    "tokenizer_sha256": tokenizer_sha256,
                    "tokenizer_source_model_id": TOKENIZER_SOURCE_MODEL_ID,
                    "tokenizer_compatibility": "approximate",
                    "tokenizer_artifact_id": TOKENIZER_ARTIFACT_ID,
                    "context_window_tokens": 32768,
                    "max_input_tokens": 32768,
                    "max_output_tokens": 512,
                    "source_kind": "user_supplied",
                    "source_reference": (
                        "Synthetic Windows TTY loopback fixture."
                    ),
                    "source_checked_at": "2026-11-30",
                    "reasoning": unknown_reasoning_capability(),
                    "official_model_id": MODEL_ID,
                    "field_sources": {
                        "tokenizer": capability_source,
                        "context_window_tokens": capability_source,
                        "max_output_tokens": capability_source,
                        "max_input_tokens": capability_source,
                    },
                }
            ],
            capability_registry_path(profile_path),
        )

    profile_bytes = profile_path.read_bytes()
    registry_bytes = capability_registry_path(profile_path).read_bytes()
    if API_KEY.encode("ascii") in profile_bytes + registry_bytes:
        raise ValueError("A synthetic Key leaked into local API metadata.")
    if not secret_sink:
        raise ValueError("The synthetic API profile did not use the secret sink.")

    environment = os.environ.copy()
    for name in tuple(environment):
        upper_name = name.upper()
        if (
            upper_name.startswith(("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"))
            or upper_name in {
                "CODING_PLAN_API_KEY",
                "GEMINI_API_KEY",
                "JOJO_API_KEY",
                "JYQF_API_KEY",
                "OPENAI_API_KEY",
                "PROVIDER_DATA_POLICY",
                "TEST_WORKSPACE_DIR",
                "TRANSLATOR_PROJECT",
                "TRANSLATORAI_API_POOL",
                "TRANSLATORAI_MODEL_ORIGINS",
            }
            or upper_name.endswith(("_API_KEY", "_ACCESS_TOKEN", "_CLIENT_SECRET"))
        ):
            environment.pop(name, None)
    environment.update(
        build_provider_environment(
            pool,
            assignments,
            "",
            grants,
            keys,
            base_environment=environment,
        )
    )
    environment["LOCALAPPDATA"] = str(local_app_data)
    environment["TRANSLATORAI_TEMP_API_SESSION"] = "1"
    environment["TRANSLATORAI_DISABLE_REPOSITORY_DOTENV"] = "1"
    environment["NO_PROXY"] = "127.0.0.1,localhost"
    environment["no_proxy"] = environment["NO_PROXY"]
    return profile_path, environment


def _run_cli(
    environment: dict[str, str],
    fixture: dict[str, object],
    *,
    keyboard_tui: bool,
) -> int:
    bundle_report = fixture["bundle_report"]
    assert isinstance(bundle_report, dict)
    if keyboard_tui:
        print(
            "\nTTY steps: at the main menu, first type `knowledge-generate`. "
            "When prompted, enter `yes` to accept the synthetic "
            "gemini-3.5-flash tokenizer as approximate for the "
            "gemini-3.6-flash route. Use the synthetic paths and values "
            "below, press Enter for the two default manifest paths and "
            "default call limit, leave the project name empty, and enter "
            "`yes` at the two remaining confirmations. Finally type `quit` "
            "in the keyboard menu filter and press Enter to exit."
        )
    else:
        print(
            "\nTTY steps: at the main menu, first enter /knowledge-generate. "
            "When prompted, enter `yes` to accept the synthetic "
            "gemini-3.5-flash tokenizer as approximate for the "
            "gemini-3.6-flash route. Use the synthetic paths and values "
            "below, press Enter for the two default manifest paths and "
            "default call limit, leave the project name empty, and enter "
            "`yes` at the two remaining confirmations. Enter /quit after "
            "the action returns to the menu."
        )
    print(f"Source root: {fixture['source_root']}")
    print("Catalog: catalog.json")
    print("Checkpoint: source_checkpoint.json")
    print(f"Bundle set: {bundle_report['bundle_set_relative_path']}")
    print(f"Human root: {fixture['human_root']}")
    print(f"AI root: {fixture['ai_root']}")
    print(f"Knowledge root: {fixture['knowledge_root']}")
    print(f"JSON config: {fixture['config_path']}")
    print("Max input characters: 10000")
    print("Safety margin tokens: 256")
    print("Message overhead tokens: 64")
    print("Max Provider calls: press Enter for the default")
    print("Synthetic input price per million tokens: 1")
    print("Synthetic output price per million tokens: 1")
    print("Synthetic cost unit: TEST")
    print("Synthetic local estimated-cost cap: 1000 TEST")
    print(f"Candidate run ID: {RUN_ID}")
    command = [sys.executable, str(ROOT / "run_translator.py")]
    if not keyboard_tui:
        command.append("--line-mode")
    return subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        check=False,
        shell=False,
    ).returncode


def _verify_run(
    fixture: dict[str, object],
    profile_path: Path,
    server: ThreadingHTTPServer,
) -> None:
    requests = server.requests
    if len(requests) != 1:
        raise ValueError("Expected exactly one synthetic Provider request.")
    method, path, authorization, request_bytes = requests[0]
    if (
        method != "POST"
        or path != "/v1/chat/completions"
        or authorization != f"Bearer {API_KEY}"
    ):
        raise ValueError("The loopback request did not match the API contract.")
    request = json.loads(request_bytes.decode("utf-8"))
    request_text = json.dumps(request, ensure_ascii=True)
    if (
        request.get("model") != MODEL_ID
        or SOURCE_TEXT.strip() not in request_text
        or "response_format" not in request
    ):
        raise ValueError("The loopback request omitted its synthetic input contract.")

    knowledge_root = fixture["knowledge_root"]
    candidate_dir = knowledge_root / "Candidates" / RUN_ID
    glossary_path = candidate_dir / "Glossary_draft.json"
    summary_path = candidate_dir / "STORY_SUMMARY_draft.md"
    provenance_path = candidate_dir / "KNOWLEDGE_PROVENANCE_draft.json"
    run_path = candidate_dir / "run.json"
    complete_path = candidate_dir / "complete.json"
    if not all(
        path.is_file()
        for path in (
            glossary_path,
            summary_path,
            provenance_path,
            run_path,
            complete_path,
        )
    ):
        raise ValueError("The candidate run is missing required artifacts.")

    glossary = json.loads(glossary_path.read_text(encoding="utf-8"))
    summary = summary_path.read_text(encoding="utf-8")
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    token_budget = provenance.get("token_budget", {})
    run_record = json.loads(run_path.read_text(encoding="utf-8"))
    complete = json.loads(complete_path.read_text(encoding="utf-8"))
    verified_bundle = fixture["verified_bundle"]
    assert isinstance(verified_bundle, dict)
    verified_episode = verified_bundle["episodes_by_source_input_file"][
        provenance["source_files"][0]["source_input_file"]
    ]
    if (
        glossary != {"Aoi": "Synthetic Aoi （Synthetic character）"}
        or "A synthetic chapter introduces Aoi in Star Harbor." not in summary
        or provenance.get("artifact_status") != "complete"
        or provenance.get("input_coverage", {}).get("scope")
        != "all_configured_chapters"
        or provenance.get("book_bundle", {}).get("ai_bundle_sha256")
        != verified_bundle.get("ai_bundle_sha256")
        or provenance.get("producer", {}).get("provider_id") != "pool-main"
        or provenance.get("producer", {}).get("model") != MODEL_ID
        or token_budget.get("tokenizer_compatibility") != "approximate"
        or token_budget.get("tokenizer_source_model_id")
        != TOKENIZER_SOURCE_MODEL_ID
        or token_budget.get("tokenizer_artifact_id") != TOKENIZER_ARTIFACT_ID
        or token_budget.get("tokenizer_approximation_opt_in") is not True
        or token_budget.get("tokenizer_sha256")
        != fixture.get("tokenizer_sha256")
        or provenance["source_files"][0].get("raw_source_sha256")
        != verified_episode.get("raw_source_sha256")
        or provenance["source_files"][0].get("source_edition_sha256")
        != verified_episode.get("source_edition_sha256")
        or run_record.get("identity", {}).get("scope") != "full_book"
        or run_record.get("identity", {}).get("data_categories")
        != ["book_knowledge", "source_text"]
        or complete.get("status") != "completed"
    ):
        raise ValueError("Candidate provenance or completion state is invalid.")
    for name, digest in complete.get("artifacts", {}).items():
        artifact_path = candidate_dir / name
        if (
            not artifact_path.is_file()
            or hashlib.sha256(artifact_path.read_bytes()).hexdigest() != digest
        ):
            raise ValueError("The completed-run artifact digest is invalid.")
    if (knowledge_root / "Glossary_reviewed.json").exists() or (
        knowledge_root / "STORY_SUMMARY_reviewed.json"
    ).exists():
        raise ValueError("Candidate generation unexpectedly published knowledge.")
    if API_KEY.encode("ascii") in (
        profile_path.read_bytes()
        + glossary_path.read_bytes()
        + summary_path.read_bytes()
        + provenance_path.read_bytes()
    ):
        raise ValueError("The synthetic Key leaked into a saved artifact.")

    hashes_after = _tree_hashes(
        fixture["source_root"],
        fixture["human_root"],
        fixture["ai_root"],
    )
    if hashes_after != fixture["hashes_before"]:
        raise ValueError("Source or edition inputs changed during generation.")


def main() -> int:
    if os.name != "nt" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows TTY.")
        return 2

    root = Path(
        tempfile.mkdtemp(prefix="translatorai-knowledge-generation-tty-")
    )
    server = None
    try:
        fixture = _create_bundle(root)
        tokenizer_path, tokenizer_sha256 = _create_tokenizer(root)
        fixture["tokenizer_sha256"] = tokenizer_sha256
        local_app_data = root / "local-app-data"
        server, thread = _loopback_server()
        endpoint = f"http://127.0.0.1:{server.server_port}/v1"
        profile_path, environment = _create_temporary_api(
            root,
            local_app_data,
            endpoint,
            tokenizer_path,
            tokenizer_sha256,
        )
        print("Synthetic verified bundle and temporary API capability are ready.")
        if _run_cli(
            environment,
            fixture,
            keyboard_tui="--keyboard-tui" in sys.argv[1:],
        ):
            raise RuntimeError("Unified CLI exited before completing the flow.")
        _verify_run(fixture, profile_path, server)
    except BaseException as exc:
        request_count = len(server.requests) if server is not None else 0
        print(
            f"Windows knowledge-generation TTY smoke failed ({type(exc).__name__}). "
            f"Loopback Provider requests observed: {request_count}. "
            f"Synthetic workspace retained at: {root}"
        )
        return 1
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    shutil.rmtree(root)
    print("Windows knowledge-generation TTY smoke passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
