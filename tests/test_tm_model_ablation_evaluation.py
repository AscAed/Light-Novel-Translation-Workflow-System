import contextlib
import copy
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.evaluate_tm_model_ablation import main
from tm_decision_evaluation import DATASET_SCHEMA_WITH_CACHED_USAGE
from tm_embedding_evaluation import DATASET_SCHEMA
from tm_evaluation_statistics import QUERY_GROUP_SCHEMA
from tm_model_ablation_evaluation import (
    REPORT_SCHEMA,
    evaluate_model_ablation,
)
import translator_cli


def _identity(model):
    return {
        "schema_version": 1,
        "provider": "gemini",
        "protocol": "google-genai",
        "model": model,
        "task_type": "gemini-embedding-2-search-v1",
        "dimensions": 3,
    }


def _judgment(relevant, faithful):
    return {
        "relevant": relevant,
        "translation_faithful": faithful,
    }


def _embedding_dataset():
    records = [
        (
            "development",
            "q-one",
            ["a", "b"],
            ["b", "a"],
            {
                "a": _judgment(True, False),
                "b": _judgment(True, True),
            },
        ),
        (
            "development",
            "q-two",
            ["c", "d"],
            ["c", "d"],
            {
                "c": _judgment(True, True),
                "d": _judgment(False, True),
            },
        ),
        (
            "development",
            "q-three",
            ["e", "f"],
            ["e", "f"],
            {
                "e": _judgment(True, False),
                "f": _judgment(False, False),
            },
        ),
        (
            "held_out",
            "q-test",
            ["g", "h"],
            ["h", "g"],
            {
                "g": _judgment(True, True),
                "h": _judgment(False, True),
            },
        ),
    ]
    return {
        "schema": DATASET_SCHEMA,
        "experiment": {
            "dataset_id": "model-ablation-synthetic",
            "baseline_index_id": "index-old",
            "candidate_index_id": "index-new",
            "baseline_embedding_identity": _identity("embedding-old"),
            "candidate_embedding_identity": _identity("gemini-embedding-2"),
        },
        "records": [
            {
                "split": split,
                "query_id": query_id,
                "candidate_ids": sorted(set(baseline) | set(candidate)),
                "baseline_order": baseline,
                "candidate_order": candidate,
                "judgments": judgments,
                "baseline_latency_ms": 10.0,
                "candidate_latency_ms": 12.0,
            }
            for split, query_id, baseline, candidate, judgments in records
        ],
    }


def _decision_record(
    query_id,
    order,
    judgments,
    *,
    noul_target,
    choice_target,
    split="development",
):
    decision_scores = {}
    for candidate_id in order:
        probability = 0.95 if candidate_id == noul_target else 0.4
        confidence = max(probability, 1.0 - probability)
        decision_scores[candidate_id] = {
            "relevance_yes_probability": probability,
            "relevance_confidence": confidence,
            "translation_faithful_yes_probability": probability,
            "translation_faithful_confidence": confidence,
        }
    if noul_target == order[0]:
        decision_order = None
        decision_status = "unchanged"
    else:
        decision_order = [
            noul_target,
            *[candidate_id for candidate_id in order if candidate_id != noul_target],
        ]
        decision_status = "promoted"

    if choice_target == "none_usable":
        choice_probabilities = {
            candidate_id: 0.04 / len(order)
            for candidate_id in order
        }
        choice_none_probability = 0.96
        choice_order = []
        choice_status = "no_usable_candidate"
    else:
        choice_probabilities = {
            candidate_id: (
                0.96 if candidate_id == choice_target else 0.04 / (len(order) - 1)
            )
            for candidate_id in order
        }
        choice_none_probability = 0.0
        if choice_target == order[0]:
            choice_order = None
            choice_status = "unchanged"
        else:
            choice_order = [
                choice_target,
                *[
                    candidate_id
                    for candidate_id in order
                    if candidate_id != choice_target
                ],
            ]
            choice_status = "promoted"

    score_values = {
        candidate_id: {
            "score": 4.0 if candidate_id == noul_target else 1.0,
            "probabilities": (
                [0.0, 0.0, 0.0, 0.0, 1.0]
                if candidate_id == noul_target
                else [0.0, 1.0, 0.0, 0.0, 0.0]
            ),
            "confidence": 1.0,
        }
        for candidate_id in order
    }
    score_order = [
        noul_target,
        *[candidate_id for candidate_id in order if candidate_id != noul_target],
    ]
    return {
        "split": split,
        "query_id": query_id,
        "candidate_ids": list(order),
        "cosine_order": list(order),
        "decision_order": decision_order,
        "decision_status": decision_status,
        "decision_scores": decision_scores,
        "choice_status": choice_status,
        "choice_order": choice_order,
        "choice_probabilities": choice_probabilities,
        "choice_none_probability": choice_none_probability,
        "choice_confidence": 0.96,
        "score_status": "valid",
        "score_order": score_order,
        "score_values": score_values,
        "judgments": {candidate_id: judgments[candidate_id] for candidate_id in order},
        "request_count": 1,
        "latency_ms": 8.0,
        "provider_input_tokens": 80,
        "provider_cached_input_tokens": 10,
        "reported_cost": {"amount": 0.001, "currency": "USD"},
    }


