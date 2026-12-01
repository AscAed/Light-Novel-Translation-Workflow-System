"""Run the development calibration analyzer from the Windows keyboard TUI."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.test_gemini_quality_calibration import _review_form  # noqa: E402


def main() -> int:
    if os.name != "nt" or not (
        sys.stdin.isatty() and sys.stdout.isatty()
    ):
        print("This smoke test requires an interactive Windows keyboard TTY.")
        return 2

    with tempfile.TemporaryDirectory(
        prefix="translatorai-gemini-review-calibration-"
    ) as temporary:
        root = Path(temporary)
        reviewer_directory = root / "reviewer-forms"
        reviewer_directory.mkdir()
        forms = (
            reviewer_directory / "reviewer-a.csv",
            reviewer_directory / "reviewer-b.csv",
        )
        forms[0].write_bytes(_review_form("synthetic-reviewer-alpha"))
        forms[1].write_bytes(_review_form("synthetic-reviewer-beta"))
        report_path = root / "calibration-report.json"

        print(
            "\nSynthetic development review forms are ready.\n"
            "In the unified keyboard TUI, filter the main menu by "
            "'分析 Gemini development 盲评表' and press Enter. Then enter:\n"
            "2\n"
            f"{forms[0]}\n"
            f"{forms[1]}\n"
            f"{report_path}\n"
            "yes\n"
            "ANALYZE DEVELOPMENT CALIBRATION\n"
            "Finally filter by '退出' and press Enter.\n"
        )
        sys.stdout.flush()
        environment = os.environ.copy()
        environment["LOCALAPPDATA"] = str(root / "local-app-data")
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
        if not report_path.is_file():
            raise AssertionError("The TUI did not create the calibration report.")

        report_bytes = report_path.read_bytes()
        report = json.loads(report_bytes.decode("utf-8"))
        report_text = report_bytes.decode("utf-8")
        if (
            report.get("split") != "development"
            or report.get("reviewer_count") != 2
            or report.get("seeded_item_count") != 4
            or report.get("severe_item_count") != 3
            or "synthetic-reviewer-" in report_text
            or "Synthetic reviewer rationale" in report_text
            or "candidate_zh" in report_text
            or "青い封筒" in report_text
        ):
            raise AssertionError(
                "The report violated the development aggregate contract."
            )
        print(
            "PASS: Windows keyboard TUI generated a development-only "
            "content-free calibration report; no provider request was made."
        )
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
