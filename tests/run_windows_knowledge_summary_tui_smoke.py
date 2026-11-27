"""Run synthetic story-summary review and publication through Windows TTY."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from source_ingestion import (  # noqa: E402
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
)
from story_summary_review import load_reviewed_story_summary  # noqa: E402
from utils import read_relative_text  # noqa: E402


def _create_fixture(root: Path) -> dict[str, object]:
    source_input = root / "source-input"
    source_root = root / "SourceArchive"
    knowledge_root = root / "Knowledge"
    for directory in (source_input, source_root, knowledge_root):
        directory.mkdir(parents=True)

    raw_text = "Synthetic source paragraph one.\n\nSynthetic source paragraph two.\n"
    (source_input / "episode-1.txt").write_text(raw_text, encoding="utf-8")
    adapter = LocalFileAdapter(
        source_input,
        [
            LocalEpisodeFile(
                EpisodeMetadata("episode-1", "Synthetic episode", 1),
                "episode-1.txt",
            )
        ],
    )
    collect_source(
        adapter,
        root=source_root,
        work_id="synthetic-summary-review",
        checkpoint_relative_path="source_checkpoint.json",
    )
    artifact = materialize_episode_markdown(
        source_root,
        work_id="synthetic-summary-review",
        episode_id="episode-1",
    )
    archived_text = read_relative_text(
        str(source_root),
        artifact["relative_path"],
    )
    summary_bytes = (
        b"# Story Summary (Draft)\n\nSynthetic plot summary for TTY verification.\n"
    )
    provenance = {
        "schema_version": 1,
        "artifact_status": "complete",
        "source_files": [
            {
                "filename": artifact["relative_path"],
                "source_sha256": hashlib.sha256(
                    archived_text.encode("utf-8")
                ).hexdigest(),
                "source_version_id": artifact["version_id"],
            }
        ],
        "summary_source_chapters": [artifact["relative_path"]],
    }
    provenance_bytes = json.dumps(
        provenance,
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")
    summary_path = knowledge_root / "STORY_SUMMARY_draft.md"
    provenance_path = knowledge_root / "KNOWLEDGE_PROVENANCE_draft.json"
    summary_path.write_bytes(summary_bytes)
    provenance_path.write_bytes(provenance_bytes)
    manifest_path = source_root / "source_manifest.json"
    return {
        "source_root": source_root,
        "knowledge_root": knowledge_root,
        "summary_path": summary_path,
        "provenance_path": provenance_path,
        "manifest_path": manifest_path,
        "review_path": knowledge_root / "summary-review.json",
        "output_path": knowledge_root / "STORY_SUMMARY_reviewed.json",
        "review_name": "summary-review.json",
        "output_name": "STORY_SUMMARY_reviewed.json",
        "summary_bytes": summary_bytes,
        "provenance_bytes": provenance_bytes,
        "manifest_bytes": manifest_path.read_bytes(),
        "raw_text": raw_text,
    }


def _run_cli(environment: dict[str, str], step: str) -> int:
    print(
        f"\nTTY step: {step}. Use /knowledge-review-prepare or "
        "/knowledge-publish, select option 2 (full story summary), enter the "
        "displayed fixture paths, and confirm the local action with yes. Run "
        "/quit when the CLI returns to its menu."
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

    review = json.loads(review_bytes)
    if (
        review.get("schema_version") != 1
        or review.get("decision") != "pending"
        or review.get("candidate_summary_sha256")
        != hashlib.sha256(fixture["summary_bytes"]).hexdigest()
        or review.get("candidate_provenance_sha256")
        != hashlib.sha256(fixture["provenance_bytes"]).hexdigest()
    ):
        raise ValueError("The CLI created an invalid pending summary receipt.")
    review["reviewer"] = {
        "provider_id": "synthetic-reviewer",
        "model_id": "fixture-v1",
        "review_id": "windows-summary-tty-fixture",
    }
    review["reviewed_at_utc"] = "2026-11-24T00:00:00Z"
    review["decision"] = "approved"
    review["rationale"] = "Synthetic fixture decision; not a human review."
    review_path.write_text(
        json.dumps(review, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _verify_published_summary(fixture: dict[str, object]) -> None:
    output_path = fixture["output_path"]
    source_root = fixture["source_root"]
    manifest_path = fixture["manifest_path"]
    assert isinstance(output_path, Path)
    assert isinstance(source_root, Path)
    assert isinstance(manifest_path, Path)

    if fixture["summary_path"].read_bytes() != fixture["summary_bytes"]:
        raise ValueError("The CLI changed the summary candidate.")
    if fixture["provenance_path"].read_bytes() != fixture["provenance_bytes"]:
        raise ValueError("The CLI changed the source provenance.")
    if manifest_path.read_bytes() != fixture["manifest_bytes"]:
        raise ValueError("The CLI changed the source manifest.")
    summary = load_reviewed_story_summary(
        str(output_path),
        str(source_root),
        "source_manifest.json",
    )
    bundle = json.loads(output_path.read_text(encoding="utf-8"))
    if (
        summary != "# Story Summary (Draft)\n\nSynthetic plot summary for TTY verification.\n"
        or bundle.get("artifact_status") != "complete"
        or bundle.get("approval_status") != "approved"
        or bundle.get("review", {}).get("decision") != "approved"
    ):
        raise ValueError("The published summary bundle failed verification.")


def main() -> int:
    if os.name != "nt" or not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive Windows TTY.")
        return 2

    with tempfile.TemporaryDirectory(
        prefix="translatorai-summary-review-tty-"
    ) as temp:
        root = Path(temp)
        fixture = _create_fixture(root)
        local_app_data = root / "local-app-data"
        local_app_data.mkdir()
        child_environment = os.environ.copy()
        child_environment["LOCALAPPDATA"] = str(local_app_data)

        print("Synthetic story-summary fixture is ready.")
        print(f"Knowledge root: {fixture['knowledge_root']}")
        print(f"Source archive: {fixture['source_root']}")
        print(f"Review receipt: {fixture['review_path']}")
        print(f"Reviewed output: {fixture['output_path']}")
        if _run_cli(child_environment, "create a pending review receipt"):
            print("Unified CLI exited before creating the review receipt.")
            return 1
        _complete_synthetic_review(fixture)
        print("The harness added a synthetic approval, not a human decision.")
        if _run_cli(child_environment, "publish the reviewed story summary"):
            print("Unified CLI exited before publishing the summary.")
            return 1
        _verify_published_summary(fixture)

    print("Windows knowledge-summary review TTY smoke passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
