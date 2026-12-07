"""Exercise temporary API setup and an approved synthetic translation on Windows."""

import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from book_bundles import export_book_bundles, load_verified_ai_book_bundle
from api_pool_store import clear_profile, load_profile
from credential_store import (
    CredentialStoreError,
    read_secret,
)
from epub_builder import get_pandoc_version, validate_epub_structure
from model_capability_store import capability_registry_path
from pipeline import validate_provider_base_url
from scripts.apply_knowledge_review import (
    apply_knowledge_review,
    create_knowledge_review_template,
)
from scripts.apply_story_summary_review import publish_reviewed_summary
from scripts.run_kakuyomu_workflow import preview_translation_plan
from scripts.validate_knowledge_provenance import audit_knowledge_provenance
from source_ingestion import source_artifact_id
from source_manifest import latest_artifacts_by_kind, load_manifest
from source_editions import read_verified_ai_edition_bytes
from story_summary_review import create_summary_review_template
from translation_plan_approval import (
    create_approval_receipt,
    create_plan_review_template,
    verify_approval_receipt,
    verify_plan_review_template,
)
from utils import split_paragraphs
from mock_server import _mock_stage_response
from run_windows_translation_plan_tui_smoke import _create_synthetic_project


def _write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )


def _complete_review_receipt(path: Path, value: dict) -> None:
    value["reviewer"] = {
        "provider_id": "synthetic-reviewer",
        "model_id": "fixture-v1",
        "review_id": "windows-api-translation-fixture",
    }
    value["reviewed_at_utc"] = "2026-11-24T00:00:00Z"
    if "candidate_summary_sha256" in value:
        value["decision"] = "approved"
        value["rationale"] = "Synthetic integration fixture only."
    for decision in value.get("decisions", []):
        decision["decision"] = "approved"
        decision["rationale"] = "Synthetic integration fixture only."
    path.write_text(
        json.dumps(value, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )


def _prepare_approved_plan(project: dict[str, Path]) -> dict:
    plan = preview_translation_plan(
        source_root=str(project["source_root"]),
        catalog="catalog.json",
        translation_root=str(project["translation_root"]),
        source_edition="ai",
        ai_edition_root=str(project["ai_root"]),
        edition_manifest="source_editions_manifest.json",
    )
    if (
        plan.get("status") != "ready_for_review"
        or plan.get("provider_calls") != 0
        or plan.get("network_requests") != 0
        or plan.get("source_text_included") is not False
    ):
        raise AssertionError("Synthetic translation plan was not ready.")
    _write_json(project["plan"], plan)
    review = create_plan_review_template(plan, project["human_index"])
    for episode in review["episodes"]:
        episode["mapping_decision"] = "pass"
        episode["ai_edition_decision"] = "pass"
        episode["human_edition_decision"] = "pass"
        episode["notes"] = "Synthetic fixture approval only."
    _write_json(project["review"], review)
    verified_review = verify_plan_review_template(
        project["review"],
        plan,
        project["human_index"],
    )
    _write_json(
        project["receipt"],
        create_approval_receipt(
            plan,
            "synthetic-tty-reviewer",
            verified_review=verified_review,
        ),
    )
    verify_approval_receipt(
        project["receipt"],
        plan,
        current_review_sha256=verified_review[1],
    )
    return plan


def _knowledge_sources(plan: dict, verified_bundle: dict, ai_root: Path):
    plan_by_source = {
        episode["source_input_file"]: episode
        for episode in plan["episodes"]
    }
    episodes = sorted(
        verified_bundle["episodes_by_source_input_file"].values(),
        key=lambda item: item["position"],
    )
    glossary_sources = []
    glossary_source_input_map = {}
    summary_sources = []
    summary_source_input_map = {}
    text_by_filename = {}
    input_characters = 0
    for source_index, episode in enumerate(episodes, start=1):
        source_input_file = episode["source_input_file"]
        plan_episode = plan_by_source[source_input_file]
        for field in (
            "source_input_file",
            "source_sha256",
            "position",
        ):
            if plan_episode[field] != episode[field]:
                raise AssertionError(
                    f"Synthetic plan and bundle disagree on {field}."
                )
        source_bytes = read_verified_ai_edition_bytes(
            str(ai_root),
            plan_episode["source_input_file"],
            plan_episode["source_sha256"],
        )
        source_text = source_bytes.decode("utf-8").replace("\r\n", "\n")
        source_text = source_text.replace("\r", "\n")
        paragraphs = split_paragraphs(source_text)
        glossary_filename = plan_episode["source_file"]
        glossary_sources.append(
            {
                "filename": glossary_filename,
                "tm_key": plan_episode["tm_key"],
                "source_sha256": plan_episode["source_sha256"],
                "included_characters": len(source_text),
                "included_sha256": hashlib.sha256(
                    source_text.encode("utf-8")
                ).hexdigest(),
                "included_paragraph_count": len(paragraphs),
                "source_index": source_index,
                "source_version_id": plan_episode["source_version_id"],
                "source_input_file": source_input_file,
                "chapter_position": plan_episode["position"],
            }
        )
        glossary_source_input_map[glossary_filename] = {
            "source_version_id": plan_episode["source_version_id"],
            "source_input_file": source_input_file,
            "source_sha256": plan_episode["source_sha256"],
        }
        summary_filename = plan_episode["source_file"]
        summary_sources.append(
            {
                "filename": summary_filename,
                "tm_key": plan_episode["tm_key"],
                "source_sha256": plan_episode["source_sha256"],
                "included_characters": len(source_text),
                "included_sha256": hashlib.sha256(
                    source_text.encode("utf-8")
                ).hexdigest(),
                "included_paragraph_count": len(paragraphs),
                "source_index": source_index,
                "source_version_id": plan_episode["source_version_id"],
                "source_input_file": source_input_file,
                "chapter_position": episode["position"],
            }
        )
        summary_source_input_map[summary_filename] = {
            "source_version_id": plan_episode["source_version_id"],
            "source_input_file": source_input_file,
            "source_sha256": plan_episode["source_sha256"],
        }
        text_by_filename[glossary_filename] = source_text
        input_characters += len(source_text)
    return (
        glossary_sources,
        glossary_source_input_map,
        summary_sources,
        summary_source_input_map,
        text_by_filename,
        input_characters,
    )


def _complete_knowledge(project: dict[str, Path], plan: dict) -> dict:
    bundle_report = export_book_bundles(
        source_root=str(project["source_root"]),
        catalog_relative_path="catalog.json",
        human_root=str(project["human_root"]),
        ai_root=str(project["ai_root"]),
        checkpoint_relative_path="source_checkpoint.json",
        manifest_relative_path="source_manifest.json",
        edition_manifest_relative_path="source_editions_manifest.json",
    )
    verified = load_verified_ai_book_bundle(
        source_root=str(project["source_root"]),
        catalog_relative_path="catalog.json",
        checkpoint_relative_path="source_checkpoint.json",
        bundle_set_relative_path=bundle_report["bundle_set_relative_path"],
        human_root=str(project["human_root"]),
        ai_root=str(project["ai_root"]),
        manifest_relative_path="source_manifest.json",
        edition_manifest_relative_path="source_editions_manifest.json",
    )
    bundle_identity = {
        field: verified[field]
        for field in (
            "source_snapshot_id",
            "ai_bundle_id",
            "bundle_set_relative_path",
            "bundle_set_sha256",
            "ai_bundle_relative_path",
            "ai_bundle_sha256",
            "episode_count",
        )
    }
    (
        glossary_sources,
        glossary_source_input_map,
        summary_sources,
        summary_source_input_map,
        text_by_filename,
        input_characters,
    ) = _knowledge_sources(plan, verified, project["ai_root"])
    knowledge_root = project["workspace"] / "Knowledge"
    knowledge_root.mkdir(parents=True, exist_ok=True)
    glossary = {"Synthetic": "合成词条"}
    glossary_evidence = []
    for source_term in glossary:
        occurrences = []
        for filename, source_text in text_by_filename.items():
            indices = [
                index
                for index, paragraph in enumerate(
                    split_paragraphs(source_text),
                    start=1,
                )
                if source_term in paragraph
            ]
            if indices:
                occurrences.append(
                    {"chapter": filename, "paragraph_indices": indices}
                )
        glossary_evidence.append(
            {"src": source_term, "occurrences": occurrences}
        )

    coverage = {
        "scope": "all_configured_chapters",
        "complete_for_configured_chapters": True,
        "configured_chapter_count": len(glossary_sources),
        "included_chapter_count": len(glossary_sources),
        "input_characters": input_characters,
        "input_character_limit": max(1, input_characters),
    }
    _write_json(knowledge_root / "Glossary_draft.json", glossary)
    shared_provenance = {
        "schema_version": 1,
        "artifact_status": "complete",
        "producer": {
            "script": "synthetic-windows-api-translation-fixture",
            "provider_id": "synthetic-fixture",
            "model": "fixture-v1",
        },
        "source_files": glossary_sources,
        "glossary_evidence": glossary_evidence,
        "summary_source_chapters": [
            source["filename"] for source in glossary_sources
        ],
        "input_coverage": coverage,
        "book_bundle": bundle_identity,
    }
    _write_json(
        knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json",
        shared_provenance,
    )
    source_findings = audit_knowledge_provenance(
        shared_provenance,
        str(project["source_root"]),
        "source_editions_manifest.json",
        source_input_root=str(project["ai_root"]),
        source_input_map=glossary_source_input_map,
    )
    if not source_findings or any(
        item["status"] != "verified" for item in source_findings
    ):
        raise AssertionError(
            f"Synthetic knowledge source provenance did not verify: {source_findings}"
        )
    glossary_template = create_knowledge_review_template(
        str(knowledge_root),
        "glossary-review.json",
    )
    _complete_review_receipt(
        knowledge_root / glossary_template["output"],
        json.loads(
            (knowledge_root / glossary_template["output"]).read_text(
                encoding="utf-8"
            )
        ),
    )
    apply_knowledge_review(
        str(knowledge_root),
        str(project["source_root"]),
        "source_editions_manifest.json",
        glossary_template["output"],
        "Glossary_reviewed.json",
        source_input_root=str(project["ai_root"]),
        source_input_map=glossary_source_input_map,
        expected_book_bundle=bundle_identity,
        require_full_book_coverage=True,
    )

    full_summary_provenance = {
        "schema_version": 1,
        "artifact_status": "complete",
        "producer": shared_provenance["producer"],
        "source_files": summary_sources,
        "summary_source_chapters": [
            source["filename"] for source in summary_sources
        ],
        "input_coverage": coverage,
        "book_bundle": bundle_identity,
    }
    _publish_summary_fixture(
        knowledge_root,
        str(project["source_root"]),
        str(project["ai_root"]),
        "STORY_SUMMARY_draft.md",
        "Synthetic whole-book summary.",
        full_summary_provenance,
        "source_editions_manifest.json",
        summary_source_input_map,
    )

    episode = plan["episodes"][0]
    source = next(
        item
        for item in summary_sources
        if item["filename"] == episode["source_file"]
    )
    source_version_key = hashlib.sha256(
        episode["source_version_id"].encode("utf-8")
    ).hexdigest()[:16]
    bundle_key = bundle_identity["bundle_set_sha256"][:16]
    chapter_knowledge_root = (
        knowledge_root
        / "ChapterDrafts"
        / (
            f"episode-{episode['position']:04d}-{episode['episode_id']}-"
            f"{source_version_key}-bundle-{bundle_key}"
        )
    )
    local_provenance = {
        "schema_version": 1,
        "artifact_status": "complete",
        "source_files": [source],
        "summary_source_chapters": [source["filename"]],
        "input_coverage": {
            "scope": "selected_chapter",
            "complete_for_configured_chapters": False,
            "configured_chapter_count": len(summary_sources),
            "included_chapter_count": 1,
            "input_characters": source["included_characters"],
            "input_character_limit": max(
                1,
                source["included_characters"],
            ),
        },
        "book_bundle": bundle_identity,
        "chapter_local": {
            "episode_id": episode["episode_id"],
            "position": episode["position"],
            "source_file": episode["source_file"],
            "source_version_id": episode["source_version_id"],
            "source_input_file": episode["source_input_file"],
            "source_sha256": episode["source_sha256"],
        },
    }
    _publish_summary_fixture(
        chapter_knowledge_root,
        str(project["source_root"]),
        str(project["ai_root"]),
        "STORY_SUMMARY_draft.md",
        "Synthetic chapter context.",
        local_provenance,
        "source_editions_manifest.json",
        summary_source_input_map,
    )

    _write_json(
        project["workspace"] / "workflow_paths.json",
        {
            "schema_version": 1,
            "output_dir": "translations",
            "human_edition_root": "human",
        },
    )
    _write_json(
        project["workspace"] / "translation-config.json",
        {
            "WORKSPACE_DIR": str(project["workspace"]),
            "INFO_PATH": str(knowledge_root / "作品基本信息.json"),
            "GLOSSARY_PATH": str(knowledge_root / "Glossary_reviewed.json"),
            "GUIDELINES_PATH": str(knowledge_root / "guidelines.txt"),
            "STORY_SUMMARY_PATH": str(
                knowledge_root / "STORY_SUMMARY_reviewed.json"
            ),
            "TM_PATH": str(knowledge_root / "translation_memory.json"),
        },
    )
    (knowledge_root / "作品基本信息.json").write_text(
        '{"title":"Synthetic translation fixture"}\n',
        encoding="utf-8",
    )
    (knowledge_root / "guidelines.txt").write_text(
        "Synthetic fixture only.\n",
        encoding="utf-8",
    )
    _write_json(knowledge_root / "translation_memory.json", {"chapters": {}})
    return bundle_identity


def _publish_summary_fixture(
    knowledge_root: Path,
    source_root: str,
    ai_root: str,
    draft_name: str,
    summary_text: str,
    provenance: dict,
    manifest_relative_path: str,
    source_input_map: dict,
) -> None:
    knowledge_root.mkdir(parents=True, exist_ok=True)
    (knowledge_root / draft_name).write_text(
        summary_text + "\n",
        encoding="utf-8",
    )
    _write_json(
        knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json",
        provenance,
    )
    receipt = create_summary_review_template(
        str(knowledge_root),
        "summary-review.json",
    )
    receipt_path = knowledge_root / receipt["output"]
    _complete_review_receipt(
        receipt_path,
        json.loads(receipt_path.read_text(encoding="utf-8")),
    )
    publish_reviewed_summary(
        str(knowledge_root),
        source_root,
        manifest_relative_path,
        receipt["output"],
        "STORY_SUMMARY_reviewed.json",
        source_input_root=ai_root,
        source_input_map=source_input_map,
    )


class _ProviderHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        try:
            payload = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_error(400)
            return
        self.server.requests.append(
            (self.path, self.headers.get("Authorization"), payload)
        )
        if self.path == "/v1/chat/completions":
            messages = payload.get("messages", [])
            prompt = messages[-1].get("content", "") if messages else ""
            if "请分析以下日文小说段落" in prompt:
                response = _mock_stage_response(prompt, "annotation")
            elif "请检查以下段落翻译" in prompt:
                response = _mock_stage_response(prompt, "proofread")
            elif "请润色以下翻译" in prompt:
                response = _mock_stage_response(prompt, "polish")
            else:
                response = _mock_stage_response(
                    prompt,
                    "translation",
                    "【初译】",
                )
            result = {
                "id": "synthetic-chat-response",
                "object": "chat.completion",
                "created": 1,
                "model": payload.get("model", ""),
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(
                                response,
                                ensure_ascii=False,
                            ),
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 16,
                    "completion_tokens": 8,
                    "total_tokens": 24,
                },
            }
        elif self.path == "/v1/embeddings":
            items = payload.get("input", [])
            result = {
                "object": "list",
                "model": payload.get("model", ""),
                "data": [
                    {
                        "object": "embedding",
                        "index": index,
                        "embedding": [0.25] * 8,
                    }
                    for index, _ in enumerate(items)
                ],
            }
        else:
            self.send_error(404)
            return
        response_bytes = json.dumps(result).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response_bytes)))
        self.end_headers()
        self.wfile.write(response_bytes)

    def log_message(self, _format, *_args):
        return