def _decision_dataset(index_id, records):
    return {
        "schema": DATASET_SCHEMA_WITH_CACHED_USAGE,
        "experiment": {
            "dataset_id": "model-ablation-synthetic",
            "decision_model_id": "gemini-decision-1",
            "decision_policy_id": "noul-rel-fidelity-0.8-0.15-v1",
            "choice_policy_id": "choice-noul-gated-0.8-0.15-v1",
            "score_policy_id": "tm-reusability-score-0-4-v1",
            "cosine_index_id": index_id,
            "minimum_useful_score": 0.8,
            "minimum_score_margin": 0.15,
        },
        "records": records,
    }


def _decision_datasets(embedding, split="development"):
    baseline_records = []
    candidate_records = []
    for record in embedding["records"]:
        if record["split"] != split:
            continue
        baseline = record["baseline_order"]
        candidate = record["candidate_order"]
        judgments = record["judgments"]
        qid = record["query_id"]
        if qid == "q-one":
            baseline_target, candidate_target, choice_target = "b", "b", "b"
        elif qid == "q-two":
            baseline_target, candidate_target, choice_target = "c", "c", "c"
        elif qid == "q-test":
            baseline_target, candidate_target, choice_target = "g", "g", "g"
        else:
            baseline_target, candidate_target, choice_target = "e", "e", "none_usable"
        baseline_records.append(
            _decision_record(
                qid,
                baseline,
                judgments,
                noul_target=baseline_target,
                choice_target=choice_target,
                split=split,
            )
        )
        candidate_records.append(
            _decision_record(
                qid,
                candidate,
                judgments,
                noul_target=candidate_target,
                choice_target=choice_target,
                split=split,
            )
        )
    return (
        _decision_dataset("index-old", baseline_records),
        _decision_dataset("index-new", candidate_records),
    )


def _query_groups(dataset):
    return {
        "schema": QUERY_GROUP_SCHEMA,
        "experiment": {
            "dataset_id": dataset["experiment"]["dataset_id"],
            "grouping_policy_id": "chapter-groups-v1",
        },
        "records": [
            {
                "split": record["split"],
                "query_id": record["query_id"],
                "group_id": (
                    "chapter-one"
                    if record["query_id"] in {"q-one", "q-three"}
                    else "chapter-two"
                    if record["query_id"] == "q-two"
                    else "chapter-held-out"
                ),
            }
            for record in dataset["records"]
        ],
    }


