import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from official_model_catalog import (
    build_catalog_field_coverage,
    catalog_field_coverage_fields,
    match_catalog_model,
    validate_catalog_cache,
)
from public_model_binding_store import (
    PublicModelBindingError,
    build_public_model_binding,
    find_public_model_binding,
    load_public_model_bindings,
    public_model_bindings_path,
    remove_public_model_binding,
    save_public_model_binding,
    write_public_model_bindings,
)


_FETCHED_AT = "2026-11-29T08:00:00+00:00"
_GOOGLE_INDEX = """# Gemini models
* [Gemini Decision 1](/docs/models/gemini-decision-1)
* Calibrated decisions.
* `gemini-decision-1`
* [Gemini Embedding 2](/docs/models/gemini-embedding-2)
* Multimodal embeddings.
* `gemini-embedding-2`
"""
_GOOGLE_DECISION = """# Gemini Decision 1
Gemini Decision 1 returns calibrated outcomes with zero output tokens for
shared input up to 262,144 tokens.

## Model code
`gemini-decision-1`
"""
_GOOGLE_EMBEDDING = """# Gemini Embedding 2
## gemini-embedding-2
* **Model code**
  `gemini-embedding-2`
* **Inputs** Text, image, video, audio, PDF
  **Output** Text embeddings
* **Input token limit** 8,192
* **Output dimension size** Flexible, supports: 128 - 3072, Recommended: 768, 1536, 3072
"""
_OPENAI_INDEX = """# All models
## Flagship models
- [GPT-4.1](/api/docs/models/gpt-4.1.md): General model.
"""
_OPENAI_DETAIL = """# GPT-4.1
Model ID: `gpt-4.1`

- Input modalities: text, image
- Output modalities: text
- 1,047,576 context window
- Maximum input tokens: 1,000,000
- 32,768 max output tokens

## Endpoints
| Endpoint | Route | Support |
| --- | --- | --- |
| Responses | `v1/responses` | Supported |
"""
_OPENAI_PRICING = """# Pricing
| Model | Input | Output |
| --- | --- | --- |
| gpt-4.1 | $2.00 | $8.00 |
"""


def _document(kind, url, content):
    return {
        "provider": "google",
        "kind": kind,
        "url": url,
        "fetched_at": _FETCHED_AT,
        "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "content": content,
    }


def _model(model_id, detail_content):
    documents = [
        _document(
            "index",
            "https://aistudio.google.com/docs/models.md",
            _GOOGLE_INDEX,
        ),
        _document(
            "detail",
            f"https://aistudio.google.com/docs/models/{model_id}.md",
            detail_content,
        ),
    ]
    catalog = validate_catalog_cache(
        {
            "version": 1,
            "refreshed_at": _FETCHED_AT,
            "documents": documents,
        }
    )
    return match_catalog_model(model_id, catalog["models"])["matches"][0]["model"]


def _openai_generation_model():
    documents = [
        {
            "provider": "openai",
            "kind": "index",
            "url": "https://developers.openai.com/api/docs/models/all.md",
            "fetched_at": _FETCHED_AT,
            "sha256": hashlib.sha256(_OPENAI_INDEX.encode("utf-8")).hexdigest(),
            "content": _OPENAI_INDEX,
        },
        {
            "provider": "openai",
            "kind": "detail",
            "url": "https://developers.openai.com/api/docs/models/gpt-4.1.md",
            "fetched_at": _FETCHED_AT,
            "sha256": hashlib.sha256(_OPENAI_DETAIL.encode("utf-8")).hexdigest(),
            "content": _OPENAI_DETAIL,
        },
        {
            "provider": "openai",
            "kind": "pricing",
            "url": "https://developers.openai.com/api/docs/pricing.md",
            "fetched_at": _FETCHED_AT,
            "sha256": hashlib.sha256(_OPENAI_PRICING.encode("utf-8")).hexdigest(),
            "content": _OPENAI_PRICING,
        },
    ]
    catalog = validate_catalog_cache(
        {
            "version": 1,
            "refreshed_at": _FETCHED_AT,
            "documents": documents,
        }
    )
    return match_catalog_model("gpt-4.1", catalog["models"])["matches"][0]["model"]


