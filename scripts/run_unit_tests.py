"""Run all unit tests except the mock-server-only E2E module."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"


def main() -> int:
    modules = sorted(
        f"tests.{path.stem}"
        for path in TESTS.glob("test_*.py")
        if path.name != "test_e2e.py"
    )
    if not modules:
        print("No unit test modules were found.", file=sys.stderr)
        return 2

    env = os.environ.copy()
    env["TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT"] = "1"
    env["TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK"] = "1"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "_run_unittest_with_synthetic_mode.py"),
            *modules,
            "-q",
        ],
        cwd=ROOT,
        env=env,
        check=False,
    )
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