def _start_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _ProviderHandler)
    server.requests = []
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def _install_synthetic_source_adapter(workspace: Path) -> Path:
    bootstrap_root = workspace / "python-bootstrap"
    bootstrap_root.mkdir()
    (bootstrap_root / "sitecustomize.py").write_text(
        """
import os

if os.environ.get("TRANSLATORAI_WINDOWS_TTY_SMOKE") == "1":
    from pathlib import Path

    import kakuyomu_page_source
    from source_ingestion import EpisodeMetadata, LocalEpisodeFile, LocalFileAdapter

    def synthetic_adapter(work_id, episodes, **_kwargs):
        input_root = Path(os.environ["TRANSLATORAI_WINDOWS_TTY_SMOKE_INPUT"])
        local_episodes = [
            LocalEpisodeFile(
                EpisodeMetadata(
                    item.metadata.episode_id,
                    item.metadata.title,
                    item.metadata.position,
                    item.page_url,
                ),
                f"{item.metadata.episode_id}.txt",
            )
            for item in episodes
        ]
        return LocalFileAdapter(input_root, local_episodes)

    kakuyomu_page_source.KakuyomuPageAdapter = synthetic_adapter
""".lstrip(),
        encoding="ascii",
    )
    return bootstrap_root


def _cleanup_saved_credentials(profile_path: Path) -> None:
    if not profile_path.is_file():
        return
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    entries = list(profile.get("pool", {}).values())
    if isinstance(profile.get("embedding"), dict):
        entries.append(profile["embedding"])
    references = []
    for entry in entries:
        reference = entry.get("credential_ref")
        if not isinstance(reference, str) or not re.fullmatch(
            r"TranslatorAI/(?:API|Embedding)/[0-9a-f]{32}",
            reference,
        ):
            raise RuntimeError(
                "The isolated profile contains an unexpected credential reference."
            )
        references.append(reference)
    clear_profile(path=profile_path)
    for reference in references:
        try:
            read_secret(reference)
        except CredentialStoreError:
            continue
        raise RuntimeError(
            "A synthetic Credential Manager target remains after cleanup: "
            f"{reference}"
        )
    if profile_path.exists():
        raise RuntimeError("The isolated API profile remains after cleanup.")


