import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts.ingest_local_sources import _paths_alias, main
from source_ingestion import new_checkpoint
from source_manifest import load_manifest, verify_manifest_files


class LocalSourceIngestionCLITests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.source_root = self.root / "source"
        self.output_root = self.root / "archive"
        self.source_root.mkdir()
        self.output_root.mkdir()

    def tearDown(self):
        self.temp_dir.cleanup()

    def _write_catalog(self, episodes):
        catalog = {
            "schema_version": 1,
            "work_id": "synthetic-work",
            "episodes": episodes,
        }
        (self.source_root / "catalog.json").write_text(
            json.dumps(catalog),
            encoding="utf-8",
        )

    def _write_catalog_v2(self, episodes, chapters):
        catalog = {
            "schema_version": 2,
            "source_type": "local",
            "work_id": "synthetic-work",
            "work_metadata": {"title": "Synthetic work"},
            "episodes": episodes,
            "chapters": chapters,
        }
        (self.source_root / "catalog.json").write_text(
            json.dumps(catalog),
            encoding="utf-8",
        )

    def _run_cli(
        self,
        *,
        output_root=None,
        manifest="source_manifest.json",
        checkpoint="source_checkpoint.json",
        max_episode_bytes=None,
        max_catalog_bytes=None,
        max_catalog_file_bytes=None,
        max_archive_bytes=None,
    ):
        stdout = io.StringIO()
        stderr = io.StringIO()
        arguments = [
            "--source-root",
            str(self.source_root),
            "--catalog",
            "catalog.json",
            "--output-root",
            str(output_root or self.output_root),
            "--page-size",
            "1",
            "--manifest",
            manifest,
            "--checkpoint",
            checkpoint,
        ]
        if max_episode_bytes is not None:
            arguments.extend(["--max-episode-bytes", str(max_episode_bytes)])
        if max_catalog_bytes is not None:
            arguments.extend(["--max-catalog-bytes", str(max_catalog_bytes)])
        if max_catalog_file_bytes is not None:
            arguments.extend(
                ["--max-catalog-file-bytes", str(max_catalog_file_bytes)]
            )
        if max_archive_bytes is not None:
            arguments.extend(["--max-archive-bytes", str(max_archive_bytes)])
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = main(arguments)
        return result, stdout.getvalue(), stderr.getvalue()

    def test_cli_archives_only_explicit_files_without_modifying_or_echoing_them(self):
        first = self.source_root / "volume-2" / "chapter-10.md"
        second = self.source_root / "chapter-2.md"
        first.parent.mkdir()
        first.write_bytes(b"synthetic source text ten")
        second.write_bytes(b"synthetic source text two")
        source_bytes = (first.read_bytes(), second.read_bytes())
        self._write_catalog(
            [
                {
                    "episode_id": "episode-10",
                    "title": "Chapter Ten",
                    "position": 10,
                    "relative_path": "volume-2/chapter-10.md",
                    "source_ref": "https://example.invalid/works/test/episodes/10",
                },
                {
                    "episode_id": "episode-2",
                    "title": "Chapter Two",
                    "position": 2,
                    "relative_path": "chapter-2.md",
                },
            ]
        )

        result, stdout, stderr = self._run_cli(
            max_catalog_file_bytes=(self.source_root / "catalog.json").stat().st_size
        )

        self.assertEqual(result, 0)
        report = json.loads(stdout)
        self.assertEqual(report["status"], "complete")
        self.assertEqual(report["completed_count"], 2)
        self.assertEqual(stderr, "")
        self.assertNotIn("synthetic source text", stdout)
        self.assertEqual((first.read_bytes(), second.read_bytes()), source_bytes)
        manifest = load_manifest(self.output_root / "source_manifest.json")
        self.assertEqual(verify_manifest_files(self.output_root, manifest), 4)
        metadata_artifact = next(
            artifact
            for artifact in manifest["artifacts"]
            if artifact["kind"] == "episode"
            and json.loads(
                (self.output_root / artifact["relative_path"]).read_text(
                    encoding="utf-8"
                )
            )["episode_id"]
            == "episode-10"
        )
        metadata = json.loads(
            (self.output_root / metadata_artifact["relative_path"]).read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            metadata["source_ref"],
            "https://example.invalid/works/test/episodes/10",
        )

    def test_cli_archives_explicit_utf8_txt_source_byte_for_byte(self):
        source = self.source_root / "episode_0001.txt"
        source_bytes = "第1話\nsynthetic source text".encode("utf-8")
        source.write_bytes(source_bytes)
        self._write_catalog(
            [
                {
                    "episode_id": "episode-1",
                    "title": "第1話",
                    "position": 1,
                    "relative_path": "episode_0001.txt",
                }
            ]
        )

        result, stdout, stderr = self._run_cli()

        self.assertEqual(result, 0)
        self.assertEqual(json.loads(stdout)["status"], "complete")
        self.assertEqual(stderr, "")
        self.assertNotIn("synthetic source text", stdout)
        self.assertEqual(source.read_bytes(), source_bytes)
        manifest = load_manifest(self.output_root / "source_manifest.json")
        raw_artifact = next(
            artifact
            for artifact in manifest["artifacts"]
            if artifact["kind"] == "raw_source"
        )
        self.assertEqual(
            (self.output_root / raw_artifact["relative_path"]).read_bytes(),
            source_bytes,
        )

    def test_cli_archives_v2_catalog_and_work_metadata_without_overwriting_input(self):
        source = self.source_root / "episode.md"
        source_bytes = b"synthetic local source"
        source.write_bytes(source_bytes)
        self._write_catalog_v2(
            [
                {
                    "episode_id": "episode-1",
                    "title": "Chapter One",
                    "position": 1,
                    "relative_path": "episode.md",
                }
            ],
            [
                {
                    "group_id": "chapter-1",
                    "chapter_id": "chapter-1",
                    "title": None,
                    "level": 1,
                    "position_start": 1,
                    "position_end": 1,
                    "episode_ids": ["episode-1"],
                }
            ],
        )
        catalog_bytes = (self.source_root / "catalog.json").read_bytes()

        result, stdout, stderr = self._run_cli()

        self.assertEqual(result, 0)
        self.assertEqual(stderr, "")
        report = json.loads(stdout)
        self.assertEqual(report["catalog_relative_path"], "catalog.json")
        self.assertEqual(
            report["catalog_sha256"],
            hashlib.sha256(catalog_bytes).hexdigest(),
        )
        self.assertEqual(
            (self.output_root / "catalog.json").read_bytes(),
            catalog_bytes,
        )
        self.assertEqual((self.source_root / "catalog.json").read_bytes(), catalog_bytes)
        self.assertEqual(source.read_bytes(), source_bytes)
        manifest = load_manifest(self.output_root / "source_manifest.json")
        work_artifact = next(
            item for item in manifest["artifacts"] if item["kind"] == "work"
        )
        work_record = json.loads(
            (self.output_root / work_artifact["relative_path"]).read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(work_record["metadata"], {"title": "Synthetic work"})

    def test_cli_refuses_to_replace_different_archived_catalog(self):
        source = self.source_root / "episode.md"
        source.write_bytes(b"synthetic source")
        self._write_catalog(
            [
                {
                    "episode_id": "episode-1",
                    "title": "Chapter One",
                    "position": 1,
                    "relative_path": "episode.md",
                }
            ]
        )
        archived_catalog = self.output_root / "catalog.json"
        archived_catalog.write_bytes(b"preserve existing catalog")

        result, stdout, stderr = self._run_cli()

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")
        self.assertEqual(archived_catalog.read_bytes(), b"preserve existing catalog")
        self.assertFalse((self.output_root / "source_manifest.json").exists())
        self.assertFalse((self.output_root / "source_checkpoint.json").exists())

    def test_cli_rejects_catalog_paths_that_escape_the_source_root(self):
        outside = self.root / "outside.md"
        outside.write_bytes(b"synthetic private text")
        self._write_catalog(
            [
                {
                    "episode_id": "episode-1",
                    "title": "Chapter One",
                    "position": 1,
                    "relative_path": "../outside.md",
                }
            ]
        )

        result, stdout, stderr = self._run_cli()

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")
        self.assertFalse((self.output_root / "source_manifest.json").exists())
        self.assertEqual(outside.read_bytes(), b"synthetic private text")

    def test_cli_rejects_manifest_that_aliases_a_listed_source_file(self):
        manifest_source = self.source_root / "source_manifest.json"
        manifest_source.write_bytes(b"synthetic source manifest input")
        original_bytes = manifest_source.read_bytes()
        self._write_catalog(
            [
                {
                    "episode_id": "episode-1",
                    "title": "Chapter One",
                    "position": 1,
                    "relative_path": "source_manifest.json",
                }
            ]
        )

        result, stdout, stderr = self._run_cli(output_root=self.source_root)

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")
        self.assertEqual(manifest_source.read_bytes(), original_bytes)
        self.assertFalse((self.source_root / "source_checkpoint.json").exists())

    def test_cli_rejects_manifest_that_aliases_the_catalog(self):
        self._write_catalog([])
        catalog_path = self.source_root / "catalog.json"
        original_bytes = catalog_path.read_bytes()

        result, stdout, stderr = self._run_cli(
            output_root=self.source_root,
            manifest="catalog.json",
        )

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")
        self.assertEqual(catalog_path.read_bytes(), original_bytes)
        self.assertFalse((self.source_root / "source_checkpoint.json").exists())

    def test_cli_rejects_checkpoint_that_aliases_a_listed_source_file(self):
        checkpoint_source = self.source_root / "source_checkpoint.json"
        checkpoint_source.write_text(
            json.dumps(new_checkpoint("synthetic-work", "synthetic-fingerprint")),
            encoding="utf-8",
        )
        original_bytes = checkpoint_source.read_bytes()
        self._write_catalog(
            [
                {
                    "episode_id": "episode-1",
                    "title": "Chapter One",
                    "position": 1,
                    "relative_path": "source_checkpoint.json",
                }
            ]
        )

        with patch(
            "scripts.ingest_local_sources.collect_source",
            return_value={"status": "complete"},
        ) as collect_source:
            result, stdout, stderr = self._run_cli(output_root=self.source_root)

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")
        collect_source.assert_not_called()
        self.assertEqual(checkpoint_source.read_bytes(), original_bytes)
        self.assertFalse((self.source_root / "source_manifest.json").exists())

    def test_path_alias_check_uses_filesystem_identity(self):
        first = self.source_root / "source_manifest.json"
        case_variant = self.source_root / "SOURCE_MANIFEST.JSON"

        with patch(
            "scripts.ingest_local_sources.os.path.normcase",
            side_effect=lambda value: str(value),
        ):
            with patch(
                "scripts.ingest_local_sources.os.path.samefile",
                return_value=True,
            ) as samefile:
                self.assertTrue(_paths_alias(first, case_variant))

        samefile.assert_called_once_with(first, case_variant)

    def test_cli_rejects_duplicate_catalog_json_fields(self):
        (self.source_root / "catalog.json").write_text(
            '{"schema_version":1,"schema_version":1,"work_id":"synthetic-work","episodes":[]}',
            encoding="utf-8",
        )

        result, stdout, stderr = self._run_cli()

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")

    def test_cli_rejects_empty_catalog_without_writing_outputs(self):
        self._write_catalog([])

        result, stdout, stderr = self._run_cli()

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")
        self.assertFalse((self.output_root / "source_manifest.json").exists())
        self.assertFalse((self.output_root / "source_checkpoint.json").exists())

    def test_cli_rejects_catalog_over_byte_limit_before_writing_outputs(self):
        source = self.source_root / "chapter.md"
        source.write_bytes(b"synthetic source")
        original = source.read_bytes()
        self._write_catalog(
            [
                {
                    "episode_id": "episode-1",
                    "title": "Chapter One",
                    "position": 1,
                    "relative_path": "chapter.md",
                }
            ]
        )

        result, stdout, stderr = self._run_cli(
            max_episode_bytes=100,
            max_catalog_bytes=8,
        )

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")
        self.assertFalse((self.output_root / "source_manifest.json").exists())
        self.assertFalse((self.output_root / "source_checkpoint.json").exists())
        self.assertEqual(source.read_bytes(), original)

    def test_cli_rejects_oversized_catalog_file_before_writing_outputs(self):
        source = self.source_root / "chapter.md"
        source.write_bytes(b"synthetic source")
        original = source.read_bytes()
        self._write_catalog(
            [
                {
                    "episode_id": "episode-1",
                    "title": "Chapter One",
                    "position": 1,
                    "relative_path": "chapter.md",
                }
            ]
        )

        result, stdout, stderr = self._run_cli(max_catalog_file_bytes=8)

        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertEqual(stderr, "ERROR: ValueError\n")
        self.assertFalse((self.output_root / "source_manifest.json").exists())
        self.assertFalse((self.output_root / "source_checkpoint.json").exists())
        self.assertEqual(source.read_bytes(), original)

    def test_cli_pauses_before_manifest_write_when_archive_budget_is_too_small(self):
        source = self.source_root / "chapter.md"
        source.write_bytes(b"synthetic source")
        self._write_catalog(
            [
                {
                    "episode_id": "episode-1",
                    "title": "Chapter One",
                    "position": 1,
                    "relative_path": "chapter.md",
                }
            ]
        )

        result, stdout, stderr = self._run_cli(max_archive_bytes=1)

        self.assertEqual(result, 2)
        self.assertEqual(
            json.loads(stdout),
            {
                "completed_count": 0,
                "discovered_count": 1,
                "pending_count": 1,
                "reason": "archive_limit",
                "status": "paused",
            },
        )
        self.assertEqual(stderr, "")
        self.assertFalse((self.output_root / "source_manifest.json").exists())
        checkpoint = json.loads(
            (self.output_root / "source_checkpoint.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(checkpoint["pause_reason"], "archive_limit")


if __name__ == "__main__":
    unittest.main()
