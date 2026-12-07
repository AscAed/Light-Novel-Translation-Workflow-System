"""Verify the API catalog sync action through the Windows keyboard TUI."""

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from interactive_selector import supports_keyboard_selector
from translator_cli import REPO_ROOT, run_session


def main() -> int:
    if not supports_keyboard_selector():
        raise SystemExit("Run this smoke test in a Windows keyboard TTY.")

    calls = []

    def process_runner(arguments, **kwargs):
        calls.append((arguments, kwargs))
        return subprocess.CompletedProcess(arguments, 0)

    result = run_session(process_runner=process_runner)
    expected = [
        sys.executable,
        str(REPO_ROOT / "scripts" / "configure_api_pool.py"),
        "--sync-public-model-catalog",
        "--dry-run",
    ]
    if result != 0 or len(calls) != 1 or calls[0][0] != expected:
        raise SystemExit("API catalog sync TUI action did not match its contract.")
    if calls[0][1].get("shell") is not False:
        raise SystemExit("API catalog sync must use a fixed argv without a shell.")
    print("Windows API catalog sync keyboard TUI smoke passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
