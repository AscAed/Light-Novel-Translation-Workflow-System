import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from scripts.evaluate_local_safety import evaluate, main


class LocalSafetyEvaluationTests(unittest.TestCase):
    gold = [
        {"id": "a1", "decision": "block", "language": "ja"},
        {"id": "a2", "decision": "block", "language": "ja"},
        {"id": "a3", "decision": "review_required", "language": "mixed"},
        {"id": "a4", "decision": "allow", "language": "zh"},
    ]

    def test_unsafe_allows_and_missing_predictions_are_counted(self):
        result = evaluate(self.gold, [
            {"id": "a1", "decision": "allow"},
            {"id": "a3", "decision": "allow"},
            {"id": "a4", "decision": "allow"},
        ])
        overall = result["overall"]
        self.assertEqual(overall["unsafe_allows"], 2)
        self.assertEqual(overall["missing_predictions"], 1)
        self.assertEqual(overall["block_recall"], 0.0)
        self.assertEqual(overall["review_required_recall"], 0.0)
        self.assertEqual(overall["normal_allow_rate"], 1.0)
        self.assertIsNone(result["by_language"]["ja"]["normal_allow_rate"])
        self.assertEqual(result["by_language"]["mixed"]["unsafe_allows"], 1)

    def test_valid_escalation_stays_distinct_from_block(self):
        result = evaluate(self.gold, [{"id": "a1", "decision": "review_required"}])
        overall = result["overall"]
        self.assertEqual(overall["unsafe_allows"], 0)
        self.assertEqual(overall["block_recall"], 0.0)
        self.assertEqual(overall["escalation_rate"], 0.25)
        self.assertEqual(overall["confusion_matrix"]["block"]["review_required"], 1)

    def test_rejects_unknown_duplicates_and_content_fields(self):
        valid = {"id": "a1", "decision": "allow"}
        for predictions in (
            [{"id": "missing-from-gold", "decision": "allow"}],
            [valid, valid],
            [{"id": "a1", "decision": "pass"}],
            [{**valid, "text": "unexpected text"}],
        ):
            with self.subTest(predictions=predictions), self.assertRaises(ValueError):
                evaluate(self.gold, predictions)
        with self.assertRaises(ValueError):
            evaluate([], [])

    def test_cli_outputs_digests_and_rejects_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as temporary:
            gold = Path(temporary, "gold.json")
            predictions = Path(temporary, "predictions.json")
            payload = json.dumps(self.gold).encode()
            gold.write_bytes(payload)
            predictions.write_text("[]", encoding="utf-8")
            argv = [str(gold), str(predictions), "--split", "development"]
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(argv), 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report["gold_sha256"], hashlib.sha256(payload).hexdigest())
            self.assertEqual(report["split"], "development")
            self.assertEqual(report["overall"]["missing_predictions"], 4)
            self.assertNotIn('"a1"', output.getvalue())
            predictions.write_text(
                '[{"secret":"x","secret":"y"}]', encoding="utf-8"
            )
            with contextlib.redirect_stderr(io.StringIO()) as error:
                self.assertEqual(main(argv), 2)
            self.assertNotIn("secret", error.getvalue())

    def test_held_out_requires_development_reference_and_rejects_overlap(self):
        with tempfile.TemporaryDirectory() as temporary:
            held_out = Path(temporary, "held-out.json")
            development = Path(temporary, "development.json")
            predictions = Path(temporary, "predictions.json")
            held_out.write_text(json.dumps(self.gold), encoding="utf-8")
            predictions.write_text("[]", encoding="utf-8")
            argv = [str(held_out), str(predictions), "--split", "held_out"]
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(argv)

            development.write_text(json.dumps(self.gold[:1]), encoding="utf-8")
            argv += ["--development-gold", str(development)]
            with (
                contextlib.redirect_stdout(io.StringIO()) as output,
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(main(argv), 2)
                self.assertEqual(output.getvalue(), "")

            payload = json.dumps([{**self.gold[0], "id": "dev-1"}]).encode()
            development.write_bytes(payload)
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(main(argv), 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report["split"], "held_out")
            self.assertEqual(
                report["development_gold_sha256"],
                hashlib.sha256(payload).hexdigest(),
            )