def _verify_saved_profile(profile_path: Path, endpoint: str) -> None:
    if not profile_path.is_file():
        raise AssertionError("The saved API profile was not created.")
    profile_text = profile_path.read_text(encoding="utf-8")
    profile = json.loads(profile_text)
    if profile.get("version") != 12:
        raise AssertionError("The saved profile is not schema v12.")
    for secret in (
        "synthetic-unified-session-key",
        "synthetic-embedding-key",
    ):
        if secret in profile_text:
            raise AssertionError("A synthetic API key leaked into the profile.")

    settings = load_profile(
        validate_provider_base_url,
        path=profile_path,
    )
    pool, assignments, fallback, grants, keys, embedding = settings
    if pool != {
        "main": {
            "base_url": endpoint,
            "model": "synthetic-chat-model",
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Test Producer",
            "model_origin_evidence": "Synthetic fixture only",
            "model_origin_verified_at": "2026-11-24",
            "protocol": "openai-compatible-chat",
        }
    }:
        raise AssertionError("The saved Chat route did not reload as configured.")
    if assignments != {
        role: "main"
        for role in (
            "ANNOTATION_MODEL",
            "KNOWLEDGE_MODEL",
            "KNOWLEDGE_REVIEW_MODEL",
            "METADATA_TRANSLATION_MODEL",
            "INITIAL_MODEL",
            "PROOFREAD_MODEL",
            "REWORK_MODEL",
            "REFLECTION_MODEL",
            "STYLE_MODEL",
        )
    } or fallback:
        raise AssertionError("The saved API role assignments did not reload.")
    if "pool-main" not in grants or not {
        "source_text",
        "translation_text",
        "book_knowledge",
    }.issubset(grants["pool-main"]):
        raise AssertionError("The saved API grants did not reload.")
    if keys != {"main": "synthetic-unified-session-key"}:
        raise AssertionError("The saved API profile did not reload its Key.")
    if embedding != {
        "provider": "synthetic-embedding",
        "protocol": "openai-compatible",
        "base_url": endpoint,
        "model": "synthetic-embedding-model",
        "grants": ["source_text"],
        "model_origin_class": "overseas",
        "model_producer": "Synthetic Test Producer",
        "model_origin_evidence": "Synthetic fixture only",
        "model_origin_verified_at": "2026-11-24",
        "api_key": "synthetic-embedding-key",
    }:
        raise AssertionError(
            "The saved embedding route or its Key did not reload as configured."
        )


