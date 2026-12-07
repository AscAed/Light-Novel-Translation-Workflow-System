import subprocess
import sys
import unittest
from pathlib import Path

import tests.run_windows_api_pool_tui_smoke as smoke


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tests" / "run_windows_api_pool_tui_smoke.py"


class WindowsApiPoolTuiSmokeArgumentTests(unittest.TestCase):
    def _run_script(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_help_exits_before_starting_configuration_wizard(self):
        result = self._run_script("--help")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--decision-binding", result.stdout)
        self.assertIn("--catalog-import", result.stdout)
        self.assertIn("--decision-catalog-import", result.stdout)
        self.assertIn("--embedding-catalog-import", result.stdout)
        self.assertIn("--new-profile-complex", result.stdout)
        self.assertIn("--loopback-decision-probe", result.stdout)
        self.assertIn("--loopback-decision-probe-429", result.stdout)
        self.assertIn("--loopback-embedding-probe", result.stdout)
        self.assertIn("--loopback-embedding-probe-429", result.stdout)
        self.assertIn("--loopback-embedding-count-tokens-429", result.stdout)
        self.assertIn("--unified-keyboard-api-diagnose", result.stdout)
        self.assertIn("--unified-keyboard-reasoning-intents", result.stdout)
        self.assertNotIn("API 池配置向导", result.stdout)

    def test_unknown_argument_exits_before_starting_configuration_wizard(self):
        result = self._run_script("--unknown-smoke-flag")

        self.assertEqual(result.returncode, 2)
        self.assertIn("unrecognized arguments", result.stderr)
        self.assertNotIn("API 池配置向导", result.stdout)

    def test_scenario_flags_are_mutually_exclusive(self):
        result = self._run_script("--decision-binding", "--embedding-binding")

        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument", result.stderr)
        self.assertNotIn("API 池配置向导", result.stdout)

    def test_gemini_probe_scenarios_are_mutually_exclusive(self):
        result = self._run_script(
            "--loopback-decision-probe",
            "--loopback-embedding-count-tokens-429",
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument", result.stderr)
        self.assertNotIn("API 池配置向导", result.stdout)

    def test_count_tokens_rate_limit_scenario_flag_is_accepted(self):
        self.assertTrue(
            smoke._parse_args(
                ["--loopback-embedding-count-tokens-429"]
            ).loopback_embedding_count_tokens_429
        )

    def test_official_catalog_import_scenario_flag_is_accepted(self):
        self.assertTrue(
            smoke._parse_args(["--catalog-import"]).catalog_import
        )

    def test_profile_catalog_scan_scenario_flag_is_accepted(self):
        self.assertTrue(
            smoke._parse_args(["--profile-catalog-scan"]).profile_catalog_scan
        )

    def test_dedicated_google_catalog_import_scenario_flags_are_accepted(self):
        self.assertTrue(
            smoke._parse_args(
                ["--decision-catalog-import"]
            ).decision_catalog_import
        )
        self.assertTrue(
            smoke._parse_args(
                ["--embedding-catalog-import"]
            ).embedding_catalog_import
        )

    def test_protocol_edit_defaults_and_accepts_explicit_protocol(self):
        self.assertEqual(
            smoke._parse_args(["--protocol-edit"]).protocol_edit,
            "openai-responses",
        )
        self.assertEqual(
            smoke._parse_args(["--protocol-edit", "google-interactions"]).protocol_edit,
            "google-interactions",
        )

    def test_complex_profile_scenario_flag_is_accepted(self):
        self.assertTrue(
            smoke._parse_args(["--new-profile-complex"]).new_profile_complex
        )

    def test_unified_keyboard_api_diagnose_flag_is_accepted(self):
        self.assertTrue(
            smoke._parse_args(
                ["--unified-keyboard-api-diagnose"]
            ).unified_keyboard_api_diagnose
        )

    def test_unified_keyboard_reasoning_intents_flag_is_accepted(self):
        self.assertTrue(
            smoke._parse_args(
                ["--unified-keyboard-reasoning-intents"]
            ).unified_keyboard_reasoning_intents
        )

    def test_direct_smoke_denies_workflow_handoff(self):
        original_module = sys.modules.get("translator_cli")

        with smoke._deny_workflow_handoff():
            from translator_cli import run_session

            with self.assertRaisesRegex(
                RuntimeError,
                "must not enter the workflow menu",
            ):
                run_session()

        self.assertIs(sys.modules.get("translator_cli"), original_module)


if __name__ == "__main__":
    unittest.main()
