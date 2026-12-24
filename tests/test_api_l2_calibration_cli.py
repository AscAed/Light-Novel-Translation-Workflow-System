from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from scripts import run_api_l2_calibration


class ApiL2CalibrationCliTests(unittest.TestCase):
    def test_send_requires_explicit_packet_and_output_before_profile_load(self):
        with tempfile.TemporaryDirectory() as temporary:
            cases = (
                (
                    "missing_packet_id",
                    [
                        "--output-dir",
                        str(Path(temporary) / "missing-packet-id"),
                        "--send",
                    ],
                ),
                (
                    "missing_output_dir",
                    [
                        "--packet-id",
                        "missing-output-dir-test",
                        "--send",
                    ],
                ),
            )
            for name, argv in cases:
                with self.subTest(name=name):
                    with (
                        patch.object(
                            run_api_l2_calibration,
                            "_load_config",
                            return_value=({}, "a" * 64),
                        ),
                        patch.object(
                            run_api_l2_calibration,
                            "load_saved_provider_environment",
                        ) as load_profile,
                        contextlib.redirect_stdout(io.StringIO()),
                    ):
                        result = run_api_l2_calibration.main(argv)

                    self.assertEqual(result, 2)
                    load_profile.assert_not_called()
            self.assertFalse(
                (Path(temporary) / "missing-packet-id").exists()
            )

    def test_send_rejects_existing_output_without_explicit_resume(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "existing-calibration"
            output_dir.mkdir()
            with (
                patch.object(
                    run_api_l2_calibration,
                    "_load_config",
                    return_value=({}, "a" * 64),
                ),
                patch.object(
                    run_api_l2_calibration,
                    "load_saved_provider_environment",
                ) as load_profile,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = run_api_l2_calibration.main(
                    [
                        "--output-dir",
                        str(output_dir),
                        "--packet-id",
                        "calibration-resume-test",
                        "--send",
                    ]
                )

        self.assertEqual(result, 2)
        load_profile.assert_not_called()

    def test_resume_existing_requires_send(self):
        with tempfile.TemporaryDirectory() as temporary:
            with (
                patch.object(
                    run_api_l2_calibration,
                    "_load_config",
                    return_value=({}, "a" * 64),
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = run_api_l2_calibration.main(
                    ["--resume-existing"]
                )

        self.assertEqual(result, 2)

    def test_resume_existing_allows_explicit_existing_scope(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "existing-calibration"
            output_dir.mkdir()
            profile_path = Path(temporary) / "profile.json"
            summary = {
                "packet_sha256": "b" * 64,
                "key_sha256": "c" * 64,
                "reviewer_results_sha256": "d" * 64,
                "case_count": 4,
                "unit_count": 2,
            }
            with (
                patch.object(
                    run_api_l2_calibration,
                    "_load_config",
                    return_value=({}, "a" * 64),
                ),
                patch.object(
                    run_api_l2_calibration,
                    "load_saved_provider_environment",
                    return_value={"SYNTHETIC_PROFILE_MARKER": "1"},
                ) as load_profile,
                patch.object(
                    run_api_l2_calibration,
                    "get_profile_digest",
                    return_value="e" * 64,
                ),
                patch.object(
                    run_api_l2_calibration,
                    "_run",
                    new=AsyncMock(return_value=summary),
                ) as run_calibration,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = run_api_l2_calibration.main(
                    [
                        "--profile",
                        str(profile_path),
                        "--output-dir",
                        str(output_dir),
                        "--packet-id",
                        "existing-calibration-test",
                        "--resume-existing",
                        "--send",
                    ]
                )

        self.assertEqual(result, 0)
        load_profile.assert_called_once()
        run_calibration.assert_awaited_once()

    def test_dry_run_does_not_load_profile_or_create_output_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "calibration"
            with (
                patch.object(
                    run_api_l2_calibration,
                    "_load_config",
                    return_value=({}, "a" * 64),
                ),
                patch.object(
                    run_api_l2_calibration,
                    "load_saved_provider_environment",
                ) as load_profile,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = run_api_l2_calibration.main(
                    [
                        "--config",
                        str(Path(temporary) / "config.json"),
                        "--output-dir",
                        str(output_dir),
                    ]
                )

        self.assertEqual(result, 0)
        load_profile.assert_not_called()
        self.assertFalse(output_dir.exists())

    def test_invalid_packet_id_is_rejected_before_profile_load_or_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "calibration"
            with (
                patch.object(
                    run_api_l2_calibration,
                    "_load_config",
                    return_value=({}, "a" * 64),
                ),
                patch.object(
                    run_api_l2_calibration,
                    "load_saved_provider_environment",
                ) as load_profile,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = run_api_l2_calibration.main(
                    [
                        "--config",
                        str(Path(temporary) / "config.json"),
                        "--output-dir",
                        str(output_dir),
                        "--packet-id",
                        "invalid packet id",
                        "--resume-existing",
                        "--send",
                    ]
                )

        self.assertEqual(result, 2)
        load_profile.assert_not_called()
        self.assertFalse(output_dir.exists())

    def test_nonfinite_timeout_is_rejected_before_profile_load_or_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "calibration"
            with (
                patch.object(
                    run_api_l2_calibration,
                    "_load_config",
                    return_value=({}, "a" * 64),
                ),
                patch.object(
                    run_api_l2_calibration,
                    "load_saved_provider_environment",
                ) as load_profile,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = run_api_l2_calibration.main(
                    [
                        "--config",
                        str(Path(temporary) / "config.json"),
                        "--output-dir",
                        str(output_dir),
                        "--packet-id",
                        "calibration-timeout-test",
                        "--timeout",
                        "nan",
                        "--send",
                    ]
                )

        self.assertEqual(result, 2)
        load_profile.assert_not_called()
        self.assertFalse(output_dir.exists())

    def test_send_flag_is_required_to_load_profile(self):
        with tempfile.TemporaryDirectory() as temporary:
            output_dir = Path(temporary) / "fresh-calibration"
            profile_path = Path(temporary) / "profile.json"
            summary = {
                "packet_sha256": "b" * 64,
                "key_sha256": "c" * 64,
                "reviewer_results_sha256": "d" * 64,
                "case_count": 4,
                "unit_count": 2,
            }
            with (
                patch.object(
                    run_api_l2_calibration,
                    "_load_config",
                    return_value=({}, "a" * 64),
                ),
                patch.object(
                    run_api_l2_calibration,
                    "load_saved_provider_environment",
                    return_value={"SYNTHETIC_PROFILE_MARKER": "1"},
                ) as load_profile,
                patch.object(
                    run_api_l2_calibration,
                    "get_profile_digest",
                    return_value="e" * 64,
                ),
                patch.object(
                    run_api_l2_calibration,
                    "_run",
                    new=AsyncMock(return_value=summary),
                ) as run_calibration,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                result = run_api_l2_calibration.main(
                    [
                        "--config",
                        str(Path(temporary) / "config.json"),
                        "--profile",
                        str(profile_path),
                        "--output-dir",
                        str(output_dir),
                        "--packet-id",
                        "fresh-calibration-test",
                        "--send",
                    ]
                )

        self.assertEqual(result, 0)
        load_profile.assert_called_once()
        run_calibration.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