def _check_result(
    project: dict[str, Path],
    server,
    profile_path: Path,
    *,
    save_profile: bool,
    allow_published: bool = False,
) -> tuple[Path, Path, bool]:
    registry_path = capability_registry_path(profile_path)
    if registry_path.exists():
        raise AssertionError("The smoke test unexpectedly created a capability registry.")
    if save_profile:
        _verify_saved_profile(
            profile_path,
            f"http://127.0.0.1:{server.server_port}/v1",
        )
    elif profile_path.exists():
        raise AssertionError("Temporary API setup unexpectedly persisted a profile.")

    config_text = (
        project["workspace"] / "translation-config.json"
    ).read_text(encoding="utf-8")
    if "synthetic-unified-session-key" in config_text or (
        "synthetic-embedding-key" in config_text
    ):
        raise AssertionError("Synthetic API key appeared in project config.")

    requests = server.requests
    chat_requests = [
        request
        for request in requests
        if request[0] == "/v1/chat/completions"
    ]
    embedding_requests = [
        request for request in requests if request[0] == "/v1/embeddings"
    ]
    if len(chat_requests) != 4 or len(embedding_requests) != 1:
        raise AssertionError(
            "The workflow did not make the expected four Chat and one embedding calls."
        )
    if len(requests) != len(chat_requests) + len(embedding_requests):
        raise AssertionError("The mock server received an unexpected request path.")
    required_prompts = (
        "请分析以下日文小说段落",
        "请将以下JSON数组中的每一个段落翻译成中文",
        "请检查以下段落翻译",
        "请润色以下翻译",
    )
    prompts = []
    for _, authorization, payload in chat_requests:
        if authorization != "Bearer synthetic-unified-session-key":
            raise AssertionError("A Chat request used an unexpected credential.")
        if payload.get("model") != "synthetic-chat-model":
            raise AssertionError("A Chat request used an unexpected model.")
        messages = payload.get("messages", [])
        prompts.append(
            messages[-1].get("content", "") if messages else ""
        )
    if any(not any(phrase in prompt for prompt in prompts) for phrase in required_prompts):
        raise AssertionError("The request set missed a translation stage.")
    if any("Synthetic body for source verification." not in prompt for prompt in prompts):
        raise AssertionError("A Chat stage did not receive the synthetic source.")

    embedding = embedding_requests[0]
    if embedding[1] != "Bearer synthetic-embedding-key":
        raise AssertionError("The embedding request used an unexpected credential.")
    embedding_payload = embedding[2]
    if (
        embedding_payload.get("model") != "synthetic-embedding-model"
        or "Synthetic body for source verification."
        not in json.dumps(embedding_payload, ensure_ascii=False)
    ):
        raise AssertionError("The embedding request contract was unexpected.")

    manifests = list((project["workspace"] / "Workflow" / "Runs").glob("*/run.json"))
    if len(manifests) != 1:
        raise AssertionError("The workflow did not create exactly one run manifest.")
    run_dir = manifests[0].parent
    state = json.loads((run_dir / "run_state.json").read_text(encoding="utf-8"))
    manifest = json.loads(manifests[0].read_text(encoding="utf-8"))
    run_status = state.get("status")
    published = run_status == "published"
    if run_status != "review_pending" and not (allow_published and published):
        raise AssertionError("The synthetic run did not stop at review.")
    draft_root = run_dir / manifest["draft_root"]
    draft_path = draft_root / "episode-0001-101.md"
    if (
        not draft_path.is_file()
        or "【润色】" not in draft_path.read_text(encoding="utf-8")
    ):
        raise AssertionError("The workflow did not create a polished run draft.")
    if published:
        _verify_published_result(project, run_dir, draft_path)
    elif any((project["translation_root"]).iterdir()):
        raise AssertionError("The workflow wrote to the publication directory.")
    tm = json.loads(
        (project["workspace"] / "Knowledge" / "translation_memory.json").read_text(
            encoding="utf-8"
        )
    )
    if not any(
        isinstance(pairs, list)
        and len(pairs) == 1
        and isinstance(pairs[0].get("embedding"), list)
        and len(pairs[0]["embedding"]) == 8
        for pairs in tm.get("chapters", {}).values()
    ):
        raise AssertionError("The workflow did not write its embedded TM pair.")
    return run_dir, draft_path, published


