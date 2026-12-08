"""Archive explicitly listed local source files without making network requests."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from source_catalog import (  # noqa: E402
    DEFAULT_MAX_CATALOG_FILE_BYTES,
    load_local_source_catalog_snapshot,
)
from source_ingestion import (  # noqa: E402
    DEFAULT_MAX_CATALOG_BYTES,
    DEFAULT_MAX_EPISODE_BYTES,
    LocalEpisodeFile,
    LocalFileAdapter,
    collect_source,
)
from utils import (  # noqa: E402
    open_regular_file,
    resolve_relative_path,
    write_new_relative_bytes,
)


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Must be a positive integer.") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("Must be a positive integer.")
    return parsed


def _positive_byte_limit(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Must be a positive byte count.") from exc
    if parsed < 1:
        raise argparse.ArgumentTypeError("Must be a positive byte count.")
    return parsed


def _load_catalog(
    source_root: str,
    catalog_relative_path: str,
    *,
    max_catalog_file_bytes: int = DEFAULT_MAX_CATALOG_FILE_BYTES,
):
    if (
        isinstance(max_catalog_file_bytes, bool)
        or not isinstance(max_catalog_file_bytes, int)
        or max_catalog_file_bytes < 1
    ):
        raise ValueError("Local source catalog byte limit must be positive.")
    snapshot = load_local_source_catalog_snapshot(
        source_root,
        catalog_relative_path,
        max_catalog_file_bytes=max_catalog_file_bytes,
    )
    episodes = tuple(
        LocalEpisodeFile(episode.metadata, episode.relative_path)
        for episode in snapshot["episodes"]
    )
    return snapshot, episodes


def _paths_alias(first: Path, second: Path) -> bool:
    if os.path.normcase(str(first)) == os.path.normcase(str(second)):
        return True
    try:
        return os.path.samefile(first, second)
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise ValueError("Could not verify source/output path identity.") from exc


def _validate_output_paths(
    source_root: str,
    output_root: str,
    catalog_path: Path,
    episodes: tuple[LocalEpisodeFile, ...],
    manifest_relative_path: str,
    checkpoint_relative_path: str,
    archive_catalog_relative_path: str,
) -> None:
    source_root_path = Path(source_root).resolve(strict=True)
    output_root_path = Path(output_root).resolve(strict=True)
    if not source_root_path.is_dir() or not output_root_path.is_dir():
        raise ValueError("Source and output roots must be directories.")

    output_paths = (
        resolve_relative_path(
            str(output_root_path), manifest_relative_path, allow_missing=True
        ),
        resolve_relative_path(
            str(output_root_path), checkpoint_relative_path, allow_missing=True
        ),
        resolve_relative_path(
            str(output_root_path),
            archive_catalog_relative_path,
            allow_missing=True,
        ),
    )
    for index, output_path in enumerate(output_paths):
        if any(_paths_alias(output_path, prior) for prior in output_paths[:index]):
            raise ValueError("Local source outputs must use distinct paths.")
    input_paths = [catalog_path]
    input_paths.extend(
        resolve_relative_path(str(source_root_path), episode.relative_path)
        for episode in episodes
    )
    if any(
        _paths_alias(output, source)
        for output in output_paths
        for source in input_paths
    ):
        raise ValueError("Source outputs must not overwrite catalog input files.")


def _write_immutable_catalog(root: str, relative_path: str, content: bytes) -> None:
    destination = resolve_relative_path(root, relative_path, allow_missing=True)
    try:
        write_new_relative_bytes(root, relative_path, content)
    except FileExistsError:
        with open_regular_file(destination, binary=True) as stream:
            existing = stream.read(len(content) + 1)
        if existing != content:
            raise ValueError("Existing archived source catalog differs.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Archive only the local files listed in an explicit JSON catalog; "
            "this command makes no network requests."
        )
    )
    parser.add_argument("--source-root", required=True)
    parser.add_argument(
        "--catalog",
        required=True,
        help="Catalog path relative to --source-root, using forward slashes.",
    )
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--page-size", type=_positive_int, default=50)
    parser.add_argument(
        "--max-episode-bytes",
        type=_positive_byte_limit,
        default=DEFAULT_MAX_EPISODE_BYTES,
        help="Maximum bytes accepted for one source file.",
    )
    parser.add_argument(
        "--max-catalog-bytes",
        type=_positive_byte_limit,
        default=DEFAULT_MAX_CATALOG_BYTES,
        help="Maximum combined bytes accepted from all episode source files.",
    )
    parser.add_argument(
        "--max-catalog-file-bytes",
        type=_positive_byte_limit,
        default=DEFAULT_MAX_CATALOG_FILE_BYTES,
        help="Maximum bytes accepted for the JSON catalog file.",
    )
    parser.add_argument(
        "--max-archive-bytes",
        type=_positive_byte_limit,
        help=(
            "Optional ceiling checked before new manifest content is appended, "
            "against verified existing payload bytes; not a physical disk quota."
        ),
    )
    parser.add_argument("--manifest", default="source_manifest.json")
    parser.add_argument("--checkpoint", default="source_checkpoint.json")
    parser.add_argument(
        "--archive-catalog",
        default="catalog.json",
        help="Create-only path for the exact input catalog in --output-root.",
    )
    args = parser.parse_args(argv)

    try:
        catalog, episodes = _load_catalog(
            args.source_root,
            args.catalog,
            max_catalog_file_bytes=args.max_catalog_file_bytes,
        )
        catalog_path = catalog["path"]
        _validate_output_paths(
            args.source_root,
            args.output_root,
            catalog_path,
            episodes,
            args.manifest,
            args.checkpoint,
            args.archive_catalog,
        )
        with open_regular_file(catalog_path, binary=True) as stream:
            catalog_bytes = stream.read(args.max_catalog_file_bytes + 1)
        if (
            len(catalog_bytes) > args.max_catalog_file_bytes
            or hashlib.sha256(catalog_bytes).hexdigest() != catalog["sha256"]
        ):
            raise ValueError("Local source catalog changed after validation.")
        _write_immutable_catalog(
            args.output_root,
            args.archive_catalog,
            catalog_bytes,
        )
        adapter = LocalFileAdapter(
            args.source_root,
            episodes,
            page_size=args.page_size,
            max_episode_bytes=args.max_episode_bytes,
            max_catalog_bytes=args.max_catalog_bytes,
        )
        report = collect_source(
            adapter,
            root=args.output_root,
            work_id=catalog["work_id"],
            manifest_relative_path=args.manifest,
            checkpoint_relative_path=args.checkpoint,
            max_archive_bytes=args.max_archive_bytes,
            work_metadata=catalog["work_metadata"],
        )
        if catalog["schema_version"] >= 2:
            report["catalog_relative_path"] = args.archive_catalog.replace(
                "\\", "/"
            )
            report["catalog_sha256"] = catalog["sha256"]
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"ERROR: {type(exc).__name__}", file=sys.stderr)
        return 1

    print(json.dumps(report, sort_keys=True))
    return 0 if report["status"] == "complete" else 2


if __name__ == "__main__":
    raise SystemExit(main())
