"""Build and reverify translation plans from verified local book bundles."""

import os
from pathlib import Path

from book_bundles import load_verified_ai_book_bundle
from source_catalog import load_source_catalog_snapshot
from source_editions import verify_ai_edition_index
from translation_plan_approval import translation_plan_sha256
from translation_review import has_verified_translation_publication
from utils import resolve_relative_path


def verify_local_bundle_resume(
    plan: dict, episode_ids: list[str] | None, workspace: str
) -> None:
    """Require verified publications for all conflicts and an explicit pending scope."""
    episodes = {item["episode_id"]: item for item in plan["episodes"]}
    issues = plan["issues"]
    if not isinstance(issues, list) or not issues or any(
        not isinstance(issue, dict)
        or issue.get("code") != "translation_target_exists"
        or not isinstance(issue.get("episode_id"), str)
        or issue["episode_id"] not in episodes
        for issue in issues
    ):
        raise ValueError("Local bundle plan has an unresolved issue.")
    conflicts = {issue["episode_id"] for issue in issues}
    if (
        len(conflicts) != len(issues)
        or not isinstance(episode_ids, list)
        or not episode_ids
        or any(
            not isinstance(episode_id, str)
            or episode_id not in episodes
            or episode_id in conflicts
            for episode_id in episode_ids
        )
        or len(episode_ids) != len(set(episode_ids))
    ):
        raise ValueError("Local bundle resume requires explicit unpublished episodes.")
    for episode_id in episode_ids:
        target = resolve_relative_path(
            plan["translation_root"],
            episodes[episode_id]["translation_file"],
            allow_missing=True,
        )
        if target.exists():
            raise ValueError("A selected local bundle translation now exists.")
    runs_root = Path(workspace).resolve(strict=True) / "Workflow" / "Runs"
    for episode_id in conflicts:
        episode = episodes[episode_id]
        if not has_verified_translation_publication(
            runs_root,
            work_id=plan["work_id"],
            episode_id=episode_id,
            source_version_id=episode["source_version_id"],
            source_sha256=episode["source_sha256"],
            translation_file=episode["translation_file"],
            translation_root=plan["translation_root"],
        ):
            raise ValueError("Existing local bundle translation is not verified.")