def _verify_published_result(
    project: dict[str, Path],
    run_dir: Path,
    draft_path: Path,
) -> None:
    episode_id = "101"
    draft_bytes = draft_path.read_bytes()
    candidate_sha256 = hashlib.sha256(draft_bytes).hexdigest()
    approval_path = (
        run_dir
        / "ReviewApprovals"
        / f"{hashlib.sha256(episode_id.encode('utf-8')).hexdigest()}.json"
    )
    receipt_path = run_dir / "Published" / f"{episode_id}.json"
    published_path = project["translation_root"] / draft_path.name
    snapshot_path = (
        run_dir / "Published" / "ReviewSnapshots" / f"{episode_id}.json"
    )
    if not all(
        path.is_file()
        for path in (
            approval_path,
            published_path,
            receipt_path,
            snapshot_path,
        )
    ):
        raise AssertionError(
            "The approval, published draft, publication receipt, or review "
            "snapshot is missing."
        )
    approval_bytes = approval_path.read_bytes()
    approval = json.loads(approval_bytes.decode("utf-8"))
    expected_checks = {
        name: "pass"
        for name in (
            "fidelity",
            "completeness",
            "terminology",
            "character_voice",
            "continuity",
            "readability",
            "format",
            "sensitive_content",
        )
    }
    if (
        approval.get("decision") != "approved"
        or approval.get("independence_confirmed") is not True
        or approval.get("checks") != expected_checks
        or not str(approval.get("reviewer_id", "")).startswith("synthetic-")
        or approval.get("candidate_sha256") != candidate_sha256
    ):
        raise AssertionError("The synthetic approval receipt did not verify.")

    state = json.loads((run_dir / "run_state.json").read_text(encoding="utf-8"))
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if (
        state.get("status") != "published"
        or published_path.read_bytes() != draft_bytes
        or snapshot_path.read_bytes() != approval_bytes
        or receipt.get("status") != "published"
        or receipt.get("candidate_sha256") != candidate_sha256
        or receipt.get("review_sha256") != hashlib.sha256(approval_bytes).hexdigest()
    ):
        raise AssertionError(
            "The published translation, review snapshot, or receipt did not verify."
        )


