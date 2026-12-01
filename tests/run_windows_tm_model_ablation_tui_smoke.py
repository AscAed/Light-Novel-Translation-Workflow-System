"""Run the Gemini Embedding/Decision evaluator through the Windows keyboard TUI."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_tm_model_ablation_evaluation import (  # noqa: E402
    _decision_datasets,
    _embedding_dataset,
)
from tm_model_ablation_evaluation import (  # noqa: E402
    REPORT_SCHEMA,
    evaluate_model_ablation,
)


_SITE_CUSTOMIZE = r"""
import os
from pathlib import Path
import subprocess
import sys

expected_script = Path(
    os.environ["TRANSLATORAI_TTY_EVALUATOR_SCRIPT"]
).resolve()
count_path = Path(os.environ["TRANSLATORAI_TTY_EVALUATOR_COUNT"])
original_run = subprocess.run

def capture_evaluator(command, *args, **kwargs):
    try:
        matches = (
            isinstance(command, (list, tuple))
            and len(command) > 1
            and Path(command[1]).resolve() == expected_script
        )
    except (OSError, TypeError, ValueError):
        matches = False
    if not matches:
        return original_run(command, *args, **kwargs)
    result = original_run(command, *args, **kwargs)
    invocation = (
        int(count_path.read_text(encoding="ascii")) + 1
        if count_path.exists()
        else 1
    )
    count_path.write_text(str(invocation), encoding="ascii")
    return result

