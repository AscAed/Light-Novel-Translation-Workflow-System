from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from scripts import run_api_l2_calibration


class ApiL2CalibrationCliTests(unittest.TestCase):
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
                        "--send",
                    ]
                )

        self.assertEqual(result, 0)
        load_profile.assert_called_once()
        run_calibration.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