def build_local_bundle_translation_plan(
    *,
    source_root: str,
    catalog: str,
    checkpoint: str,
    bundle_set: str,
    human_root: str,
    ai_root: str,
    translation_root: str,
    manifest: str = "source_manifest.json",
    edition_manifest: str = "source_editions_manifest.json",
) -> dict:
    source_path = Path(source_root).resolve(strict=True)
    translation_path = Path(translation_root).resolve(strict=True)
    human_path = Path(human_root).resolve(strict=True)
    ai_path = Path(ai_root).resolve(strict=True)
    roots = (source_path, human_path, ai_path, translation_path)
    if any(not path.is_dir() for path in roots):
        raise ValueError("Source, edition, and translation roots must be directories.")
    for left_index, left in enumerate(roots):
        for right in roots[left_index + 1 :]:
            try:
                common = Path(os.path.commonpath((left, right)))
            except ValueError:
                continue
            if common in {left, right}:
                raise ValueError(
                    "Source, edition, and translation roots must be pairwise disjoint."
                )

    snapshot = load_source_catalog_snapshot(str(source_path), catalog)
    if snapshot.get("source_type") != "local" or snapshot.get("schema_version") != 2:
        raise ValueError("A local v2 source catalog is required.")
    verified = load_verified_ai_book_bundle(
        source_root=str(source_path),
        catalog_relative_path=catalog,
        checkpoint_relative_path=checkpoint,
        bundle_set_relative_path=bundle_set,
        human_root=human_root,
        ai_root=ai_root,
        manifest_relative_path=manifest,
        edition_manifest_relative_path=edition_manifest,
    )
    if verified.get("status") != "verified" or verified.get("source_type") != "local":
        raise ValueError("A verified local AI book bundle is required.")

    ai_index = verify_ai_edition_index(
        source_root=str(source_path),
        ai_root=ai_root,
        source_manifest_relative_path=manifest,
        edition_manifest_relative_path=edition_manifest,
    )
    index = ai_index["index"]
    catalog_episodes = {
        item.metadata.episode_id: item.metadata
        for item in snapshot["episodes"]
    }
    bundled = sorted(
        verified["episodes_by_source_input_file"].values(),
        key=lambda item: item["position"],
    )
    if len(bundled) != len(catalog_episodes) or len(bundled) != verified.get(
        "episode_count"
    ):
        raise ValueError("Verified local bundle does not cover the current catalog.")

    episodes = []
    issues = []
    seen_ids = set()
    for item in bundled:
        episode_id = item.get("episode_id")
        metadata = catalog_episodes.get(episode_id)
        ai_episode = ai_index["episodes_by_id"].get(episode_id)
        if (
            metadata is None
            or ai_episode is None
            or episode_id in seen_ids
            or metadata.position != item.get("position")
            or metadata.title != item.get("title")
        ):
            raise ValueError("Verified local bundle episode mapping is inconsistent.")
        seen_ids.add(episode_id)
        position = metadata.position
        target_relative = f"episode-{position:04d}-{episode_id}.md"
        target_path = resolve_relative_path(
            str(translation_path),
            target_relative,
            allow_missing=True,
        )
        if target_path.exists():
            if not target_path.is_file():
                raise ValueError("A translation target is not a regular file.")
            issues.append(
                {"episode_id": episode_id, "code": "translation_target_exists"}
            )
        episodes.append(
            {
                "episode_id": episode_id,
                "position": position,
                "title": metadata.title,
                "source_file": ai_episode["ai_archive_relative_path"],
                "source_version_id": ai_episode["ai_edition_version_id"],
                "source_input_version_id": ai_episode["raw_source_version_id"],
                "source_input_file": item["source_input_file"],
                "source_sha256": item["source_edition_sha256"],
                "translation_file": target_relative,
                "tm_key": f"source-edition:{snapshot['work_id']}:{episode_id}",
            }
        )
    if seen_ids != set(catalog_episodes):
        raise ValueError("Verified local bundle is missing catalog episodes.")

    source_edition = {
        "profile_id": index["cleaning_profile"]["id"],
        "index_root": str(Path(ai_root).resolve(strict=True)),
        "index_relative_path": "catalog.json",
        "index_sha256": ai_index["index_sha256"],
        "manifest": edition_manifest.replace("\\", "/"),
        "manifest_sha256": index["edition_manifest"]["sha256"],
    }
    plan = {
        "schema_version": 2,
        "status": "ready_for_review" if not issues else "blocked",
        "work_id": snapshot["work_id"],
        "source_root": str(source_path),
        "catalog": catalog.replace("\\", "/"),
        "manifest": manifest.replace("\\", "/"),
        "source_edition": source_edition,
        "verified_book_bundle": {
            "source_type": "local",
            "source_snapshot_id": verified["source_snapshot_id"],
            "bundle_set_relative_path": verified[
                "bundle_set_relative_path"
            ],
            "bundle_set_sha256": verified["bundle_set_sha256"],
            "ai_bundle_relative_path": verified["ai_bundle_relative_path"],
            "ai_bundle_sha256": verified["ai_bundle_sha256"],
            "checkpoint_relative_path": checkpoint.replace("\\", "/"),
            "human_root": str(human_path),
            "ai_root": str(ai_path),
        },
        "translation_root": str(translation_path),
        "episode_count": len(episodes),
        "verified_source_count": len(episodes),
        "network_requests": 0,
        "provider_calls": 0,
        "filesystem_writes": 0,
        "source_text_included": False,
        "episodes": episodes,
        "issues": issues,
    }
    plan["plan_sha256"] = translation_plan_sha256(plan)
    return plan
