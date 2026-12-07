"""Run a synthetic translation-plan approval flow through the unified TTY."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from source_editions import prepare_source_editions  # noqa: E402
from source_ingestion import (  # noqa: E402
    EpisodeMetadata,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
    materialize_episode_markdown,
)
from translation_plan_approval import (  # noqa: E402
    create_plan_review_template,
    load_translation_plan,
    verify_approval_receipt,
    verify_plan_review_template,
)


def _create_synthetic_project(root: Path) -> dict[str, Path]:
    input_root = root / "input"
    source_root = root / "SourceArchive"
    human_root = root / "human"
    ai_root = root / "ai"
    translation_root = root / "translations"
    plans_root = root / "Workflow" / "Plans"
    for path in (
        input_root,
        source_root,
        human_root,
        ai_root,
        translation_root,
        plans_root,
    ):
        path.mkdir(parents=True, exist_ok=True)

    work_id = "12345"
    work_metadata = {
        "source_url": "https://kakuyomu.jp/works/12345",
        "title": "Synthetic translation plan",
        "author_name": "Synthetic author",
        "author_screen_name": "synthetic",
        "catchphrase": "Synthetic catchphrase",
        "introduction": "Synthetic introduction",
        "genre": "fantasy",
        "tags": ["synthetic"],
        "serial_status": "ongoing",
        "published_at": None,
        "last_episode_published_at": None,
        "public_episode_count": 1,
    }
    episodes = (
        LocalEpisodeFile(
            EpisodeMetadata(
                "101",
                "Synthetic episode",
                1,
                "https://kakuyomu.jp/works/12345/episodes/101",
            ),
            "101.txt",
        ),
    )
    (input_root / "101.txt").write_text(
        "Synthetic body for source verification.\n",
        encoding="utf-8",
    )
    collect_source(
        LocalFileAdapter(input_root, episodes),
        root=source_root,
        work_id=work_id,
        work_metadata=work_metadata,
    )

    catalog = {
        "schema_version": 3,
        "work_id": work_id,
        "work_metadata": work_metadata,
        "episodes": [
            {
                "episode_id": episode.metadata.episode_id,
                "title": episode.metadata.title,
                "position": episode.metadata.position,
                "page_url": episode.metadata.source_ref,
            }
            for episode in episodes
        ],
        "chapters": [
            {
                "group_id": "chapter-1",
                "chapter_id": "chapter-1",
                "title": "Synthetic chapter",
                "level": 1,
                "position_start": 1,
                "position_end": 1,
                "episode_ids": ["101"],
            }
        ],
    }
    (source_root / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False),
        encoding="utf-8",
    )
    for episode in episodes:
        materialize_episode_markdown(
            source_root,
            work_id=work_id,
            episode_id=episode.metadata.episode_id,
        )
    prepare_source_editions(
        source_root=str(source_root),
        catalog_relative_path="catalog.json",
        manifest_relative_path="source_manifest.json",
        human_root=str(human_root),
        ai_root=str(ai_root),
    )
    return {
        "source_root": source_root,
        "human_index": human_root / "SOURCE_MAP.json",
        "ai_root": ai_root,
        "translation_root": translation_root,
        "plan": plans_root / "translation-plan.json",
        "review_template": plans_root / "translation-review-template.json",
        "working_review": plans_root / "translation-review-content.json",
        "receipt": plans_root / "translation-approval.json",
    }


def _run_cli(environment: dict[str, str], step: str) -> int:
    print(
        f"\nTTY step: {step}. Use the numbered menu, complete the local "
        "form, confirm only the displayed synthetic paths, then choose "
        "quit to return to the smoke harness."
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


def main() -> int:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("This smoke test requires an interactive TTY.")
        return 2

    with tempfile.TemporaryDirectory(
        prefix="translatorai-plan-approval-tty-"
    ) as temporary:
        root = Path(temporary)
        project = _create_synthetic_project(root)
        local_app_data = root / "local-app-data"
        local_app_data.mkdir()
        child_environment = os.environ.copy()
        child_environment["LOCALAPPDATA"] = str(local_app_data)

        print("Synthetic translation project is ready.")
        print(f"Source root: {project['source_root']}")
        print(f"Catalog: {project['source_root'] / 'catalog.json'}")
        print(f"Translation root: {project['translation_root']}")
        print(f"AI edition: {project['ai_root']}")
        print(f"Human index: {project['human_index']}")
        print(f"Plan output: {project['plan']}")
        print(f"Review template: {project['review_template']}")
        print(f"Review working file: {project['working_review']}")
        print(f"Receipt output: {project['receipt']}")
        if _run_cli(child_environment, "save plan and create pending review template"):
            print("Unified CLI exited before the review template was created.")
            return 1

        plan = load_translation_plan(project["plan"])
        plan_bytes = project["plan"].read_bytes()
        if (
            plan.get("status") != "ready_for_review"
            or plan.get("provider_calls") != 0
            or plan.get("network_requests") != 0
            or plan.get("source_text_included") is not False
            or b"Synthetic body for source verification." in plan_bytes
        ):
            print("The saved plan violates the synthetic local-only contract.")
            return 1
        if not project["review_template"].is_file():
            print("The pending dual-edition review template was not created.")
            return 1

        expected_template = create_plan_review_template(
            plan,
            project["human_index"],
        )
        template_bytes = project["review_template"].read_bytes()
        if (
            json.loads(template_bytes.decode("utf-8")) != expected_template
            or any(
                episode["mapping_decision"] != "pending"
                or episode["ai_edition_decision"] != "pending"
                or episode["human_edition_decision"] != "pending"
                for episode in expected_template["episodes"]
            )
        ):
            print("The generated review template is not a pending template.")
            return 1

        print(
            "\nInspect the synthetic episode in all three editions. In the "
            "content-review child, enter p for each of its three decisions."
        )
        if _run_cli(child_environment, "review synthetic chapter content"):
            print("Unified CLI exited before content review completed.")
            return 1

        if project["review_template"].read_bytes() != template_bytes:
            print("The content reviewer modified its source template.")
            return 1
        verified_review = verify_plan_review_template(
            project["working_review"],
            plan,
            project["human_index"],
        )
        review_digest = verified_review[1]
        print(
            "\nThe unified CLI content reviewer completed all synthetic "
            "decisions; this smoke does not represent book-content approval."
        )
        print(f"Plan SHA-256 to confirm in the approval child: {plan['plan_sha256']}")
        print(f"Review SHA-256 verified by harness: {review_digest}")
        if _run_cli(child_environment, "approve the content-reviewed synthetic plan"):
            print("Unified CLI exited before approval completed.")
            return 1

        receipt = verify_approval_receipt(
            project["receipt"],
            plan,
            current_review_sha256=review_digest,
        )
        if (
            receipt.get("schema_version") != 3
            or receipt.get("review_sha256") != review_digest
            or receipt.get("review_scope") != "full_content_review"
            or receipt.get("approved_by") != "synthetic-tty-reviewer"
        ):
            print("The approval receipt does not match the synthetic review.")
            return 1
        if (
            project["receipt"].resolve().is_relative_to(
                project["source_root"].resolve()
            )
        ):
            print("The approval receipt was written inside SourceArchive.")
            return 1
        print(
            "PASS: Windows unified CLI TTY created a verified local plan, "
            "completed a resumable three-edition content review, and created "
            "a matching SHA-bound receipt."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