subprocess.run = capture_evaluator
"""


def _write_datasets(directory: Path, split: str) -> tuple[Path, Path, Path]:
    embedding = _embedding_dataset()
    embedding["records"] = [
        record
        for record in embedding["records"]
        if record["split"] == split
    ]
    baseline_decision, candidate_decision = _decision_datasets(
        embedding,
        split=split,
    )
    payloads = (
        ("embedding.json", embedding),
        ("baseline-decision.json", baseline_decision),
        ("candidate-decision.json", candidate_decision),
    )
    paths = []
    for name, payload in payloads:
        path = directory / name
        path.write_text(
            json.dumps(payload, ensure_ascii=True, indent=2) + "\n",
            encoding="utf-8",
        )
        paths.append(path)
    return tuple(paths)


def _report_sha256(report: dict) -> str:
    payload = json.dumps(
        report,
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def main() -> int:
    if os.name != "nt" or not (
        sys.stdin.isatty() and sys.stdout.isatty()
    ):
        print("This smoke test requires an interactive Windows keyboard TTY.")
        return 2

    with tempfile.TemporaryDirectory(
        prefix="translatorai-tm-model-ablation-tty-"
    ) as temporary:
        root = Path(temporary)
        development_directory = root / "development-gold"
        held_out_directory = root / "held-out-gold"
        state_directory = root / "evaluation-state"
        local_app_data = root / "local-app-data"
        development_directory.mkdir()
        held_out_directory.mkdir()
        state_directory.mkdir()
        local_app_data.mkdir()
        development_paths = _write_datasets(
            development_directory,
            "development",
        )
        held_out_paths = _write_datasets(held_out_directory, "held_out")
        startup_directory = root / "python-startup"
        startup_directory.mkdir()
        (startup_directory / "sitecustomize.py").write_text(
            _SITE_CUSTOMIZE,
            encoding="ascii",
        )
        count_path = root / "evaluator-invocation-count.txt"
        paths = (*development_paths, *held_out_paths)
        initial_hashes = {
            path: hashlib.sha256(path.read_bytes()).digest()
            for path in paths
        }

        print(
            "\nSynthetic split-only development and held-out gold are ready.\n"
            "Run the unified keyboard TUI action three times. Each time, filter "
            "the main menu by '联合评估 Gemini Decision 与 Embedding' and press "
            "Enter.\nDevelopment paths:"
        )
        for path in development_paths:
            print(path)
        print(
            "First run: choose Development, leave group sidecar blank, type yes.\n"
            "Second run: reuse the development paths, choose '复核报告并冻结 "
            "development', enter this state directory, leave group sidecar "
            "blank, type yes, then type FREEZE DEVELOPMENT at the child prompt.\n"
            "State directory:"
        )
        print(state_directory)
        print("Third run held-out paths:")
        for path in held_out_paths:
            print(path)
        print(
            "Choose '冻结后一次性评估 held-out', enter the same state directory, "
            "leave group sidecar blank, type yes, then type RUN HELD_OUT ONCE. "
            "Inspect the result and filter the main menu by '退出'."
        )
        sys.stdout.flush()

        environment = os.environ.copy()
        environment["LOCALAPPDATA"] = str(local_app_data)
        environment["TRANSLATORAI_TTY_EVALUATOR_SCRIPT"] = str(
            ROOT / "scripts" / "evaluate_tm_model_ablation.py"
        )
        environment["TRANSLATORAI_TTY_EVALUATOR_COUNT"] = str(count_path)
        existing_pythonpath = environment.get("PYTHONPATH", "")
        environment["PYTHONPATH"] = os.pathsep.join(
            value
            for value in (str(startup_directory), existing_pythonpath)
            if value
        )
        for name in (
            "TRANSLATORAI_API_PROFILE_PATH",
            "TRANSLATORAI_API_PROFILE_SHA256",
            "PROVIDER_DATA_POLICY",
            "GEMINI_API_KEY",
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
        ):
            environment.pop(name, None)

        result = subprocess.run(
            [sys.executable, str(ROOT / "run_translator.py")],
            cwd=ROOT,
            env=environment,
            check=False,
            shell=False,
        )
        if result.returncode:
            print(
                "Unified keyboard TUI exited with code "
                f"{result.returncode}."
            )
            return result.returncode

        if not count_path.is_file() or count_path.read_text(
            encoding="ascii"
        ) != "3":
            raise AssertionError(
                "The TUI did not launch all three evaluator operations."
            )
        freeze_artifacts = list(state_directory.glob("*.development-freeze.json"))
        held_out_artifacts = list(state_directory.glob("*.held-out-result.json"))
        development_payloads = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in development_paths
        ]
        development_report = evaluate_model_ablation(*development_payloads)
        held_out_artifact = (
            json.loads(held_out_artifacts[0].read_text(encoding="utf-8"))
            if len(held_out_artifacts) == 1
            else {}
        )
        held_out_report = held_out_artifact.get("report", {})
        freeze = (
            json.loads(freeze_artifacts[0].read_text(encoding="utf-8"))
            if len(freeze_artifacts) == 1
            else {}
        )
        held_out_report_text = json.dumps(
            held_out_report,
            ensure_ascii=True,
            sort_keys=True,
        )
        if (
            development_report.get("schema") != REPORT_SCHEMA
            or set(development_report["splits"]) != {"development"}
            or development_report["splits"]["development"].get("query_count") != 3
            or development_report["splits"]["development"]["systems"]["candidate_cosine"]["rankings"][
                "usable"
            ]["top1_accuracy"]
            != 0.666667
            or any(
                private_id in held_out_report_text
                for private_id in (
                    "q-one",
                    "q-two",
                    "q-three",
                    "q-test",
                    "chapter-one",
                )
            )
            or held_out_report.get("schema") != REPORT_SCHEMA
            or set(held_out_report["splits"]) != {"held_out"}
            or held_out_report["splits"]["held_out"].get("query_count") != 1
            or len(freeze_artifacts) != 1
            or len(held_out_artifacts) != 1
            or freeze.get("development_report_sha256")
            != _report_sha256(development_report)
            or held_out_artifact.get("held_out_report_sha256")
            != _report_sha256(held_out_report)
        ):
            raise AssertionError(
                "The evaluator lifecycle failed its synthetic assertions."
            )
        if any(
            hashlib.sha256(path.read_bytes()).digest() != digest
            for path, digest in initial_hashes.items()
        ):
            raise AssertionError("The evaluator changed an input gold file.")
        print(
            "PASS: Windows keyboard TUI ran development, freeze, and held-out "
            "operations; split reports and state artifacts matched, gold inputs "
            "were unchanged, and no provider request was made."
        )
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
