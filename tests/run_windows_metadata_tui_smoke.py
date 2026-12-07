import argparse
from contextlib import contextmanager
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api_pool import POOL_ENV
from api_pool_runtime import build_provider_environment
from api_pool_store import default_profile_path, save_profile
from book_bundles import export_book_bundles
from epub_builder import get_pandoc_version, validate_epub_structure
from metadata_translation import (
    verify_metadata_translation_candidate,
    verify_metadata_translation_plan,
)
from metadata_translation_review import (
    verify_metadata_translation_review,
    verify_metadata_translation_review_template,
)
from metadata_translation_publication import (
    verify_metadata_translation_artifact,
)
from model_capability_store import (
    capability_registry_path,
    endpoint_fingerprint,
    save_registry,
    tokenizer_metadata,
)
from pipeline import validate_provider_base_url
from scripts.configure_api_pool import ROLES, _minimum_grants
from scripts.prepare_metadata_translation import prepare_metadata_translation
from source_editions import prepare_source_editions
from source_ingestion import (
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
    source_artifact_id,
)
from source_manifest import latest_artifacts_by_kind, load_manifest

_MODEL_ID = "synthetic-metadata-model"
_API_KEY = "synthetic-metadata-loopback-key"
_CHAT_PATH = "/v1/chat/completions"
_USER_PREFIX = (
    "Translate each listed metadata field from ja-JP to zh-CN. Preserve "
    "field IDs exactly and return only the required JSON object:\n"
)


class _MetadataGenerationHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        request = {}
        field_ids = []
        contains_episode_body = False
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            if content_length <= 0 or content_length > 1024 * 1024:
                raise ValueError
            request = json.loads(self.rfile.read(content_length).decode("utf-8"))
            if not isinstance(request, dict):
                raise ValueError
            messages = request.get("messages")
            user_text = (
                messages[1].get("content")
                if isinstance(messages, list) and len(messages) == 2
                else None
            )
            if not isinstance(user_text, str) or not user_text.startswith(
                _USER_PREFIX
            ):
                raise ValueError
            records = json.loads(user_text[len(_USER_PREFIX) :])
            if not isinstance(records, list) or not records:
                raise ValueError
            field_ids = [
                record.get("field_id")
                for record in records
                if isinstance(record, dict)
            ]
            if (
                len(field_ids) != len(records)
                or not all(isinstance(field_id, str) for field_id in field_ids)
                or len(set(field_ids)) != len(field_ids)
            ):
                raise ValueError
            contains_episode_body = any(
                sentinel in user_text
                for sentinel in ("Synthetic body one.", "Synthetic body two.")
            )
            valid = (
                self.path == _CHAT_PATH
                and self.headers.get("Authorization") == f"Bearer {_API_KEY}"
                and request.get("model") == _MODEL_ID
                and request.get("stream") is not True
                and not contains_episode_body
            )
        except (
            UnicodeError,
            ValueError,
            TypeError,
            AttributeError,
            json.JSONDecodeError,
        ):
            valid = False

        self.server.request_summaries.append(
            {
                "path": self.path,
                "authorization_valid": (
                    self.headers.get("Authorization") == f"Bearer {_API_KEY}"
                ),
                "model": request.get("model"),
                "field_ids": field_ids,
                "contains_episode_body": contains_episode_body,
                "valid": valid,
            }
        )
        if not valid:
            self._respond(
                400,
                {"error": {"message": "Synthetic fixture rejected request."}},
            )
            return
        content = json.dumps(
            {
                "translations": [
                    {
                        "field_id": field_id,
                        "translation_value": f"Synthetic zh {index}",
                    }
                    for index, field_id in enumerate(field_ids, start=1)
                ]
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        self._respond(
            200,
            {
                "id": "chatcmpl-synthetic-metadata",
                "object": "chat.completion",
                "created": 0,
                "model": _MODEL_ID,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            },
        )

    def _respond(self, status: int, payload: dict) -> None:
        response = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, _format: str, *_args: object) -> None:
        return


@contextmanager
def _metadata_generation_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _MetadataGenerationHandler)
    server.request_summaries = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def _create_synthetic_project(project_root: Path) -> dict[str, Path | str]:
    input_root = project_root / "input"
    source_root = project_root / "SourceArchive"
    human_root = project_root / "human"
    ai_root = project_root / "ai"
    for path in (input_root, source_root, human_root, ai_root):
        path.mkdir()

    work_id = "12345"
    work_metadata = {
        "source_url": "https://kakuyomu.jp/works/12345",
        "title": "Synthetic TTY work",
        "author_name": "Synthetic author",
        "author_screen_name": "synthetic",
        "catchphrase": "Synthetic catchphrase",
        "introduction": "Synthetic introduction",
        "genre": "fantasy",
        "tags": ["synthetic"],
        "serial_status": "ongoing",
        "published_at": None,
        "last_episode_published_at": None,
        "public_episode_count": 2,
    }
    episodes = (
        LocalEpisodeFile(
            EpisodeMetadata(
                "101",
                "Synthetic first episode",
                1,
                "https://kakuyomu.jp/works/12345/episodes/101",
            ),
            "101.txt",
        ),
        LocalEpisodeFile(
            EpisodeMetadata(
                "102",
                "Synthetic second episode",
                2,
                "https://kakuyomu.jp/works/12345/episodes/102",
            ),
            "102.txt",
        ),
    )
    for episode, body in zip(
        episodes,
        ("Synthetic body one.", "Synthetic body two."),
        strict=True,
    ):
        (input_root / episode.relative_path).write_text(
            body + "\n",
            encoding="utf-8",
        )
    collect_source(
        LocalFileAdapter(input_root, episodes),
        root=source_root,
        work_id=work_id,
        work_metadata=work_metadata,
    )

    catalog = {
        "schema_version": 3,
        "work_id": work_id,
        "work_metadata": work_metadata,
        "episodes": [
            {
                "episode_id": episode.metadata.episode_id,
                "title": episode.metadata.title,
                "position": episode.metadata.position,
                "page_url": episode.metadata.source_ref,
            }
            for episode in episodes
        ],
        "chapters": [
            {
                "group_id": "chapter-1",
                "chapter_id": "chapter-1",
                "title": "Synthetic chapter",
                "level": 1,
                "position_start": 1,
                "position_end": 2,
                "episode_ids": ["101", "102"],
            }
        ],
    }
    (source_root / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False),
        encoding="utf-8",
    )
    for episode in episodes:
        materialize_episode_markdown(
            source_root,
            work_id=work_id,
            episode_id=episode.metadata.episode_id,
        )
    prepare_source_editions(
        source_root=str(source_root),
        catalog_relative_path="catalog.json",
        manifest_relative_path="source_manifest.json",
        human_root=str(human_root),
        ai_root=str(ai_root),
    )
    bundle = export_book_bundles(
        source_root=str(source_root),
        catalog_relative_path="catalog.json",
        human_root=str(human_root),
        ai_root=str(ai_root),
        checkpoint_relative_path="source_checkpoint.json",
    )
    plans_root = project_root / "Workflow" / "Plans"
    plans_root.mkdir(parents=True)
    return {
        "source_root": source_root,
        "human_root": human_root,
        "ai_root": ai_root,
        "bundle_set": bundle["bundle_set_relative_path"],
        "plans_root": plans_root,
    }


