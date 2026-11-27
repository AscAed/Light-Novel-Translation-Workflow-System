"""Run a synthetic local source import through the unified Windows TTY."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from source_manifest import load_manifest, verify_manifest_files  # noqa: E402


def _create_fixture(root: Path) -> dict[str, object]:
    source_root = root / "input"
    archive_root = root / "archive"
    source_root.mkdir()
    archive_root.mkdir()

    source_bytes = b"Synthetic source chapter.\nSecond synthetic line.\n"
    (source_root / "episode-001.txt").write_bytes(source_bytes)
    catalog = {
        "schema_version": 1,
        "work_id": "synthetic-local-import",
        "episodes": [
            {
                "episode_id": "episode-001",
                "title": "Synthetic Chapter",
                "position": 1,
                "relative_path": "episode-001.txt",
            }
        ],
    }
    (source_root / "catalog.json").write_text(
        json.dumps(catalog, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "source_root": source_root,
        "archive_root": archive_root,
        "source_bytes": source_bytes,
    }


def _run_cli(environment: dict[str, str]) -> int:
    print(
        "\nIn the unified CLI, run /source-import, enter the displayed input "
        "and archive paths, keep the default manifest/checkpoint names, leave "
        "the byte limit blank, and type yes at the confirmation. After import "
        "completes, run /source-check, enter the archive root, keep the default "
        "manifest name, confirm the read-only check, then run /quit."
    )
    return subprocess.run(
        [
            sys.executable,
            str(ROOT / "run_translator.py"),
            "--line-mode",
        ],
        cwd=ROOT,
        env=environment,
        check=False,
        shell=False,
    ).returncode


def _verify_fixture(fixture: dict[str, object]) -> None:
    source_root = fixture["source_root"]
    archive_root = fixture["archive_root"]
    source_bytes = fixture["source_bytes"]
    assert isinstance(source_root, Path)
    assert isinstance(archive_root, Path)
    assert isinstance(source_bytes, bytes)

    source_path = source_root / "episode-001.txt"
    if source_path.read_bytes() != source_bytes:
        raise ValueError("The synthetic input source changed during import.")

    checkpoint = json.loads(
        (archive_root / "source_checkpoint.json").read_text(encoding="utf-8")
    )
    if (
        checkpoint.get("status") != "complete"
        or checkpoint.get("discovered_episode_ids") != ["episode-001"]
        or checkpoint.get("completed_episode_ids") != ["episode-001"]
    ):
        raise ValueError("The local source checkpoint is incomplete.")

    manifest = load_manifest(archive_root / "source_manifest.json")
    verify_manifest_files(archive_root, manifest)
    raw_artifacts = [
        artifact
        for artifact in manifest["artifacts"]
        if artifact["kind"] == "raw_source"
    ]
    if len(raw_artifacts) != 1:
        raise ValueError("Expected exactly one archived raw source artifact.")
    raw_path = archive_root / raw_artifacts[0]["relative_path"]
    if raw_path.read_bytes() != source_bytes:
        raise ValueError("The raw source artifact does not match its input.")


def main() -> int:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive TTY.")
        return 2

    with tempfile.TemporaryDirectory(
        prefix="translatorai-source-import-tty-"
    ) as temporary:
        root = Path(temporary)
        fixture = _create_fixture(root)
        local_app_data = root / "local-app-data"
        local_app_data.mkdir()
        child_environment = os.environ.copy()
        child_environment["LOCALAPPDATA"] = str(local_app_data)

        print("Synthetic local source fixture is ready.")
        print(f"Source root: {fixture['source_root']}")
        print(f"Catalog: {fixture['source_root'] / 'catalog.json'}")
        print(f"Archive root: {fixture['archive_root']}")
        if _run_cli(child_environment):
            print("Unified CLI exited before the import workflow completed.")
            return 1

        _verify_fixture(fixture)

    print("Windows local source import TTY smoke passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
