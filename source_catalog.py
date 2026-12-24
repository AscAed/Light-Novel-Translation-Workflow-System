"""Load source catalogs through source-specific validation into one view."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from scripts.ingest_kakuyomu_pages import _load_catalog_snapshot as _load_kakuyomu_catalog
from source_ingestion import EpisodeMetadata, _validate_episode_metadata
from utils import open_regular_file, resolve_relative_path


DEFAULT_MAX_CATALOG_FILE_BYTES = 16 * 1024 * 1024
_LOCAL_V1_FIELDS = frozenset({"schema_version", "work_id", "episodes"})
_LOCAL_V2_FIELDS = frozenset(
    {
        "schema_version",
        "source_type",
        "work_id",
        "work_metadata",
        "episodes",
        "chapters",
    }
)
_LOCAL_METADATA_FIELDS = frozenset(
    {"title", "author_name", "catchphrase", "introduction", "genre", "tags"}
)
_LOCAL_EPISODE_REQUIRED_FIELDS = frozenset(
    {"episode_id", "title", "position", "relative_path"}
)
_LOCAL_EPISODE_FIELDS = _LOCAL_EPISODE_REQUIRED_FIELDS | {"source_ref"}
_CHAPTER_FIELDS = frozenset(
    {
        "group_id",
        "chapter_id",
        "title",
        "level",
        "position_start",
        "position_end",
        "episode_ids",
    }
)


@dataclass(frozen=True)
class SourceCatalogEpisode:
    metadata: EpisodeMetadata
    page_url: str | None = None
    relative_path: str | None = None


def _reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Source catalog contains a duplicate JSON field.")
        result[key] = value
    return result


def _read_catalog(
    source_root: str,
    catalog_relative_path: str,
    *,
    max_catalog_file_bytes: int,
) -> tuple[dict[str, Any], bytes, Path]:
    if (
        isinstance(max_catalog_file_bytes, bool)
        or not isinstance(max_catalog_file_bytes, int)
        or max_catalog_file_bytes < 1
    ):
        raise ValueError("Source catalog byte limit must be positive.")
    root = Path(source_root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Source catalog root must be a directory.")
    path = resolve_relative_path(str(root), catalog_relative_path)
    with open_regular_file(path, binary=True) as stream:
        content = stream.read(max_catalog_file_bytes + 1)
    if len(content) > max_catalog_file_bytes:
        raise ValueError("Source catalog exceeds the configured byte limit.")
    try:
        catalog = json.loads(
            content.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("Source catalog is not valid UTF-8 JSON.") from exc
    if not isinstance(catalog, dict):
        raise ValueError("Source catalog must be a JSON object.")
    return catalog, content, path


def _validate_local_work_metadata(value: Any) -> dict:
    if (
        not isinstance(value, dict)
        or "title" not in value
        or not set(value) <= _LOCAL_METADATA_FIELDS
    ):
        raise ValueError("Local source catalog has invalid work metadata.")
    for field, item in value.items():
        if field == "tags":
            if not isinstance(item, list) or any(
                not isinstance(tag, str)
                or not tag.strip()
                or any(ord(character) < 32 for character in tag)
                for tag in item
            ):
                raise ValueError("Local source catalog has invalid work metadata.")
        elif field == "title":
            if (
                not isinstance(item, str)
                or not item.strip()
                or any(ord(character) < 32 for character in item)
            ):
                raise ValueError("Local source catalog has invalid work metadata.")
        elif item is not None and (
            not isinstance(item, str)
            or any(
                ord(character) < 32 and character not in "\t\n\r"
                for character in item
            )
        ):
            raise ValueError("Local source catalog has invalid work metadata.")
    return value


def _validate_local_chapters(
    chapters: Any,
    episodes: tuple[SourceCatalogEpisode, ...],
) -> tuple[dict, ...]:
    if not isinstance(chapters, list) or not chapters:
        raise ValueError("Local source catalog must contain chapter groups.")
    episode_ids = [episode.metadata.episode_id for episode in episodes]
    positions = [episode.metadata.position for episode in episodes]
    if (
        len(episode_ids) != len(set(episode_ids))
        or positions != list(range(1, len(episodes) + 1))
    ):
        raise ValueError(
            "Local source catalog episodes must have unique IDs and ordered positions."
        )
    episode_positions = {
        episode_id: position
        for episode_id, position in zip(episode_ids, positions)
    }

    seen_group_ids = set()
    grouped_episode_ids = []
    for chapter in chapters:
        if not isinstance(chapter, dict) or set(chapter) != _CHAPTER_FIELDS:
            raise ValueError("Local source catalog has an invalid chapter group.")
        group_id = chapter["group_id"]
        chapter_id = chapter["chapter_id"]
        title = chapter["title"]
        level = chapter["level"]
        position_start = chapter["position_start"]
        position_end = chapter["position_end"]
        chapter_episode_ids = chapter["episode_ids"]
        if (
            not isinstance(group_id, str)
            or not group_id.strip()
            or any(ord(character) < 32 for character in group_id)
            or group_id in seen_group_ids
            or (
                chapter_id is not None
                and (
                    not isinstance(chapter_id, str)
                    or not chapter_id.strip()
                    or any(ord(character) < 32 for character in chapter_id)
                )
            )
            or (
                title is not None
                and (
                    not isinstance(title, str)
                    or any(ord(character) < 32 for character in title)
                )
            )
            or (
                level is not None
                and (
                    isinstance(level, bool)
                    or not isinstance(level, int)
                    or level < 0
                )
            )
            or not isinstance(chapter_episode_ids, list)
            or any(not isinstance(item, str) for item in chapter_episode_ids)
            or len(chapter_episode_ids) != len(set(chapter_episode_ids))
            or not chapter_episode_ids
        ):
            raise ValueError("Local source catalog has invalid chapter metadata.")
        if (
            isinstance(position_start, bool)
            or not isinstance(position_start, int)
            or isinstance(position_end, bool)
            or not isinstance(position_end, int)
            or position_start < 1
            or position_end < position_start
            or position_end - position_start + 1 != len(chapter_episode_ids)
            or any(
                    episode_id not in episode_positions
                    or episode_positions[episode_id] != position_start + index
                    for index, episode_id in enumerate(chapter_episode_ids)
            )
        ):
            raise ValueError("Local source catalog chapter positions are inconsistent.")
        seen_group_ids.add(group_id)
        grouped_episode_ids.extend(chapter_episode_ids)

    if grouped_episode_ids != episode_ids:
        raise ValueError(
            "Local source catalog chapter groups do not match episode order."
        )
    return tuple(chapters)


def _parse_local_catalog(
    catalog: dict[str, Any],
    content: bytes,
    path: Path,
    *,
    max_catalog_file_bytes: int,
) -> dict[str, Any]:
    version = catalog.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ValueError("Unsupported local source catalog schema_version.")
    expected_fields = {
        1: _LOCAL_V1_FIELDS,
        2: _LOCAL_V2_FIELDS,
    }.get(version)
    if expected_fields is None or set(catalog) != expected_fields:
        raise ValueError("Local source catalog has an invalid field set.")
    if version == 2 and catalog["source_type"] != "local":
        raise ValueError("Local source catalog has an invalid source_type.")

    work_id = catalog["work_id"]
    if (
        not isinstance(work_id, str)
        or not work_id
        or work_id.strip() != work_id
        or any(ord(character) < 32 for character in work_id)
    ):
        raise ValueError("Local source catalog has an invalid work_id.")

    records = catalog["episodes"]
    if not isinstance(records, list) or not records:
        raise ValueError("Local source catalog must contain at least one episode.")
    episodes = []
    for record in records:
        if (
            not isinstance(record, dict)
            or not _LOCAL_EPISODE_REQUIRED_FIELDS <= set(record)
            or not set(record) <= _LOCAL_EPISODE_FIELDS
        ):
            raise ValueError("Local source catalog has an invalid episode entry.")
        metadata = EpisodeMetadata(
            episode_id=record["episode_id"],
            title=record["title"],
            position=record["position"],
            source_ref=record.get("source_ref"),
        )
        _validate_episode_metadata(metadata)
        relative_path = record["relative_path"]
        if (
            not isinstance(relative_path, str)
            or not relative_path
            or "\\" in relative_path
            or any(part in {"", ".", ".."} for part in relative_path.split("/"))
            or ":" in relative_path
            or Path(relative_path).is_absolute()
        ):
            raise ValueError("Local source catalog has an invalid relative_path.")
        episodes.append(
            SourceCatalogEpisode(
                metadata=metadata,
                relative_path=relative_path,
            )
        )
    normalized_episodes = tuple(episodes)
    relative_paths = [
        episode.relative_path.casefold() for episode in normalized_episodes
    ]
    if len(relative_paths) != len(set(relative_paths)):
        raise ValueError("Local source catalog repeats a relative_path.")

    if version == 2:
        work_metadata = _validate_local_work_metadata(catalog["work_metadata"])
        chapters = _validate_local_chapters(catalog["chapters"], normalized_episodes)
    else:
        work_metadata = None
        chapters = ()

    return {
        "schema_version": version,
        "source_type": "local",
        "work_id": work_id,
        "work_metadata": work_metadata,
        "episodes": normalized_episodes,
        "chapters": chapters,
        "path": path,
        "sha256": hashlib.sha256(content).hexdigest(),
        "catalog_file_bytes": len(content),
        "max_catalog_file_bytes": max_catalog_file_bytes,
    }


def load_local_source_catalog_snapshot(
    source_root: str,
    catalog_relative_path: str,
    *,
    max_catalog_file_bytes: int = DEFAULT_MAX_CATALOG_FILE_BYTES,
) -> dict[str, Any]:
    catalog, content, path = _read_catalog(
        source_root,
        catalog_relative_path,
        max_catalog_file_bytes=max_catalog_file_bytes,
    )
    return _parse_local_catalog(
        catalog,
        content,
        path,
        max_catalog_file_bytes=max_catalog_file_bytes,
    )


def load_source_catalog_snapshot(
    source_root: str,
    catalog_relative_path: str,
    *,
    max_catalog_file_bytes: int = DEFAULT_MAX_CATALOG_FILE_BYTES,
) -> dict[str, Any]:
    catalog, content, path = _read_catalog(
        source_root,
        catalog_relative_path,
        max_catalog_file_bytes=max_catalog_file_bytes,
    )
    version = catalog.get("schema_version")
    if catalog.get("source_type") == "local" or (
        "source_type" not in catalog
        and version == 1
        and isinstance(catalog.get("episodes"), list)
        and catalog["episodes"]
        and isinstance(catalog["episodes"][0], dict)
        and "relative_path" in catalog["episodes"][0]
    ):
        return _parse_local_catalog(
            catalog,
            content,
            path,
            max_catalog_file_bytes=max_catalog_file_bytes,
        )
    if "source_type" in catalog:
        raise ValueError("Source catalog has an unsupported source_type.")
    snapshot = _load_kakuyomu_catalog(
        source_root,
        catalog_relative_path,
        max_catalog_file_bytes=max_catalog_file_bytes,
    )
    return {
        **snapshot,
        "source_type": "kakuyomu",
        "catalog_file_bytes": len(content),
        "max_catalog_file_bytes": max_catalog_file_bytes,
    }