def _prepare_synthetic_metadata_api(
    project_root: Path,
    *,
    local_app_data: Path,
    endpoint: str,
) -> dict[str, str]:
    from tokenizers import Tokenizer, models, pre_tokenizers

    tokenizer_path = project_root / "synthetic-tokenizer.json"
    tokenizer = Tokenizer(
        models.WordLevel({"[UNK]": 0, "hello": 1}, unk_token="[UNK]")
    )
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    tokenizer.save(str(tokenizer_path))
    resolved_tokenizer, tokenizer_sha256 = tokenizer_metadata(tokenizer_path)

    entry = {
        "base_url": endpoint,
        "model": _MODEL_ID,
        "protocol": "openai-compatible-chat",
        "model_origin_class": "overseas",
        "model_producer": "Synthetic fixture",
        "model_origin_evidence": (
            "Synthetic loopback declaration only; not evidence about a real provider."
        ),
        "model_origin_verified_at": date.today().isoformat(),
    }
    pool = {"main": entry}
    assignments = {role: "main" for role, _, _ in ROLES}
    grants = _minimum_grants(assignments, "", version=12)
    secret_targets = []

    def synthetic_secret_sink(target: str, serialized_secret: str) -> None:
        secret = json.loads(serialized_secret)
        if (
            not target.startswith("TranslatorAI/API/")
            or secret.get("key") != _API_KEY
        ):
            raise ValueError("Synthetic secret sink rejected value.")
        secret_targets.append(target)

    with patch.dict(os.environ, {"LOCALAPPDATA": str(local_app_data)}):
        profile_path = default_profile_path()
        with patch(
            "api_pool_store.write_secret",
            side_effect=synthetic_secret_sink,
        ):
            save_profile(
                pool,
                assignments,
                "",
                grants,
                {"main": _API_KEY},
                validate_provider_base_url,
                path=profile_path,
                profile_version=12,
            )
        if len(secret_targets) != 1:
            raise AssertionError(
                "Synthetic profile did not invoke the isolated secret sink."
            )

        endpoint_sha256 = endpoint_fingerprint(endpoint)
        save_registry(
            [
                {
                    "provider_id": "pool-main",
                    "request_model_id": _MODEL_ID,
                    "endpoint_sha256": endpoint_sha256,
                    "protocol": "openai-compatible-chat",
                    "tokenizer_path": resolved_tokenizer,
                    "tokenizer_sha256": tokenizer_sha256,
                    "context_window_tokens": 32768,
                    "max_output_tokens": 512,
                    "source_kind": "user_supplied",
                    "source_reference": "synthetic Windows TTY loopback fixture",
                    "source_checked_at": date.today().isoformat(),
                }
            ],
            capability_registry_path(profile_path),
        )
        if _API_KEY.encode("utf-8") in profile_path.read_bytes():
            raise AssertionError(
                "Synthetic API Key leaked into the temporary profile."
            )

        environment = build_provider_environment(
            pool,
            assignments,
            "",
            grants,
            {"main": _API_KEY},
            base_environment=os.environ.copy(),
        )
    environment["LOCALAPPDATA"] = str(local_app_data)
    environment["TRANSLATORAI_TEMP_API_SESSION"] = "1"
    for name in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
    ):
        environment.pop(name, None)
    environment["NO_PROXY"] = "127.0.0.1,localhost"
    environment["no_proxy"] = environment["NO_PROXY"]
    return environment


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a temporary, synthetic Windows metadata TTY smoke test."
    )
    parser.add_argument(
        "--line-mode",
        action="store_true",
        help="Use the numbered menu instead of keyboard TUI navigation.",
    )
    workflow_mode = parser.add_mutually_exclusive_group()
    workflow_mode.add_argument(
        "--m1-loopback",
        action="store_true",
        help="Exercise metadata generation against a synthetic loopback API.",
    )
    workflow_mode.add_argument(
        "--import-review-template",
        action="store_true",
        help="Exercise manual metadata import and pending review-template creation.",
    )
    workflow_mode.add_argument(
        "--pending-finalize-refusal",
        action="store_true",
        help="Verify pending review cannot be finalized or published.",
    )
    workflow_mode.add_argument(
        "--unapproved-epub-refusal",
        action="store_true",
        help="Verify EPUB metadata building stops without an approved artifact.",
    )
    workflow_mode.add_argument(
        "--synthetic-approved-review-epub",
        action="store_true",
        help=(
            "Exercise synthetic review finalization, metadata publication, "
            "and a Pandoc EPUB candidate build."
        ),
    )
    args = parser.parse_args(argv)
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive TTY.")
        return 2

    with tempfile.TemporaryDirectory(
        prefix="translatorai-metadata-tty-smoke-"
    ) as temporary:
        temporary_root = Path(temporary)
        project = _create_synthetic_project(temporary_root)
        source_manifest = load_manifest(
            project["source_root"] / "source_manifest.json"
        )
        episode_source_version = latest_artifacts_by_kind(
            source_manifest,
            "normalized_source",
        )[
            source_artifact_id("12345", "normalized_source", "101")
        ]["version_id"]
        plan_path = project["plans_root"] / "metadata-tty-smoke.json"
        local_app_data = Path(temporary) / "local-app-data"
        local_app_data.mkdir()
        child_environment = os.environ.copy()
        child_environment["LOCALAPPDATA"] = str(local_app_data)
        command = [sys.executable, str(ROOT / "run_translator.py")]
        if args.line_mode:
            command.append("--line-mode")

        if (
            args.import_review_template
            or args.pending_finalize_refusal
            or args.unapproved_epub_refusal
            or args.synthetic_approved_review_epub
        ):
            prepare_metadata_translation(
                source_root=str(project["source_root"]),
                catalog_relative_path="catalog.json",
                checkpoint_relative_path="source_checkpoint.json",
                bundle_set_relative_path=str(project["bundle_set"]),
                human_root=str(project["human_root"]),
                ai_root=str(project["ai_root"]),
                plan_name=plan_path.name,
            )
            plan_bytes = plan_path.read_bytes()
            plan = json.loads(plan_bytes.decode("utf-8"))
            verify_metadata_translation_plan(plan)
            expected_ids = [
                field["field_id"]
                for field in plan["fields"]
                if field["source_value"] is not None
            ]
            translations_path = temporary_root / "synthetic-translations.json"
            translation_input = {
                "schema_version": 1,
                "plan_sha256": plan["plan_sha256"],
                "translations": {
                    field_id: f"Synthetic manual translation {index}"
                    for index, field_id in enumerate(expected_ids, start=1)
                },
                "translation_provenance": {
                    "declared_origin": "manual",
                    "provider_id": None,
                    "model_id": None,
                    "prompt_sha256": None,
                    "recorded_at_utc": "2026-11-24T00:00:00Z",
                },
            }
            translations_path.write_text(
                json.dumps(
                    translation_input,
                    ensure_ascii=False,
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
            translation_input_bytes = translations_path.read_bytes()
            metadata_root = temporary_root / "Metadata"
            metadata_root.mkdir()
            if args.unapproved_epub_refusal:
                epub_input_root = temporary_root / "EPUBInput"
                epub_input_root.mkdir()
                (epub_input_root / "101.md").write_text(
                    "# Synthetic first episode\nSynthetic translated body.\n",
                    encoding="utf-8",
                )
                source_title = next(
                    field
                    for field in plan["fields"]
                    if field["field_id"] == "episode.101.title"
                )
                epub_catalog_path = epub_input_root / "catalog.json"
                epub_catalog_path.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "work_id": plan["work_id"],
                            "build_id": "synthetic-tty-build",
                            "expected_pandoc_version": "3.9.0.2",
                            "title": "Synthetic source title",
                            "author": "Synthetic author",
                            "language": plan["target_locale"],
                            "identifier": "urn:synthetic:metadata-tty",
                            "chapters": [
                                {
                                    "episode_id": "101",
                                    "position": 1,
                                    "title": source_title["source_value"],
                                    "translation_path": "101.md",
                                    "source_version_id": episode_source_version,
                                }
                            ],
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                epub_catalog_bytes = epub_catalog_path.read_bytes()
                epub_output_root = temporary_root / "EPUBCandidate"
            elif args.synthetic_approved_review_epub:
                pandoc_executable = shutil.which("pandoc")
                if not pandoc_executable:
                    print(
                        "Pandoc is required for the synthetic EPUB success path."
                    )
                    return 2
                pandoc_version = get_pandoc_version(pandoc_executable)
                epub_input_root = temporary_root / "EPUBInput"
                epub_input_root.mkdir()
                (epub_input_root / "101.md").write_text(
                    "# Synthetic first episode\nSynthetic translated body.\n",
                    encoding="utf-8",
                )
                source_title = next(
                    field
                    for field in plan["fields"]
                    if field["field_id"] == "episode.101.title"
                )
                epub_catalog_path = epub_input_root / "catalog.json"
                epub_catalog_path.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "work_id": plan["work_id"],
                            "build_id": "synthetic-tty-build",
                            "expected_pandoc_version": pandoc_version,
                            "title": "Synthetic source title",
                            "author": "Synthetic author",
                            "language": plan["target_locale"],
                            "identifier": "urn:synthetic:metadata-tty",
                            "chapters": [
                                {
                                    "episode_id": "101",
                                    "position": 1,
                                    "title": source_title["source_value"],
                                    "translation_path": "101.md",
                                    "source_version_id": episode_source_version,
                                }
                            ],
                        },
                        ensure_ascii=False,
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                epub_catalog_bytes = epub_catalog_path.read_bytes()
                epub_output_root = temporary_root / "EPUBCandidate"
            for name in tuple(child_environment):
                normalized_name = name.upper()
                if (
                    normalized_name.startswith(
                        ("TRANSLATORAI_", "OPENAI_", "ANTHROPIC_")
                    )
                    or normalized_name.endswith(("_API_KEY", "_TOKEN"))
                    or normalized_name.endswith("_PROXY")
                ):
                    child_environment.pop(name, None)
            child_environment["LOCALAPPDATA"] = str(local_app_data)
            if args.pending_finalize_refusal:
                print(
                    "Synthetic source-bound metadata plan and complete "
                    "manual translation are ready. Import the translation "
                    "and create the pending review template as described "
                    "below. Then choose metadata-review again, move to the "
                    "finalize action, enter the plan path, accept the "
                    "candidate default, enter source root/catalog.json, "
                    "accept the manifest default, enter the pending template "
                    "and a new receipt name, then confirm. After the "
                    "expected refusal, choose metadata-publish; enter the "
                    "plan path, accept the candidate default, enter the "
                    "pending template name as the review input, enter the "
                    "source root/catalog.json, accept the manifest default, "
                    "enter an artifact name, and confirm. Then quit."
                )
            elif args.unapproved_epub_refusal:
                print(
                    "Synthetic source-bound metadata plan, pending review "
                    "template, and EPUB input are ready. Import the "
                    "translation and create the pending review template as "
                    "described below. Then choose metadata-epub-candidate; "
                    "enter the printed EPUB input root, catalog.json, source "
                    "root, metadata catalog.json, and plan path; accept the "
                    "candidate default, enter the pending review template "
                    "name, enter missing-approved-metadata.json, enter the "
                    "printed output root, and enter the printed Python "
                    "executable path as the Pandoc sentinel. Accept all "
                    "remaining numeric defaults, confirm, then quit."
                )
            elif args.synthetic_approved_review_epub:
                print(
                    "Synthetic source-bound metadata plan and complete "
                    "manual translation are ready. First import the "
                    "translation and create the pending review template, "
                    "then quit. The harness will fill the template with "
                    "explicitly synthetic decisions; they are not a human "
                    "semantic review. In the next CLI session choose "
                    "metadata-review and finalize the template, then "
                    "metadata-publish, then metadata-epub-candidate. Confirm "
                    "each action and quit after the EPUB candidate is built."
                )
            else:
                print(
                    "Synthetic source-bound metadata plan and complete "
                    "manual translation are ready. In the unified TUI choose "
                    "metadata-import, enter the printed plan/input paths and "
                    "candidate name, and confirm. Then choose metadata-review, "
                    "accept the default pending-template action, enter the plan "
                    "path, press Enter for the imported candidate default, enter "
                    "the source root and catalog.json, accept the manifest "
                    "default, enter the template name, and confirm. Do not edit "
                    "or finalize the template; then quit."
                )
            print(f"Source root: {project['source_root']}")
            print(f"Catalog (relative to source root): catalog.json")
            print(f"Plan: {plan_path}")
            print(f"Complete translations: {translations_path}")
            print("Candidate name: metadata-import-tty-smoke.json")
            print("Review template name: metadata-review-tty-smoke.json")
            if args.pending_finalize_refusal:
                print("Finalize receipt name: pending-finalize-refusal.json")
                print("Publish artifact name: pending-publish-refusal.json")
            if args.unapproved_epub_refusal:
                print(f"EPUB input root: {epub_input_root}")
                print("EPUB catalog (relative to input root): catalog.json")
                print(f"EPUB output root: {epub_output_root}")
                print(f"Pandoc sentinel executable: {sys.executable}")
            if args.synthetic_approved_review_epub:
                print(f"EPUB input root: {epub_input_root}")
                print("EPUB catalog (relative to input root): catalog.json")
                print(f"EPUB output root: {epub_output_root}")
                print(f"Pandoc executable: {pandoc_executable}")
                print(f"Pandoc version: {pandoc_version}")
            stderr_path = temporary_root / "unified-cli-stderr.log"
            with stderr_path.open("w", encoding="utf-8") as stderr_stream:
                result = subprocess.run(
                    command,
                    cwd=ROOT,
                    env=child_environment,
                    check=False,
                    shell=False,
                    stderr=(
                        stderr_stream
                        if (
                            args.pending_finalize_refusal
                            or args.unapproved_epub_refusal
                        )
                        else None
                    ),
                )
            if result.returncode:
                print(f"Unified CLI exited with status {result.returncode}.")
                return result.returncode

            candidate_path = (
                project["plans_root"] / "metadata-import-tty-smoke.json"
            )
            template_path = (
                project["plans_root"] / "metadata-review-tty-smoke.json"
            )
            if not candidate_path.is_file() or not template_path.is_file():
                print("Metadata candidate or pending review template is missing.")
                return 1
            candidate_bytes = candidate_path.read_bytes()
            candidate = json.loads(candidate_bytes.decode("utf-8"))
            verify_metadata_translation_candidate(candidate, plan)
            template_bytes = template_path.read_bytes()
            template = json.loads(template_bytes.decode("utf-8"))
            verify_metadata_translation_review_template(
                template,
                plan,
                candidate,
            )
            provenance = candidate.get("translation_provenance", {})
            expected_translations = translation_input["translations"]
            actual_translations = {
                field["field_id"]: field["translation_value"]
                for field in candidate["fields"]
            }
            with patch.dict(
                os.environ,
                {"LOCALAPPDATA": str(local_app_data)},
            ):
                profile_path = default_profile_path()
                registry_path = capability_registry_path(profile_path)
            body_sentinels = (
                "Synthetic body one.",
                "Synthetic body two.",
            )
            serialized_outputs = (
                translation_input_bytes.decode("utf-8")
                + candidate_bytes.decode("utf-8")
                + template_bytes.decode("utf-8")
            )
            if (
                candidate.get("status") != "review_pending"
                or candidate.get("field_count") != len(expected_ids)
                or actual_translations != expected_translations
                or provenance
                != {
                    "declared_origin": "manual",
                    "provider_id": None,
                    "model_id": None,
                    "prompt_sha256": None,
                    "recorded_at_utc": "2026-11-24T00:00:00Z",
                }
                or template.get("status") != "pending_review"
                or template.get("reviewer_id") is not None
                or template.get("reviewed_at_utc") is not None
                or any(
                    check.get("status") != "pending"
                    for item in template.get("decisions", [])
                    for check in item.get("quality_checks", {}).values()
                )
                or plan_path.read_bytes() != plan_bytes
                or translations_path.read_bytes() != translation_input_bytes
                or any(sentinel in serialized_outputs for sentinel in body_sentinels)
                or profile_path.exists()
                or registry_path.exists()
            ):
                print(
                    "Metadata import or pending review-template checks failed."
                )
                return 1
            if args.pending_finalize_refusal:
                receipt_path = (
                    project["plans_root"] / "pending-finalize-refusal.json"
                )
                stderr = stderr_path.read_text(encoding="utf-8")
                if (
                    "ERROR: metadata review operation refused" not in stderr
                    or "ERROR: metadata publication refused" not in stderr
                    or receipt_path.exists()
                    or template_path.read_bytes() != template_bytes
                    or any(metadata_root.iterdir())
                ):
                    print(
                        "Pending review refusal or no-write checks failed."
                    )
                    return 1
            if args.unapproved_epub_refusal:
                stderr = stderr_path.read_text(encoding="utf-8")
                artifact_path = metadata_root / "missing-approved-metadata.json"
                if (
                    "ERROR: EPUB candidate with metadata refused "
                    "(FileNotFoundError)." not in stderr
                    or artifact_path.exists()
                    or epub_output_root.exists()
                    or epub_catalog_path.read_bytes() != epub_catalog_bytes
                    or list(
                        epub_input_root.glob(".metadata-epub-catalog-*")
                    )
                ):
                    print(
                        "Unapproved EPUB refusal or no-Pandoc checks failed."
                    )
                    return 1
            if args.synthetic_approved_review_epub:
                template["reviewer_id"] = "synthetic-harness-reviewer"
                template["reviewed_at_utc"] = "2026-11-24T00:00:00Z"
                for item in template["decisions"]:
                    for check in item["quality_checks"].values():
                        check["status"] = "pass"
                        check["rationale"] = (
                            "Synthetic harness fixture only; no semantic review."
                        )
                template_path.write_text(
                    json.dumps(
                        template,
                        ensure_ascii=False,
                        indent=2,
                        sort_keys=True,
                    )
                    + "\n",
                    encoding="utf-8",
                )
                verify_metadata_translation_review_template(
                    template,
                    plan,
                    candidate,
                )
                print(
                    "Synthetic review fixture written. It exercises schema "
                    "and CLI mechanics only; it is not a human review."
                )
                print(
                    "Next run: finalize `metadata-review` using the plan, "
                    "candidate, source root/catalog, edited template, and "
                    "receipt name `metadata-review-receipt-tty-smoke.json`; "
                    "publish artifact `metadata-approved-tty-smoke.json`; "
                    "build EPUB with the printed input root/catalog, approved "
                    "artifact, output root, and Pandoc executable. Accept "
                    "the displayed defaults and confirmations, then quit."
                )
                print(
                    "Receipt name: metadata-review-receipt-tty-smoke.json"
                )
                print("Approved artifact name: metadata-approved-tty-smoke.json")
                print("EPUB candidate build ID: synthetic-tty-build")
                result = subprocess.run(
                    command,
                    cwd=ROOT,
                    env=child_environment,
                    check=False,
                    shell=False,
                )
                if result.returncode:
                    print(
                        f"Unified CLI exited with status {result.returncode}."
                    )
                    return result.returncode

                receipt_path = (
                    project["plans_root"]
                    / "metadata-review-receipt-tty-smoke.json"
                )
                artifact_path = (
                    metadata_root / "metadata-approved-tty-smoke.json"
                )
                if not receipt_path.is_file() or not artifact_path.is_file():
                    print("Metadata review receipt or approved artifact is missing.")
                    return 1
                report = json.loads(receipt_path.read_text(encoding="utf-8"))
                verify_metadata_translation_review(report, plan, candidate)
                artifact = json.loads(artifact_path.read_text(encoding="utf-8"))
                verify_metadata_translation_artifact(
                    artifact,
                    plan,
                    candidate,
                    report,
                    report["source_snapshot"],
                )
                build_directory = (
                    epub_output_root / plan["work_id"] / "synthetic-tty-build"
                )
                build_path = build_directory / "build.json"
                epub_path = build_directory / "candidate.epub"
                if not build_path.is_file() or not epub_path.is_file():
                    print("Metadata EPUB candidate or build sidecar is missing.")
                    return 1
                build_manifest = json.loads(
                    build_path.read_text(encoding="utf-8")
                )
                expected_work_title = next(
                    field["translation_value"]
                    for field in candidate["fields"]
                    if field["field_id"] == "work.title"
                )
                expected_episode_title = next(
                    field["translation_value"]
                    for field in candidate["fields"]
                    if field["field_id"] == "episode.101.title"
                )
                package_titles = []
                chapter_headings = []
                with zipfile.ZipFile(epub_path) as archive:
                    container = ET.fromstring(
                        archive.read("META-INF/container.xml")
                    )
                    rootfile = next(
                        element
                        for element in container.iter()
                        if element.tag.rsplit("}", 1)[-1] == "rootfile"
                    )
                    package = ET.fromstring(archive.read(rootfile.get("full-path")))
                    package_titles = [
                        "".join(element.itertext()).strip()
                        for element in package.iter()
                        if element.tag.rsplit("}", 1)[-1] == "title"
                    ]
                    for name in archive.namelist():
                        if not name.lower().endswith(".xhtml"):
                            continue
                        document = ET.fromstring(archive.read(name))
                        chapter_headings.extend(
                            "".join(element.itertext()).strip()
                            for element in document.iter()
                            if element.tag.rsplit("}", 1)[-1] == "h1"
                        )
                with patch.dict(
                    os.environ,
                    {"LOCALAPPDATA": str(local_app_data)},
                ):
                    profile_path = default_profile_path()
                    registry_path = capability_registry_path(profile_path)
                if (
                    report.get("status") != "approved"
                    or report.get("reviewer_id") != "synthetic-harness-reviewer"
                    or report["decision_counts"].get("approved")
                    != len(candidate["fields"])
                    or report.get("reviewer_authenticated") is not None
                    or artifact.get("status") != "approved"
                    or artifact.get("review_sha256") != report["review_sha256"]
                    or build_manifest.get("artifact_status") != "candidate"
                    or build_manifest.get("quality_gate_status") != "not_evaluated"
                    or build_manifest.get("metadata_translation", {}).get(
                        "artifact_sha256"
                    )
                    != artifact["artifact_sha256"]
                    or build_manifest.get("metadata", {}).get("title")
                    != expected_work_title
                    or expected_work_title not in package_titles
                    or expected_episode_title not in chapter_headings
                    or epub_catalog_path.read_bytes() != epub_catalog_bytes
                    or list(epub_input_root.glob(".metadata-epub-catalog-*"))
                    or profile_path.exists()
                    or registry_path.exists()
                ):
                    print(
                        "Approved metadata or EPUB candidate verification failed."
                    )
                    return 1
                if validate_epub_structure(epub_path) != build_manifest.get(
                    "validation"
                ):
                    print("EPUB structure validation differs from its sidecar.")
                    return 1
                if build_manifest["epub"].get("content_sha256") != hashlib.sha256(
                    epub_path.read_bytes()
                ).hexdigest():
                    print("EPUB candidate digest does not match its sidecar.")
                    return 1
                print(
                    "PASS: unified CLI finalized the synthetic review fixture, "
                    "published a source-bound metadata artifact, and built a "
                    "Pandoc EPUB candidate with translated title overlays. "
                    "The output remains a candidate; the fixture is not a "
                    "human semantic review."
                )
                return 0
            if args.pending_finalize_refusal:
                print(
                    "PASS: unified CLI imported a complete synthetic manual "
                    f"translation for {len(expected_ids)} fields, created a "
                    "source-bound all-pending template, and observed both "
                    "finalize and publish reject it without writing a receipt "
                    "or metadata artifact."
                )
            elif args.unapproved_epub_refusal:
                print(
                    "PASS: unified CLI refused the metadata EPUB candidate "
                    "because no approved artifact exists; failure occurred "
                    "before Pandoc and no output was created."
                )
            else:
                print(
                    "PASS: unified CLI imported a complete synthetic manual "
                    f"translation for {len(expected_ids)} fields and created "
                    "a source-bound all-pending review template; no Provider, "
                    "review decision, credential profile, or publication was used."
                )
            return 0

        if args.m1_loopback:
            with _metadata_generation_server() as server:
                endpoint = f"http://127.0.0.1:{server.server_port}/v1"
                prepare_metadata_translation(
                    source_root=str(project["source_root"]),
                    catalog_relative_path="catalog.json",
                    checkpoint_relative_path="source_checkpoint.json",
                    bundle_set_relative_path=str(project["bundle_set"]),
                    human_root=str(project["human_root"]),
                    ai_root=str(project["ai_root"]),
                    plan_name=plan_path.name,
                )
                plan_bytes = plan_path.read_bytes()
                plan = json.loads(plan_bytes.decode("utf-8"))
                verify_metadata_translation_plan(plan)
                child_environment = _prepare_synthetic_metadata_api(
                    temporary_root,
                    local_app_data=local_app_data,
                    endpoint=endpoint,
                )
                if (
                    POOL_ENV not in child_environment
                    or child_environment.get("TRANSLATORAI_TEMP_API_SESSION")
                    != "1"
                ):
                    raise AssertionError(
                        "Synthetic provider session environment is incomplete."
                    )
                print(
                    "Synthetic metadata plan and API capability are ready. "
                    "In the unified TUI choose metadata-generate, select the "
                    "single synthetic route, enter the printed source/plan "
                    "paths and small local budget values, confirm the "
                    "read-only preflight, then confirm sending metadata to "
                    "the loopback fixture. The declared overseas origin is "
                    "fixture-only and does not identify a real provider."
                )
                print(f"Source root: {project['source_root']}")
                print(f"Catalog: {project['source_root'] / 'catalog.json'}")
                print(f"Plan: {plan_path}")
                print("Candidate name: metadata-m1-tty-smoke.json")
                print(f"Loopback endpoint: {endpoint}")
                result = subprocess.run(
                    command,
                    cwd=ROOT,
                    env=child_environment,
                    check=False,
                    shell=False,
                )
                if result.returncode:
                    print(
                        f"Unified CLI exited with status {result.returncode}."
                    )
                    return result.returncode

                candidate_path = (
                    project["plans_root"] / "metadata-m1-tty-smoke.json"
                )
                if not candidate_path.is_file():
                    print("Metadata candidate was not created.")
                    return 1
                candidate_bytes = candidate_path.read_bytes()
                candidate = json.loads(candidate_bytes.decode("utf-8"))
                verify_metadata_translation_candidate(candidate, plan)
                requests = server.request_summaries
                requested_ids = [
                    field_id
                    for request in requests
                    for field_id in request["field_ids"]
                ]
                expected_ids = [
                    field["field_id"]
                    for field in plan["fields"]
                    if field["source_value"] is not None
                ]
                provenance = candidate.get("translation_provenance", {})
                if (
                    candidate.get("status") != "review_pending"
                    or candidate.get("field_count") != len(expected_ids)
                    or provenance.get("provider_id") != "pool-main"
                    or provenance.get("model_id") != _MODEL_ID
                    or requested_ids != expected_ids
                    or not requests
                    or not all(
                        request["path"] == _CHAT_PATH
                        and request["authorization_valid"]
                        and request["model"] == _MODEL_ID
                        and not request["contains_episode_body"]
                        and request["valid"]
                        for request in requests
                    )
                    or plan_path.read_bytes() != plan_bytes
                    or any(
                        sentinel in candidate_bytes.decode("utf-8")
                        for sentinel in (
                            "Synthetic body one.",
                            "Synthetic body two.",
                        )
                    )
                    or _API_KEY.encode("utf-8") in candidate_bytes
                ):
                    print(
                        "Metadata M1 candidate or loopback request checks failed."
                    )
                    return 1
                print(
                    "PASS: unified CLI generated a verified review-pending "
                    f"metadata candidate from {len(requests)} loopback "
                    "request(s), with exact field coverage, no episode body "
                    "text, and an unchanged source plan."
                )
            return 0

        print(
            "Synthetic metadata project is ready. In the unified CLI choose "
            "metadata-prepare, enter the printed paths, and confirm creation."
        )
        print(f"Source root: {project['source_root']}")
        print("Catalog (relative to source root): catalog.json")
        print("Checkpoint (relative to source root): source_checkpoint.json")
        print(
            "Bundle set (relative to source root): "
            f"{project['bundle_set']}"
        )
        print(f"Human edition: {project['human_root']}")
        print(f"AI edition: {project['ai_root']}")
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=child_environment,
            check=False,
            shell=False,
        )
        if result.returncode:
            print(f"Unified CLI exited with status {result.returncode}.")
            return result.returncode
        if not plan_path.is_file():
            print("Metadata plan was not created.")
            return 1
        plan_bytes = plan_path.read_bytes()
        plan = json.loads(plan_bytes.decode("utf-8"))
        verify_metadata_translation_plan(plan)
        serialized = plan_bytes.decode("utf-8")
        if any(
            body in serialized
            for body in ("Synthetic body one.", "Synthetic body two.")
        ):
            print("Metadata plan unexpectedly contains synthetic episode text.")
            return 1
        if plan.get("field_count", 0) < 1 or plan.get("pending_count") != plan.get(
            "field_count"
        ):
            print("Metadata plan field counts are invalid.")
            return 1
        print(
            "PASS: unified CLI created a verified source-bound metadata plan "
            f"with {plan['field_count']} fields and no episode body text."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
