"""Run a test script with the repository's explicit synthetic runner marker."""

from __future__ import annotations

import builtins
import runpy
import subprocess
import sys
from pathlib import Path


def _install_child_bootstrap(repo_root: Path, bootstrap: Path) -> None:
    original_run = subprocess.run

    def run(*args, **kwargs):
        command = args[0] if args else kwargs.get("args")
        if isinstance(command, (list, tuple)) and len(command) >= 2:
            executable = Path(str(command[0])).resolve()
            script = Path(str(command[1])).resolve()
            if (
                executable == Path(sys.executable).resolve()
                and script.suffix == ".py"
                and script != bootstrap
                and repo_root in script.parents
            ):
                wrapped = [str(executable), str(bootstrap), *map(str, command[1:])]
                if args:
                    args = (wrapped, *args[1:])
                else:
                    kwargs["args"] = wrapped
        return original_run(*args, **kwargs)

    subprocess.run = run


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit("usage: _run_script_with_synthetic_mode.py SCRIPT [ARGS...]")

    script = Path(sys.argv[1]).resolve()
    repo_root = Path(__file__).resolve().parents[1]
    _install_child_bootstrap(repo_root, Path(__file__).resolve())
    sys.path.insert(0, str(script.parent))
    if script.parent.name == "tests":
        sys.path.insert(0, str(repo_root))
    builtins._TRANSLATORAI_SYNTHETIC_TEST_MODE = True
    sys.argv = [str(script), *sys.argv[2:]]
    runpy.run_path(str(script), run_name="__main__")


if __name__ == "__main__":
    main()
