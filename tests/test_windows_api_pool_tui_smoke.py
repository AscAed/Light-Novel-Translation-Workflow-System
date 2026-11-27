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
        self.assertIn("--new-profile-complex", result.stdout)
        self.assertIn("--loopback-decision-probe", result.stdout)
        self.assertIn("--loopback-decision-probe-429", result.stdout)
        self.assertIn("--loopback-embedding-probe", result.stdout)
        self.assertIn("--loopback-embedding-probe-429", result.stdout)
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
            "--loopback-embedding-probe-429",
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument", result.stderr)
        self.assertNotIn("API 池配置向导", result.stdout)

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
