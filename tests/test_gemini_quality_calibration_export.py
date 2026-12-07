from __future__ import annotations

import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import export_gemini_quality_calibration_packet as exporter


class GeminiQualityCalibrationExportTests(unittest.TestCase):
    def test_exports_only_development_packet_form_and_hash_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "reviewer-01"
            output = io.StringIO()

            with contextlib.redirect_stdout(output):
                result = exporter.main(["--output-dir", str(target)])

            self.assertEqual(0, result)
            self.assertEqual(
                {
                    "review-packet.json",
                    "reviewer-form.csv",
                    "export-manifest.json",
                },
                {path.name for path in target.iterdir()},
            )
            packet_bytes = (target / "review-packet.json").read_bytes()
            form_bytes = (target / "reviewer-form.csv").read_bytes()
            manifest = json.loads(
                (target / "export-manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual("development", manifest["split"])
            self.assertEqual("gqc-synthetic-development-01", manifest["packet_id"])
            self.assertEqual(
                hashlib.sha256(packet_bytes).hexdigest(),
                manifest["files"]["review-packet.json"]["sha256"],
            )
            self.assertEqual(
                hashlib.sha256(form_bytes).hexdigest(),
                manifest["files"]["reviewer-form.csv"]["sha256"],
            )
            self.assertNotIn("answer-key.json", manifest["files"])
            self.assertNotIn("held-out.packet.json", manifest["files"])
            self.assertNotIn(b"answer_key", packet_bytes)
            self.assertIn("no answer key or held-out packet was read", output.getvalue())

    def test_rejects_existing_target_without_changing_it(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "existing"
            target.mkdir()
            marker = target / "keep.txt"
            marker.write_text("preserve", encoding="ascii")
            error_output = io.StringIO()

            with contextlib.redirect_stderr(error_output):
                result = exporter.main(["--output-dir", str(target)])

            self.assertEqual(2, result)
            self.assertEqual("preserve", marker.read_text(encoding="ascii"))
            self.assertEqual(["keep.txt"], [path.name for path in target.iterdir()])
            self.assertIn("no output was created", error_output.getvalue())

    def test_rejects_repository_output_before_creating_it(self):
        target = exporter.REPO_ROOT / "not-created-gemini-review-export"

        with self.assertRaisesRegex(ValueError, "outside the repository"):
            exporter._resolve_new_external_directory(str(target))

        self.assertFalse(target.exists())

    def test_rejects_relative_output_directory(self):
        with self.assertRaisesRegex(ValueError, "absolute"):
            exporter._resolve_new_external_directory("relative-export")

    def test_manifest_is_written_last_as_completion_marker(self):
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "reviewer-01"
            original_open = Path.open

            def fail_manifest_open(path, *args, **kwargs):
                if path.name == "export-manifest.json":
                    raise OSError("simulated write failure")
                return original_open(path, *args, **kwargs)

            with patch.object(Path, "open", fail_manifest_open):
                with self.assertRaisesRegex(
                    exporter.ExportIncompleteError,
                    "partial files",
                ):
                    exporter.export_development_packet(target)

            self.assertTrue((target / "review-packet.json").is_file())
            self.assertTrue((target / "reviewer-form.csv").is_file())
            self.assertFalse((target / "export-manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
