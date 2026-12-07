import asyncio
import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from argparse import Namespace

from pipeline import Config
from knowledge_batching import synthesis_candidate_batch_limit
from scripts import auto_extract_knowledge
from source_ingestion import source_artifact_id


def make_client(response_text):
    client = SimpleNamespace()
    client.chat = SimpleNamespace()
    client.chat.completions = SimpleNamespace()
    client.chat.completions.create = AsyncMock(
        return_value=SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=response_text)
                )
            ]
        )
    )
    return client


class CharacterTokenizer:
    def encode(self, text):
        return SimpleNamespace(ids=list(text))


class TestKnowledgeExtractionUnit(unittest.TestCase):
    def test_provider_json_parser_accepts_plain_and_fenced_json(self):
        expected = {"summary_claims": [], "glossary": []}
        payload = json.dumps(expected)

        self.assertEqual(
            auto_extract_knowledge._parse_provider_json_response(payload),
            expected,
        )
        self.assertEqual(
            auto_extract_knowledge._parse_provider_json_response(
                f"```json\n{payload}\n```"
            ),
            expected,
        )

    def test_provider_json_parser_rejects_text_outside_fence(self):
        with self.assertRaises(json.JSONDecodeError):
            auto_extract_knowledge._parse_provider_json_response(
                'Here is the result:\n```json\n{"summary_claims":[]}\n```'
            )

    def test_evidence_ids_normalize_only_unique_in_batch_numeric_matches(self):
        paragraph = auto_extract_knowledge.SourceParagraph(
            source_id="C0001P00001",
            filename="chapter.md",
            paragraph_index=1,
            text="Synthetic paragraph.",
        )
        paragraphs = {"C0001P00001": paragraph}

        self.assertEqual(
            auto_extract_knowledge._validate_evidence_ids(
                ["C1P1"], paragraphs, "summary evidence"
            ),
            [
                {
                    "source_id": "C0001P00001",
                    "filename": "chapter.md",
                    "paragraph_index": 1,
                }
            ],
        )
        with self.assertRaisesRegex(ValueError, "invalid summary evidence"):
            auto_extract_knowledge._validate_evidence_ids(
                ["C1P2"], paragraphs, "summary evidence"
            )
        with self.assertRaisesRegex(ValueError, "invalid summary evidence"):
            auto_extract_knowledge._validate_evidence_ids(
                ["C1P1", "C0001P00001"],
                paragraphs,
                "summary evidence",
            )

    def test_evidence_id_ranges_expand_only_bounded_current_batch_spans(self):
        paragraphs = {
            f"C0001P{index:05d}": auto_extract_knowledge.SourceParagraph(
                source_id=f"C0001P{index:05d}",
                filename="chapter.md",
                paragraph_index=index,
                text=f"Synthetic paragraph {index}.",
            )
            for index in range(1, 4)
        }

        evidence = auto_extract_knowledge._validate_evidence_ids(
            ["C0001P00001-C0001P00003"],
            paragraphs,
            "summary evidence",
        )
        self.assertEqual(
            [item["source_id"] for item in evidence],
            ["C0001P00001", "C0001P00002", "C0001P00003"],
        )
        for invalid_range in (
            "C0001P00001-C0002P00001",
            "C0001P00001-C0001P00004",
            "C0001P00003-C0001P00001",
            "C0001P00001-C0001P00051",
        ):
            with self.subTest(invalid_range=invalid_range):
                with self.assertRaisesRegex(
                    ValueError,
                    "invalid summary evidence",
                ):
                    auto_extract_knowledge._validate_evidence_ids(
                        [invalid_range],
                        paragraphs,
                        "summary evidence",
                    )

    def test_evidence_ranges_expand_to_shared_limit_and_reject_larger_spans(self):
        paragraphs = {
            f"C0001P{index:05d}": auto_extract_knowledge.SourceParagraph(
                source_id=f"C0001P{index:05d}",
                filename="chapter.md",
                paragraph_index=index,
                text=f"Synthetic paragraph {index}.",
            )
            for index in range(1, 102)
        }

        evidence = auto_extract_knowledge._validate_evidence_ids(
            ["C0001P00001-C0001P00100"],
            paragraphs,
            "summary evidence",
        )
        self.assertEqual(len(evidence), 100)
        self.assertEqual(evidence[-1]["source_id"], "C0001P00100")
        with self.assertRaisesRegex(ValueError, "invalid summary evidence"):
            auto_extract_knowledge._validate_evidence_ids(
                ["C0001P00001-C0001P00101"],
                paragraphs,
                "summary evidence",
            )

    def test_evidence_id_lists_use_the_shared_item_limit(self):
        paragraphs = {
            f"C0001P{index:05d}": auto_extract_knowledge.SourceParagraph(
                source_id=f"C0001P{index:05d}",
                filename="chapter.md",
                paragraph_index=index,
                text=f"Synthetic paragraph {index}.",
            )
            for index in range(1, 102)
        }
        evidence_ids = list(paragraphs)

        evidence = auto_extract_knowledge._validate_evidence_ids(
            evidence_ids[:59], paragraphs, "summary evidence"
        )
        self.assertEqual(len(evidence), 59)
        self.assertEqual(evidence[-1]["source_id"], "C0001P00059")
        with self.assertRaisesRegex(ValueError, "invalid summary evidence"):
            auto_extract_knowledge._validate_evidence_ids(
                evidence_ids, paragraphs, "summary evidence"
            )

    def test_full_book_batch_records_unreferenced_glossary_as_excluded(self):
        paragraphs = [
            auto_extract_knowledge.SourceParagraph(
                source_id="C0001P00001",
                filename="chapter.md",
                paragraph_index=1,
                text="Synthetic opening paragraph.",
            ),
            auto_extract_knowledge.SourceParagraph(
                source_id="C0001P00002",
                filename="chapter.md",
                paragraph_index=2,
                text="Synthetic closing paragraph.",
            ),
        ]
        response = {
            "glossary": [
                {
                    "src": "Unsupported synthetic term",
                    "dst": "Unsupported translation",
                    "info": "Synthetic candidate",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "summary_claims": [
                {
                    "text": "Synthetic summary claim.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "worldbuilding_claims": [],
            "narrative_voice_claims": [],
        }

        validated = auto_extract_knowledge._validate_full_book_batch_result(
            response,
            paragraphs,
            1,
        )

        self.assertEqual(validated["glossary"], [])
        self.assertEqual(len(validated["excluded_candidates"]), 1)
        excluded = validated["excluded_candidates"][0]
        self.assertEqual(excluded["batch_id"], "B0001")
        self.assertEqual(
            excluded["rejection_code"],
            "term_absent_from_cited_evidence",
        )
        self.assertEqual(
            excluded["evidence"][0]["source_id"],
            "C0001P00001",
        )
        self.assertEqual(len(validated["claim_evidence"]), 1)

    def test_safe_exception_type_excludes_exception_text_and_unusual_names(self):
        class SyntheticProviderFailure(Exception):
            pass

        error = SyntheticProviderFailure("private source and credential marker")
        self.assertEqual(
            auto_extract_knowledge._safe_exception_type(error),
            "SyntheticProviderFailure",
        )
        self.assertNotIn(
            "credential marker",
            auto_extract_knowledge._safe_exception_type(error),
        )

        unusual_error = type(
            "Synthetic Error with secret",
            (Exception,),
            {},
        )("private details")
        self.assertEqual(
            auto_extract_knowledge._safe_exception_type(unusual_error),
            "UnknownError",
        )

    def test_safe_exception_location_contains_frames_not_exception_text(self):
        def synthetic_failure():
            raise RuntimeError("private source and credential marker")

        try:
            synthetic_failure()
        except RuntimeError as error:
            location = auto_extract_knowledge._safe_exception_location(error)

        self.assertIn("synthetic_failure", location)
        self.assertNotIn("private source", location)
        self.assertNotIn("credential marker", location)

    def setUp(self):
        origin_patch = patch(
            "api_pool.model_origin_class_for_provider",
            return_value="overseas",
        )
        origin_patch.start()
        self.addCleanup(origin_patch.stop)
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.raw_dir = self.root / "raw"
        self.output_dir = self.root / "Knowledge"
        base_url_patch = patch.object(
            Config, "DEEPSEEK_BASE_URL", "http://127.0.0.1:6006/v1"
        )
        base_url_patch.start()
        self.addCleanup(base_url_patch.stop)
        mock_port_patch = patch.dict(os.environ, {"MOCK_SERVER_PORT": ""})
        mock_port_patch.start()
        self.addCleanup(mock_port_patch.stop)
        self.raw_dir.mkdir()
        (self.raw_dir / "第1話.md").write_text(
            "サンプル語はテスト用語です。\n\n第二段落です。",
            encoding="utf-8",
        )
        self.full_book_budget = {
            "tokenizer_json": "synthetic-tokenizer.json",
            "context_window_tokens": 100000,
            "max_output_tokens": 2048,
            "safety_margin_tokens": 512,
            "message_overhead_tokens": 128,
            "max_provider_calls": 100,
        }
        tokenizer_patch = patch(
            "scripts.auto_extract_knowledge.load_tokenizer_json",
            return_value=(CharacterTokenizer(), "a" * 64),
        )
        tokenizer_patch.start()
        self.addCleanup(tokenizer_patch.stop)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _chapter_local_bundle_fixture(self):
        source_root = self.root / "SourceArchive"
        ai_root = self.root / "RAWs_AI"
        source_root.mkdir()
        ai_root.mkdir()
        (source_root / "source_manifest.json").write_text(
            "{}", encoding="utf-8"
        )
        source_rows = [
            (
                "editions/ai-efficient-v1/episode-1.md",
                "episodes/episode-1.md",
                "ai-version-1",
                "episode-one",
                1,
                "First chapter must stay out of the prompt.",
            ),
            (
                "editions/ai-efficient-v1/episode-2.md",
                "episodes/episode-2.md",
                "ai-version-2",
                "episode-two",
                2,
                "Selected second chapter paragraph.",
            ),
        ]
        chapters = []
        episodes = {}
        artifacts = []
        for raw_file, input_file, version_id, episode_id, position, text in source_rows:
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            chapters.append(
                SimpleNamespace(
                    raw_file=raw_file,
                    source_input_file=input_file,
                    source_version_id=version_id,
                    source_sha256=digest,
                    source_edition_sha256=digest,
                    chapter_position=position,
                    tm_key=f"episode-{position}",
                )
            )
            episodes[input_file] = {
                "source_input_file": input_file,
                "source_file": raw_file,
                "source_version_id": f"raw-version-{position}",
                "source_edition_version_id": version_id,
                "source_sha256": digest,
                "source_edition_sha256": digest,
                "position": position,
                "episode_id": episode_id,
                "source_text": text,
            }
            artifacts.append(
                {
                    "version_id": version_id,
                    "kind": "normalized_source",
                    "relative_path": raw_file,
                    "content_sha256": digest,
                }
            )

        bundle = {
            "status": "verified",
            "source_snapshot_id": "source-v1-" + "a" * 64,
            "ai_bundle_id": "ai-v1-" + "b" * 64,
            "bundle_set_relative_path": "collections/set/bundle-set.json",
            "bundle_set_sha256": "c" * 64,
            "ai_bundle_relative_path": "collections/ai/book.json",
            "ai_bundle_sha256": "d" * 64,
            "episode_count": len(episodes),
            "episodes_by_source_input_file": episodes,
        }
        return source_root, ai_root, chapters, bundle, {"artifacts": artifacts}

    def _enable_synthetic_verified_book_bundle(self, source_rows=None):
        if source_rows is None:
            source_rows = []
            for path in sorted(self.raw_dir.glob("*.md")):
                source_rows.append(
                    (path.name, path.read_text(encoding="utf-8"))
                )
        source_manifest = self.raw_dir / "source_manifest.json"
        source_manifest.write_text("{}", encoding="utf-8")
        ai_root = self.root / "RAWs_AI_SyntheticBundle"
        ai_root.mkdir(exist_ok=True)
        chapters = []
        episodes = {}
        artifacts = []
        chapter_map = []
        for position, (raw_file, text) in enumerate(source_rows, start=1):
            input_file = f"episodes/episode-{position}.md"
            version_id = f"ai-version-{position}"
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            episode_id = f"episode-{position}"
            chapters.append(
                SimpleNamespace(
                    raw_file=raw_file,
                    source_input_file=input_file,
                    source_version_id=version_id,
                    source_sha256=digest,
                    source_edition_sha256=digest,
                    chapter_position=position,
                    tm_key=f"episode-{position}",
                )
            )
            chapter_map.append(
                {
                    "raw_file": raw_file,
                    "source_input_file": input_file,
                    "source_sha256": digest,
                    "source_version_id": version_id,
                    "chapter_position": position,
                }
            )
            episodes[input_file] = {
                "source_input_file": input_file,
                "source_file": raw_file,
                "source_version_id": f"raw-version-{position}",
                "source_edition_version_id": version_id,
                "source_sha256": digest,
                "source_edition_sha256": digest,
                "position": position,
                "episode_id": episode_id,
                "source_text": text,
            }
            artifacts.append(
                {
                    "version_id": version_id,
                    "kind": "normalized_source",
                    "relative_path": raw_file,
                    "content_sha256": digest,
                }
            )
        bundle = {
            "status": "verified",
            "source_snapshot_id": "source-v1-" + "a" * 64,
            "ai_bundle_id": "ai-v1-" + "b" * 64,
            "bundle_set_relative_path": "collections/set/bundle-set.json",
            "bundle_set_sha256": "c" * 64,
            "ai_bundle_relative_path": "collections/ai/book.json",
            "ai_bundle_sha256": "d" * 64,
            "episode_count": len(episodes),
            "episodes_by_source_input_file": episodes,
        }
        stack = ExitStack()
        stack.enter_context(patch.object(Config, "CHAPTER_MAP", chapter_map))
        stack.enter_context(
            patch.object(Config, "OUTPUT_DIR", str(self.root / "translations"))
        )
        stack.enter_context(
            patch.object(Config, "SOURCE_MANIFEST_PATH", "source_manifest.json")
        )
        stack.enter_context(patch.object(Config, "AI_EDITION_ROOT", str(ai_root)))
        stack.enter_context(
            patch(
                "scripts.auto_extract_knowledge.get_chapter_specs",
                return_value=chapters,
            )
        )
        stack.enter_context(
            patch(
                "scripts.auto_extract_knowledge.load_manifest",
                return_value={"artifacts": artifacts},
            )
        )
        stack.enter_context(
            patch(
                "scripts.auto_extract_knowledge.load_verified_ai_book_bundle",
                return_value=bundle,
            )
        )
        self.addCleanup(stack.close)
        return chapters, bundle

    def test_knowledge_provenance_records_source_version_id(self):
        content = "Synthetic source paragraph."
        sample_text = f"\n\n--- source.md ---\n\n{content}"
        content_start = sample_text.index(content)
        provenance = auto_extract_knowledge._build_provenance_manifest(
            [
                {
                    "filename": "source.md",
                    "tm_key": "Volume1/source.md",
                    "content": content,
                    "content_start": content_start,
                    "content_end": content_start + len(content),
                    "source_version_id": "source-version-1",
                }
            ],
            sample_text,
            [],
            "synthetic-model",
            "synthetic-provider",
        )

        self.assertEqual(
            provenance["source_files"][0]["source_version_id"],
            "source-version-1",
        )
        self.assertEqual(provenance["producer"]["provider_id"], "synthetic-provider")

    def test_verified_bundle_chapter_map_requires_exact_current_lineage(self):
        chapter = SimpleNamespace(
            raw_file="editions/ai/episode-1.md",
            source_input_file="episodes/episode-1.md",
            source_version_id="ai-version-1",
            source_sha256="a" * 64,
            source_edition_sha256="a" * 64,
            chapter_position=1,
        )
        verified_bundle = {
            "episodes_by_source_input_file": {
                "episodes/episode-1.md": {
                    "source_input_file": chapter.source_input_file,
                    "source_file": "normalized-source/episode-1.md",
                    "source_version_id": "raw-version-1",
                    "source_edition_version_id": chapter.source_version_id,
                    "source_sha256": chapter.source_sha256,
                    "source_edition_sha256": chapter.source_edition_sha256,
                    "position": 1,
                    "source_text": "Synthetic verified bundle text.\r\n",
                }
            }
        }

        self.assertEqual(
            auto_extract_knowledge._verified_bundle_chapter_texts(
                [chapter], verified_bundle
            ),
            {"episodes/episode-1.md": "Synthetic verified bundle text.\n"},
        )

        chapter.source_version_id = "stale-version"
        with self.assertRaisesRegex(ValueError, "does not match"):
            auto_extract_knowledge._verified_bundle_chapter_texts(
                [chapter], verified_bundle
            )

    def test_required_verified_bundle_arguments_fail_before_provider_check(self):
        with patch(
            "scripts.auto_extract_knowledge.resolve_openai_client_settings"
        ) as provider_check:
            with self.assertRaisesRegex(ValueError, "verified AI bundle set"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        **self.full_book_budget,
                    )
                )

        provider_check.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_mapped_ai_knowledge_input_reads_raws_ai_mirror(self):
        source_root = self.root / "SourceArchive"
        ai_root = self.root / "RAWs_AI"
        translation_root = self.root / "translations"
        source_root.mkdir()
        ai_root.mkdir()
        translation_root.mkdir()
        content = "Synthetic AI-cleaned source."
        content_bytes = content.encode("utf-8")
        digest = hashlib.sha256(content_bytes).hexdigest()
        raw_path = source_root / "raw" / "episode.txt"
        archive_path = (
            source_root
            / "editions"
            / "ai-efficient-v1"
            / "episode-1"
            / "ai-version-1.md"
        )
        mirror_path = ai_root / "episodes" / "episode-1.md"
        raw_path.parent.mkdir()
        archive_path.parent.mkdir(parents=True)
        mirror_path.parent.mkdir(parents=True)
        raw_path.write_bytes(content_bytes)
        archive_path.write_bytes(content_bytes)
        mirror_path.write_bytes(content_bytes)
        (source_root / "source_editions_manifest.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "artifacts": [
                        {
                            "artifact_id": "synthetic-raw",
                            "version_id": "raw-version-1",
                            "kind": "raw_source",
                            "content_sha256": digest,
                            "relative_path": "raw/episode.txt",
                            "parent_version_ids": [],
                        },
                        {
                            "artifact_id": "synthetic-ai-edition",
                            "version_id": "ai-version-1",
                            "kind": "normalized_source",
                            "content_sha256": digest,
                            "relative_path": (
                                "editions/ai-efficient-v1/episode-1/"
                                "ai-version-1.md"
                            ),
                            "parent_version_ids": ["raw-version-1"],
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )
        chapter_map = [
            {
                "raw_file": (
                    "editions/ai-efficient-v1/episode-1/ai-version-1.md"
                ),
                "source_input_file": "episodes/episode-1.md",
                "source_sha256": digest,
                "translation_file": "episode-1.md",
                "tm_key": "episode-1",
                "source_version_id": "ai-version-1",
                "chapter_position": 1,
            }
        ]
        client = make_client(
            json.dumps(
                {
                    "glossary": [],
                    "summary": "Synthetic summary.",
                },
                ensure_ascii=False,
            )
        )
        reader = auto_extract_knowledge._read_source_chapter

        with (
            patch.object(Config, "CHAPTER_MAP", chapter_map),
            patch.object(Config, "OUTPUT_DIR", str(translation_root)),
            patch.object(
                Config,
                "SOURCE_MANIFEST_PATH",
                "source_editions_manifest.json",
            ),
            patch.object(Config, "AI_EDITION_ROOT", str(ai_root)),
            patch(
                "scripts.auto_extract_knowledge.get_openai_client",
                return_value=client,
            ),
            patch(
                "scripts.auto_extract_knowledge._read_source_chapter",
                wraps=reader,
            ) as read_source,
        ):
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(source_root),
                    str(self.output_dir),
                )
            )

        self.assertEqual(
            read_source.call_args.args[:2],
            (str(ai_root), "episodes/episode-1.md"),
        )
        provenance = json.loads(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            provenance["source_files"][0]["filename"],
            chapter_map[0]["raw_file"],
        )
        self.assertEqual(provenance["source_files"][0]["source_sha256"], digest)

    def test_bounded_source_read_accepts_limit_and_normalizes_newlines(self):
        source_path = self.raw_dir / "第1話.md"
        source_path.write_bytes(b"a\r\nb")

        with patch.object(
            auto_extract_knowledge, "_MAX_SOURCE_FILE_BYTES", len(b"a\r\nb")
        ):
            content = auto_extract_knowledge._read_source_chapter(
                str(self.raw_dir), "第1話.md", mapped=False
            )

        self.assertEqual(content, "a\nb")

    def test_bound_source_is_rechecked_after_mapping_validation_before_provider(self):
        source_path = self.raw_dir / "normalized" / "episode-1.md"
        source_path.parent.mkdir()
        original = b"versioned source"
        source_path.write_bytes(original)
        raw_source_path = self.raw_dir / "raw" / "episode-1.txt"
        raw_source_path.parent.mkdir()
        raw_source_path.write_bytes(original)
        (self.raw_dir / "source_manifest.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "artifacts": [
                        {
                            "artifact_id": source_artifact_id(
                                "synthetic-work",
                                "raw_source",
                                "episode-1",
                            ),
                            "version_id": "raw-version-1",
                            "kind": "raw_source",
                            "content_sha256": hashlib.sha256(
                                original
                            ).hexdigest(),
                            "relative_path": "raw/episode-1.txt",
                            "parent_version_ids": [],
                        },
                        {
                            "artifact_id": source_artifact_id(
                                "synthetic-work",
                                "normalized_source",
                                "episode-1",
                            ),
                            "version_id": "version-1",
                            "kind": "normalized_source",
                            "content_sha256": hashlib.sha256(original).hexdigest(),
                            "relative_path": "normalized/episode-1.md",
                            "parent_version_ids": ["raw-version-1"],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        chapter_map = [
            {
                "raw_file": "normalized/episode-1.md",
                "translation_file": "episode-1.md",
                "tm_key": "episode-1",
                "source_version_id": "version-1",
            }
        ]
        translation_root = self.root / "translations"
        translation_root.mkdir()
        original_reader = auto_extract_knowledge._read_source_chapter

        def replace_before_read(*args, **kwargs):
            source_path.write_bytes(b"changed source")
            return original_reader(*args, **kwargs)

        with patch.object(Config, "CHAPTER_MAP", chapter_map), patch.object(
            Config, "OUTPUT_DIR", str(translation_root)
        ), patch.object(
            Config, "SOURCE_MANIFEST_PATH", "source_manifest.json"
        ), patch(
            "scripts.auto_extract_knowledge._read_source_chapter",
            side_effect=replace_before_read,
        ), patch(
            "scripts.auto_extract_knowledge.get_openai_client"
        ) as client_factory:
            with self.assertRaisesRegex(ValueError, "changed after source-version"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir), str(self.output_dir)
                    )
                )

        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_oversized_source_is_rejected_before_provider_creation(self):
        (self.raw_dir / "第1話.md").write_bytes(b"12345")

        with patch.object(auto_extract_knowledge, "_MAX_SOURCE_FILE_BYTES", 4):
            with patch(
                "scripts.auto_extract_knowledge.get_openai_client"
            ) as client_factory:
                with self.assertRaisesRegex(ValueError, "size limit"):
                    asyncio.run(
                        auto_extract_knowledge.extract_knowledge(
                            str(self.raw_dir), str(self.output_dir)
                        )
                    )

        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_unapproved_remote_provider_is_rejected_before_source_read(self):
        with patch.object(
            Config, "DEEPSEEK_BASE_URL", "https://provider.example/v1"
        ):
            with patch.object(Config, "PROVIDER_DATA_POLICY", {}):
                with patch(
                    "scripts.auto_extract_knowledge.get_api_key",
                    return_value="test-key",
                ) as key_loader:
                    with patch(
                        "scripts.auto_extract_knowledge._read_source_chapter"
                    ) as source_reader:
                        with patch(
                            "scripts.auto_extract_knowledge.get_openai_client"
                        ) as client_factory:
                            with self.assertRaisesRegex(
                                PermissionError, "not authorized"
                            ):
                                asyncio.run(
                                    auto_extract_knowledge.extract_knowledge(
                                        str(self.raw_dir), str(self.output_dir)
                                    )
                                )

        source_reader.assert_not_called()
        key_loader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_unknown_origin_is_rejected_before_key_or_chapter_discovery(self):
        with (
            patch.object(
                Config,
                "DEEPSEEK_BASE_URL",
                "https://provider.example/v1",
            ),
            patch.object(
                Config,
                "PROVIDER_DATA_POLICY",
                {"deepseek": frozenset({"source_text"})},
            ),
            patch(
                "api_pool.model_origin_class_for_provider",
                return_value="unknown",
            ),
            patch(
                "scripts.auto_extract_knowledge.get_api_key"
            ) as key_loader,
            patch(
                "scripts.auto_extract_knowledge.get_chapters"
            ) as chapter_discovery,
            patch(
                "scripts.auto_extract_knowledge._read_source_chapter"
            ) as source_reader,
            patch(
                "scripts.auto_extract_knowledge.get_openai_client"
            ) as client_factory,
        ):
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                    )
                )

        key_loader.assert_not_called()
        chapter_discovery.assert_not_called()
        source_reader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_missing_remote_provider_key_is_rejected_before_source_read(self):
        with patch.object(
            Config, "DEEPSEEK_BASE_URL", "https://provider.example/v1"
        ):
            with patch.object(
                Config,
                "PROVIDER_DATA_POLICY",
                {"deepseek": frozenset({"source_text"})},
            ):
                with patch(
                    "scripts.auto_extract_knowledge.get_api_key",
                    return_value=None,
                ):
                    with patch(
                        "scripts.auto_extract_knowledge._read_source_chapter"
                    ) as source_reader:
                        with patch(
                            "scripts.auto_extract_knowledge.get_openai_client"
                        ) as client_factory:
                            with self.assertRaisesRegex(
                                RuntimeError, "API key is required"
                            ):
                                asyncio.run(
                                    auto_extract_knowledge.extract_knowledge(
                                        str(self.raw_dir), str(self.output_dir)
                                    )
                                )

        source_reader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_full_book_requires_knowledge_authorization_before_source_read(self):
        self._enable_synthetic_verified_book_bundle()
        with patch.object(
            Config, "DEEPSEEK_BASE_URL", "https://provider.example/v1"
        ), patch.object(
            Config,
            "PROVIDER_DATA_POLICY",
            {"deepseek": frozenset({"source_text"})},
        ), patch(
            "scripts.auto_extract_knowledge.get_api_key",
            return_value="synthetic-key",
        ) as key_loader, patch(
            "scripts.auto_extract_knowledge._read_source_chapter"
        ) as source_reader, patch(
            "scripts.auto_extract_knowledge.get_openai_client"
        ) as client_factory:
            with self.assertRaisesRegex(PermissionError, "book_knowledge"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        **self.full_book_budget,
                    )
                )

        key_loader.assert_not_called()
        source_reader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_full_book_rejects_unknown_origin_before_key_or_source_read(self):
        self._enable_synthetic_verified_book_bundle()
        with (
            patch.object(
                Config,
                "DEEPSEEK_BASE_URL",
                "https://provider.example/v1",
            ),
            patch.object(
                Config,
                "PROVIDER_DATA_POLICY",
                {
                    "deepseek": frozenset(
                        {"source_text", "book_knowledge"}
                    )
                },
            ),
            patch(
                "api_pool.model_origin_class_for_provider",
                return_value="unknown",
            ),
            patch(
                "scripts.auto_extract_knowledge.get_api_key"
            ) as key_loader,
            patch(
                "scripts.auto_extract_knowledge.load_verified_ai_book_bundle"
            ) as bundle_loader,
            patch(
                "scripts.auto_extract_knowledge._read_source_chapter"
            ) as source_reader,
            patch(
                "scripts.auto_extract_knowledge.get_openai_client"
            ) as client_factory,
        ):
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        **self.full_book_budget,
                    )
                )

        key_loader.assert_not_called()
        bundle_loader.assert_not_called()
        source_reader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_chapter_local_extraction_uses_only_selected_verified_episode(self):
        source_root, ai_root, chapters, bundle, manifest = (
            self._chapter_local_bundle_fixture()
        )
        response = {
            "glossary": [],
            "summary_claims": [
                {
                    "text": "Synthetic current chapter summary.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "worldbuilding_claims": [],
            "narrative_voice_claims": [],
        }
        client = make_client(
            f"```json\n{json.dumps(response, ensure_ascii=False)}\n```"
        )
        bundle_dir = (
            self.output_dir
            / "ChapterDrafts"
            / (
                "episode-0002-episode-two-"
                + hashlib.sha256(b"ai-version-2").hexdigest()[:16]
                + "-bundle-"
                + "c" * 16
            )
        )
        with (
            patch.object(
                Config,
                "CHAPTER_MAP",
                [{"chapter_position": 1}, {"chapter_position": 2}],
            ),
            patch.object(Config, "OUTPUT_DIR", str(self.root / "translations")),
            patch.object(Config, "SOURCE_MANIFEST_PATH", "source_manifest.json"),
            patch.object(Config, "AI_EDITION_ROOT", str(ai_root)),
            patch(
                "scripts.auto_extract_knowledge.get_chapter_specs",
                return_value=chapters,
            ),
            patch(
                "scripts.auto_extract_knowledge.load_manifest",
                return_value=manifest,
            ),
            patch(
                "scripts.auto_extract_knowledge.load_verified_ai_book_bundle",
                return_value=bundle,
            ) as bundle_loader,
            patch(
                "scripts.auto_extract_knowledge._read_source_chapter"
            ) as source_reader,
            patch(
                "scripts.auto_extract_knowledge.get_openai_client",
                return_value=client,
            ) as client_factory,
        ):
            extraction = auto_extract_knowledge.extract_knowledge(
                str(source_root),
                str(self.output_dir),
                chapter_position=2,
                require_book_bundle=True,
                max_input_characters=10000,
                catalog_relative_path="catalog.json",
                checkpoint_relative_path="checkpoint.json",
                bundle_set_relative_path="bundle-set.json",
                ai_book_bundle_path="collections/ai/book.json",
                human_root=str(self.root / "human"),
                **self.full_book_budget,
            )
            asyncio.run(extraction)
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(source_root),
                    str(self.output_dir),
                    chapter_position=2,
                    require_book_bundle=True,
                    max_input_characters=10000,
                    catalog_relative_path="catalog.json",
                    checkpoint_relative_path="checkpoint.json",
                    bundle_set_relative_path="bundle-set.json",
                    ai_book_bundle_path="collections/ai/book.json",
                    human_root=str(self.root / "human"),
                    **self.full_book_budget,
                )
            )
            self.assertEqual(client.chat.completions.create.await_count, 1)
            bundle_loader.return_value = {
                **bundle,
                "bundle_set_sha256": "e" * 64,
            }
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(source_root),
                    str(self.output_dir),
                    chapter_position=2,
                    require_book_bundle=True,
                    max_input_characters=10000,
                    catalog_relative_path="catalog.json",
                    checkpoint_relative_path="checkpoint.json",
                    bundle_set_relative_path="bundle-set.json",
                    ai_book_bundle_path="collections/ai/book.json",
                    human_root=str(self.root / "human"),
                    **self.full_book_budget,
                )
            )
            refreshed_bundle_dir = (
                self.output_dir
                / "ChapterDrafts"
                / (
                    "episode-0002-episode-two-"
                    + hashlib.sha256(b"ai-version-2").hexdigest()[:16]
                    + "-bundle-"
                    + "e" * 16
                )
            )

        provenance = json.loads(
            (bundle_dir / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        prompt = client.chat.completions.create.call_args.kwargs["messages"][1][
            "content"
        ]
        prompt_rows = json.loads(prompt.split("[原文段落 JSON]\n", 1)[1])
        self.assertEqual(
            [row["text"] for row in prompt_rows],
            ["Selected second chapter paragraph."],
        )
        self.assertEqual(client.chat.completions.create.await_count, 2)
        self.assertEqual(bundle_loader.call_count, 3)
        self.assertEqual(client_factory.call_count, 3)
        source_reader.assert_not_called()
        self.assertEqual(
            provenance["input_coverage"]["scope"], "selected_chapter"
        )
        self.assertEqual(
            [row["filename"] for row in provenance["source_files"]],
            ["editions/ai-efficient-v1/episode-2.md"],
        )
        self.assertEqual(
            provenance["chapter_local"],
            {
                "episode_id": "episode-two",
                "position": 2,
                "source_file": "editions/ai-efficient-v1/episode-2.md",
                "source_version_id": "ai-version-2",
                "source_input_file": "episodes/episode-2.md",
                "normalized_source_version_id": "raw-version-2",
                "source_sha256": hashlib.sha256(
                    b"Selected second chapter paragraph."
                ).hexdigest(),
                "source_edition_sha256": hashlib.sha256(
                    b"Selected second chapter paragraph."
                ).hexdigest(),
            },
        )
        summary = (bundle_dir / "STORY_SUMMARY_draft.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("当前话剧情概要候选", summary)
        self.assertIn("Synthetic current chapter summary.", summary)
        self.assertTrue(bundle_dir.exists())
        self.assertTrue(refreshed_bundle_dir.exists())
        refreshed_provenance = json.loads(
            (
                refreshed_bundle_dir / "KNOWLEDGE_PROVENANCE_draft.json"
            ).read_text(encoding="utf-8")
        )
        self.assertEqual(
            refreshed_provenance["book_bundle"]["bundle_set_sha256"],
            "e" * 64,
        )

    def test_chapter_local_requires_knowledge_authorization_before_bundle_load(self):
        source_root, ai_root, chapters, bundle, manifest = (
            self._chapter_local_bundle_fixture()
        )
        with (
            patch.object(
                Config,
                "DEEPSEEK_BASE_URL",
                "https://provider.example/v1",
            ),
            patch.object(
                Config,
                "PROVIDER_DATA_POLICY",
                {"deepseek": frozenset({"source_text"})},
            ),
            patch.object(
                Config,
                "CHAPTER_MAP",
                [{"chapter_position": 1}, {"chapter_position": 2}],
            ),
            patch.object(Config, "AI_EDITION_ROOT", str(ai_root)),
            patch.object(Config, "SOURCE_MANIFEST_PATH", "source_manifest.json"),
            patch(
                "scripts.auto_extract_knowledge.get_api_key",
                return_value="synthetic-key",
            ) as key_loader,
            patch(
                "scripts.auto_extract_knowledge.load_verified_ai_book_bundle"
            ) as bundle_loader,
            patch(
                "scripts.auto_extract_knowledge._read_source_chapter"
            ) as source_reader,
            patch(
                "scripts.auto_extract_knowledge.get_openai_client"
            ) as client_factory,
        ):
            with self.assertRaisesRegex(PermissionError, "book_knowledge"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(source_root),
                        str(self.output_dir),
                        chapter_position=2,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        **self.full_book_budget,
                    )
                )

        key_loader.assert_not_called()
        bundle_loader.assert_not_called()
        source_reader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_chapter_position_rejects_invalid_values_before_provider_preflight(self):
        with patch(
            "scripts.auto_extract_knowledge.resolve_openai_client_settings"
        ) as provider_preflight:
            for position in (0, True, 1.5):
                with self.subTest(position=position):
                    with self.assertRaisesRegex(
                        ValueError, "positive catalog position"
                    ):
                        asyncio.run(
                            auto_extract_knowledge.extract_knowledge(
                                str(self.raw_dir),
                                str(self.output_dir),
                                chapter_position=position,
                            )
                        )

            with self.assertRaisesRegex(ValueError, "cannot be combined"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        chapter_position=1,
                        full_book=True,
                    )
                )

        provider_preflight.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_valid_response_creates_only_non_overwriting_drafts(self):
        response = {
            "glossary": [
                {
                    "src": "サンプル語",
                    "dst": "示例词",
                    "info": "测试条目",
                }
            ],
            "summary": "Synthetic chapter summary.",
        }
        client = make_client(json.dumps(response, ensure_ascii=False))

        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ) as client_factory:
            with patch(
                "scripts.auto_extract_knowledge.get_api_key",
                return_value=None,
            ):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir), str(self.output_dir)
                    )
                )

        glossary_path = self.output_dir / "Glossary_draft.json"
        summary_path = self.output_dir / "STORY_SUMMARY_draft.md"
        provenance_path = self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json"
        self.assertEqual(
            json.loads(glossary_path.read_text(encoding="utf-8")),
            {"サンプル語": "示例词 （测试条目）"},
        )
        self.assertIn(
            "Synthetic chapter summary.",
            summary_path.read_text(encoding="utf-8"),
        )
        self.assertFalse((self.output_dir / "Glossary.json").exists())
        self.assertFalse((self.output_dir / "STORY_SUMMARY.md").exists())
        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
        self.assertEqual(provenance["schema_version"], 1)
        self.assertEqual(provenance["artifact_status"], "complete")
        self.assertEqual(
            provenance["glossary_evidence"],
            [
                {
                    "src": "サンプル語",
                    "occurrences": [
                        {"chapter": "第1話.md", "paragraph_indices": [1]}
                    ],
                }
            ],
        )
        self.assertEqual(provenance["summary_source_chapters"], ["第1話.md"])
        self.assertEqual(
            provenance["source_files"][0]["source_sha256"],
            hashlib.sha256(
                "サンプル語はテスト用語です。\n\n第二段落です。".encode("utf-8")
            ).hexdigest(),
        )
        client_factory.assert_called_once_with(
            Config.DEEPSEEK_BASE_URL,
            None,
            provider_id="deepseek",
            data_categories={"source_text"},
            model_id="deepseek-v4-flash",
            protocol="openai-compatible-chat",
            allow_insecure_http=False,
        )
        client.chat.completions.create.assert_awaited_once()

    def test_full_book_reads_every_configured_chapter_and_records_coverage(self):
        from model_capability_store import endpoint_fingerprint

        chapter_texts = {
            "第2話.md": "Synthetic chapter two.",
            "第3話.md": "Synthetic chapter three.",
            "第4話.md": "Synthetic chapter four.",
        }
        for filename, content in chapter_texts.items():
            (self.raw_dir / filename).write_text(content, encoding="utf-8")
        (self.raw_dir / "第5話.md").write_text("", encoding="utf-8")
        self._enable_synthetic_verified_book_bundle()
        response = {
            "glossary": [
                {
                    "src": "サンプル語",
                    "dst": "示例词",
                    "info": "synthetic",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "summary_claims": [
                {
                    "text": "Synthetic whole-book summary.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "worldbuilding_claims": [
                {
                    "text": "Synthetic world setting.",
                    "evidence_ids": ["C0002P00001"],
                }
            ],
            "narrative_voice_claims": [
                {
                    "text": "Synthetic first-person voice.",
                    "evidence_ids": ["C0003P00001"],
                }
            ],
        }
        client = make_client(json.dumps(response, ensure_ascii=False))
        endpoint = "https://api.example/v1"
        endpoint_sha256 = endpoint_fingerprint(endpoint)
        capability = {
            "provider_id": "pool-main",
            "model_id": "request-model",
            "endpoint_sha256": endpoint_sha256,
            "protocol": "openai-compatible-chat",
            "tokenizer_sha256": "a" * 64,
            "tokenizer_compatibility": "approximate",
            "tokenizer_source_model_id": "gemini-3.5-flash",
            "tokenizer_artifact_id": (
                "google/gemma-4-E4B-it@4ecc2ba63bcac23ba4a767fc87025b1450f84c9c/"
                "tokenizer.json#sha256=91d9cf86906f78e197021fda88214d448e5c120665d0243a8e776e046986c6bc"
            ),
            "context_window_tokens": self.full_book_budget[
                "context_window_tokens"
            ],
            "max_input_tokens": None,
            "max_output_tokens": self.full_book_budget["max_output_tokens"],
            "capability_sha256": "b" * 64,
        }
        route = SimpleNamespace(
            provider_id="pool-main",
            base_url=endpoint,
            protocol="openai-compatible-chat",
            request_model="request-model",
            api_key_env="SYNTHETIC_API_KEY",
            allow_insecure_http=False,
        )

        with (
            patch.object(Config, "KNOWLEDGE_MODEL", "configured-model"),
            patch.object(
                Config,
                "KNOWLEDGE_EXTRACTION_API_TIMEOUT",
                47.0,
            ),
            patch.object(
                Config,
                "PROVIDER_DATA_POLICY",
                {
                    "pool-main": frozenset(
                        {"source_text", "book_knowledge"}
                    )
                },
            ),
            patch(
                "scripts.auto_extract_knowledge.get_primary_provider_route",
                return_value=route,
            ),
            patch(
                "scripts.auto_extract_knowledge.load_api_profile_knowledge_capability",
                return_value=capability,
            ),
            patch(
                "scripts.auto_extract_knowledge.get_api_key",
                return_value="synthetic-key",
            ),
            patch(
                "scripts.auto_extract_knowledge.resolve_openai_client_settings",
                return_value=(endpoint, "synthetic-key"),
            ),
            patch(
                "scripts.auto_extract_knowledge.get_openai_client",
                return_value=client,
            ) as client_factory,
            patch(
                "scripts.auto_extract_knowledge.build_runtime_reasoning_request_options",
                return_value={"extra_body": {"reasoning_effort": "high"}},
            ) as reasoning_options,
        ):
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(self.raw_dir),
                    str(self.output_dir),
                    full_book=True,
                    require_book_bundle=True,
                    max_input_characters=10000,
                    catalog_relative_path="catalog.json",
                    checkpoint_relative_path="checkpoint.json",
                    bundle_set_relative_path="bundle-set.json",
                    ai_book_bundle_path="collections/ai/book.json",
                    human_root=str(self.root / "human"),
                    expected_model_id="request-model",
                    expected_tokenizer_sha256="a" * 64,
                    expected_provider_id="pool-main",
                    expected_endpoint_sha256=endpoint_sha256,
                    expected_protocol="openai-compatible-chat",
                    expected_capability_sha256="b" * 64,
                    allow_approximate_tokenizer=True,
                    **self.full_book_budget,
                )
            )

        prompt = client.chat.completions.create.call_args.kwargs["messages"][1][
            "content"
        ]
        prompt_sample = json.loads(prompt.split("[原文段落 JSON]\n", 1)[1])
        source_pairs = {
            (record["filename"], record["text"])
            for record in prompt_sample
        }
        self.assertIn(
            ("第1話.md", "サンプル語はテスト用語です。"),
            source_pairs,
        )
        self.assertIn(("第1話.md", "第二段落です。"), source_pairs)
        for filename, content in chapter_texts.items():
            self.assertIn((filename, content), source_pairs)
        self.assertNotIn(
            ("第5話.md", ""),
            source_pairs,
        )
        self.assertEqual(client.chat.completions.create.await_count, 1)
        client_factory.assert_called_once()
        self.assertEqual(client_factory.call_args.kwargs["api_timeout"], 47.0)
        self.assertEqual(
            client.chat.completions.create.call_args.kwargs["max_tokens"],
            self.full_book_budget["max_output_tokens"],
        )
        self.assertEqual(
            client.chat.completions.create.call_args.kwargs["extra_body"],
            {"reasoning_effort": "high"},
        )
        self.assertEqual(
            json.loads((self.output_dir / "run.json").read_text(encoding="utf-8"))[
                "identity"
            ]["generation_options"],
            {"extra_body": {"reasoning_effort": "high"}},
        )
        self.assertEqual(
            json.loads((self.output_dir / "run.json").read_text(encoding="utf-8"))[
                "identity"
            ]["request_timeout_seconds"],
            47.0,
        )
        self.assertGreaterEqual(reasoning_options.call_count, 2)

        provenance = json.loads(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            provenance["input_coverage"]["scope"],
            "all_configured_chapters",
        )
        self.assertIs(
            provenance["input_coverage"]["complete_for_configured_chapters"],
            True,
        )
        self.assertEqual(
            provenance["input_coverage"]["configured_chapter_count"], 5
        )
        self.assertEqual(
            provenance["input_coverage"]["included_chapter_count"], 5
        )
        self.assertLessEqual(
            provenance["input_coverage"]["input_characters"], 10000
        )
        self.assertEqual(
            provenance["input_coverage"]["input_character_limit"], 10000
        )
        self.assertEqual(
            [item["filename"] for item in provenance["source_files"]],
            [
                "第1話.md",
                "第2話.md",
                "第3話.md",
                "第4話.md",
                "第5話.md",
            ],
        )
        self.assertEqual(
            provenance["source_files"][-1]["included_characters"], 0
        )
        self.assertEqual(provenance["token_budget"]["provider_call_count"], 1)
        self.assertEqual(
            provenance["token_budget"]["tokenizer_compatibility"],
            "approximate",
        )
        self.assertEqual(
            provenance["token_budget"]["tokenizer_source_model_id"],
            "gemini-3.5-flash",
        )
        self.assertTrue(
            provenance["token_budget"]["tokenizer_approximation_opt_in"]
        )
        self.assertEqual(len(provenance["claim_evidence"]), 3)
        summary = (self.output_dir / "STORY_SUMMARY_draft.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Synthetic world setting.", summary)
        self.assertIn("Synthetic first-person voice.", summary)

    def test_required_full_book_extraction_uses_verified_bundle_text(self):
        source_root = self.root / "SourceArchive"
        ai_root = self.root / "RAWs_AI"
        translation_root = self.root / "translations"
        source_root.mkdir()
        ai_root.mkdir()
        translation_root.mkdir()
        text = "Synthetic verified bundle chapter."
        source_bytes = text.encode("utf-8")
        digest = hashlib.sha256(source_bytes).hexdigest()
        archive_file = "editions/ai-efficient-v1/episode-1.md"
        mirror_file = "episodes/episode-1.md"
        archive_path = source_root / archive_file
        mirror_path = ai_root / mirror_file
        archive_path.parent.mkdir(parents=True)
        mirror_path.parent.mkdir(parents=True)
        archive_path.write_bytes(source_bytes)
        mirror_path.write_bytes(source_bytes)
        raw_file = "raw/episode-1.txt"
        raw_path = source_root / raw_file
        raw_path.parent.mkdir(parents=True)
        raw_path.write_bytes(source_bytes)
        (source_root / "source_manifest.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "artifacts": [
                        {
                            "artifact_id": "synthetic-raw",
                            "version_id": "raw-version-1",
                            "kind": "raw_source",
                            "content_sha256": digest,
                            "relative_path": raw_file,
                            "parent_version_ids": [],
                        },
                        {
                            "artifact_id": "synthetic-normalized",
                            "version_id": "ai-version-1",
                            "kind": "normalized_source",
                            "content_sha256": digest,
                            "relative_path": archive_file,
                            "parent_version_ids": ["raw-version-1"],
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        chapter_map = [
            {
                "raw_file": archive_file,
                "source_input_file": mirror_file,
                "source_sha256": digest,
                "translation_file": "episode-1.md",
                "tm_key": "episode-1",
                "source_version_id": "ai-version-1",
                "chapter_position": 1,
            }
        ]
        bundle_identity = {
            "status": "verified",
            "source_snapshot_id": "source-v1-" + "a" * 64,
            "ai_bundle_id": "ai-v1-" + "b" * 64,
            "bundle_set_relative_path": "collections/set/bundle-set.json",
            "bundle_set_sha256": "c" * 64,
            "ai_bundle_relative_path": "collections/ai/book.json",
            "ai_bundle_sha256": "d" * 64,
            "episode_count": 1,
            "episodes_by_source_input_file": {
                mirror_file: {
                    "source_input_file": mirror_file,
                    "source_file": archive_file,
                    "source_version_id": "raw-version-1",
                    "raw_source_version_id": "raw-version-1",
                    "raw_source_sha256": digest,
                    "source_edition_version_id": "ai-version-1",
                    "source_sha256": digest,
                    "source_edition_sha256": digest,
                    "position": 1,
                    "source_text": text,
                }
            },
        }
        response = {
            "glossary": [
                {
                    "src": "Synthetic",
                    "dst": "synthetic translation",
                    "info": "",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "summary_claims": [
                {
                    "text": "Synthetic plot claim.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "worldbuilding_claims": [
                {
                    "text": "Synthetic setting claim.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "narrative_voice_claims": [
                {
                    "text": "Synthetic voice claim.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
        }
        client = make_client(json.dumps(response, ensure_ascii=False))

        with (
            patch.object(Config, "CHAPTER_MAP", chapter_map),
            patch.object(Config, "OUTPUT_DIR", str(translation_root)),
            patch.object(Config, "SOURCE_MANIFEST_PATH", "source_manifest.json"),
            patch.object(Config, "AI_EDITION_ROOT", str(ai_root)),
            patch(
                "scripts.auto_extract_knowledge.load_verified_ai_book_bundle",
                return_value=bundle_identity,
            ) as bundle_loader,
            patch(
                "scripts.auto_extract_knowledge._read_source_chapter"
            ) as source_reader,
            patch(
                "scripts.auto_extract_knowledge.get_api_key",
                return_value=None,
            ),
            patch(
                "scripts.auto_extract_knowledge.get_openai_client",
                return_value=client,
            ),
        ):
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(source_root),
                    str(self.output_dir),
                    full_book=True,
                    require_book_bundle=True,
                    max_input_characters=10000,
                    catalog_relative_path="catalog.json",
                    checkpoint_relative_path="checkpoint.json",
                    bundle_set_relative_path="bundle-set.json",
                    ai_book_bundle_path="collections/ai/book.json",
                    human_root=str(self.root / "human"),
                    **self.full_book_budget,
                )
            )

        bundle_loader.assert_called_once()
        source_reader.assert_not_called()
        prompt = client.chat.completions.create.call_args.kwargs["messages"][1][
            "content"
        ]
        prompt_sample = json.loads(prompt.split("[原文段落 JSON]\n", 1)[1])
        self.assertEqual(prompt_sample[0]["text"], text)
        provenance = json.loads(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            provenance["book_bundle"],
            {
                field: bundle_identity[field]
                for field in (
                    "source_snapshot_id",
                    "ai_bundle_id",
                    "bundle_set_relative_path",
                    "bundle_set_sha256",
                    "ai_bundle_relative_path",
                    "ai_bundle_sha256",
                    "episode_count",
                )
            },
        )

    def test_full_book_requires_explicit_budget_before_source_read(self):
        self._enable_synthetic_verified_book_bundle()
        with patch(
            "scripts.auto_extract_knowledge._read_source_chapter"
        ) as source_reader:
            with patch(
                "scripts.auto_extract_knowledge.get_openai_client"
            ) as client_factory:
                with self.assertRaisesRegex(ValueError, "requires a positive"):
                    asyncio.run(
                        auto_extract_knowledge.extract_knowledge(
                            str(self.raw_dir),
                            str(self.output_dir),
                            full_book=True,
                            require_book_bundle=True,
                            catalog_relative_path="catalog.json",
                            checkpoint_relative_path="checkpoint.json",
                            bundle_set_relative_path="bundle-set.json",
                            ai_book_bundle_path="collections/ai/book.json",
                            human_root=str(self.root / "human"),
                            **self.full_book_budget,
                        )
                    )

        source_reader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_full_book_budget_overflow_fails_before_provider_creation(self):
        self._enable_synthetic_verified_book_bundle()
        with patch(
            "scripts.auto_extract_knowledge.get_openai_client"
        ) as client_factory:
            with self.assertRaisesRegex(
                auto_extract_knowledge._KnowledgeInputBudgetError,
                "character limit",
            ):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        **self.full_book_budget,
                    )
                )

        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_full_book_chapter_count_overflow_fails_before_source_read(self):
        self._enable_synthetic_verified_book_bundle(
            [
                (f"第{index}話.md", f"Synthetic chapter {index}.")
                for index in range(1, 1002)
            ]
        )
        with patch(
            "scripts.auto_extract_knowledge.get_chapters",
            return_value=[f"第{index}話.md" for index in range(1, 1002)],
        ):
            with patch(
                "scripts.auto_extract_knowledge._read_source_chapter"
            ) as source_reader:
                with patch(
                    "scripts.auto_extract_knowledge.get_openai_client"
                ) as client_factory:
                    with self.assertRaisesRegex(
                        auto_extract_knowledge._KnowledgeChapterCountLimitError,
                        "source limit",
                    ):
                        asyncio.run(
                            auto_extract_knowledge.extract_knowledge(
                                str(self.raw_dir),
                                str(self.output_dir),
                                full_book=True,
                                require_book_bundle=True,
                                max_input_characters=10000,
                                catalog_relative_path="catalog.json",
                                checkpoint_relative_path="checkpoint.json",
                                bundle_set_relative_path="bundle-set.json",
                                ai_book_bundle_path="collections/ai/book.json",
                                human_root=str(self.root / "human"),
                                **self.full_book_budget,
                            )
                        )

        source_reader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_full_book_requires_worldbuilding_and_narrative_voice(self):
        self._enable_synthetic_verified_book_bundle()
        response = {
            "glossary": [],
            "summary_claims": [
                {
                    "text": "Synthetic whole-book summary.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "worldbuilding_claims": [],
        }
        client = make_client(json.dumps(response, ensure_ascii=False))

        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ):
            with self.assertRaisesRegex(ValueError, "invalid JSON field set"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        **self.full_book_budget,
                    )
                )

        self.assertFalse(
            (self.output_dir / "Glossary_draft.json").exists()
        )
        self.assertFalse(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").exists()
        )

    def test_full_book_batches_cover_all_paragraphs_and_bind_claim_evidence(self):
        source_paragraphs = [
            "Alpha " + "a" * 694,
            "Alpha " + "b" * 694,
            "Alpha " + "c" * 694,
        ]
        (self.raw_dir / "第1話.md").write_text(
            "\n\n".join(source_paragraphs),
            encoding="utf-8",
        )
        self._enable_synthetic_verified_book_bundle()
        client = make_client("{}")
        batch_number = 0

        async def response_for_batch(**kwargs):
            nonlocal batch_number
            prompt = kwargs["messages"][1]["content"]
            if "[批次候选 JSON]\n" in prompt:
                candidates = json.loads(
                    prompt.split("[批次候选 JSON]\n", 1)[1]
                )
                source_ids = list(
                    dict.fromkeys(
                        source_id
                        for candidate in candidates
                        for source_id in candidate["evidence_ids"]
                    )
                )
                summary_candidates = [
                    candidate
                    for candidate in candidates
                    if candidate["kind"] == "claim"
                    and candidate["category"] == "summary"
                ]
                summary_source_ids = list(
                    dict.fromkeys(
                        source_id
                        for candidate in summary_candidates
                        for source_id in candidate["evidence_ids"]
                    )
                )
                glossary_candidate = next(
                    (
                        candidate
                        for candidate in candidates
                        if candidate["kind"] == "glossary"
                    ),
                    None,
                )
                response = {
                    "glossary": (
                        [
                            {
                                "src": glossary_candidate["src"],
                                "dst": glossary_candidate["dst"],
                                "info": glossary_candidate["info"],
                                "candidate_ids": [
                                    glossary_candidate["candidate_id"]
                                ],
                                "evidence_ids": glossary_candidate[
                                    "evidence_ids"
                                ],
                            }
                        ]
                        if glossary_candidate is not None
                        else []
                    ),
                    "summary_claims": [
                        {
                            "text": "Synthetic cross-batch summary.",
                            "candidate_ids": [
                                candidate["candidate_id"]
                                for candidate in summary_candidates
                            ],
                            "evidence_ids": summary_source_ids,
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                }
            else:
                batch_number += 1
                source_rows = json.loads(
                    prompt.split("[原文段落 JSON]\n", 1)[1]
                )
                source_id = source_rows[0]["source_id"]
                response = {
                    "glossary": [
                        {
                            "src": "Alpha",
                            "dst": f"阿尔法-{batch_number}",
                            "info": "Synthetic term",
                            "evidence_ids": [source_id],
                        }
                    ],
                    "summary_claims": [
                        {
                            "text": f"Synthetic summary claim {batch_number}.",
                            "evidence_ids": [source_id],
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                }
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps(response, ensure_ascii=False)
                        ),
                        finish_reason="stop",
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=1300),
            )

        client.chat.completions.create.side_effect = response_for_batch
        token_budget = {
            **self.full_book_budget,
            "context_window_tokens": 4096,
            "max_output_tokens": 2048,
            "safety_margin_tokens": 100,
            "message_overhead_tokens": 100,
            "max_provider_calls": 8,
        }
        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ):
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(self.raw_dir),
                    str(self.output_dir),
                    full_book=True,
                    require_book_bundle=True,
                    max_input_characters=10000,
                    catalog_relative_path="catalog.json",
                    checkpoint_relative_path="checkpoint.json",
                    bundle_set_relative_path="bundle-set.json",
                    ai_book_bundle_path="collections/ai/book.json",
                    human_root=str(self.root / "human"),
                    **token_budget,
                )
            )

        provenance = json.loads(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        batches = provenance["token_budget"]["batches"]
        self.assertGreater(len(batches), 1)
        self.assertEqual(
            provenance["token_budget"]["provider_call_count"],
            client.chat.completions.create.await_count,
        )
        self.assertEqual(
            provenance["token_budget"]["extraction_provider_call_count"],
            len(batches),
        )
        self.assertEqual(
            provenance["token_budget"]["synthesis_provider_call_count"],
            sum(
                round_record["provider_call_count"]
                for round_record in provenance["token_budget"][
                    "synthesis_rounds"
                ]
            ),
        )
        self.assertEqual(
            provenance["token_budget"]["synthesis_status"], "completed"
        )
        self.assertGreaterEqual(
            len(provenance["token_budget"]["synthesis_rounds"]), 1
        )
        synthesis_contract = provenance["synthesis_evidence_contract"]
        self.assertEqual(synthesis_contract["contract_version"], 2)
        self.assertEqual(synthesis_contract["status"], "provider_v2")
        self.assertEqual(
            len(synthesis_contract["requests"]),
            provenance["token_budget"]["synthesis_provider_call_count"],
        )
        self.assertTrue(
            all(
                row["prompt_version"] == "candidate-lineage-v2"
                and len(row["request_sha256"]) == 64
                and len(row["response_sha256"]) == 64
                for row in synthesis_contract["requests"]
            )
        )
        self.assertTrue(
            all(
                row["input_candidate_ids"]
                and row["source_candidate_ids"]
                and row["evidence_ids"]
                for row in synthesis_contract["candidate_lineage"]
            )
        )
        self.assertTrue(
            all(
                row["estimated_input_tokens"]
                <= provenance["token_budget"]["max_input_tokens_per_request"]
                for row in batches
            )
        )
        self.assertLessEqual(
            provenance["token_budget"]["provider_call_count"],
            provenance["token_budget"]["max_provider_calls"],
        )
        source_ids = [source_id for batch in batches for source_id in batch["source_ids"]]
        self.assertEqual(
            source_ids,
            ["C0001P00001", "C0001P00002", "C0001P00003"],
        )
        self.assertEqual(
            [item["claim_id"] for item in provenance["claim_evidence"]],
            [
                next(
                    candidate_id
                    for candidate_id in provenance["token_budget"][
                        "synthesis_rounds"
                    ][-1]["batches"][0]["output_candidate_ids"]
                    if "-summary-" in candidate_id
                )
            ],
        )
        self.assertEqual(
            [item["claim_id"] for item in provenance["batch_claim_evidence"]],
            [
                "B0001-summary-0001",
                "B0002-summary-0001",
                "B0003-summary-0001",
            ],
        )
        summary = (self.output_dir / "STORY_SUMMARY_draft.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Synthetic cross-batch summary.", summary)
        self.assertNotIn("Synthetic summary claim 1.", summary)

    def test_full_book_retries_unknown_synthesis_as_a_linked_request(self):
        paragraphs = [
            "Alpha " + "a" * 694,
            "Alpha " + "b" * 694,
            "Alpha " + "c" * 694,
        ]
        (self.raw_dir / "第1話.md").write_text(
            "\n\n".join(paragraphs),
            encoding="utf-8",
        )
        self._enable_synthetic_verified_book_bundle()
        client = make_client("{}")
        extraction_number = 0
        synthesis_failed_once = False

        async def response_for_request(**kwargs):
            nonlocal extraction_number, synthesis_failed_once
            prompt = kwargs["messages"][1]["content"]
            if "[批次候选 JSON]\n" in prompt:
                candidates = json.loads(
                    prompt.split("[批次候选 JSON]\n", 1)[1]
                )
                if not synthesis_failed_once:
                    synthesis_failed_once = True
                    raise TimeoutError("synthetic synthesis timeout")
                source_ids = list(
                    dict.fromkeys(
                        source_id
                        for candidate in candidates
                        for source_id in candidate["evidence_ids"]
                    )
                )
                result = {
                    "glossary": [],
                    "summary_claims": [
                        {
                            "text": "Synthetic retried synthesis.",
                            "candidate_ids": [
                                candidate["candidate_id"]
                                for candidate in candidates
                                if candidate["kind"] == "claim"
                                and candidate["category"] == "summary"
                                and set(candidate["evidence_ids"])
                                .intersection(source_ids)
                            ],
                            "evidence_ids": source_ids,
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                }
            else:
                extraction_number += 1
                source_rows = json.loads(
                    prompt.split("[原文段落 JSON]\n", 1)[1]
                )
                result = {
                    "glossary": [],
                    "summary_claims": [
                        {
                            "text": f"Synthetic batch {extraction_number}.",
                            "evidence_ids": [source_rows[0]["source_id"]],
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                }
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps(result, ensure_ascii=False)
                        ),
                        finish_reason="stop",
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=1300),
            )

        client.chat.completions.create.side_effect = response_for_request
        token_budget = {
            **self.full_book_budget,
            "context_window_tokens": 4096,
            "max_output_tokens": 2048,
            "safety_margin_tokens": 100,
            "message_overhead_tokens": 100,
            "max_provider_calls": 8,
        }
        common_arguments = {
            "full_book": True,
            "require_book_bundle": True,
            "max_input_characters": 10000,
            "catalog_relative_path": "catalog.json",
            "checkpoint_relative_path": "checkpoint.json",
            "bundle_set_relative_path": "bundle-set.json",
            "ai_book_bundle_path": "collections/ai/book.json",
            "human_root": str(self.root / "human"),
            **token_budget,
        }
        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ), patch.object(
            Config,
            "KNOWLEDGE_SYNTHESIS_RETRY_API_TIMEOUT",
            600.0,
        ):
            with self.assertRaisesRegex(TimeoutError, "synthesis timeout"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        **common_arguments,
                    )
                )
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(self.raw_dir),
                    str(self.output_dir),
                    retry_unknown_synthesis=True,
                    **common_arguments,
                )
            )

        parent_intent = self.output_dir / "synthesis-R001B0001.intent.json"
        parent_failure = self.output_dir / "synthesis-R001B0001.failure.json"
        retry_intent = (
            self.output_dir
            / "synthesis-R001B0001-retry-0001.intent.json"
        )
        self.assertTrue(parent_intent.is_file())
        self.assertTrue(parent_failure.is_file())
        self.assertTrue(retry_intent.is_file())
        parent_intent_record = json.loads(
            parent_intent.read_text(encoding="utf-8")
        )
        retry_intent_record = json.loads(
            retry_intent.read_text(encoding="utf-8")
        )
        self.assertEqual(
            retry_intent_record["supersedes_request_id"],
            "synthesis-R001B0001",
        )
        self.assertEqual(
            retry_intent_record["request_timeout_seconds"],
            600.0,
        )
        self.assertEqual(
            parent_intent_record["synthesis_batch_policy_version"],
            "candidate-cap-v1",
        )
        self.assertEqual(
            parent_intent_record["synthesis_max_candidates_per_batch"],
            4,
        )
        self.assertEqual(
            retry_intent_record["synthesis_max_candidates_per_batch"],
            2,
        )
        self.assertNotEqual(
            parent_intent_record["request_sha256"],
            retry_intent_record["request_sha256"],
        )
        synthesis_calls = [
            call.kwargs
            for call in client.chat.completions.create.await_args_list
            if "[批次候选 JSON]\n"
            in call.kwargs["messages"][1]["content"]
        ]
        self.assertNotIn("timeout", synthesis_calls[0])
        self.assertEqual(synthesis_calls[1]["timeout"], 600.0)
        provenance = json.loads(
            (
                self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json"
            ).read_text(encoding="utf-8")
        )
        token_budget_record = provenance["token_budget"]
        first_synthesis = token_budget_record["synthesis_rounds"][0]["batches"][0]
        self.assertEqual(
            first_synthesis["request_id"],
            "synthesis-R001B0001-retry-0001",
        )
        self.assertEqual(
            first_synthesis["supersedes_request_id"],
            "synthesis-R001B0001",
        )
        self.assertEqual(
            token_budget_record["provider_attempt_count"],
            client.chat.completions.create.await_count,
        )
        self.assertGreater(
            token_budget_record["provider_attempt_count"],
            token_budget_record["provider_call_count"],
        )

    def test_full_book_synthesis_rejects_evidence_outside_candidate_inputs(self):
        (self.raw_dir / "第1話.md").write_text(
            "a" * 700 + "\n\n" + "b" * 700,
            encoding="utf-8",
        )
        self._enable_synthetic_verified_book_bundle()
        client = make_client("{}")
        extraction_count = 0

        async def response_for_request(**kwargs):
            nonlocal extraction_count
            prompt = kwargs["messages"][1]["content"]
            if "[批次候选 JSON]\n" in prompt:
                response = {
                    "glossary": [],
                    "summary_claims": [
                        {
                            "text": "Synthetic invalid synthesis.",
                            "candidate_ids": [
                                candidate["candidate_id"]
                                for candidate in json.loads(
                                    prompt.split("[批次候选 JSON]\n", 1)[1]
                                )
                                if candidate["kind"] == "claim"
                                and candidate["category"] == "summary"
                            ],
                            "evidence_ids": ["C9999P99999"],
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                }
            else:
                extraction_count += 1
                source_rows = json.loads(
                    prompt.split("[原文段落 JSON]\n", 1)[1]
                )
                response = {
                    "glossary": [],
                    "summary_claims": [
                        {
                            "text": f"Synthetic batch {extraction_count}.",
                            "evidence_ids": [source_rows[0]["source_id"]],
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                }
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps(response, ensure_ascii=False)
                        ),
                        finish_reason="stop",
                    )
                ],
                usage=None,
            )

        client.chat.completions.create.side_effect = response_for_request
        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ):
            with self.assertRaisesRegex(
                ValueError, "invalid synthesis summary_claims evidence"
            ):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        **{
                            **self.full_book_budget,
                            "context_window_tokens": 2000,
                            "max_output_tokens": 200,
                            "safety_margin_tokens": 100,
                            "message_overhead_tokens": 100,
                            "max_provider_calls": 5,
                        },
                    )
                )

        self.assertGreaterEqual(extraction_count, 2)
        self.assertFalse(
            (self.output_dir / "Glossary_draft.json").exists()
        )
        self.assertFalse(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").exists()
        )
        self.assertTrue((self.output_dir / "run.json").is_file())
        self.assertTrue(
            list(self.output_dir.glob("synthesis-*.intent.json"))
        )

    def test_full_book_synthesis_preserves_glossary_source_terms(self):
        paragraphs = [
            auto_extract_knowledge.SourceParagraph(
                source_id="C0001P00001",
                filename="chapter.md",
                paragraph_index=1,
                text="Alpha and Beta appear.",
            )
        ]
        candidates = [
            {
                "candidate_id": "B0001-glossary-0001",
                "kind": "glossary",
                "src": "Alpha",
                "dst": "阿尔法",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0002-glossary-0001",
                "kind": "glossary",
                "src": "Alpha",
                "dst": "阿爾法",
                "info": "alternate term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0001-summary-0001",
                "kind": "claim",
                "category": "summary",
                "text": "Synthetic summary.",
                "evidence_ids": ["C0001P00001"],
            },
        ]
        with self.assertRaisesRegex(ValueError, "source-term set"):
            auto_extract_knowledge._validate_full_book_synthesis_result(
                {
                    "glossary": [],
                    "summary_claims": [
                        {
                            "text": "Synthetic summary.",
                            "evidence_ids": ["C0001P00001"],
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                },
                candidates,
                {"C0001P00001": paragraphs[0]},
                "R001B0001",
            )

    def test_checkpoint_revalidation_restores_one_unique_existing_glossary_candidate(self):
        paragraph = auto_extract_knowledge.SourceParagraph(
            source_id="C0001P00001",
            filename="chapter.md",
            paragraph_index=1,
            text="Alpha and Beta appear.",
        )
        candidates = [
            {
                "candidate_id": "B0001-glossary-0001",
                "kind": "glossary",
                "src": "Alpha",
                "dst": "阿尔法",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0001-glossary-0002",
                "kind": "glossary",
                "src": "Beta",
                "dst": "贝塔",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0001-summary-0001",
                "kind": "claim",
                "category": "summary",
                "text": "Synthetic summary.",
                "evidence_ids": ["C0001P00001"],
            },
        ]
        result = {
            "glossary": [
                {
                    "src": "Alpha",
                    "dst": "阿尔法",
                    "info": "term",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "summary_claims": [
                {
                    "text": "Synthetic summary.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "worldbuilding_claims": [],
            "narrative_voice_claims": [],
        }
        with self.assertRaisesRegex(ValueError, "source-term set"):
            auto_extract_knowledge._validate_full_book_synthesis_result(
                result,
                candidates,
                {paragraph.source_id: paragraph},
                "R001B0001",
            )

        validated, restored_ids = (
            auto_extract_knowledge._validate_full_book_synthesis_result(
                result,
                candidates,
                {paragraph.source_id: paragraph},
                "R001B0001",
                recover_missing_unique_glossary_candidate=True,
                return_restored_glossary_candidate_ids=True,
            )
        )
        restored = [
            item for item in validated if item["kind"] == "glossary"
        ]
        self.assertEqual(restored_ids, ["B0001-glossary-0002"])
        self.assertEqual(
            [(item["src"], item["dst"]) for item in restored],
            [("Alpha", "阿尔法"), ("Beta", "贝塔")],
        )

    def test_checkpoint_revalidation_rejects_ambiguous_missing_candidate(self):
        paragraph = auto_extract_knowledge.SourceParagraph(
            source_id="C0001P00001",
            filename="chapter.md",
            paragraph_index=1,
            text="Alpha and Beta appear.",
        )
        candidates = [
            {
                "candidate_id": "B0001-glossary-0001",
                "kind": "glossary",
                "src": "Alpha",
                "dst": "阿尔法",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0001-glossary-0002",
                "kind": "glossary",
                "src": "Beta",
                "dst": "贝塔",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0002-glossary-0001",
                "kind": "glossary",
                "src": "Beta",
                "dst": "乙塔",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0001-summary-0001",
                "kind": "claim",
                "category": "summary",
                "text": "Synthetic summary.",
                "evidence_ids": ["C0001P00001"],
            },
        ]
        result = {
            "glossary": [
                {
                    "src": "Alpha",
                    "dst": "阿尔法",
                    "info": "term",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "summary_claims": [
                {
                    "text": "Synthetic summary.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "worldbuilding_claims": [],
            "narrative_voice_claims": [],
        }
        with self.assertRaisesRegex(ValueError, "no unique candidate translation"):
            auto_extract_knowledge._validate_full_book_synthesis_result(
                result,
                candidates,
                {paragraph.source_id: paragraph},
                "R001B0001",
                recover_missing_unique_glossary_candidate=True,
            )

    def test_checkpoint_revalidation_restores_changed_unique_glossary_translation(self):
        paragraph = auto_extract_knowledge.SourceParagraph(
            source_id="C0001P00001",
            filename="chapter.md",
            paragraph_index=1,
            text="Alpha appears.",
        )
        candidates = [
            {
                "candidate_id": "B0001-glossary-0001",
                "kind": "glossary",
                "src": "Alpha",
                "dst": "阿尔法",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0001-summary-0001",
                "kind": "claim",
                "category": "summary",
                "text": "Synthetic summary.",
                "evidence_ids": ["C0001P00001"],
            },
        ]
        result = {
            "glossary": [
                {
                    "src": "Alpha",
                    "dst": "unapproved translation",
                    "info": "term",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "summary_claims": [
                {
                    "text": "Synthetic summary.",
                    "evidence_ids": ["C0001P00001"],
                }
            ],
            "worldbuilding_claims": [],
            "narrative_voice_claims": [],
        }

        with self.assertRaisesRegex(ValueError, "changed a candidate translation"):
            auto_extract_knowledge._validate_full_book_synthesis_result(
                result,
                candidates,
                {paragraph.source_id: paragraph},
                "R001B0001",
            )

        validated, restored_ids = (
            auto_extract_knowledge._validate_full_book_synthesis_result(
                result,
                candidates,
                {paragraph.source_id: paragraph},
                "R001B0001",
                recover_missing_unique_glossary_candidate=True,
                return_restored_glossary_candidate_ids=True,
            )
        )
        self.assertEqual(restored_ids, ["B0001-glossary-0001"])
        self.assertEqual(validated[0]["dst"], "阿尔法")

    def test_full_book_synthesis_prompt_requires_complete_glossary_source_set(self):
        paragraph = auto_extract_knowledge.SourceParagraph(
            source_id="B0001-glossary-0001",
            filename="candidate.json",
            paragraph_index=1,
            text=json.dumps(
                {
                    "candidate_id": "B0001-glossary-0001",
                    "kind": "glossary",
                    "src": "Alpha",
                    "dst": "阿尔法",
                    "info": "term",
                    "evidence_ids": ["C0001P00001"],
                },
                ensure_ascii=False,
            ),
        )
        prompt = auto_extract_knowledge._render_full_book_synthesis_prompt(
            [paragraph]
        )

        self.assertIn("每个不同的 src", prompt)
        self.assertIn("每个 src 恰好输出一次", prompt)
        self.assertIn("唯一 src 集合完全相同", prompt)
        self.assertIn("已有的候选译名", prompt)

    def test_full_book_synthesis_rejects_conflicting_duplicate_glossary_terms(self):
        paragraph = auto_extract_knowledge.SourceParagraph(
            source_id="C0001P00001",
            filename="chapter.md",
            paragraph_index=1,
            text="Alpha appears.",
        )
        candidates = [
            {
                "candidate_id": "B0001-glossary-0001",
                "kind": "glossary",
                "src": "Alpha",
                "dst": "阿尔法",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0001-summary-0001",
                "kind": "claim",
                "category": "summary",
                "text": "Synthetic summary.",
                "evidence_ids": ["C0001P00001"],
            },
        ]
        with self.assertRaisesRegex(ValueError, "conflicting translations"):
            auto_extract_knowledge._validate_full_book_synthesis_result(
                {
                    "glossary": [
                        {
                            "src": "Alpha",
                            "dst": "阿尔法",
                            "info": "first",
                            "evidence_ids": ["C0001P00001"],
                        },
                        {
                            "src": "Alpha",
                            "dst": "阿尔法二",
                            "info": "second",
                            "evidence_ids": ["C0001P00001"],
                        },
                    ],
                    "summary_claims": [
                        {
                            "text": "Synthetic summary.",
                            "evidence_ids": ["C0001P00001"],
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                },
                candidates,
                {paragraph.source_id: paragraph},
                "R001B0001",
            )

    def test_full_book_synthesis_rejects_destination_not_in_candidates(self):
        paragraph = auto_extract_knowledge.SourceParagraph(
            source_id="C0001P00001",
            filename="chapter.md",
            paragraph_index=1,
            text="Alpha appears.",
        )
        candidates = [
            {
                "candidate_id": "B0001-glossary-0001",
                "kind": "glossary",
                "src": "Alpha",
                "dst": "阿尔法",
                "info": "term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0002-glossary-0001",
                "kind": "glossary",
                "src": "Alpha",
                "dst": "阿爾法",
                "info": "alternate term",
                "evidence_ids": ["C0001P00001"],
            },
            {
                "candidate_id": "B0001-summary-0001",
                "kind": "claim",
                "category": "summary",
                "text": "Synthetic summary.",
                "evidence_ids": ["C0001P00001"],
            },
        ]

        with self.assertRaisesRegex(ValueError, "changed a candidate translation"):
            auto_extract_knowledge._validate_full_book_synthesis_result(
                {
                    "glossary": [
                        {
                            "src": "Alpha",
                            "dst": "乙",
                            "info": "term",
                            "evidence_ids": ["C0001P00001"],
                        }
                    ],
                    "summary_claims": [
                        {
                            "text": "Synthetic summary.",
                            "evidence_ids": ["C0001P00001"],
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                },
                candidates,
                {paragraph.source_id: paragraph},
                "R001B0001",
            )
        with self.assertRaisesRegex(ValueError, "changed a candidate translation"):
            auto_extract_knowledge._validate_full_book_synthesis_result(
                {
                    "glossary": [
                        {
                            "src": "Alpha",
                            "dst": "乙",
                            "info": "term",
                            "evidence_ids": ["C0001P00001"],
                        }
                    ],
                    "summary_claims": [
                        {
                            "text": "Synthetic summary.",
                            "evidence_ids": ["C0001P00001"],
                        }
                    ],
                    "worldbuilding_claims": [],
                    "narrative_voice_claims": [],
                },
                candidates,
                {paragraph.source_id: paragraph},
                "R001B0001",
                recover_missing_unique_glossary_candidate=True,
            )

    def test_synthesis_candidate_limit_scales_with_output_budget_and_retry(self):
        limit = synthesis_candidate_batch_limit

        self.assertEqual(limit(8192), 16)
        self.assertEqual(limit(8192, retry_unknown_synthesis=True), 8)
        self.assertEqual(limit(2048), 4)
        self.assertEqual(limit(1024), 2)
        self.assertEqual(limit(256), 1)
        self.assertEqual(
            limit(256, retry_unknown_synthesis=True),
            1,
        )
        self.assertEqual(limit(131072), 32)
        with self.assertRaisesRegex(ValueError, "output batch limits"):
            limit(True)

    def test_full_book_synthesis_uses_bounded_hierarchical_rounds(self):
        paragraphs = [
            auto_extract_knowledge.SourceParagraph(
                source_id=f"C0001P{index:05d}",
                filename="chapter.md",
                paragraph_index=index,
                text=f"Synthetic source paragraph {index}.",
            )
            for index in range(1, 41)
        ]
        candidates = [
            {
                "candidate_id": f"B{index:04d}-summary-0001",
                "kind": "claim",
                "category": "summary",
                "text": f"Candidate {index}: " + ("x" * 600),
                "evidence_ids": [paragraph.source_id],
            }
            for index, paragraph in enumerate(paragraphs, start=1)
        ]
        client = make_client("{}")
        call_count = 0

        async def response_for_synthesis(**kwargs):
            nonlocal call_count
            call_count += 1
            prompt = kwargs["messages"][1]["content"]
            input_candidates = json.loads(
                prompt.split("[批次候选 JSON]\n", 1)[1]
            )
            evidence_ids = list(
                dict.fromkeys(
                    source_id
                    for candidate in input_candidates
                    for source_id in candidate["evidence_ids"]
                )
            )
            response = {
                "glossary": [],
                "summary_claims": [
                    {
                        "text": f"Synthetic synthesized result {call_count}.",
                        "candidate_ids": [
                            candidate["candidate_id"]
                            for candidate in input_candidates
                            if candidate["kind"] == "claim"
                            and candidate["category"] == "summary"
                            and set(candidate["evidence_ids"])
                            .intersection(evidence_ids)
                        ],
                        "evidence_ids": evidence_ids,
                    }
                ],
                "worldbuilding_claims": [],
                "narrative_voice_claims": [],
            }
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content=json.dumps(response, ensure_ascii=False)
                        ),
                        finish_reason="stop",
                    )
                ],
                usage=None,
            )

        client.chat.completions.create.side_effect = response_for_synthesis
        final_candidates, rounds, synthesis_calls = asyncio.run(
            auto_extract_knowledge._synthesize_full_book_candidates(
                client,
                candidates,
                paragraphs,
                tokenizer=CharacterTokenizer(),
                input_token_limit=20000,
                message_overhead_tokens=50,
                max_output_tokens=8192,
                max_provider_calls=10,
                provider_calls_used=4,
            )
        )

        self.assertEqual(len(rounds), 2)
        self.assertEqual(synthesis_calls, call_count)
        self.assertEqual(
            call_count,
            sum(round_record["provider_call_count"] for round_record in rounds),
        )
        self.assertGreaterEqual(call_count, 3)
        self.assertEqual(
            [len(batch["input_candidate_ids"]) for batch in rounds[0]["batches"]],
            [16, 16, 8],
        )
        self.assertTrue(
            all(
                batch["synthesis_batch_policy_version"] == "candidate-cap-v1"
                and batch["synthesis_max_candidates_per_batch"] == 16
                for round_record in rounds
                for batch in round_record["batches"]
            )
        )
        self.assertEqual(len(final_candidates), 1)
        self.assertEqual(
            set(final_candidates[0]["evidence_ids"]),
            {paragraph.source_id for paragraph in paragraphs},
        )

    def test_full_book_synthesis_call_budget_is_reserved_before_client_creation(self):
        (self.raw_dir / "第1話.md").write_text(
            "\n\n".join(("a" * 700, "b" * 700, "c" * 700)),
            encoding="utf-8",
        )
        self._enable_synthetic_verified_book_bundle()
        with patch(
            "scripts.auto_extract_knowledge.get_openai_client"
        ) as client_factory:
            with self.assertRaisesRegex(
                auto_extract_knowledge._KnowledgeBatchCountLimitError,
                "reserve provider calls",
            ):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        **{
                            **self.full_book_budget,
                            "context_window_tokens": 1700,
                            "max_output_tokens": 200,
                            "safety_margin_tokens": 100,
                            "message_overhead_tokens": 100,
                            "max_provider_calls": 3,
                        },
                    )
                )

        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_full_book_batch_failure_writes_no_partial_drafts(self):
        source_paragraphs = ["a" * 700, "b" * 700, "c" * 700]
        (self.raw_dir / "第1話.md").write_text(
            "\n\n".join(source_paragraphs),
            encoding="utf-8",
        )
        self._enable_synthetic_verified_book_bundle()
        first_response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content=json.dumps(
                            {
                                "glossary": [],
                                "summary_claims": [
                                    {
                                        "text": "Synthetic summary claim.",
                                        "evidence_ids": ["C0001P00001"],
                                    }
                                ],
                                "worldbuilding_claims": [],
                                "narrative_voice_claims": [],
                            }
                        )
                    ),
                    finish_reason="stop",
                )
            ],
            usage=None,
        )
        client = make_client("{}")
        client.chat.completions.create.side_effect = [
            first_response,
            RuntimeError("synthetic provider failure"),
        ]
        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ):
            with self.assertRaisesRegex(RuntimeError, "synthetic provider failure"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        **{
                            **self.full_book_budget,
                            "context_window_tokens": 1700,
                            "max_output_tokens": 200,
                            "safety_margin_tokens": 100,
                            "message_overhead_tokens": 100,
                            "max_provider_calls": 5,
                        },
                    )
                )

        self.assertGreater(client.chat.completions.create.await_count, 1)
        self.assertFalse(
            (self.output_dir / "Glossary_draft.json").exists()
        )
        self.assertTrue((self.output_dir / "run.json").is_file())
        self.assertEqual(
            len(list(self.output_dir.glob("*.checkpoint.json"))),
            1,
        )
        self.assertEqual(len(list(self.output_dir.glob("*.intent.json"))), 2)
        retry_client = make_client("{}")
        with (
            patch(
                "scripts.auto_extract_knowledge.get_openai_client",
                return_value=retry_client,
            ),
            self.assertRaisesRegex(ValueError, "automatic resend is refused"),
        ):
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(self.raw_dir),
                    str(self.output_dir),
                    full_book=True,
                    require_book_bundle=True,
                    max_input_characters=10000,
                    catalog_relative_path="catalog.json",
                    checkpoint_relative_path="checkpoint.json",
                    bundle_set_relative_path="bundle-set.json",
                    ai_book_bundle_path="collections/ai/book.json",
                    human_root=str(self.root / "human"),
                    **{
                        **self.full_book_budget,
                        "context_window_tokens": 1700,
                        "max_output_tokens": 200,
                        "safety_margin_tokens": 100,
                        "message_overhead_tokens": 100,
                        "max_provider_calls": 5,
                    },
                )
            )
        self.assertEqual(retry_client.chat.completions.create.await_count, 0)

    def test_extraction_uses_the_configured_model_provider_route(self):
        routes = (
            (
                "gpt-6-luna",
                "JOJO_BASE_URL",
                "jojo",
                "JOJO_API_KEY",
            ),
            (
                "deepseek-v4.1-flash",
                "JYQF_BASE_URL",
                "jyqf",
                "JYQF_API_KEY",
            ),
        )
        response = json.dumps(
            {"glossary": [], "summary": "Synthetic summary."}
        )

        for index, (model, base_url_name, provider_id, api_key_name) in enumerate(
            routes
        ):
            with self.subTest(provider=provider_id):
                client = make_client(response)
                base_url = f"https://{provider_id}.example/v1"
                output_dir = self.root / f"Knowledge-{index}"
                with patch.object(Config, "KNOWLEDGE_MODEL", model):
                    with patch.object(Config, base_url_name, base_url):
                        with patch.object(
                            Config,
                            "PROVIDER_DATA_POLICY",
                            {provider_id: frozenset({"source_text"})},
                        ):
                            with patch(
                                "scripts.auto_extract_knowledge.get_api_key",
                                return_value=f"synthetic-{provider_id}-key",
                            ) as key_loader:
                                with patch(
                                    "scripts.auto_extract_knowledge.get_openai_client",
                                    return_value=client,
                                ) as client_factory:
                                    asyncio.run(
                                        auto_extract_knowledge.extract_knowledge(
                                            str(self.raw_dir), str(output_dir)
                                        )
                                    )

                key_loader.assert_called_once_with(api_key_name)
                client_factory.assert_called_once_with(
                    base_url,
                    f"synthetic-{provider_id}-key",
                    provider_id=provider_id,
                    data_categories={"source_text"},
                    model_id=model,
                    protocol="openai-compatible-chat",
                    allow_insecure_http=False,
                )
                self.assertEqual(
                    client.chat.completions.create.call_args.kwargs["model"],
                    model,
                )
                provenance = json.loads(
                    (
                        output_dir / "KNOWLEDGE_PROVENANCE_draft.json"
                    ).read_text(encoding="utf-8")
                )
                self.assertEqual(
                    provenance["producer"]["provider_id"], provider_id
                )

    def test_unsupported_extraction_model_fails_before_source_read(self):
        with patch.object(Config, "PROOFREAD_MODEL", "unsupported-model"):
            with patch(
                "scripts.auto_extract_knowledge._read_source_chapter"
            ) as source_reader:
                with patch(
                    "scripts.auto_extract_knowledge.get_openai_client"
                ) as client_factory:
                    with self.assertRaisesRegex(
                        ValueError, "Unsupported model name"
                    ):
                        asyncio.run(
                            auto_extract_knowledge.extract_knowledge(
                                str(self.raw_dir), str(self.output_dir)
                            )
                        )

        source_reader.assert_not_called()
        client_factory.assert_not_called()
        self.assertFalse(self.output_dir.exists())

    def test_extraction_reads_only_the_explicit_nested_source_mapping(self):
        raw_file = "Volume 2/第3話.md"
        source_text = "合成章节原文。"
        nested_raw = self.raw_dir / "Volume 2"
        nested_translation = self.root / "translated" / "Ntera"
        nested_raw.mkdir()
        nested_translation.mkdir(parents=True)
        (nested_raw / "第3話.md").write_text(source_text, encoding="utf-8")
        response = {
            "glossary": [{"src": "合成", "dst": "synthetic"}],
            "summary": "Synthetic summary.",
        }
        client = make_client(json.dumps(response, ensure_ascii=False))
        chapter_map = [
            {
                "raw_file": raw_file,
                "translation_file": "Ntera/第3話.md",
                "tm_key": "Volume2/第3話.md",
            }
        ]

        with patch.object(Config, "CHAPTER_MAP", chapter_map):
            with patch.object(Config, "OUTPUT_DIR", str(self.root / "translated")):
                with patch(
                    "scripts.auto_extract_knowledge.get_openai_client",
                    return_value=client,
                ):
                    asyncio.run(
                        auto_extract_knowledge.extract_knowledge(
                            str(self.raw_dir), str(self.output_dir)
                        )
                    )

        provenance = json.loads(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(provenance["summary_source_chapters"], [raw_file])
        self.assertEqual(
            provenance["source_files"][0]["tm_key"], "Volume2/第3話.md"
        )
        self.assertEqual(
            provenance["source_files"][0]["source_sha256"],
            hashlib.sha256(source_text.encode("utf-8")).hexdigest(),
        )

    def test_malformed_response_does_not_create_draft_files(self):
        invalid_results = (
            [],
            {"summary": "summary without glossary"},
            {"glossary": [], "summary": "   "},
            {"glossary": ["not an object"], "summary": "summary"},
            {
                "glossary": [{"src": "source", "dst": ""}],
                "summary": "summary",
            },
            {
                "glossary": [
                    {"src": "source", "dst": "first"},
                    {"src": "source", "dst": "second"},
                ],
                "summary": "summary",
            },
        )

        for result in invalid_results:
            with self.subTest(result=result):
                client = make_client(json.dumps(result, ensure_ascii=False))
                with patch(
                    "scripts.auto_extract_knowledge.get_openai_client",
                    return_value=client,
                ):
                    with self.assertRaises(ValueError):
                        asyncio.run(
                            auto_extract_knowledge.extract_knowledge(
                                str(self.raw_dir), str(self.output_dir)
                            )
                        )

                self.assertFalse(
                    (self.output_dir / "Glossary_draft.json").exists()
                )
                self.assertFalse(
                    (self.output_dir / "STORY_SUMMARY_draft.md").exists()
                )

    def test_existing_draft_is_never_overwritten_or_sent_to_provider(self):
        self.output_dir.mkdir()
        draft_path = self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json"
        draft_path.write_text("preserve this draft", encoding="utf-8")

        with patch(
            "scripts.auto_extract_knowledge.get_openai_client"
        ) as client_factory:
            with self.assertRaises(FileExistsError):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir), str(self.output_dir)
                    )
                )

        self.assertEqual(
            draft_path.read_text(encoding="utf-8"),
            "preserve this draft",
        )
        client_factory.assert_not_called()

    def test_unmatched_glossary_term_is_marked_without_source_occurrences(self):
        response = {
            "glossary": [{"src": "未登場語", "dst": "未登场词"}],
            "summary": "Synthetic chapter summary.",
        }
        client = make_client(json.dumps(response, ensure_ascii=False))

        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ):
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(self.raw_dir), str(self.output_dir)
                )
            )

        provenance = json.loads(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            provenance["glossary_evidence"],
            [{"src": "未登場語", "occurrences": []}],
        )

    def test_source_manifest_records_only_text_within_prompt_limit(self):
        raw_text = "サンプル語。\n\n" + ("synthetic " * 3000)
        (self.raw_dir / "第1話.md").write_text(raw_text, encoding="utf-8")
        client = make_client(
            json.dumps(
                {"glossary": [], "summary": "Synthetic summary."},
                ensure_ascii=False,
            )
        )

        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ):
            asyncio.run(
                auto_extract_knowledge.extract_knowledge(
                    str(self.raw_dir), str(self.output_dir)
                )
            )

        prompt = client.chat.completions.create.call_args.kwargs["messages"][1][
            "content"
        ]
        prompt_sample = prompt.split("[小说内容]\n", 1)[1]
        provenance = json.loads(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(len(prompt_sample), 20000)
        self.assertEqual(
            provenance["prompt_sample_sha256"],
            hashlib.sha256(prompt_sample.encode("utf-8")).hexdigest(),
        )
        self.assertEqual(
            provenance["source_files"][0]["included_characters"],
            len(prompt_sample) - len("\n\n--- 第1話.md ---\n\n"),
        )

    def test_partial_write_failure_leaves_no_complete_provenance_marker(self):
        response = {
            "glossary": [{"src": "サンプル語", "dst": "示例词"}],
            "summary": "Synthetic chapter summary.",
        }
        client = make_client(json.dumps(response, ensure_ascii=False))
        write_child = auto_extract_knowledge.write_new_child_text

        def fail_summary_write(root, filename, content):
            if filename == "STORY_SUMMARY_draft.md":
                raise OSError("synthetic write failure")
            write_child(root, filename, content)

        with patch(
            "scripts.auto_extract_knowledge.get_openai_client",
            return_value=client,
        ):
            with patch(
                "scripts.auto_extract_knowledge.write_new_child_text",
                side_effect=fail_summary_write,
            ):
                with self.assertRaisesRegex(OSError, "synthetic write failure"):
                    asyncio.run(
                        auto_extract_knowledge.extract_knowledge(
                            str(self.raw_dir), str(self.output_dir)
                        )
                    )

        self.assertTrue((self.output_dir / "Glossary_draft.json").exists())
        self.assertFalse((self.output_dir / "STORY_SUMMARY_draft.md").exists())
        self.assertFalse(
            (self.output_dir / "KNOWLEDGE_PROVENANCE_draft.json").exists()
        )

    def test_no_chapters_returns_without_provider_call(self):
        with patch("scripts.auto_extract_knowledge.get_chapters", return_value=[]):
            with patch(
                "scripts.auto_extract_knowledge.get_openai_client"
            ) as client_factory:
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir), str(self.output_dir)
                    )
                )

        self.assertFalse(self.output_dir.exists())
        client_factory.assert_not_called()

    def test_provider_preflight_runs_before_chapter_discovery(self):
        with patch.object(
            Config, "DEEPSEEK_BASE_URL", "https://provider.example/v1"
        ):
            with patch.object(Config, "PROVIDER_DATA_POLICY", {}):
                with patch(
                    "scripts.auto_extract_knowledge.get_api_key",
                    return_value="test-key",
                ):
                    with patch(
                        "scripts.auto_extract_knowledge.get_chapters"
                    ) as chapter_scan:
                        with self.assertRaisesRegex(
                            PermissionError, "not authorized"
                        ):
                            asyncio.run(
                                auto_extract_knowledge.extract_knowledge(
                                    str(self.raw_dir), str(self.output_dir)
                                )
                            )

        chapter_scan.assert_not_called()

    def test_cli_error_does_not_print_exception_message(self):
        stderr = io.StringIO()
        with patch("scripts.auto_extract_knowledge.Config.load_config"):
            with patch.object(
                Config, "WORKSPACE_DIR", str(self.root), create=True
            ):
                with patch.object(
                    Config, "RAW_DIR", str(self.raw_dir), create=True
                ):
                    with patch(
                        "scripts.auto_extract_knowledge.extract_knowledge",
                        new_callable=AsyncMock,
                        side_effect=RuntimeError("SYNTHETIC_PRIVATE_ERROR"),
                    ):
                        with redirect_stderr(stderr):
                            with self.assertRaises(SystemExit) as raised:
                                auto_extract_knowledge.main()

        self.assertEqual(raised.exception.code, 1)
        self.assertIn("Inspect the candidate run record", stderr.getvalue())
        self.assertIn("before retrying", stderr.getvalue())
        self.assertIn("error type: RuntimeError", stderr.getvalue())
        self.assertNotIn("SYNTHETIC_PRIVATE_ERROR", stderr.getvalue())

    def test_cli_reports_source_limit_without_sensitive_error_text(self):
        stderr = io.StringIO()
        with patch("scripts.auto_extract_knowledge.Config.load_config"):
            with patch.object(
                Config, "WORKSPACE_DIR", str(self.root), create=True
            ):
                with patch.object(
                    Config, "RAW_DIR", str(self.raw_dir), create=True
                ):
                    with patch(
                        "scripts.auto_extract_knowledge.extract_knowledge",
                        new_callable=AsyncMock,
                        side_effect=auto_extract_knowledge._SourceChapterSizeLimitError(
                            "SYNTHETIC_PRIVATE_CHAPTER_NAME"
                        ),
                    ):
                        with redirect_stderr(stderr):
                            with self.assertRaises(SystemExit) as raised:
                                auto_extract_knowledge.main()

        self.assertEqual(raised.exception.code, 1)
        self.assertIn("exceeds the configured source read limit", stderr.getvalue())
        self.assertNotIn("SYNTHETIC_PRIVATE_CHAPTER_NAME", stderr.getvalue())

    def test_bounded_cli_bindings_match_selected_project_and_preflight(self):
        workspace = self.root / "project"
        source_root = workspace / "SourceArchive"
        ai_root = workspace / "RAWs_AI"
        knowledge_root = workspace / "Knowledge"
        candidate_dir = knowledge_root / "Candidates" / "k5-run"
        args = Namespace(
            project="synthetic-project",
            config=None,
            candidate_dir=str(candidate_dir),
            expected_source_root=str(source_root),
            expected_ai_root=str(ai_root),
            expected_manifest="source_manifest.json",
            edition_manifest="source_editions_manifest.json",
            expected_model_id="request-model",
            expected_tokenizer_sha256="a" * 64,
            source_manifest="source_manifest.json",
        )
        patches = (
            patch.object(Config, "WORKSPACE_DIR", str(workspace)),
            patch.object(Config, "RAW_DIR", str(source_root)),
            patch.object(Config, "AI_EDITION_ROOT", str(ai_root)),
            patch.object(
                Config,
                "SOURCE_MANIFEST_PATH",
                "source_editions_manifest.json",
            ),
            patch.object(Config, "KNOWLEDGE_MODEL", "configured-model"),
            patch(
                "scripts.auto_extract_knowledge.get_primary_provider_route",
                return_value=SimpleNamespace(request_model="request-model"),
            ),
        )
        with ExitStack() as stack:
            for item in patches:
                stack.enter_context(item)
            result = auto_extract_knowledge._validate_bounded_cli_bindings(args)
            self.assertEqual(result, str(candidate_dir.resolve(strict=False)))

            args.edition_manifest = "source_manifest.json"
            with self.assertRaisesRegex(
                ValueError, "Configured edition manifest differs"
            ):
                auto_extract_knowledge._validate_bounded_cli_bindings(args)
            args.edition_manifest = "source_editions_manifest.json"

            args.source_manifest = "other_source_manifest.json"
            with self.assertRaisesRegex(
                ValueError, "Selected source manifest differs"
            ):
                auto_extract_knowledge._validate_bounded_cli_bindings(args)
            args.source_manifest = "source_manifest.json"

            args.expected_ai_root = str(workspace / "changed-ai-root")
            with self.assertRaisesRegex(ValueError, "AI root differs"):
                auto_extract_knowledge._validate_bounded_cli_bindings(args)

    def test_bounded_cli_revalidates_registered_api_route_before_execution(self):
        from model_capability_store import endpoint_fingerprint

        workspace = self.root / "project"
        source_root = workspace / "SourceArchive"
        ai_root = workspace / "RAWs_AI"
        knowledge_root = workspace / "Knowledge"
        candidate_dir = knowledge_root / "Candidates" / "k5-run"
        endpoint = "https://api.example/v1"
        endpoint_sha256 = endpoint_fingerprint(endpoint)
        capability = {
            "provider_id": "pool-main",
            "model_id": "request-model",
            "endpoint_sha256": endpoint_sha256,
            "protocol": "openai-compatible-chat",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 128000,
            "max_output_tokens": 8192,
            "capability_sha256": "b" * 64,
        }
        args = Namespace(
            project="synthetic-project",
            config=None,
            candidate_dir=str(candidate_dir),
            expected_source_root=str(source_root),
            expected_ai_root=str(ai_root),
            expected_manifest="source_manifest.json",
            edition_manifest="source_editions_manifest.json",
            expected_model_id="request-model",
            expected_tokenizer_sha256="a" * 64,
            expected_provider_id="pool-main",
            expected_endpoint_sha256=endpoint_sha256,
            expected_protocol="openai-compatible-chat",
            expected_capability_sha256="b" * 64,
            context_window_tokens=128000,
            max_output_tokens=8192,
            source_manifest="source_manifest.json",
        )
        patches = (
            patch.object(Config, "WORKSPACE_DIR", str(workspace)),
            patch.object(Config, "RAW_DIR", str(source_root)),
            patch.object(Config, "AI_EDITION_ROOT", str(ai_root)),
            patch.object(
                Config,
                "SOURCE_MANIFEST_PATH",
                "source_editions_manifest.json",
            ),
            patch.object(Config, "KNOWLEDGE_MODEL", "configured-model"),
            patch(
                "scripts.auto_extract_knowledge.get_primary_provider_route",
                return_value=SimpleNamespace(
                    provider_id="pool-main",
                    base_url=endpoint,
                    protocol="openai-compatible-chat",
                    request_model="request-model",
                ),
            ),
            patch(
                "scripts.auto_extract_knowledge.load_api_profile_knowledge_capability",
                return_value=capability,
            ),
        )
        with ExitStack() as stack:
            for item in patches:
                stack.enter_context(item)
            result = auto_extract_knowledge._validate_bounded_cli_bindings(args)
            self.assertEqual(result, str(candidate_dir.resolve(strict=False)))

            args.expected_endpoint_sha256 = "c" * 64
            with self.assertRaisesRegex(ValueError, "differs from preflight"):
                auto_extract_knowledge._validate_bounded_cli_bindings(args)

    def test_extraction_revalidates_capability_before_reading_credentials(self):
        from model_capability_store import endpoint_fingerprint

        endpoint = "https://api.example/v1"
        endpoint_sha256 = endpoint_fingerprint(endpoint)
        capability = {
            "provider_id": "pool-main",
            "model_id": "request-model",
            "endpoint_sha256": endpoint_sha256,
            "protocol": "openai-compatible-chat",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": 128000,
            "max_output_tokens": 8192,
            "capability_sha256": "c" * 64,
        }
        route = SimpleNamespace(
            provider_id="pool-main",
            base_url=endpoint,
            protocol="openai-compatible-chat",
            request_model="request-model",
            api_key_env="SYNTHETIC_API_KEY",
        )

        with (
            patch.object(Config, "KNOWLEDGE_MODEL", "configured-model"),
            patch(
                "scripts.auto_extract_knowledge.get_primary_provider_route",
                return_value=route,
            ),
            patch(
                "scripts.auto_extract_knowledge.load_api_profile_knowledge_capability",
                return_value=capability,
            ),
            patch("scripts.auto_extract_knowledge.get_api_key") as get_api_key,
            patch(
                "scripts.auto_extract_knowledge.get_openai_client"
            ) as get_openai_client,
        ):
            with self.assertRaisesRegex(ValueError, "differs from preflight"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        expected_model_id="request-model",
                        expected_tokenizer_sha256="a" * 64,
                        expected_provider_id="pool-main",
                        expected_endpoint_sha256=endpoint_sha256,
                        expected_protocol="openai-compatible-chat",
                        expected_capability_sha256="b" * 64,
                        context_window_tokens=128000,
                        max_output_tokens=8192,
                    )
                )

        get_api_key.assert_not_called()
        get_openai_client.assert_not_called()

    def test_extraction_rechecks_capability_before_persisting_request_intent(self):
        from model_capability_store import endpoint_fingerprint

        self._enable_synthetic_verified_book_bundle()
        endpoint = "https://api.example/v1"
        endpoint_sha256 = endpoint_fingerprint(endpoint)
        capability = {
            "provider_id": "pool-main",
            "model_id": "request-model",
            "endpoint_sha256": endpoint_sha256,
            "protocol": "openai-compatible-chat",
            "tokenizer_sha256": "a" * 64,
            "context_window_tokens": self.full_book_budget[
                "context_window_tokens"
            ],
            "max_output_tokens": self.full_book_budget["max_output_tokens"],
            "capability_sha256": "b" * 64,
        }
        changed_capability = dict(capability)
        changed_capability["capability_sha256"] = "c" * 64
        route = SimpleNamespace(
            provider_id="pool-main",
            base_url=endpoint,
            protocol="openai-compatible-chat",
            request_model="request-model",
            api_key_env="SYNTHETIC_API_KEY",
        )
        client = make_client("{}")

        with (
            patch.object(Config, "KNOWLEDGE_MODEL", "configured-model"),
            patch(
                "scripts.auto_extract_knowledge.get_primary_provider_route",
                return_value=route,
            ),
            patch(
                "scripts.auto_extract_knowledge.load_api_profile_knowledge_capability",
                side_effect=[capability, changed_capability],
            ) as load_capability,
            patch.object(
                Config,
                "PROVIDER_DATA_POLICY",
                {
                    "pool-main": frozenset(
                        {"source_text", "book_knowledge"}
                    )
                },
            ),
            patch(
                "scripts.auto_extract_knowledge.get_api_key",
                return_value="synthetic-key",
            ),
            patch(
                "scripts.auto_extract_knowledge.resolve_openai_client_settings",
                return_value=(endpoint, "synthetic-key"),
            ),
            patch(
                "scripts.auto_extract_knowledge.get_openai_client",
                return_value=client,
            ),
        ):
            with self.assertRaisesRegex(ValueError, "differs from preflight"):
                asyncio.run(
                    auto_extract_knowledge.extract_knowledge(
                        str(self.raw_dir),
                        str(self.output_dir),
                        full_book=True,
                        require_book_bundle=True,
                        max_input_characters=10000,
                        catalog_relative_path="catalog.json",
                        checkpoint_relative_path="checkpoint.json",
                        bundle_set_relative_path="bundle-set.json",
                        ai_book_bundle_path="collections/ai/book.json",
                        human_root=str(self.root / "human"),
                        expected_model_id="request-model",
                        expected_tokenizer_sha256="a" * 64,
                        expected_provider_id="pool-main",
                        expected_endpoint_sha256=endpoint_sha256,
                        expected_protocol="openai-compatible-chat",
                        expected_capability_sha256="b" * 64,
                        **self.full_book_budget,
                    )
                )

        self.assertEqual(load_capability.call_count, 2)
        client.chat.completions.create.assert_not_awaited()
        self.assertEqual(list(self.output_dir.glob("*.intent.json")), [])

    def test_bounded_cli_requires_project_and_preflight_identity_before_extraction(self):
        stderr = io.StringIO()
        with (
            patch("scripts.auto_extract_knowledge.Config.load_config") as load_config,
            patch(
                "scripts.auto_extract_knowledge.extract_knowledge",
                new_callable=AsyncMock,
            ) as extract,
            patch("sys.argv", ["auto_extract_knowledge.py", "--full-book"]),
            redirect_stderr(stderr),
        ):
            with self.assertRaises(SystemExit) as raised:
                auto_extract_knowledge.main()

        self.assertEqual(raised.exception.code, 1)
        self.assertIn("before retrying", stderr.getvalue())
        self.assertIn("error type: ValueError", stderr.getvalue())
        load_config.assert_called_once_with(project=None, config_file=None)
        extract.assert_not_awaited()