class TranslationMemoryModelAblationTests(unittest.TestCase):
    def setUp(self):
        self.embedding = _embedding_dataset()
        self.baseline_decision, self.candidate_decision = _decision_datasets(
            self.embedding
        )

    def test_compares_four_ranking_methods_across_both_embedding_indexes(self):
        report = evaluate_model_ablation(
            self.embedding,
            self.baseline_decision,
            self.candidate_decision,
        )
        development = report["splits"]["development"]
        self.assertEqual(report["schema"], REPORT_SCHEMA)
        self.assertEqual(development["query_count"], 3)
        self.assertIn("baseline_choice", development["systems"])
        self.assertIn("candidate_score", development["systems"])
        self.assertEqual(
            development["systems"]["baseline_cosine"]["rankings"]["usable"][
                "top1_accuracy"
            ],
            0.333333,
        )
        self.assertEqual(
            development["systems"]["candidate_cosine"]["rankings"]["usable"][
                "top1_accuracy"
            ],
            0.666667,
        )
        self.assertEqual(
            development["systems"]["baseline_noul"]["rankings"]["usable"][
                "top1_accuracy"
            ],
            0.666667,
        )
        self.assertEqual(
            development["systems"]["baseline_choice"]["rankings"]["usable"][
                "top1_accuracy"
            ],
            0.666667,
        )
        self.assertEqual(
            development["paired_effects"]["embedding_decision_interaction"][
                "usable"
            ]["noul"]["estimate"],
            -0.333333,
        )
        self.assertEqual(
            development["systems"]["baseline_choice"]["status_counts"][
                "no_usable_candidate"
            ],
            1,
        )
        self.assertEqual(
            development["decision_requests"]["baseline_embedding"][
                "provider_input_token_total"
            ],
            240,
        )
        self.assertEqual(
            development["query_latency_ms"]["noul"][
                "baseline_embedding_ms"
            ]["mean"],
            18.0,
        )

        encoded = json.dumps(report)
        for private_id in ("q-one", "candidate-secret", "chapter-one"):
            self.assertNotIn(private_id, encoded)

    def test_cluster_bootstrap_is_paired_by_query_group(self):
        report = evaluate_model_ablation(
            self.embedding,
            self.baseline_decision,
            self.candidate_decision,
            query_groups=_query_groups(self.embedding),
            bootstrap_resamples=100,
        )
        bootstrap = report["splits"]["development"]["cluster_bootstrap"]
        self.assertEqual(bootstrap["resamples"], 100)
        self.assertIn(
            "embedding_decision_interaction",
            bootstrap["metrics"],
        )
        self.assertEqual(
            bootstrap["metrics"]["embedding_decision_interaction"]["usable"][
                "noul"
            ]["query_count"],
            3,
        )

    def test_rejects_decision_capture_with_different_cosine_order(self):
        mismatched = copy.deepcopy(self.embedding)
        mismatched["records"][0]["baseline_order"].reverse()
        with self.assertRaisesRegex(ValueError, "does not match its embedding"):
            evaluate_model_ablation(
                mismatched,
                self.baseline_decision,
                self.candidate_decision,
            )

    def test_rejects_different_decision_policy_between_embedding_arms(self):
        mismatched = copy.deepcopy(self.candidate_decision)
        mismatched["experiment"]["decision_model_id"] = "other-model"
        with self.assertRaisesRegex(ValueError, "same model and frozen policies"):
            evaluate_model_ablation(
                self.embedding,
                self.baseline_decision,
                mismatched,
            )

    def test_requires_capture_for_every_eligible_selected_query(self):
        missing_baseline = copy.deepcopy(self.baseline_decision)
        missing = copy.deepcopy(self.candidate_decision)
        missing_baseline["records"].pop()
        missing["records"].pop()
        with self.assertRaisesRegex(ValueError, "capture is required exactly"):
            evaluate_model_ablation(
                self.embedding,
                missing_baseline,
                missing,
            )

    def test_allows_independent_decision_capture_coverage_per_embedding_arm(self):
        embedding = copy.deepcopy(self.embedding)
        embedding["records"][0]["candidate_order"] = ["b"]
        candidate_decision = copy.deepcopy(self.candidate_decision)
        candidate_decision["records"] = [
            record
            for record in candidate_decision["records"]
            if record["query_id"] != "q-one"
        ]

        report = evaluate_model_ablation(
            embedding,
            self.baseline_decision,
            candidate_decision,
        )

        development = report["splits"]["development"]
        self.assertEqual(development["query_count"], 3)
        self.assertEqual(
            development["decision_requests"]["baseline_embedding"][
                "request_count"
            ],
            3,
        )
        self.assertEqual(
            development["decision_requests"]["candidate_embedding"][
                "request_count"
            ],
            2,
        )

    def test_held_out_requires_matching_held_out_decision_captures(self):
        with self.assertRaisesRegex(ValueError, "capture is required exactly"):
            evaluate_model_ablation(
                self.embedding,
                self.baseline_decision,
                self.candidate_decision,
                split="held_out",
            )

    def test_cli_reports_content_free_aggregate(self):
        development = copy.deepcopy(self.embedding)
        development["records"] = [
            record
            for record in development["records"]
            if record["split"] == "development"
        ]
        baseline, candidate = _decision_datasets(development)
        with tempfile.TemporaryDirectory() as temp_dir:
            paths = self._write_cli_datasets(
                Path(temp_dir),
                development,
                baseline,
                candidate,
            )
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(
                stderr
            ):
                result = main(paths)
        self.assertEqual(result, 0)
        self.assertEqual(stderr.getvalue(), "")
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["schema"], REPORT_SCHEMA)
        self.assertNotIn("q-one", stdout.getvalue())

    def test_unified_cli_runs_evaluator_subprocess_on_synthetic_gold(self):
        development = copy.deepcopy(self.embedding)
        development["records"] = [
            record
            for record in development["records"]
            if record["split"] == "development"
        ]
        baseline, candidate = _decision_datasets(development)
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            paths = [
                directory / "embedding.json",
                directory / "baseline.json",
                directory / "candidate.json",
            ]
            for path, payload in zip(paths, (development, baseline, candidate)):
                path.write_text(json.dumps(payload), encoding="utf-8")

            child_results = []

            def run_child(argv, **kwargs):
                kwargs.pop("stdout", None)
                kwargs.pop("stderr", None)
                result = subprocess.run(
                    argv,
                    capture_output=True,
                    text=True,
                    **kwargs,
                )
                child_results.append(result)
                return result

            answers = iter([*(str(path) for path in paths), "1", "", "yes"])
            interface_output = io.StringIO()
            translator_cli.dispatch(
                "tm-model-ablation-evaluate",
                process_runner=run_child,
                input_fn=lambda _: next(answers),
                output=interface_output,
            )

        self.assertEqual(len(child_results), 1)
        result = child_results[0]
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(result.stderr)
        self.assertEqual(Path(result.args[1]).name, "evaluate_tm_model_ablation.py")
        report = json.loads(result.stdout)
        self.assertEqual(report["schema"], REPORT_SCHEMA)
        development = report["splits"]["development"]
        self.assertEqual(development["query_count"], 3)
        self.assertEqual(
            development["systems"]["candidate_cosine"]["rankings"]["usable"][
                "top1_accuracy"
            ],
            0.666667,
        )
        for private_id in ("q-one", "candidate-secret", "chapter-one"):
            self.assertNotIn(private_id, result.stdout)

    def test_cli_rejects_mixed_split_files_before_reporting(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            paths = self._write_cli_datasets(
                Path(temp_dir),
                self.embedding,
                self.baseline_decision,
                self.candidate_decision,
            )
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(
                stderr
            ):
                result = main(paths)
        self.assertEqual(result, 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("no report was produced", stderr.getvalue())

    def test_development_freeze_and_held_out_are_split_bound_and_one_time(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            state_directory = directory / "state"
            state_directory.mkdir()

            development = copy.deepcopy(self.embedding)
            development["records"] = [
                record
                for record in development["records"]
                if record["split"] == "development"
            ]
            development_baseline, development_candidate = _decision_datasets(
                development,
                split="development",
            )
            development_paths = self._write_cli_datasets(
                directory / "development",
                development,
                development_baseline,
                development_candidate,
            )
            stdout = io.StringIO()
            stderr = io.StringIO()
            with (
                patch("builtins.input", return_value="FREEZE DEVELOPMENT"),
                contextlib.redirect_stdout(stdout),
                contextlib.redirect_stderr(stderr),
            ):
                result = main(
                    [
                        *development_paths,
                        "--freeze-development",
                        "--state-directory",
                        str(state_directory),
                    ]
                )
            self.assertEqual(result, 0, stderr.getvalue())
            self.assertEqual(json.loads(stdout.getvalue())["schema"], REPORT_SCHEMA)
            freeze_path = next(state_directory.glob("*.development-freeze.json"))
            freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
            self.assertEqual(
                freeze["schema"],
                "translatorai.tm-model-ablation-development-freeze.v1",
            )
            self.assertEqual(len(freeze["development_query_id_sha256"]), 3)
            self.assertNotIn("q-one", freeze_path.read_text(encoding="utf-8"))

            held_out = copy.deepcopy(self.embedding)
            held_out["records"] = [
                record
                for record in held_out["records"]
                if record["split"] == "held_out"
            ]
            held_out_baseline, held_out_candidate = _decision_datasets(
                held_out,
                split="held_out",
            )
            held_out_paths = self._write_cli_datasets(
                directory / "held-out",
                held_out,
                held_out_baseline,
                held_out_candidate,
            )
            held_out_stdout = io.StringIO()
            held_out_stderr = io.StringIO()
            with (
                patch("builtins.input", return_value="RUN HELD_OUT ONCE"),
                contextlib.redirect_stdout(held_out_stdout),
                contextlib.redirect_stderr(held_out_stderr),
            ):
                result = main(
                    [
                        *held_out_paths,
                        "--split",
                        "held_out",
                        "--state-directory",
                        str(state_directory),
                    ]
                )
            self.assertEqual(result, 0, held_out_stderr.getvalue())
            self.assertNotIn("q-test", held_out_stdout.getvalue())
            held_out_result_path = next(
                state_directory.glob("*.held-out-result.json")
            )
            held_out_result = json.loads(
                held_out_result_path.read_text(encoding="utf-8")
            )
            self.assertEqual(
                held_out_result["schema"],
                "translatorai.tm-model-ablation-held-out-result.v1",
            )
            self.assertEqual(
                held_out_result["report"]["evaluation_scope"],
                "held_out_only",
            )

            repeated_stderr = io.StringIO()
            with (
                patch("builtins.input", return_value="RUN HELD_OUT ONCE"),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(repeated_stderr),
            ):
                result = main(
                    [
                        *held_out_paths,
                        "--split",
                        "held_out",
                        "--state-directory",
                        str(state_directory),
                    ]
                )
            self.assertEqual(result, 2)
            self.assertIn("no report was produced", repeated_stderr.getvalue())

    def _write_cli_datasets(self, directory, embedding, baseline, candidate):
        directory.mkdir(exist_ok=True)
        paths = []
        for name, payload in (
            ("embedding.json", embedding),
            ("baseline.json", baseline),
            ("candidate.json", candidate),
        ):
            path = directory / name
            path.write_text(json.dumps(payload), encoding="utf-8")
            paths.append(str(path))
        return paths
        self.assertIn("不读取 API profile/凭据，不联网", interface_output.getvalue())


if __name__ == "__main__":
    unittest.main()