class PublicModelBindingStoreTests(unittest.TestCase):
    def test_decision_binding_round_trips_zero_output_and_public_source(self):
        route = {
            "route_id": "decision",
            "provider_id": "gemini-decision",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-decision-1",
            "protocol": "google-decisions",
        }
        model = _model("gemini-decision-1", _GOOGLE_DECISION)
        model_card_url = (
            "https://deepmind.google/models/model-cards/gemini-3-6-flash/"
        )
        model["source_documents"].append(
            {
                "kind": "model_card",
                "url": model_card_url,
                "fetched_at": _FETCHED_AT,
                "sha256": hashlib.sha256(b"official model card fixture").hexdigest(),
            }
        )
        record = build_public_model_binding(route, model, "exact official ID")

        with tempfile.TemporaryDirectory() as directory:
            profile_path = Path(directory) / "api-pool.json"
            registry_path = public_model_bindings_path(profile_path)
            records = save_public_model_binding([], record)
            write_public_model_bindings(registry_path, records)
            loaded = load_public_model_bindings(registry_path)

        self.assertEqual(len(loaded), 1)
        self.assertEqual(
            loaded[0]["endpoint_sha256"],
            record["endpoint_sha256"],
        )
        self.assertEqual(loaded[0]["official_model_id"], "gemini-decision-1")
        self.assertEqual(loaded[0]["model"]["max_input_tokens"], 262_144)
        self.assertEqual(loaded[0]["model"]["max_output_tokens"], 0)
        self.assertEqual(
            loaded[0]["source"]["url"],
            "https://aistudio.google.com/docs/models/gemini-decision-1.md",
        )
        self.assertEqual(
            loaded[0]["source"]["sha256"],
            hashlib.sha256(_GOOGLE_DECISION.encode("utf-8")).hexdigest(),
        )
        self.assertIn(
            model_card_url,
            {source["url"] for source in loaded[0]["source_documents"]},
        )
        self.assertNotIn("credential_ref", json.dumps(loaded[0]))

    def test_embedding_binding_persists_dimension_contract(self):
        route = {
            "route_id": "embedding",
            "provider_id": "gemini",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-embedding-2",
            "protocol": "google-genai",
        }
        model = _model("gemini-embedding-2", _GOOGLE_EMBEDDING)
        record = build_public_model_binding(route, model, "exact official ID")

        self.assertEqual(record["model"]["model_kind"], "embedding")
        self.assertEqual(record["model"]["max_input_tokens"], 8192)
        self.assertEqual(record["model"]["output_dimension_min"], 128)
        self.assertEqual(record["model"]["output_dimension_max"], 3072)
        self.assertEqual(
            record["model"]["output_dimension_recommended"],
            [768, 1536, 3072],
        )

    def test_embedding_binding_allows_unknown_minimum_with_verified_maximum(self):
        route = {
            "route_id": "embedding",
            "provider_id": "mistral",
            "base_url": "https://api.mistral.ai/v1",
            "model": "codestral-embed",
            "protocol": "openai-compatible",
        }
        model = _model("gemini-embedding-2", _GOOGLE_EMBEDDING)
        model["provider"] = "mistral"
        model["model_id"] = "codestral-embed"
        model["output_dimension_min"] = None
        model["output_dimension_max"] = 3072
        model["output_dimension_recommended"] = []
        source_documents = (
            (
                "index",
                "https://docs.mistral.ai/models",
                "Codestral Embed official model ID.",
            ),
            (
                "detail",
                "https://docs.mistral.ai/models/codestral-embed-25-05",
                "Codestral Embed model details.",
            ),
            (
                "capability",
                "https://docs.mistral.ai/inference/embeddings/code-embeddings",
                "Codestral Embed API default dimension 1536; maximum 3072.",
            ),
        )
        model["source_url"] = source_documents[1][1]
        model["source_document_url"] = source_documents[1][1]
        model["source_document_fetched_at"] = _FETCHED_AT
        model["source_document_sha256"] = hashlib.sha256(
            source_documents[1][2].encode("utf-8")
        ).hexdigest()
        model["source_documents"] = [
            {
                "kind": kind,
                "url": url,
                "fetched_at": _FETCHED_AT,
                "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
            }
            for kind, url, content in source_documents
        ]
        model["capability_status"] = "conflicting_default"
        model["field_coverage"] = build_catalog_field_coverage(
            model,
            [
                {
                    "kind": kind,
                    "url": url,
                    "fetched_at": _FETCHED_AT,
                    "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                    "content": content,
                }
                for kind, url, content in source_documents
            ],
        )
        record = build_public_model_binding(route, model, "exact official ID")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public-model-bindings.json"
            write_public_model_bindings(path, [record])
            loaded = load_public_model_bindings(path)

        self.assertIsNone(loaded[0]["model"]["output_dimension_min"])
        self.assertEqual(loaded[0]["model"]["output_dimension_max"], 3072)
        self.assertEqual(
            loaded[0]["model"]["output_dimension_recommended"],
            [],
        )
        self.assertIn(
            "capability",
            {item["kind"] for item in loaded[0]["source_documents"]},
        )
        coverage = loaded[0]["field_coverage"]["fields"]
        self.assertEqual(coverage["output_dimension_max"]["status"], "parsed")
        self.assertEqual(
            coverage["output_dimension_recommended"]["status"],
            "source-only",
        )
        self.assertEqual(coverage["output_dimension_min"]["status"], "unknown")

        incomplete = dict(model)
        incomplete["output_dimension_max"] = None
        with self.assertRaises(PublicModelBindingError):
            build_public_model_binding(route, incomplete, "exact official ID")

    def test_generation_binding_persists_all_public_source_fingerprints(self):
        route = {
            "route_id": "main",
            "provider_id": "pool-main",
            "base_url": "https://api.example/v1",
            "model": "gpt-4.1",
            "protocol": "openai-responses",
        }
        model = _openai_generation_model()
        record = build_public_model_binding(route, model, "exact official ID")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public-model-bindings.json"
            write_public_model_bindings(path, [record])
            loaded = load_public_model_bindings(path)

        self.assertEqual(loaded[0]["route_id"], "main")
        self.assertEqual(loaded[0]["provider_id"], "pool-main")
        self.assertEqual(loaded[0]["official_provider"], "openai")
        self.assertEqual(loaded[0]["model"]["model_kind"], "generation")
        self.assertEqual(loaded[0]["model"]["aliases"], [])
        self.assertEqual(
            {item["kind"] for item in loaded[0]["source_documents"]},
            {"index", "detail", "pricing"},
        )
        self.assertEqual(
            loaded[0]["model"]["supported_endpoints"],
            ["Responses"],
        )
        self.assertEqual(
            loaded[0]["model"]["pricing"],
            [
                {
                    "schedule": "Pricing",
                    "columns": ["Model", "Input", "Output"],
                    "rows": [["gpt-4.1", "$2.00", "$8.00"]],
                }
            ],
        )
        coverage = loaded[0]["field_coverage"]["fields"]
        self.assertEqual(coverage["context_window_tokens"]["status"], "parsed")
        self.assertEqual(coverage["pricing"]["status"], "parsed")
        self.assertEqual(coverage["tokenizer"]["status"], "unknown")
        self.assertEqual(
            coverage["other_public_metadata"]["status"],
            "source-only",
        )
        detail_sha = next(
            source["sha256"]
            for source in loaded[0]["source_documents"]
            if source["kind"] == "detail"
        )
        self.assertIn(
            detail_sha,
            coverage["context_window_tokens"]["source_sha256"],
        )
        pricing_sha = next(
            source["sha256"]
            for source in loaded[0]["source_documents"]
            if source["kind"] == "pricing"
        )
        self.assertEqual(
            coverage["pricing"]["source_sha256"],
            [pricing_sha],
        )

    def test_generation_binding_preserves_shutdown_lifecycle(self):
        model = _openai_generation_model()
        model["lifecycle"] = "shutdown"
        record = build_public_model_binding(
            {
                "route_id": "main",
                "provider_id": "pool-main",
                "base_url": "https://api.example/v1",
                "model": "gpt-4.1",
                "protocol": "openai-responses",
            },
            model,
            "exact official ID",
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public-model-bindings.json"
            write_public_model_bindings(path, [record])
            loaded = load_public_model_bindings(path)

        self.assertEqual(loaded[0]["model"]["lifecycle"], "shutdown")

    def test_v1_binding_registry_migrates_on_next_write(self):
        route = {
            "route_id": "decision",
            "provider_id": "gemini-decision",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-decision-1",
            "protocol": "google-decisions",
        }
        record = build_public_model_binding(
            route,
            _model("gemini-decision-1", _GOOGLE_DECISION),
            "exact official ID",
        )
        legacy = dict(record)
        legacy.pop("source_documents")
        legacy.pop("field_coverage")
        legacy["model"] = dict(record["model"])
        legacy["model"].pop("aliases")
        legacy["model"].pop("pricing")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public-model-bindings.json"
            path.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "records": [legacy],
                    }
                ),
                encoding="utf-8",
            )
            loaded = load_public_model_bindings(path)
            write_public_model_bindings(path, loaded)
            saved = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(loaded[0]["model"]["aliases"], [])
        self.assertEqual(
            loaded[0]["source_documents"],
            [{"kind": "detail", **legacy["source"]}],
        )
        self.assertEqual(saved["version"], 4)
        self.assertTrue(
            all(
                entry["status"] == "unknown"
                for entry in loaded[0]["field_coverage"]["fields"].values()
            )
        )

    def test_v2_binding_registry_migrates_coverage_as_unknown_on_next_write(self):
        route = {
            "route_id": "decision",
            "provider_id": "gemini-decision",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-decision-1",
            "protocol": "google-decisions",
        }
        current = build_public_model_binding(
            route,
            _model("gemini-decision-1", _GOOGLE_DECISION),
            "exact official ID",
        )
        legacy = dict(current)
        legacy.pop("field_coverage")
        legacy["model"] = dict(legacy["model"])
        legacy["model"].pop("pricing")

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public-model-bindings.json"
            path.write_text(
                json.dumps({"version": 2, "records": [legacy]}),
                encoding="utf-8",
            )
            loaded = load_public_model_bindings(path)
            write_public_model_bindings(path, loaded)
            saved = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(
            set(loaded[0]["field_coverage"]["fields"]),
            set(catalog_field_coverage_fields("decision")),
        )
        self.assertTrue(
            all(
                item["status"] == "unknown"
                and item["source_sha256"] == []
                for item in loaded[0]["field_coverage"]["fields"].values()
            )
        )
        self.assertEqual(saved["version"], 4)
        self.assertEqual(loaded[0]["model"]["pricing"], [])

    def test_v3_binding_migrates_without_losing_existing_field_evidence(self):
        route = {
            "route_id": "decision",
            "provider_id": "gemini-decision",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-decision-1",
            "protocol": "google-decisions",
        }
        record = build_public_model_binding(
            route,
            _model("gemini-decision-1", _GOOGLE_DECISION),
            "exact official ID",
        )
        record["model"].pop("pricing")
        identity_evidence = list(
            record["field_coverage"]["fields"]["identity"]["source_sha256"]
        )

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "public-model-bindings.json"
            path.write_text(
                json.dumps({"version": 3, "records": [record]}),
                encoding="utf-8",
            )
            loaded = load_public_model_bindings(path)
            write_public_model_bindings(path, loaded)
            saved = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(loaded[0]["model"]["pricing"], [])
        self.assertEqual(
            loaded[0]["field_coverage"]["fields"]["pricing"]["status"],
            "unknown",
        )
        self.assertEqual(
            loaded[0]["field_coverage"]["fields"]["identity"]["source_sha256"],
            identity_evidence,
        )
        self.assertEqual(saved["version"], 4)

    def test_invalid_structured_price_matrix_is_rejected(self):
        record = build_public_model_binding(
            {
                "route_id": "main",
                "provider_id": "pool-main",
                "base_url": "https://api.example/v1",
                "model": "gpt-4.1",
                "protocol": "openai-responses",
            },
            _openai_generation_model(),
            "exact official ID",
        )
        record["model"]["pricing"][0]["rows"][0].pop()

        with self.assertRaises(PublicModelBindingError):
            save_public_model_binding([], record)

    def test_field_coverage_rejects_unbacked_status_and_foreign_source(self):
        record = build_public_model_binding(
            {
                "route_id": "decision",
                "provider_id": "gemini-decision",
                "base_url": "https://generativelanguage.googleapis.com",
                "model": "gemini-decision-1",
                "protocol": "google-decisions",
            },
            _model("gemini-decision-1", _GOOGLE_DECISION),
            "exact official ID",
        )
        parsed_without_source = json.loads(json.dumps(record))
        parsed_without_source["field_coverage"]["fields"]["identity"][
            "source_sha256"
        ] = []
        with self.assertRaises(PublicModelBindingError):
            save_public_model_binding([], parsed_without_source)

        foreign_source = json.loads(json.dumps(record))
        foreign_source["field_coverage"]["fields"]["identity"][
            "source_sha256"
        ] = ["0" * 64]
        with self.assertRaises(PublicModelBindingError):
            save_public_model_binding([], foreign_source)

        parsed_missing_value = json.loads(json.dumps(record))
        parsed_missing_value["field_coverage"]["fields"][
            "context_window_tokens"
        ] = {
            "status": "parsed",
            "source_sha256": [record["source"]["sha256"]],
        }
        with self.assertRaises(PublicModelBindingError):
            save_public_model_binding([], parsed_missing_value)

    def test_documented_alias_match_basis_is_persistable(self):
        route = {
            "route_id": "embedding",
            "provider_id": "gemini",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-embedding-2",
            "protocol": "google-genai",
        }
        record = build_public_model_binding(
            route,
            _model("gemini-embedding-2", _GOOGLE_EMBEDDING),
            "documented alias",
        )
        self.assertEqual(record["match_basis"], "documented alias")

    def test_binding_update_is_idempotent_and_exact_route_scoped(self):
        route = {
            "route_id": "decision",
            "provider_id": "gemini-decision",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-decision-1",
            "protocol": "google-decisions",
        }
        record = build_public_model_binding(
            route,
            _model("gemini-decision-1", _GOOGLE_DECISION),
            "exact official ID",
        )
        records = save_public_model_binding([], record)
        records = save_public_model_binding(records, record)

        self.assertEqual(len(records), 1)
        self.assertIs(find_public_model_binding(records, route), records[0])
        changed_route = {**route, "base_url": "https://other.example"}
        self.assertIsNone(find_public_model_binding(records, changed_route))
        remaining, removed = remove_public_model_binding(records, route)
        self.assertTrue(removed)
        self.assertEqual(remaining, [])

    def test_only_parsed_verified_detail_can_be_imported(self):
        route = {
            "route_id": "decision",
            "provider_id": "gemini-decision",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-decision-1",
            "protocol": "google-decisions",
        }
        model = _model("gemini-decision-1", _GOOGLE_DECISION)
        model["detail_status"] = "index only"

        with self.assertRaises(PublicModelBindingError):
            build_public_model_binding(route, model, "exact official ID")

    def test_store_rejects_duplicate_route_records_and_invalid_source_hash(self):
        route = {
            "route_id": "decision",
            "provider_id": "gemini-decision",
            "base_url": "https://generativelanguage.googleapis.com",
            "model": "gemini-decision-1",
            "protocol": "google-decisions",
        }
        record = build_public_model_binding(
            route,
            _model("gemini-decision-1", _GOOGLE_DECISION),
            "exact official ID",
        )
        invalid = {
            **record,
            "source": {**record["source"], "sha256": "not-a-hash"},
        }

        with (
            self.assertRaises(PublicModelBindingError),
            tempfile.TemporaryDirectory() as directory,
        ):
            path = Path(directory) / "public-model-bindings.json"
            write_public_model_bindings(path, [record, record])

        with self.assertRaises(PublicModelBindingError):
            save_public_model_binding([], invalid)


if __name__ == "__main__":
    unittest.main()
