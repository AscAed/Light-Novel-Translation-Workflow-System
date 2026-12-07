import asyncio
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from rag_engine import RAGEngine
from embedding_provider import embedding_identity_for_vector
from gemini_embedding_batch import (
    GeminiEmbeddingBatchPending,
    load_batch_state,
)
from source_ingestion import (
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
)
from tm_review import (
    create_tm_review_template,
    load_reviewed_tm_snapshot,
    publish_reviewed_tm,
)
from scripts.rebuild_tm_embeddings import rebuild_translation_memory_embeddings


class TranslationMemoryReviewTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.source_input = self.root / "source-input"
        self.source_root = self.root / "source"
        self.translation_root = self.root / "translated"
        self.knowledge_root = self.root / "Knowledge"
        for directory in (
            self.source_input,
            self.source_root,
            self.translation_root,
            self.knowledge_root,
        ):
            directory.mkdir()

        self.raw_text = "alpha raw\n\nbeta raw\n"
        self.translation_text = "alpha target\n\nbeta target\n"
        (self.source_input / "chapter.txt").write_bytes(self.raw_text.encode())
        self.artifact_root = self.root / "archive"
        self.artifact_root.mkdir()
        adapter = LocalFileAdapter(
            self.source_input,
            [
                LocalEpisodeFile(
                    EpisodeMetadata("episode-1", "Synthetic chapter", 1),
                    "chapter.txt",
                )
            ],
        )
        collect_source(
            adapter,
            root=str(self.artifact_root),
            work_id="synthetic-work",
            checkpoint_relative_path="checkpoint.json",
        )
        artifact = materialize_episode_markdown(
            str(self.artifact_root),
            work_id="synthetic-work",
            episode_id="episode-1",
        )
        self.source_root = self.artifact_root
        self.translation_path = self.translation_root / "第1話.md"
        self.translation_path.write_bytes(self.translation_text.encode())
        self.tm_path = self.knowledge_root / "translation_memory.json"
        source_digest = hashlib.sha256(self.raw_text.encode()).hexdigest()
        translation_digest = hashlib.sha256(
            self.translation_text.encode()
        ).hexdigest()
        embedding_a = [1.0, 0.0]
        embedding_b = [0.0, 1.0]
        identity = embedding_identity_for_vector(embedding_a)
        self.tm = {
            "chapters": {
                "第1話.md": [
                    {
                        "raw": "alpha raw",
                        "translated": "alpha target",
                        "embedding": embedding_a,
                        "embedding_identity": identity,
                    },
                    {
                        "raw": "beta raw",
                        "translated": "beta target",
                        "embedding": embedding_b,
                        "embedding_identity": identity,
                    },
                ]
            },
            "source_provenance": {
                "第1話.md": {
                    "schema_version": 1,
                    "producer": "synthetic-test",
                    "raw_file": artifact["relative_path"],
                    "raw_sha256": source_digest,
                    "translation_file": "第1話.md",
                    "translation_sha256": translation_digest,
                    "source_version_id": artifact["version_id"],
                    "pair_mappings": [
                        {
                            "pair_index": 1,
                            "raw_paragraph_indices": [1],
                            "translation_paragraph_indices": [1],
                            "trace_status": "matched",
                        },
                        {
                            "pair_index": 2,
                            "raw_paragraph_indices": [2],
                            "translation_paragraph_indices": [2],
                            "trace_status": "matched",
                        },
                    ],
                }
            },
        }
        self.tm_path.write_text(
            json.dumps(self.tm, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self.review_path = self.knowledge_root / "tm-review.json"
        self.bundle_path = self.knowledge_root / "translation_memory_reviewed.json"

    def tearDown(self):
        self.temporary.cleanup()

    def _template(self):
        return create_tm_review_template(
            str(self.tm_path),
            self.review_path.name,
            str(self.source_root),
            str(self.translation_root),
            "source_manifest.json",
        )

    def _complete_receipt(self, decisions=("approved", "rejected")):
        template = json.loads(self.review_path.read_text(encoding="utf-8"))
        template["reviewer"] = {
            "provider_id": "synthetic-reviewer",
            "model_id": "fixture-v1",
            "review_id": "review-001",
        }
        template["reviewed_at_utc"] = "2026-11-15T00:00:00Z"
        for item, decision in zip(template["decisions"], decisions):
            item["decision"] = decision
            item["rationale"] = f"Synthetic decision: {decision}."
        self.review_path.write_text(
            json.dumps(template, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return template

    def _replace_with_repeated_pairs(self):
        self.raw_text = "alpha raw\n\nbeta raw\n\nalpha raw\n"
        self.translation_text = "alpha target\n\nbeta target\n\nalpha target\n"
        (self.source_input / "chapter.txt").write_bytes(self.raw_text.encode())
        adapter = LocalFileAdapter(
            self.source_input,
            [
                LocalEpisodeFile(
                    EpisodeMetadata("episode-1", "Synthetic chapter", 1),
                    "chapter.txt",
                )
            ],
        )
        collect_source(
            adapter,
            root=str(self.artifact_root),
            work_id="synthetic-work",
            checkpoint_relative_path="checkpoint-repeated.json",
        )
        artifact = materialize_episode_markdown(
            str(self.artifact_root),
            work_id="synthetic-work",
            episode_id="episode-1",
        )
        self.translation_path.write_bytes(self.translation_text.encode())
        raw_digest = hashlib.sha256(self.raw_text.encode()).hexdigest()
        translation_digest = hashlib.sha256(
            self.translation_text.encode()
        ).hexdigest()
        pairs = [
            {
                "raw": raw,
                "translated": translated,
                "embedding": [float(index == 1), float(index == 2)],
                "embedding_identity": embedding_identity_for_vector(
                    [float(index == 1), float(index == 2)]
                ),
            }
            for index, (raw, translated) in enumerate(
                (
                    ("alpha raw", "alpha target"),
                    ("beta raw", "beta target"),
                    ("alpha raw", "alpha target"),
                ),
                start=1,
            )
        ]
        self.tm = {
            "chapters": {"第1話.md": pairs},
            "source_provenance": {
                "第1話.md": {
                    "schema_version": 1,
                    "producer": "synthetic-test",
                    "raw_file": artifact["relative_path"],
                    "raw_sha256": raw_digest,
                    "translation_file": "第1話.md",
                    "translation_sha256": translation_digest,
                    "source_version_id": artifact["version_id"],
                    "pair_mappings": [
                        {
                            "pair_index": index,
                            "raw_paragraph_indices": [index],
                            "translation_paragraph_indices": [index],
                            "trace_status": "matched",
                        }
                        for index in range(1, 4)
                    ],
                }
            },
        }
        self.tm_path.write_text(
            json.dumps(self.tm, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _publish(self):
        return publish_reviewed_tm(
            str(self.tm_path),
            str(self.review_path),
            self.bundle_path.name,
            str(self.source_root),
            str(self.translation_root),
            "source_manifest.json",
        )

    def test_rebuild_creates_source_verified_candidate_and_preserves_source_tm(self):
        original_bytes = self.tm_path.read_bytes()
        vectors = [[0.5, 0.5], [0.25, 0.75]]
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
        }
        identity = embedding_identity_for_vector(vectors[0], config)
        with patch.dict(
            os.environ,
            {"TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config)},
        ), patch(
            "scripts.rebuild_tm_embeddings.generate_embeddings",
            return_value=(vectors, identity),
        ) as generate:
            result = rebuild_translation_memory_embeddings(
                str(self.tm_path),
                "translation_memory.reembedded.json",
                str(self.source_root),
                str(self.translation_root),
                "source_manifest.json",
            )

        candidate_path = self.knowledge_root / result["output"]
        candidate = json.loads(candidate_path.read_text(encoding="utf-8"))
        self.assertEqual(self.tm_path.read_bytes(), original_bytes)
        self.assertEqual(result["chapter_count"], 1)
        self.assertEqual(result["pair_count"], 2)
        self.assertEqual(
            [pair["embedding"] for pair in candidate["chapters"]["第1話.md"]],
            vectors,
        )
        self.assertEqual(
            [
                pair["embedding_identity"]
                for pair in candidate["chapters"]["第1話.md"]
            ],
            [identity, identity],
        )
        self.assertEqual(identity["model"], "gemini-embedding-2")
        self.assertEqual(
            identity["task_type"],
            "gemini-embedding-2-search-v1",
        )
        self.assertEqual(
            candidate["source_provenance"],
            self.tm["source_provenance"],
        )
        generate.assert_called_once()
        create_tm_review_template(
            str(candidate_path),
            "reembedded-review.json",
            str(self.source_root),
            str(self.translation_root),
            "source_manifest.json",
        )

    def test_rebuild_rejects_mismatched_embedding_batch_without_writing(self):
        original_bytes = self.tm_path.read_bytes()
        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
        }
        vector = [0.5, 0.5]
        identity = embedding_identity_for_vector(vector, config)
        mismatched_identity = embedding_identity_for_vector(
            [0.25, 0.25, 0.5],
            config,
        )
        cases = (
            ("wrong-count.json", [vector], identity),
            ("wrong-identity.json", [vector, vector], mismatched_identity),
        )

        with patch.dict(
            os.environ,
            {"TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config)},
        ):
            for output_name, vectors, response_identity in cases:
                with self.subTest(output=output_name), patch(
                    "scripts.rebuild_tm_embeddings.generate_embeddings",
                    return_value=(vectors, response_identity),
                ):
                    with self.assertRaisesRegex(
                        ValueError,
                        "Embedding response did not match",
                    ):
                        rebuild_translation_memory_embeddings(
                            str(self.tm_path),
                            output_name,
                            str(self.source_root),
                            str(self.translation_root),
                            "source_manifest.json",
                        )
                    self.assertFalse((self.knowledge_root / output_name).exists())

        self.assertEqual(self.tm_path.read_bytes(), original_bytes)

    def test_rebuild_refuses_existing_candidate_before_provider_call(self):
        output_path = self.knowledge_root / "translation_memory.reembedded.json"
        output_path.write_text("preserve", encoding="utf-8")
        with patch(
            "scripts.rebuild_tm_embeddings.generate_embeddings"
        ) as generate:
            with self.assertRaises(FileExistsError):
                rebuild_translation_memory_embeddings(
                    str(self.tm_path),
                    output_path.name,
                    str(self.source_root),
                    str(self.translation_root),
                    "source_manifest.json",
                )
        self.assertEqual(output_path.read_text(encoding="utf-8"), "preserve")
        generate.assert_not_called()

    def test_rebuild_discards_candidate_if_source_changes_during_provider_call(self):
        output_path = self.knowledge_root / "translation_memory.reembedded.json"
        identity = embedding_identity_for_vector([0.5, 0.5])

        def update_source(_texts, **_kwargs):
            self.translation_path.write_text(
                "changed target\n\nbeta target\n",
                encoding="utf-8",
            )
            return [[0.5, 0.5], [0.25, 0.75]], identity

        with patch(
            "scripts.rebuild_tm_embeddings.generate_embeddings",
            side_effect=update_source,
        ):
            with self.assertRaisesRegex(ValueError, "not fully verified"):
                rebuild_translation_memory_embeddings(
                    str(self.tm_path),
                    output_path.name,
                    str(self.source_root),
                    str(self.translation_root),
                    "source_manifest.json",
                )
        self.assertFalse(output_path.exists())

    def test_rebuild_discards_candidate_if_tm_changes_during_provider_call(self):
        output_path = self.knowledge_root / "translation_memory.reembedded.json"
        identity = embedding_identity_for_vector([0.5, 0.5])

        def update_tm(_texts, **_kwargs):
            changed = json.loads(self.tm_path.read_text(encoding="utf-8"))
            changed["concurrent_change"] = True
            self.tm_path.write_text(
                json.dumps(changed, ensure_ascii=False),
                encoding="utf-8",
            )
            return [[0.5, 0.5], [0.25, 0.75]], identity

        with patch(
            "scripts.rebuild_tm_embeddings.generate_embeddings",
            side_effect=update_tm,
        ):
            with self.assertRaisesRegex(ValueError, "Translation memory changed"):
                rebuild_translation_memory_embeddings(
                    str(self.tm_path),
                    output_path.name,
                    str(self.source_root),
                    str(self.translation_root),
                    "source_manifest.json",
                )
        self.assertFalse(output_path.exists())

    def test_rebuild_provider_failure_leaves_source_and_candidate_unchanged(self):
        original_bytes = self.tm_path.read_bytes()
        output_path = self.knowledge_root / "translation_memory.reembedded.json"
        with patch(
            "scripts.rebuild_tm_embeddings.generate_embeddings",
            side_effect=RuntimeError("synthetic provider failure"),
        ):
            with self.assertRaisesRegex(RuntimeError, "synthetic provider failure"):
                rebuild_translation_memory_embeddings(
                    str(self.tm_path),
                    output_path.name,
                    str(self.source_root),
                    str(self.translation_root),
                    "source_manifest.json",
                )
        self.assertEqual(self.tm_path.read_bytes(), original_bytes)
        self.assertFalse(output_path.exists())

    def test_async_batch_rebuild_recovers_after_candidate_write_interruption(self):
        class FakeBatches:
            def __init__(self, job):
                self.job = job
                self.create_calls = 0

            def create_embeddings(self, **_kwargs):
                self.create_calls += 1
                return SimpleNamespace(
                    name="batches/synthetic-job",
                    state=SimpleNamespace(name="JOB_STATE_PENDING"),
                    dest=None,
                )

            def get(self, *, name):
                self.asserted_name = name
                return self.job

            def list(self):
                return iter(())

        class FakeClient:
            def __init__(self, batches):
                self.batches = batches
                self.models = SimpleNamespace(
                    count_tokens=lambda **_kwargs: SimpleNamespace(
                        total_tokens=64
                    )
                )

            def close(self):
                return None

        config = {
            "provider": "gemini",
            "protocol": "google-genai",
            "model": "gemini-embedding-2",
            "google_data_tier": "paid",
            "model_origin_class": "overseas",
            "model_producer": "Synthetic Provider",
            "model_origin_evidence": "synthetic fixture",
            "model_origin_verified_at": "2026-11-26",
        }
        environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(config),
            "TRANSLATORAI_EMBEDDING_KEY": "synthetic-key",
        }
        state_path = self.root / "gemini-batch-state.json"
        output_name = "translation_memory.gemini-candidate.json"
        original_tm = self.tm_path.read_bytes()
        source_text = [pair["raw"] for pair in self.tm["chapters"]["第1話.md"]]
        vectors = [[0.5, 0.5], [0.25, 0.75]]
        response_job = SimpleNamespace(
            name="batches/synthetic-job",
            state=SimpleNamespace(name="JOB_STATE_SUCCEEDED"),
            dest=SimpleNamespace(
                inlined_embed_content_responses=[
                    SimpleNamespace(
                        error=None,
                        response=SimpleNamespace(
                            embedding=SimpleNamespace(values=vector),
                        ),
                    )
                    for vector in vectors
                ]
            ),
        )
        output_path = self.knowledge_root / output_name

        with patch.dict(os.environ, environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(FakeBatches(None)),
        ):
            with self.assertRaises(GeminiEmbeddingBatchPending):
                rebuild_translation_memory_embeddings(
                    str(self.tm_path),
                    output_name,
                    str(self.source_root),
                    str(self.translation_root),
                    "source_manifest.json",
                    provider_data_policy={"gemini": frozenset({"source_text"})},
                    google_async_batch_state_path=str(state_path),
                    batch_confirmation_fn=lambda _prompt: "SEND",
                )

        self.assertEqual(load_batch_state(state_path)["status"], "submitted")
        self.assertFalse(output_path.exists())

        with patch.dict(os.environ, environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(FakeBatches(response_job)),
        ), patch(
            "scripts.rebuild_tm_embeddings.write_new_child_bytes_atomically",
            side_effect=OSError("synthetic interruption before candidate write"),
        ):
            with self.assertRaisesRegex(OSError, "synthetic interruption"):
                rebuild_translation_memory_embeddings(
                    str(self.tm_path),
                    output_name,
                    str(self.source_root),
                    str(self.translation_root),
                    "source_manifest.json",
                    provider_data_policy={"gemini": frozenset({"source_text"})},
                    google_async_batch_state_path=str(state_path),
                )

        self.assertEqual(
            load_batch_state(state_path)["status"],
            "candidate_ready",
        )
        self.assertFalse(output_path.exists())
        self.assertEqual(self.tm_path.read_bytes(), original_tm)

        with patch.dict(os.environ, environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(FakeBatches(response_job)),
        ):
            result = rebuild_translation_memory_embeddings(
                str(self.tm_path),
                output_name,
                str(self.source_root),
                str(self.translation_root),
                "source_manifest.json",
                provider_data_policy={"gemini": frozenset({"source_text"})},
                google_async_batch_state_path=str(state_path),
            )

        candidate_bytes = output_path.read_bytes()
        candidate = json.loads(candidate_bytes)
        self.assertEqual(result["output_sha256"], hashlib.sha256(candidate_bytes).hexdigest())
        self.assertEqual(
            [pair["embedding"] for pair in candidate["chapters"]["第1話.md"]],
            vectors,
        )
        self.assertEqual(self.tm_path.read_bytes(), original_tm)
        self.assertEqual(
            load_batch_state(state_path)["status"],
            "completed",
        )
        state_text = state_path.read_text(encoding="utf-8")
        for private_text in (*source_text, "synthetic-key"):
            self.assertNotIn(private_text, state_text)

    def test_receipt_is_pending_hash_bound_and_approved_snapshot_is_filtered(self):
        result = self._template()
        receipt = json.loads(self.review_path.read_text(encoding="utf-8"))
        self.assertEqual(result["decision_count"], 2)
        self.assertEqual(
            receipt["candidate_tm_sha256"],
            hashlib.sha256(self.tm_path.read_bytes()).hexdigest(),
        )
        self.assertTrue(
            all(item["decision"] == "pending" for item in receipt["decisions"])
        )
        self.assertEqual(
            result["output_sha256"],
            hashlib.sha256(self.review_path.read_bytes()).hexdigest(),
        )

        self._complete_receipt()
        published = self._publish()
        self.assertEqual(
            published["output_sha256"],
            hashlib.sha256(self.bundle_path.read_bytes()).hexdigest(),
        )
        snapshot = load_reviewed_tm_snapshot(
            str(self.bundle_path),
            str(self.source_root),
            str(self.translation_root),
            "source_manifest.json",
        )

        self.assertEqual(published["approved_pair_count"], 1)
        self.assertEqual(
            [pair["raw"] for pair in snapshot["chapters"]["第1話.md"]],
            ["alpha raw"],
        )
        self.assertEqual(
            [item["pair_index"] for item in snapshot["source_provenance"]["第1話.md"]["pair_mappings"]],
            [1],
        )

    def test_pending_and_stale_receipts_cannot_publish(self):
        self._template()
        with self.assertRaisesRegex(ValueError, "pending or unknown"):
            self._publish()

        self._complete_receipt()
        with self.tm_path.open("a", encoding="utf-8") as stream:
            stream.write(" ")
        with self.assertRaisesRegex(ValueError, "current inputs"):
            self._publish()
        self.assertFalse(self.bundle_path.exists())

    def test_reviewed_snapshot_rejects_source_changes(self):
        self._template()
        self._complete_receipt()
        self._publish()

        self.translation_path.write_text(
            "changed target\n\nbeta target\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "fully verified"):
            load_reviewed_tm_snapshot(
                str(self.bundle_path),
                str(self.source_root),
                str(self.translation_root),
                "source_manifest.json",
            )

    def test_rag_uses_only_the_explicit_reviewed_snapshot(self):
        self._template()
        self._complete_receipt()
        self._publish()
        rag = RAGEngine(
            str(self.tm_path),
            str(self.knowledge_root / "Glossary.json"),
            str(self.knowledge_root / "guidelines.txt"),
            source_root=str(self.source_root),
            source_manifest_path="source_manifest.json",
            reviewed_tm_path=str(self.bundle_path),
            translation_root=str(self.translation_root),
            allow_unreviewed_tm=True,
        )

        with patch.object(
            RAGEngine,
            "_generate_embedding_sync",
            return_value=[1.0, 0.0],
        ):
            result = asyncio.run(
                rag.query_translation_memory("synthetic query", top_k=5)
            )

        self.assertEqual(
            result,
            [{"raw": "alpha raw", "translated": "alpha target"}],
        )
        self.assertEqual(len(rag.tm_data["chapters"]["第1話.md"]), 2)
        self.assertEqual(
            len(rag.tm_retrieval_data["chapters"]["第1話.md"]),
            1,
        )

    def test_repeated_pairs_receive_distinct_review_ids_and_are_preserved(self):
        self._replace_with_repeated_pairs()

        result = self._template()
        receipt = json.loads(self.review_path.read_text(encoding="utf-8"))
        pair_ids = [item["pair_sha256"] for item in receipt["decisions"]]
        self.assertEqual(result["decision_count"], 3)
        self.assertEqual(len(pair_ids), 3)
        self.assertEqual(len(set(pair_ids)), 3)

        self._complete_receipt(("approved", "rejected", "approved"))
        published = self._publish()
        self.assertEqual(
            published["output_sha256"],
            hashlib.sha256(self.bundle_path.read_bytes()).hexdigest(),
        )
        snapshot = load_reviewed_tm_snapshot(
            str(self.bundle_path),
            str(self.source_root),
            str(self.translation_root),
            "source_manifest.json",
        )
        self.assertEqual(
            [
                pair["raw"]
                for pair in snapshot["chapters"]["第1話.md"]
            ],
            ["alpha raw", "alpha raw"],
        )
        self.assertEqual(
            [
                mapping["pair_index"]
                for mapping in snapshot["source_provenance"]["第1話.md"][
                    "pair_mappings"
                ]
            ],
            [1, 2],
        )
        self.assertEqual(
            [
                mapping["source_pair_index"]
                for mapping in snapshot["source_provenance"]["第1話.md"][
                    "pair_mappings"
                ]
            ],
            [1, 3],
        )


if __name__ == "__main__":
    unittest.main()
