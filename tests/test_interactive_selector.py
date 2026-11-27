import io
import unittest
from unittest.mock import patch

from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

import interactive_selector


class InteractiveSelectorTests(unittest.TestCase):
    def test_line_mode_uses_numbered_choices_and_defaults(self):
        output = io.StringIO()
        selected = interactive_selector.select_option(
            "Choose provider",
            (("a", "Alpha"), ("b", "Beta")),
            default="b",
            input_fn=lambda _: "",
            output=output,
        )
        self.assertEqual(selected, "b")
        self.assertIn("1. Alpha", output.getvalue())
        self.assertIn("2. Beta", output.getvalue())

    def test_line_mode_filter_and_cancel(self):
        answers = iter(("f", "Beta", "1"))
        selected = interactive_selector.select_option(
            "Choose provider",
            (("a", "Alpha"), ("b", "Beta")),
            input_fn=lambda _: next(answers),
            output=io.StringIO(),
        )
        self.assertEqual(selected, "b")

        cancelled = interactive_selector.select_option(
            "Choose provider",
            (("a", "Alpha"),),
            input_fn=lambda _: "0",
            output=io.StringIO(),
        )
        self.assertIsNone(cancelled)

    def test_explicit_line_mode_wins_over_available_tty(self):
        output = io.StringIO()
        with (
            patch(
                "interactive_selector.supports_keyboard_selector",
                return_value=True,
            ),
            interactive_selector.force_line_mode(),
        ):
            selected = interactive_selector.select_option(
                "Choose provider",
                (("a", "Alpha"), ("b", "Beta")),
                input_fn=lambda _: "2",
                output=output,
            )

        self.assertEqual(selected, "b")
        self.assertIn("1. Alpha", output.getvalue())
        self.assertIn("2. Beta", output.getvalue())

    def test_keyboard_selector_supports_arrow_navigation(self):
        with create_pipe_input() as pipe:
            pipe.send_bytes(b"\x1b[B\r")
            with patch(
                "interactive_selector.supports_keyboard_selector",
                return_value=True,
            ):
                selected = interactive_selector.select_option(
                    "Choose provider",
                    (("a", "Alpha"), ("b", "Beta")),
                    ui_input=pipe,
                    ui_output=DummyOutput(),
                )
        self.assertEqual(selected, "b")

    def test_keyboard_selector_filters_as_user_types(self):
        with create_pipe_input() as pipe:
            pipe.send_text("beta\r")
            with patch(
                "interactive_selector.supports_keyboard_selector",
                return_value=True,
            ):
                selected = interactive_selector.select_option(
                    "Choose provider",
                    (("a", "Alpha"), ("b", "Beta")),
                    ui_input=pipe,
                    ui_output=DummyOutput(),
                )
        self.assertEqual(selected, "b")


if __name__ == "__main__":
    unittest.main()
