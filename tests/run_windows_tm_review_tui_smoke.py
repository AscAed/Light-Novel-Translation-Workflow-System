"""Run a synthetic TM review and publish flow through the Windows TTY."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from embedding_provider import embedding_identity_for_vector  # noqa: E402
from source_ingestion import (  # noqa: E402
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
)
from tm_review import load_reviewed_tm_snapshot  # noqa: E402


def _create_fixture(root: Path) -> dict[str, object]:
    input_root = root / "input"
    source_root = root / "SourceArchive"
    translation_root = root / "translations"
    knowledge_root = root / "Knowledge"
    for directory in (input_root, source_root, translation_root, knowledge_root):
        directory.mkdir(parents=True)

    raw_text = "Synthetic source paragraph one.\n\nSynthetic source paragraph two.\n"
    translated_text = (
        "Synthetic translation paragraph one.\n\n"
        "Synthetic translation paragraph two.\n"
    )
    (input_root / "episode-1.txt").write_text(raw_text, encoding="utf-8")
    (translation_root / "episode-1.md").write_text(
        translated_text,
        encoding="utf-8",
    )
    adapter = LocalFileAdapter(
        input_root,
        [
            LocalEpisodeFile(
                EpisodeMetadata("episode-1", "Synthetic chapter", 1),
                "episode-1.txt",
            )
        ],
    )
    collect_source(
        adapter,
        root=source_root,
        work_id="synthetic-tm-review",
        checkpoint_relative_path="source_checkpoint.json",
    )
    artifact = materialize_episode_markdown(
        source_root,
        work_id="synthetic-tm-review",
        episode_id="episode-1",
    )

    vector = [1.0, 0.0]
    identity = embedding_identity_for_vector(vector)
    tm = {
        "chapters": {
            "episode-1.md": [
                {
                    "raw": "Synthetic source paragraph one.",
                    "translated": "Synthetic translation paragraph one.",
                    "embedding": vector,
                    "embedding_identity": identity,
                },
                {
                    "raw": "Synthetic source paragraph two.",
                    "translated": "Synthetic translation paragraph two.",
                    "embedding": [0.0, 1.0],
                    "embedding_identity": identity,
                },
            ]
        },
        "source_provenance": {
            "episode-1.md": {
                "schema_version": 1,
                "producer": "synthetic-windows-tty",
                "raw_file": artifact["relative_path"],
                "raw_sha256": hashlib.sha256(raw_text.encode("utf-8")).hexdigest(),
                "translation_file": "episode-1.md",
                "translation_sha256": hashlib.sha256(
                    translated_text.encode("utf-8")
                ).hexdigest(),
                "source_version_id": artifact["version_id"],
                "pair_mappings": [
                    {
                        "pair_index": index,
                        "raw_paragraph_indices": [index],
                        "translation_paragraph_indices": [index],
                        "trace_status": "matched",
                    }
                    for index in (1, 2)
                ],
            }
        },
    }
    tm_path = knowledge_root / "translation_memory.json"
    tm_path.write_text(
        json.dumps(tm, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "source_root": source_root,
        "translation_root": translation_root,
        "tm_path": tm_path,
        "review_path": knowledge_root / "tm-review.json",
        "review_name": "tm-review.json",
        "snapshot_path": knowledge_root / "translation_memory.reviewed.json",
        "snapshot_name": "translation_memory.reviewed.json",
        "raw_text": raw_text,
        "translated_text": translated_text,
        "tm_bytes": tm_path.read_bytes(),
        "manifest_path": source_root / "source_manifest.json",
        "manifest_bytes": (source_root / "source_manifest.json").read_bytes(),
    }


def _run_cli(environment: dict[str, str], step: str) -> int:
    print(
        f"\nTTY step: {step}. In the unified CLI run the displayed slash "
        "command, enter the fixture paths, keep source_manifest.json, leave "
        "AI edition root blank, and confirm the displayed local-only action "
        "with yes. Run /quit when the command returns to the menu."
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


def _complete_synthetic_review(fixture: dict[str, object]) -> None:
    review_path = fixture["review_path"]
    assert isinstance(review_path, Path)
    review_bytes = review_path.read_bytes()
    if fixture["raw_text"].encode("utf-8") in review_bytes:
        raise ValueError("The pending review template contains source text.")
    if fixture["translated_text"].encode("utf-8") in review_bytes:
        raise ValueError("The pending review template contains translation text.")

    review = json.loads(review_bytes)
    if (
        review.get("schema_version") != 1
        or len(review.get("decisions", [])) != 2
        or any(item.get("decision") != "pending" for item in review["decisions"])
    ):
        raise ValueError("The CLI did not create a complete pending TM template.")

    review["reviewer"] = {
        "provider_id": "synthetic-reviewer",
        "model_id": "fixture-v1",
        "review_id": "windows-tm-tty-fixture",
    }
    review["reviewed_at_utc"] = "2026-11-24T00:00:00Z"
    for index, item in enumerate(review["decisions"]):
        item["decision"] = "approved" if index == 0 else "rejected"
        item["rationale"] = (
            "Synthetic fixture decision: "
            + ("approved." if index == 0 else "rejected.")
        )
    review_path.write_text(
        json.dumps(review, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )


def _verify_published_snapshot(fixture: dict[str, object]) -> None:
    tm_path = fixture["tm_path"]
    source_root = fixture["source_root"]
    translation_root = fixture["translation_root"]
    snapshot_path = fixture["snapshot_path"]
    manifest_path = fixture["manifest_path"]
    assert isinstance(tm_path, Path)
    assert isinstance(source_root, Path)
    assert isinstance(translation_root, Path)
    assert isinstance(snapshot_path, Path)
    assert isinstance(manifest_path, Path)

    if tm_path.read_bytes() != fixture["tm_bytes"]:
        raise ValueError("The CLI changed the original translation memory.")
    if manifest_path.read_bytes() != fixture["manifest_bytes"]:
        raise ValueError("The CLI changed the source manifest.")
    snapshot = load_reviewed_tm_snapshot(
        str(snapshot_path),
        str(source_root),
        str(translation_root),
        "source_manifest.json",
    )
    chapter = snapshot["chapters"]["episode-1.md"]
    if (
        len(chapter) != 1
        or chapter[0]["raw"] != "Synthetic source paragraph one."
        or chapter[0]["translated"]
        != "Synthetic translation paragraph one."
        or snapshot["review"]["approved_pair_count"] != 1
    ):
        raise ValueError("The snapshot does not contain only the approved pair.")


def main() -> int:
    if os.name != "nt" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows TTY.")
        return 2

    with tempfile.TemporaryDirectory(prefix="translatorai-tm-review-tty-") as temp:
        root = Path(temp)
        fixture = _create_fixture(root)
        local_app_data = root / "local-app-data"
        local_app_data.mkdir()
        child_environment = os.environ.copy()
        child_environment["LOCALAPPDATA"] = str(local_app_data)

        print("Synthetic TM review fixture is ready.")
        print(f"TM: {fixture['tm_path']}")
        print(f"Source archive: {fixture['source_root']}")
        print(f"Translations: {fixture['translation_root']}")
        print(f"Review template: {fixture['review_path']}")
        print(f"Reviewed snapshot: {fixture['snapshot_path']}")
        if _run_cli(child_environment, "create the pending review template"):
            print("Unified CLI exited before creating the TM review template.")
            return 1

        _complete_synthetic_review(fixture)
        print(
            "\nThe harness filled synthetic review decisions. "
            "This is not a human content review."
        )
        if _run_cli(child_environment, "publish the reviewed TM snapshot"):
            print("Unified CLI exited before publishing the reviewed snapshot.")
            return 1
        _verify_published_snapshot(fixture)

    print("Windows TM review and publish TTY smoke passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