def _prepare_epub_candidate_inputs(
    project: dict[str, Path],
    plan: dict,
    draft_path: Path,
) -> dict:
    episode = next(
        item for item in plan["episodes"] if item["episode_id"] == "101"
    )
    published_path = project["translation_root"] / draft_path.name
    published_bytes = published_path.read_bytes()
    chapter_text = published_bytes.decode("utf-8")
    chapter_title_line = next(
        (line.strip() for line in chapter_text.splitlines() if line.strip()),
        "",
    )
    if not chapter_title_line.startswith("# ") or not chapter_title_line[2:]:
        raise AssertionError("The published synthetic chapter has no H1 title.")

    source_manifest_path = project["source_root"] / "source_manifest.json"
    source_manifest_bytes = source_manifest_path.read_bytes()
    source_manifest = load_manifest(source_manifest_path)
    normalized_sources = latest_artifacts_by_kind(
        source_manifest,
        "normalized_source",
    )
    normalized_source = normalized_sources.get(
        source_artifact_id(
            plan["work_id"],
            "normalized_source",
            episode["episode_id"],
        )
    )
    if normalized_source is None:
        raise AssertionError(
            "The synthetic source manifest has no current normalized episode."
        )

    pandoc_version = get_pandoc_version("pandoc")
    catalog_path = project["translation_root"] / "epub-catalog.json"
    catalog = {
        "schema_version": 1,
        "work_id": plan["work_id"],
        "build_id": "synthetic-api-tty-build",
        "expected_pandoc_version": pandoc_version,
        "title": "Synthetic API translation",
        "author": "Synthetic author",
        "language": plan["target_locale"],
        "identifier": "urn:synthetic:api-tty",
        "chapters": [
            {
                "episode_id": episode["episode_id"],
                "position": episode["position"],
                "title": chapter_title_line[2:],
                "translation_path": published_path.relative_to(
                    project["translation_root"]
                ).as_posix(),
                "source_version_id": normalized_source["version_id"],
            }
        ],
    }
    _write_json(catalog_path, catalog)
    return {
        "build_id": catalog["build_id"],
        "catalog_bytes": catalog_path.read_bytes(),
        "catalog_path": catalog_path,
        "chapter_title": catalog["chapters"][0]["title"],
        "episode_id": episode["episode_id"],
        "input_root": project["translation_root"],
        "output_root": project["workspace"] / "EPUBCandidate",
        "pandoc_version": pandoc_version,
        "published_bytes": published_bytes,
        "published_path": published_path,
        "source_manifest_bytes": source_manifest_bytes,
        "source_manifest_path": source_manifest_path,
        "source_version_id": normalized_source["version_id"],
        "work_id": plan["work_id"],
    }


def _verify_epub_candidate(result: dict) -> None:
    build_directory = (
        result["output_root"] / result["work_id"] / result["build_id"]
    )
    epub_path = build_directory / "candidate.epub"
    sidecar_path = build_directory / "build.json"
    if not epub_path.is_file() or not sidecar_path.is_file():
        raise AssertionError("The EPUB candidate or build sidecar is missing.")
    if {item.name for item in build_directory.iterdir()} != {
        "build.json",
        "candidate.epub",
    }:
        raise AssertionError("The EPUB candidate directory has unexpected files.")

    manifest = json.loads(sidecar_path.read_text(encoding="utf-8"))
    epub_bytes = epub_path.read_bytes()
    chapter_digest = hashlib.sha256(result["published_bytes"]).hexdigest()
    epub_digest = hashlib.sha256(epub_bytes).hexdigest()
    expected_validation = {
        "zip_crc": "passed",
        "container_package": "passed",
        "spine_xhtml": "passed",
        "epubcheck": "not_run",
    }
    chapters = manifest.get("chapters")
    chapter = chapters[0] if isinstance(chapters, list) and len(chapters) == 1 else {}
    if (
        manifest.get("artifact_status") != "candidate"
        or manifest.get("quality_gate_status") != "not_evaluated"
        or manifest.get("coverage_scope") != "explicit_episode_selection"
        or manifest.get("work_id") != result["work_id"]
        or manifest.get("build_id") != result["build_id"]
        or manifest.get("source_manifest")
        != {
            "relative_path": "source_manifest.json",
            "content_sha256": hashlib.sha256(
                result["source_manifest_bytes"]
            ).hexdigest(),
        }
        or manifest.get("pandoc", {}).get("version")
        != result["pandoc_version"]
        or chapter.get("episode_id") != result["episode_id"]
        or chapter.get("title") != result["chapter_title"]
        or chapter.get("translation_path")
        != result["published_path"].relative_to(
            result["input_root"]
        ).as_posix()
        or chapter.get("source_version_id") != result["source_version_id"]
        or chapter.get("content_sha256") != chapter_digest
        or chapter.get("content_bytes") != len(result["published_bytes"])
        or manifest.get("epub")
        != {
            "relative_path": "candidate.epub",
            "content_bytes": len(epub_bytes),
            "content_sha256": epub_digest,
        }
        or manifest.get("validation") != expected_validation
        or validate_epub_structure(epub_path) != expected_validation
    ):
        raise AssertionError("The EPUB candidate sidecar did not verify.")

    with zipfile.ZipFile(epub_path) as archive:
        if archive.testzip() is not None:
            raise AssertionError("The EPUB ZIP contains a corrupt member.")
        chapter_headings = []
        for name in archive.namelist():
            if name.lower().endswith(".xhtml"):
                document = ET.fromstring(archive.read(name))
                chapter_headings.extend(
                    "".join(element.itertext()).strip()
                    for element in document.iter()
                    if element.tag.rsplit("}", 1)[-1] == "h1"
                )
    if result["chapter_title"] not in chapter_headings:
        raise AssertionError("The EPUB spine omitted the selected chapter title.")
    if (
        result["catalog_path"].read_bytes() != result["catalog_bytes"]
        or result["published_path"].read_bytes() != result["published_bytes"]
        or result["source_manifest_path"].read_bytes()
        != result["source_manifest_bytes"]
    ):
        raise AssertionError("The EPUB build modified one of its input files.")
    artifact_paths = {
        item.relative_to(result["output_root"]).as_posix()
        for item in result["output_root"].rglob("*")
        if item.is_file()
    }
    if artifact_paths != {
        f"{result['work_id']}/{result['build_id']}/build.json",
        f"{result['work_id']}/{result['build_id']}/candidate.epub",
    }:
        raise AssertionError("The EPUB output root contains unexpected artifacts.")


