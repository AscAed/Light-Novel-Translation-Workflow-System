import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from embedding_provider import embedding_identity_for_vector
from gemini_embedding_batch import (
    GeminiEmbeddingBatchError,
    GeminiEmbeddingBatchPending,
    generate_embeddings_async_batch,
    load_batch_state,
)


def _embedding_response(values):
    return SimpleNamespace(
        error=None,
        response=SimpleNamespace(
            embedding=SimpleNamespace(
                values=values,
                statistics=SimpleNamespace(truncated=False),
            ),
        ),
    )


def _job(
    *,
    name="batches/synthetic-job",
    display_name="",
    state="JOB_STATE_PENDING",
    responses=None,
):
    return SimpleNamespace(
        name=name,
        display_name=display_name,
        state=SimpleNamespace(name=state),
        dest=(
            None
            if responses is None
            else SimpleNamespace(inlined_embed_content_responses=responses)
        ),
    )


class FakeBatches:
    def __init__(
        self,
        *,
        state_path=None,
        create_result=None,
        create_error=None,
        listed_jobs=(),
        get_result=None,
    ):
        self.state_path = state_path
        self.create_result = create_result
        self.create_error = create_error
        self.listed_jobs = list(listed_jobs)
        self.get_result = get_result
        self.create_calls = []
        self.get_calls = []
        self.list_calls = 0

    def create_embeddings(self, *, model, src, config):
        self.create_calls.append((model, src, config))
        if self.state_path is not None:
            state = json.loads(Path(self.state_path).read_text(encoding="utf-8"))
            if state["status"] != "sent_unknown":
                raise AssertionError("send intent was not durable before submission")
        if self.create_error is not None:
            raise self.create_error
        return self.create_result

    def list(self):
        self.list_calls += 1
        return iter(self.listed_jobs)

    def get(self, *, name):
        self.get_calls.append(name)
        return self.get_result


class FakeClient:
    def __init__(self, batches):
        self.batches = batches
        self.models = FakeModels()
        self.closed = False

    def close(self):
        self.closed = True


class FakeModels:
    def __init__(self):
        self.count_calls = []
        self.count_result = SimpleNamespace(total_tokens=64)
        self.count_error = None

    def count_tokens(self, *, model, contents):
        self.count_calls.append((model, contents))
        if self.count_error is not None:
            raise self.count_error
        return self.count_result


class GeminiEmbeddingBatchTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.state_path = self.root / "batch-state.json"
        self.texts = ["source one", "source two"]
        self.policy = {"gemini": frozenset({"source_text"})}
        self.environment = {
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(
                {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "google_data_tier": "paid",
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Provider",
                    "model_origin_evidence": "synthetic fixture",
                    "model_origin_verified_at": "2026-11-26",
                }
            ),
            "TRANSLATORAI_EMBEDDING_KEY": "synthetic-key",
        }

    def tearDown(self):
        self.temporary.cleanup()

    def _run(self, *, state_path=None, texts=None, confirm_send=None):
        return generate_embeddings_async_batch(
            self.texts if texts is None else texts,
            state_path=self.state_path if state_path is None else state_path,
            output_filename="translation_memory.candidate.json",
            source_tm_sha256="a" * 64,
            source_manifest_sha256="b" * 64,
            item_count=len(self.texts if texts is None else texts),
            chapter_count=1,
            provider_data_policy=self.policy,
            api_timeout=2,
            confirm_send=confirm_send or (lambda _prompt: "SEND"),
        )

    def test_async_batch_submission_uses_genai_sdk_loopback_contract(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                return

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(
                    {
                        "path": self.path,
                        "key": self.headers.get("x-goog-api-key"),
                        "body": body,
                    }
                )
                if self.path.endswith(":countTokens"):
                    result = {"totalTokens": 64}
                else:
                    batch = body.get("batch", {})
                    result = {
                        "name": "batches/loopback-job",
                        "metadata": {
                            "displayName": batch.get("displayName"),
                            "state": "JOB_STATE_PENDING",
                        },
                    }
                payload = json.dumps(result).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_address[1]}"
        from google import genai
        from google.genai import types

        real_client = genai.Client

        def create_loopback_client(*, api_key, http_options):
            return real_client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    base_url=endpoint,
                    api_version=http_options.api_version,
                    timeout=http_options.timeout,
                    retry_options=http_options.retry_options,
                ),
            )

        environment = {
            **self.environment,
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(
                {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "output_dimensionality": 1024,
                    "google_data_tier": "paid",
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Provider",
                    "model_origin_evidence": "synthetic fixture",
                    "model_origin_verified_at": "2026-11-26",
                }
            ),
            "MOCK_SERVER_PORT": "",
            "NO_PROXY": "127.0.0.1,localhost",
            "no_proxy": "127.0.0.1,localhost",
        }
        try:
            with patch.dict(os.environ, environment), patch(
                "google.genai.Client",
                side_effect=create_loopback_client,
            ):
                with self.assertRaises(GeminiEmbeddingBatchPending) as pending:
                    self._run()
        finally:
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(pending.exception.job_name, "batches/loopback-job")
        self.assertEqual(len(requests), 2)
        count_request, request = requests
        self.assertEqual(
            count_request["path"],
            "/v1beta/models/gemini-embedding-2:countTokens",
        )
        self.assertEqual(
            [
                item["parts"][0]["text"]
                for item in count_request["body"]["contents"]
            ],
            ["title: none | text: source one", "title: none | text: source two"],
        )
        self.assertEqual(
            request["path"],
            "/v1beta/models/gemini-embedding-2:asyncBatchEmbedContent",
        )
        self.assertEqual(request["key"], "synthetic-key")
        batch = request["body"]["batch"]
        self.assertEqual(batch["displayName"], pending.exception.display_name)
        sdk_requests = batch["inputConfig"]["requests"]["requests"]
        self.assertEqual(
            [
                item["request"]["content"]["parts"][0]["text"]
                for item in sdk_requests
            ],
            [
                "title: none | text: source one",
                "title: none | text: source two",
            ],
        )
        self.assertEqual(
            [
                item["request"]["outputDimensionality"]
                for item in sdk_requests
            ],
            [1024, 1024],
        )
        self.assertTrue(
            all("autoTruncate" not in item["request"] for item in sdk_requests)
        )
        state = load_batch_state(self.state_path)
        self.assertEqual(state["status"], "submitted")
        self.assertEqual(state["job_name"], "batches/loopback-job")
        state_text = self.state_path.read_text(encoding="utf-8")
        self.assertNotIn("source one", state_text)
        self.assertNotIn("source two", state_text)
        self.assertNotIn("synthetic-key", state_text)

    def test_submit_records_content_free_intent_then_resume_validates_ordered_results(self):
        pending_job = _job(display_name="unused")
        batches = FakeBatches(
            state_path=self.state_path,
            create_result=pending_job,
        )
        client = FakeClient(batches)
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=client,
        ):
            with self.assertRaises(GeminiEmbeddingBatchPending) as pending:
                self._run()

        self.assertEqual(pending.exception.job_name, "batches/synthetic-job")
        state = load_batch_state(self.state_path)
        self.assertEqual(state["status"], "submitted")
        state_text = self.state_path.read_text(encoding="utf-8")
        self.assertNotIn("source one", state_text)
        self.assertNotIn("source two", state_text)
        self.assertNotIn("synthetic-key", state_text)
        model, source, create_config = batches.create_calls[0]
        self.assertEqual(model, "gemini-embedding-2")
        self.assertNotIn(
            state["request_sha256"][:16],
            create_config["display_name"],
        )
        self.assertEqual(
            [
                item["parts"][0]["text"]
                for item in source["inlined_requests"]["contents"]
            ],
            [
                "title: none | text: source one",
                "title: none | text: source two",
            ],
        )
        self.assertIn("display_name", create_config)
        self.assertTrue(client.closed)

        vectors = [[1.0, 0.0], [0.0, 1.0]]
        completed = _job(
            state="JOB_STATE_SUCCEEDED",
            responses=[
                _embedding_response(vectors[0]),
                _embedding_response(vectors[1]),
            ],
        )
        resume_client = FakeClient(
            FakeBatches(get_result=completed),
        )
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=resume_client,
        ):
            result_vectors, identity = self._run(
                confirm_send=lambda _prompt: self.fail(
                    "resume must not request a new-send confirmation"
                )
            )

        self.assertEqual(result_vectors, vectors)
        self.assertEqual(
            identity,
            embedding_identity_for_vector(
                vectors[0],
                {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "google_data_tier": "paid",
                },
            ),
        )
        self.assertEqual(resume_client.batches.get_calls, ["batches/synthetic-job"])
        self.assertEqual(load_batch_state(self.state_path)["status"], "job_succeeded")
        self.assertTrue(resume_client.closed)

    def test_oversized_input_fails_before_batch_intent_or_submission(self):
        batches = FakeBatches()
        client = FakeClient(batches)
        client.models.count_result = SimpleNamespace(total_tokens=8193)
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=client,
        ):
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "exceeds the 8192-token",
            ):
                self._run(texts=["synthetic oversized source"])

        self.assertFalse(self.state_path.exists())
        self.assertEqual(batches.create_calls, [])
        self.assertEqual(len(client.models.count_calls), 1)
        self.assertTrue(client.closed)

    def test_successful_batch_rejects_provider_reported_truncation(self):
        submit_client = FakeClient(
            FakeBatches(create_result=_job(state="JOB_STATE_PENDING"))
        )
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=submit_client,
        ):
            with self.assertRaises(GeminiEmbeddingBatchPending):
                self._run()

        truncated = _job(
            state="JOB_STATE_SUCCEEDED",
            responses=[
                SimpleNamespace(
                    error=None,
                    response=SimpleNamespace(
                        embedding=SimpleNamespace(
                            values=[1.0, 0.0],
                            statistics=SimpleNamespace(truncated=True),
                        )
                    ),
                ),
                _embedding_response([0.0, 1.0]),
            ],
        )
        resume_client = FakeClient(FakeBatches(get_result=truncated))
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=resume_client,
        ):
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "output failed validation",
            ):
                self._run()

        self.assertEqual(load_batch_state(self.state_path)["status"], "failed")
        self.assertTrue(resume_client.closed)

    def test_lost_submit_response_reconciles_by_unique_display_name_without_resend(self):
        first_batches = FakeBatches(
            state_path=self.state_path,
            create_error=TimeoutError("response lost"),
        )
        first_client = FakeClient(first_batches)
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=first_client,
        ):
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "status is unknown",
            ):
                self._run()
        state = load_batch_state(self.state_path)
        self.assertEqual(state["status"], "sent_unknown")
        self.assertIsNone(state["job_name"])

        recovered = _job(
            name="batches/recovered-job",
            display_name=state["display_name"],
            state="JOB_STATE_SUCCEEDED",
            responses=[
                _embedding_response([0.5, 0.5]),
                _embedding_response([0.25, 0.75]),
            ],
        )
        resume_batches = FakeBatches(
            listed_jobs=[recovered],
            get_result=recovered,
        )
        resume_client = FakeClient(resume_batches)
        with patch.dict(os.environ, self.environment, clear=True), patch(
            "gemini_embedding_batch._create_client",
            return_value=resume_client,
        ):
            vectors, _identity = self._run()

        self.assertEqual(len(vectors), 2)
        self.assertEqual(resume_batches.list_calls, 1)
        self.assertEqual(resume_batches.create_calls, [])
        self.assertEqual(resume_batches.get_calls, ["batches/recovered-job"])
        self.assertEqual(
            load_batch_state(self.state_path)["status"],
            "job_succeeded",
        )

    def test_unknown_submit_without_matching_job_never_resubmits(self):
        batches = FakeBatches(
            state_path=self.state_path,
            create_error=TimeoutError("response lost"),
        )
        with patch.dict(os.environ, self.environment, clear=True), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(batches),
        ):
            with self.assertRaises(GeminiEmbeddingBatchError):
                self._run()

        resume_batches = FakeBatches()
        with patch.dict(os.environ, self.environment, clear=True), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(resume_batches),
        ):
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "Do not submit again",
            ):
                self._run()
        self.assertEqual(resume_batches.create_calls, [])
        self.assertEqual(load_batch_state(self.state_path)["status"], "sent_unknown")

    def test_non_paid_binding_is_rejected_before_state_or_client(self):
        environment = {
            **self.environment,
            "TRANSLATORAI_EMBEDDING_CONFIG": json.dumps(
                {
                    "provider": "gemini",
                    "protocol": "google-genai",
                    "model": "gemini-embedding-2",
                    "google_data_tier": "free_approved",
                    "model_origin_class": "overseas",
                    "model_producer": "Synthetic Provider",
                    "model_origin_evidence": "synthetic fixture",
                    "model_origin_verified_at": "2026-11-26",
                }
            ),
        }
        with patch.dict(os.environ, environment), patch(
            "gemini_embedding_batch._create_client"
        ) as create_client:
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "paid Gemini Embedding 2",
            ):
                self._run()
        self.assertFalse(self.state_path.exists())
        create_client.assert_not_called()

    def test_changed_source_or_model_request_cannot_resume_saved_job(self):
        batches = FakeBatches(
            state_path=self.state_path,
            create_result=_job(),
        )
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(batches),
        ):
            with self.assertRaises(GeminiEmbeddingBatchPending):
                self._run()

        resume_batches = FakeBatches()
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(resume_batches),
        ):
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "does not match",
            ):
                self._run(texts=["changed source", "source two"])
        self.assertEqual(resume_batches.get_calls, [])
        self.assertEqual(load_batch_state(self.state_path)["status"], "submitted")

    def test_partial_or_invalid_results_fail_without_returning_vectors(self):
        batches = FakeBatches(
            state_path=self.state_path,
            create_result=_job(),
        )
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(batches),
        ):
            with self.assertRaises(GeminiEmbeddingBatchPending):
                self._run()

        invalid_job = _job(
            state="JOB_STATE_SUCCEEDED",
            responses=[
                _embedding_response([1.0, 0.0]),
                SimpleNamespace(error=SimpleNamespace(code=3), response=None),
            ],
        )
        resume_batches = FakeBatches(get_result=invalid_job)
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(resume_batches),
        ):
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "output failed validation",
            ):
                self._run()
        self.assertEqual(load_batch_state(self.state_path)["status"], "failed")

    def test_expired_remote_job_is_terminal(self):
        batches = FakeBatches(
            state_path=self.state_path,
            create_result=_job(),
        )
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=FakeClient(batches),
        ):
            with self.assertRaises(GeminiEmbeddingBatchPending):
                self._run()

        expired = _job(state="JOB_STATE_EXPIRED")
        resume_client = FakeClient(FakeBatches(get_result=expired))
        with patch.dict(os.environ, self.environment), patch(
            "gemini_embedding_batch._create_client",
            return_value=resume_client,
        ):
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "expired",
            ):
                self._run()

        self.assertEqual(load_batch_state(self.state_path)["status"], "failed")
        self.assertEqual(
            resume_client.batches.get_calls,
            ["batches/synthetic-job"],
        )

    def test_first_submission_requires_exact_tty_confirmation(self):
        batches = FakeBatches()
        environment = dict(self.environment)
        environment.pop("TRANSLATORAI_EMBEDDING_KEY")
        with (
            patch.dict(os.environ, environment, clear=True),
            patch(
                "gemini_embedding_batch._create_client",
                return_value=FakeClient(batches),
            ),
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as resolve_credential,
        ):
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "not confirmed",
            ):
                self._run(confirm_send=lambda _prompt: "yes")
        resolve_credential.assert_not_called()
        self.assertFalse(self.state_path.exists())
        self.assertEqual(batches.create_calls, [])

    def test_first_submission_rejects_missing_grant_before_key_or_intent(self):
        environment = dict(self.environment)
        environment.pop("TRANSLATORAI_EMBEDDING_KEY")
        self.policy = {}
        confirm_send = MagicMock(return_value="SEND")
        with (
            patch.dict(os.environ, environment, clear=True),
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as resolve_credential,
            patch("gemini_embedding_batch._create_client") as create_client,
        ):
            with self.assertRaises(PermissionError):
                self._run(confirm_send=confirm_send)

        resolve_credential.assert_not_called()
        create_client.assert_not_called()
        confirm_send.assert_not_called()
        self.assertFalse(self.state_path.exists())

    def test_first_submission_rejects_unknown_origin_before_key_or_intent(self):
        environment = dict(self.environment)
        environment.pop("TRANSLATORAI_EMBEDDING_KEY")
        confirm_send = MagicMock(return_value="SEND")
        with (
            patch.dict(os.environ, environment, clear=True),
            patch(
                "api_pool.model_origin_class_for_provider",
                return_value="unknown",
            ) as origin_lookup,
            patch(
                "api_pool_runtime.get_runtime_profile_credential"
            ) as resolve_credential,
            patch("gemini_embedding_batch._create_client") as create_client,
        ):
            with self.assertRaisesRegex(PermissionError, "origin is unknown"):
                self._run(confirm_send=confirm_send)

        origin_lookup.assert_called_once_with(
            "gemini",
            "gemini-embedding-2",
        )
        resolve_credential.assert_not_called()
        create_client.assert_not_called()
        confirm_send.assert_not_called()
        self.assertFalse(self.state_path.exists())

    def test_state_path_inside_repository_is_rejected(self):
        repository_state = Path(__file__).resolve().parents[1] / "batch-state.json"
        with patch.dict(os.environ, self.environment, clear=True), patch(
            "gemini_embedding_batch._create_client"
        ) as create_client:
            with self.assertRaisesRegex(
                GeminiEmbeddingBatchError,
                "outside the repository",
            ):
                self._run(state_path=repository_state)
        create_client.assert_not_called()


if __name__ == "__main__":
    unittest.main()
