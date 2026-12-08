import json
import tempfile
import unittest
from pathlib import Path

from source_catalog import (
    load_local_source_catalog_snapshot,
    load_source_catalog_snapshot,
)


class SourceCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def _write(self, catalog):
        path = self.root / "catalog.json"
        path.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
        return path

    @staticmethod
    def _episode(episode_id, position, relative_path=None):
        return {
            "episode_id": episode_id,
            "title": f"Episode {position}",
            "position": position,
            "relative_path": relative_path or f"episode-{position}.md",
        }

    def _local_v2(self):
        return {
            "schema_version": 2,
            "source_type": "local",
            "work_id": "local-work",
            "work_metadata": {
                "title": "Synthetic work",
                "author_name": "Project author",
            },
            "episodes": [self._episode("episode-1", 1), self._episode("episode-2", 2)],
            "chapters": [
                {
                    "group_id": "chapter-1",
                    "chapter_id": "chapter-1",
                    "title": None,
                    "level": 1,
                    "position_start": 1,
                    "position_end": 2,
                    "episode_ids": ["episode-1", "episode-2"],
                }
            ],
        }

    def test_local_v1_remains_readable_for_ingestion(self):
        self._write(
            {
                "schema_version": 1,
                "work_id": "local-work",
                "episodes": [self._episode("episode-1", 1)],
            }
        )

        snapshot = load_local_source_catalog_snapshot(
            str(self.root),
            "catalog.json",
        )

        self.assertEqual(snapshot["source_type"], "local")
        self.assertEqual(snapshot["schema_version"], 1)
        self.assertIsNone(snapshot["work_metadata"])
        self.assertEqual(snapshot["chapters"], ())
        self.assertEqual(snapshot["episodes"][0].relative_path, "episode-1.md")

    def test_local_v2_normalizes_source_metadata_and_chapter_groups(self):
        self._write(self._local_v2())

        snapshot = load_source_catalog_snapshot(str(self.root), "catalog.json")

        self.assertEqual(snapshot["source_type"], "local")
        self.assertEqual(snapshot["schema_version"], 2)
        self.assertEqual(snapshot["work_metadata"]["title"], "Synthetic work")
        self.assertEqual(snapshot["chapters"][0]["episode_ids"], ["episode-1", "episode-2"])
        self.assertIsNone(snapshot["episodes"][0].page_url)

    def test_local_v2_rejects_platform_identity_fields(self):
        catalog = self._local_v2()
        catalog["work_metadata"]["source_url"] = (
            "https://kakuyomu.jp/works/123"
        )
        self._write(catalog)

        with self.assertRaisesRegex(ValueError, "work metadata"):
            load_local_source_catalog_snapshot(str(self.root), "catalog.json")

    def test_local_v2_rejects_chapter_gaps_and_path_traversal(self):
        catalog = self._local_v2()
        catalog["chapters"][0]["episode_ids"] = ["episode-1"]
        self._write(catalog)
        with self.assertRaisesRegex(ValueError, "chapter"):
            load_local_source_catalog_snapshot(str(self.root), "catalog.json")

        catalog = self._local_v2()
        catalog["episodes"][0]["relative_path"] = "../outside.md"
        self._write(catalog)
        with self.assertRaisesRegex(ValueError, "relative_path"):
            load_local_source_catalog_snapshot(str(self.root), "catalog.json")

    def test_local_v2_rejects_duplicate_relative_paths_case_insensitively(self):
        catalog = self._local_v2()
        catalog["episodes"][1]["relative_path"] = "EPISODE-1.MD"
        self._write(catalog)

        with self.assertRaisesRegex(ValueError, "relative_path"):
            load_local_source_catalog_snapshot(str(self.root), "catalog.json")

    def test_local_v2_rejects_unknown_source_type_and_duplicate_keys(self):
        catalog = self._local_v2()
        catalog["source_type"] = "kakuyomu"
        self._write(catalog)
        with self.assertRaisesRegex(ValueError, "source_type"):
            load_source_catalog_snapshot(str(self.root), "catalog.json")

        (self.root / "catalog.json").write_text(
            '{"schema_version":2,"schema_version":2}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_local_source_catalog_snapshot(str(self.root), "catalog.json")


if __name__ == "__main__":
    unittest.main()