def main() -> int:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows TTY.")
        return 2
    arguments = sys.argv[1:]
    supported_arguments = {
        "--save-profile",
        "--review-publish",
        "--epub-candidate",
    }
    if (
        len(arguments) > len(supported_arguments)
        or len(arguments) != len(set(arguments))
        or set(arguments) - supported_arguments
        or (
            "--epub-candidate" in arguments
            and "--review-publish" not in arguments
        )
    ):
        print(
            "Usage: run_windows_temporary_api_translation_tui_smoke.py "
            "[--save-profile] [--review-publish [--epub-candidate]]"
        )
        return 2
    if "--save-profile" in arguments and os.name != "nt":
        print("--save-profile requires Windows Credential Manager.")
        return 2
    save_profile = "--save-profile" in arguments
    review_publish = "--review-publish" in arguments
    epub_candidate = "--epub-candidate" in arguments

    with tempfile.TemporaryDirectory(
        prefix="translatorai-temporary-api-translation-"
    ) as temporary:
        workspace = Path(temporary)
        project = _create_synthetic_project(workspace)
        project["input_root"] = workspace / "input"
        project["workspace"] = workspace
        project["human_root"] = workspace / "human"
        project["translation_root"] = workspace / "translations"
        plan = _prepare_approved_plan(project)
        _complete_knowledge(project, plan)

        local_app_data = workspace / "local-app-data"
        local_app_data.mkdir()
        profile_path = local_app_data / "TranslatorAI" / "api-pool.json"
        review_policy_path = workspace / "synthetic-review-policy.json"
        _write_json(
            review_policy_path,
            {
                "schema_version": 1,
                "policy_id": "synthetic-windows-tty-review",
                "revision": 1,
                "issue_codes": [
                    {
                        "code": "omission",
                        "stages": ["fidelity"],
                        "definition": "Synthetic fidelity issue.",
                    }
                ],
            },
        )
        server, thread = _start_server()
        environment = os.environ.copy()
        environment["LOCALAPPDATA"] = str(local_app_data)
        environment["TRANSLATORAI_WINDOWS_TTY_SMOKE"] = "1"
        environment["TRANSLATORAI_WINDOWS_TTY_SMOKE_INPUT"] = str(
            project["input_root"]
        )
        bootstrap_root = _install_synthetic_source_adapter(workspace)
        existing_pythonpath = environment.get("PYTHONPATH")
        environment["PYTHONPATH"] = os.pathsep.join(
            item
            for item in (str(bootstrap_root), str(ROOT), existing_pythonpath)
            if item
        )
        for name in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
        ):
            environment.pop(name, None)
        endpoint = f"http://127.0.0.1:{server.server_port}/v1"
        print("Synthetic project, plan, review receipts, and knowledge are ready.")
        print(f"Workspace: {workspace}")
        print(f"Source root: {project['source_root']}")
        print(f"Translation output root: {project['translation_root']}")
        print(f"AI edition: {project['ai_root']}")
        print(f"Translation config: {workspace / 'translation-config.json'}")
        print(f"Approval receipt: {project['receipt']}")
        print(f"Loopback endpoint: {endpoint}")
        print(
            "At the API-origin prompts, use overseas only as a synthetic "
            "authorized-route fixture; the endpoint is loopback and no real "
            "provider is involved."
        )
        instruction = (
            "Choose /api, configure main and all six roles, authorize the "
            "displayed categories, configure OpenAI-compatible embedding, "
            "skip endpoint probing, "
            + (
                "save the profile, continue to the "
                if save_profile
                else "decline profile saving, continue to the "
            )
            + "workflow menu, and choose /translation-run. Enter the printed "
            "source root, catalog path `catalog.json` relative to that root, "
            "printed translation root, AI edition root, translation config, "
            "and approval receipt in that order. Accept the two default "
            "manifest names; leave optional checkpoint and run ID blank. "
            + (
                "Confirm the per-run HTTP warning for the displayed "
                "127.0.0.1 endpoint and the final synthetic request. "
                if save_profile
                else "Confirm only the final displayed synthetic request. "
            )
            + "After the "
            "run completes, enter /quit or choose the displayed 43. 退出 "
            "item to close this CLI session."
        )
        print(instruction)
        try:
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "run_translator.py"),
                    "--line-mode",
                ],
                cwd=ROOT,
                env=environment,
                check=False,
                shell=False,
            )
            if result.returncode:
                return result.returncode
            run_dir, draft_path, published = _check_result(
                project,
                server,
                profile_path,
                save_profile=save_profile,
                allow_published=review_publish,
            )
            if review_publish and not published:
                episode_id = "101"
                candidate_sha256 = hashlib.sha256(
                    draft_path.read_bytes()
                ).hexdigest()
                print("\nSynthetic review/publish fixture is ready.")
                print(f"Run directory: {run_dir}")
                print(f"Episode ID: {episode_id}")
                print(f"Review policy: {review_policy_path}")
                print(f"Candidate SHA-256: {candidate_sha256}")
                print(
                    "In this second CLI session, every reviewer label, pass "
                    "verdict, and independence answer is a synthetic test "
                    "fixture, not a human semantic review or real approval. "
                    "Choose /translation-review-record and enter the printed "
                    "run directory, episode ID 101, the printed policy path, "
                    "the printed candidate SHA-256, reviewer label "
                    "`synthetic-stage-review-fixture`, timestamp "
                    "`2026-11-24T01:00:00Z`, leave candidate path blank, "
                    "accept the default rework count, enter pass for fidelity, "
                    "fluency, and style, then yes. Run "
                    "/translation-review-prepare with the run directory "
                    "blank, episode ID 101, and yes. Then choose "
                    "/translation-review-finalize; leave the run directory "
                    "blank, enter episode ID 101, reviewer label "
                    "`synthetic-independent-checklist-fixture`, timestamp "
                    "`2026-11-24T01:01:00Z`, answer yes to the fixture "
                    "independence prompt, enter pass for all eight checks, "
                    "then yes. Finally choose /translation-publish, leave "
                    "run directory and review path blank, enter episode ID "
                    "101, then yes. "
                    + (
                        "After publication, enter /quit to exit this session; "
                        "a separate session will build the EPUB candidate. "
                        if epub_candidate
                        else "Enter /quit to exit the CLI."
                    )
                )
                review_result = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "run_translator.py"),
                        "--line-mode",
                    ],
                    cwd=ROOT,
                    env=environment,
                    check=False,
                    shell=False,
                )
                if review_result.returncode:
                    return review_result.returncode
                _verify_published_result(project, run_dir, draft_path)
                if len(server.requests) != 5:
                    raise AssertionError(
                        "Review and publish unexpectedly called the API endpoint."
                    )
                if epub_candidate:
                    epub_inputs = _prepare_epub_candidate_inputs(
                        project,
                        plan,
                        draft_path,
                    )
                    print("\nPublished synthetic translation is ready for EPUB.")
                    print(f"Translation input root: {epub_inputs['input_root']}")
                    print("EPUB catalog path: epub-catalog.json")
                    print(f"Source root: {project['source_root']}")
                    print(f"EPUB output root: {epub_inputs['output_root']}")
                    print(
                        "In a third CLI session, choose /epub-candidate, enter "
                        "the printed translation input root, catalog path "
                        "`epub-catalog.json`, printed source root, accept the "
                        "default source manifest, enter the printed output "
                        "root, then accept the Pandoc and all resource-limit "
                        "defaults. Confirm the candidate build, then enter "
                        "/quit."
                    )
                    epub_result = subprocess.run(
                        [
                            sys.executable,
                            str(ROOT / "run_translator.py"),
                            "--line-mode",
                        ],
                        cwd=ROOT,
                        env=environment,
                        check=False,
                        shell=False,
                    )
                    if epub_result.returncode:
                        return epub_result.returncode
                    _verify_epub_candidate(epub_inputs)
                    if len(server.requests) != 5:
                        raise AssertionError(
                            "EPUB candidate construction unexpectedly called "
                            "the API endpoint."
                        )
        finally:
            try:
                _cleanup_saved_credentials(profile_path)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)
        print(
            "Windows temporary API translation TTY smoke passed: four "
            "loopback Chat stages, one embedding call, a review-pending "
            "draft, and TM update, "
            + (
                "saved profile and Windows Credential Manager cleanup."
                if save_profile
                else "and no saved profile."
            )
        )
        if review_publish:
            print(
                "The synthetic review TTY also passed: stage "
                "decision, eight-check approval, byte-matched publication, "
                "review snapshot, and publication receipt."
            )
        if epub_candidate:
            print(
                "The Windows EPUB candidate TTY also passed: one published "
                "synthetic chapter, source-manifest lineage, unchanged input "
                "bytes, and verified Pandoc/ZIP structure."
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
