"""Run synthetic source-edition generation and validation in Windows TTY."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from source_editions import validate_source_editions  # noqa: E402
from source_ingestion import (  # noqa: E402
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
)
from source_manifest import load_manifest, verify_manifest_files  # noqa: E402


def _write_catalog(path: Path) -> None:
    catalog = {
        "schema_version": 2,
        "work_id": "12345",
        "episodes": [
            {
                "episode_id": "episode-001",
                "title": "Synthetic Chapter",
                "position": 1,
                "page_url": (
                    "https://example.invalid/works/12345/episodes/episode-001"
                ),
            }
        ],
        "chapters": [
            {
                "group_id": "chapter-one",
                "chapter_id": "chapter-one",
                "title": "Synthetic Chapter Group",
                "level": 1,
                "position_start": 1,
                "position_end": 1,
                "episode_ids": ["episode-001"],
            }
        ],
    }
    path.write_text(
        json.dumps(catalog, indent=2) + "\n",
        encoding="utf-8",
    )


def _create_fixture(root: Path) -> dict[str, object]:
    input_root = root / "input"
    archive_root = root / "archive"
    human_root = root / "human-edition"
    ai_root = root / "ai-edition"
    input_root.mkdir()
    archive_root.mkdir()
    source_bytes = b"Synthetic chapter.\nSecond synthetic paragraph.\n"
    (input_root / "episode-001.txt").write_bytes(source_bytes)
    episode = EpisodeMetadata("episode-001", "Synthetic Chapter", 1)
    collect_source(
        LocalFileAdapter(
            input_root,
            [LocalEpisodeFile(episode, "episode-001.txt")],
        ),
        root=archive_root,
        work_id="12345",
        checkpoint_relative_path="source_checkpoint.json",
    )
    materialize_episode_markdown(
        archive_root,
        work_id="12345",
        episode_id="episode-001",
    )
    catalog_path = archive_root / "source_catalog.json"
    _write_catalog(catalog_path)
    source_manifest_path = archive_root / "source_manifest.json"
    source_manifest_before = source_manifest_path.read_bytes()
    return {
        "input_root": input_root,
        "archive_root": archive_root,
        "catalog_path": catalog_path,
        "human_root": human_root,
        "ai_root": ai_root,
        "source_bytes": source_bytes,
        "source_manifest_sha256": hashlib.sha256(
            source_manifest_before
        ).hexdigest(),
    }


def _run_cli(environment: dict[str, str], fixture: dict[str, object]) -> int:
    archive_root = fixture["archive_root"]
    catalog_path = fixture["catalog_path"]
    human_root = fixture["human_root"]
    ai_root = fixture["ai_root"]
    print(
        "\nIn the unified CLI, run /editions-prepare. Enter the displayed "
        "archive, catalog, human-edition, and AI-edition paths; keep both "
        "manifest defaults, choose no index refresh, leave the byte limit "
        "blank, and confirm with yes. Then run /editions-check with the same "
        "paths and defaults, confirm the read-only check, and run /quit."
    )
    print(f"Archive root: {archive_root}")
    print(f"Catalog: {catalog_path}")
    print(f"Human edition root: {human_root}")
    print(f"AI edition root: {ai_root}")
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
    input_root = fixture["input_root"]
    archive_root = fixture["archive_root"]
    catalog_path = fixture["catalog_path"]
    human_root = fixture["human_root"]
    ai_root = fixture["ai_root"]
    source_bytes = fixture["source_bytes"]
    expected_manifest_sha256 = fixture["source_manifest_sha256"]
    assert isinstance(input_root, Path)
    assert isinstance(archive_root, Path)
    assert isinstance(catalog_path, Path)
    assert isinstance(human_root, Path)
    assert isinstance(ai_root, Path)
    assert isinstance(source_bytes, bytes)
    assert isinstance(expected_manifest_sha256, str)

    if (input_root / "episode-001.txt").read_bytes() != source_bytes:
        raise ValueError("The synthetic input source changed.")
    source_manifest_path = archive_root / "source_manifest.json"
    source_manifest_bytes = source_manifest_path.read_bytes()
    if hashlib.sha256(source_manifest_bytes).hexdigest() != expected_manifest_sha256:
        raise ValueError("Edition generation changed the source manifest.")
    source_manifest = load_manifest(source_manifest_path)
    verify_manifest_files(archive_root, source_manifest)
    raw_artifacts = [
        item
        for item in source_manifest["artifacts"]
        if item["kind"] == "raw_source"
    ]
    if len(raw_artifacts) != 1:
        raise ValueError("Expected one synthetic raw-source artifact.")
    raw_path = archive_root.joinpath(
        *raw_artifacts[0]["relative_path"].split("/")
    )
    if raw_path.read_bytes() != source_bytes:
        raise ValueError("The archived raw source differs from its input.")

    edition_manifest_path = archive_root / "source_editions_manifest.json"
    if not edition_manifest_path.is_file():
        raise ValueError("The CLI did not create the edition manifest.")
    edition_manifest = load_manifest(edition_manifest_path)
    verify_manifest_files(archive_root, edition_manifest)
    report = validate_source_editions(
        source_root=str(archive_root),
        catalog_relative_path=catalog_path.name,
        human_root=str(human_root),
        ai_root=str(ai_root),
        source_manifest_relative_path="source_manifest.json",
        edition_manifest_relative_path="source_editions_manifest.json",
        human_index_relative_path="SOURCE_MAP.json",
        ai_index_relative_path="catalog.json",
    )
    if report.get("status") != "verified" or report.get("episode_count") != 1:
        raise ValueError("The generated editions did not pass verification.")

    human_index = json.loads(
        (human_root / "SOURCE_MAP.json").read_text(encoding="utf-8")
    )
    ai_index = json.loads(
        (ai_root / "catalog.json").read_text(encoding="utf-8")
    )
    human_episode = human_index["episodes"][0]
    ai_episode = ai_index["episodes"][0]
    human_output = human_root.joinpath(
        *human_episode["human_relative_path"].split("/")
    )
    ai_output = ai_root.joinpath(*ai_episode["ai_relative_path"].split("/"))
    if not human_output.is_file() or not ai_output.is_file():
        raise ValueError("An edition mirror file is missing.")
    human_index_path = human_root / "SOURCE_MAP.json"
    ai_index_path = ai_root / "catalog.json"
    if (
        hashlib.sha256(human_index_path.read_bytes()).hexdigest()
        != report["human_index_sha256"]
    ):
        raise ValueError("The human-edition index hash is inconsistent.")
    if (
        hashlib.sha256(ai_index_path.read_bytes()).hexdigest()
        != report["ai_index_sha256"]
    ):
        raise ValueError("The AI-edition index hash is inconsistent.")


def main() -> int:
    if os.name != "nt" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows TTY.")
        return 2

    with tempfile.TemporaryDirectory(
        prefix="translatorai-editions-tty-"
    ) as temporary:
        root = Path(temporary)
        fixture = _create_fixture(root)
        local_app_data = root / "local-app-data"
        local_app_data.mkdir()
        child_environment = os.environ.copy()
        child_environment["LOCALAPPDATA"] = str(local_app_data)
        if _run_cli(child_environment, fixture):
            print("Unified CLI exited before edition generation and validation.")
            return 1
        _verify_fixture(fixture)

    print("Windows source-edition generation and validation TTY smoke passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
