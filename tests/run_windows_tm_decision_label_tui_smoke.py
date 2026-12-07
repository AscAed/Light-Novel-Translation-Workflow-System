"""Run synthetic Gemini Decision labeling through the Windows keyboard TTY."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tm_decision_labeling import LABEL_SHEET_SCHEMA  # noqa: E402
from tm_reusability_rubric import (  # noqa: E402
    TM_REUSABILITY_SCORE_LABEL_SCHEMA,
)
from tm_decision_trial import TRIAL_SCHEMA_V2, load_trial_input  # noqa: E402


def _write_worksheet(path: Path) -> bytes:
    worksheet = {
        "schema": LABEL_SHEET_SCHEMA,
        "experiment": {
            "dataset_id": "synthetic-windows-tty",
            "cosine_index_id": "synthetic-cosine",
        },
        "split": "development",
        "labeling_protocol_id": "synthetic-label-protocol",
        "records": [
            {
                "query_id": "synthetic-query-001",
                "query": "Synthetic query about the harbor.",
                "candidate_ids": ["synthetic-a", "synthetic-b"],
                "cosine_order": ["synthetic-a", "synthetic-b"],
                "candidates": {
                    "synthetic-a": {
                        "raw": "Synthetic source describing a harbor.",
                        "translated": "Synthetic translation describing a harbor.",
                    },
                    "synthetic-b": {
                        "raw": "Synthetic source describing a mountain.",
                        "translated": "Synthetic translation describing a mountain.",
                    },
                },
            }
        ],
    }
    path.write_text(
        json.dumps(worksheet, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return hashlib.sha256(path.read_bytes()).digest()


def _verify_trial(
    worksheet_path: Path,
    output_path: Path,
    human_score_path: Path,
    worksheet_digest: bytes,
) -> dict:
    if hashlib.sha256(worksheet_path.read_bytes()).digest() != worksheet_digest:
        raise ValueError("The Windows TTY changed the source worksheet.")
    raw_trial = json.loads(output_path.read_text(encoding="utf-8"))
    if raw_trial.get("schema") != TRIAL_SCHEMA_V2:
        raise ValueError("The Windows TTY did not create a trial v2 file.")
    trial, _ = load_trial_input(output_path)
    receipt = trial["label_review_receipt"]
    if (
        receipt["reviewer_label"] != "windows-tty-reviewer"
        or receipt["worksheet_sha256"] != worksheet_digest.hex()
        or receipt["judgment_count"] != 2
    ):
        raise ValueError("The trial receipt does not match the synthetic worksheet.")

    record = trial["records"][0]
    judgments = record["judgments"]
    if set(judgments) != {"synthetic-a", "synthetic-b"}:
        raise ValueError("The labeled trial lost candidate identity.")
    if len(judgments) != 2:
        raise ValueError("The labeled trial does not contain both judgments.")
    if any(
        not isinstance(item.get("relevant"), bool)
        or not isinstance(item.get("translation_faithful"), bool)
        for item in judgments.values()
    ):
        raise ValueError("The labeled trial contains an invalid judgment.")

    score_labels_bytes = human_score_path.read_bytes()
    score_labels = json.loads(score_labels_bytes.decode("utf-8"))
    if (
        score_labels.get("schema") != TM_REUSABILITY_SCORE_LABEL_SCHEMA
        or score_labels.get("split") != "development"
        or score_labels.get("label_review_receipt") != receipt
    ):
        raise ValueError("The human score sidecar is not bound to the same review.")
    score_judgments = score_labels["records"][0]["judgments"]
    if set(score_judgments) != set(judgments):
        raise ValueError("The human score sidecar lost candidate identity.")
    if any(
        not isinstance(item.get("relevant"), bool)
        or not isinstance(item.get("translation_faithful"), bool)
        or type(item.get("reusability_score")) is not int
        or not 0 <= item["reusability_score"] <= 4
        for item in score_judgments.values()
    ):
        raise ValueError("The human score sidecar contains invalid labels.")
    for candidate_id, item in score_judgments.items():
        if {
            "relevant": item["relevant"],
            "translation_faithful": item["translation_faithful"],
        } != judgments[candidate_id]:
            raise ValueError("The score sidecar binary labels do not match the trial.")
    if (
        b"Synthetic source" in score_labels_bytes
        or b"Synthetic translation" in score_labels_bytes
    ):
        raise ValueError("The score sidecar contains candidate text.")
    return trial


def _run_trial_dry_run(
    trial_path: Path,
    results_path: Path,
    environment: dict[str, str],
) -> None:
    results_path.mkdir()
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "run_tm_decision_trial.py"),
            str(trial_path),
            str(results_path),
            "--split",
            "development",
        ],
        cwd=ROOT,
        env=environment,
        check=False,
        shell=False,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        raise ValueError(
            "The labeled trial did not pass dry-run validation "
            f"(exit code {result.returncode})."
        )
    if (
        "Dry run only; no profile or credentials were read." not in result.stdout
        or "Synthetic source" in result.stdout
        or "Synthetic translation" in result.stdout
        or any(results_path.iterdir())
    ):
        raise ValueError("The Decision trial dry-run crossed its local-only boundary.")


def main() -> int:
    if os.name != "nt" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows keyboard TTY.")
        return 2

    with tempfile.TemporaryDirectory(prefix="translatorai-d1-label-tty-") as temp:
        root = Path(temp)
        worksheet_path = root / "worksheet.json"
        output_path = root / "labeled-trial.json"
        human_score_path = root / "labeled-trial.human-scores.json"
        results_path = root / "trial-results"
        local_app_data = root / "local-app-data"
        local_app_data.mkdir()
        worksheet_digest = _write_worksheet(worksheet_path)

        child_environment = os.environ.copy()
        child_environment["LOCALAPPDATA"] = str(local_app_data)

        print(
            "\nSynthetic worksheet ready. In the keyboard menu, type "
            "'command' and press Enter. At the command prompt enter "
            "'/tm-decision-label'; then enter the worksheet and trial paths "
            "and reviewer label shown below. For each displayed candidate, "
            "enter relevance, fidelity, and a 0-4 reusability score, then "
            "confirm with yes."
        )
        print(f"Worksheet: {worksheet_path}")
        print(f"New output: {output_path}")
        print(f"New score labels: {human_score_path}")
        print("Reviewer: windows-tty-reviewer")

        result = subprocess.run(
            [sys.executable, str(ROOT / "run_translator.py")],
            cwd=ROOT,
            env=child_environment,
            check=False,
            shell=False,
        )
        if result.returncode:
            print(f"Unified CLI exited with code {result.returncode}.")
            return 1
        if not output_path.is_file() or not human_score_path.is_file():
            print("The labeled trial and score sidecar were not both created.")
            return 1

        _verify_trial(
            worksheet_path,
            output_path,
            human_score_path,
            worksheet_digest,
        )
        _run_trial_dry_run(output_path, results_path, child_environment)
        print(
            "PASS: Windows keyboard TTY created a validated trial v2, "
            "worksheet-bound 0-4 score sidecar, and passing trial dry-run."
        )
        print("Provider requests: 0. Worksheet changed: no. Trial state written: no.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
