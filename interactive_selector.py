"""Shared keyboard and line-mode selection for local CLI workflows."""

from contextlib import contextmanager
from contextvars import ContextVar
import sys
from typing import Callable, Sequence, TextIO, TypeVar

try:
    from prompt_toolkit.application import Application
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import Dimension, HSplit, Layout, Window
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.styles import Style
except ImportError:
    Application = None
    KeyBindings = None

T = TypeVar("T")
_FORCE_LINE_MODE = ContextVar("interactive_selector_force_line_mode", default=False)

_STYLE = Style.from_dict(
    {
        "title": "bold",
        "selected": "reverse",
        "option": "",
        "hint": "italic",
        "empty": "italic",
    }
)


@contextmanager
def force_line_mode(enabled: bool = True):
    token = _FORCE_LINE_MODE.set(_FORCE_LINE_MODE.get() or enabled)
    try:
        yield
    finally:
        _FORCE_LINE_MODE.reset(token)


def supports_keyboard_selector() -> bool:
    return (
        Application is not None
        and hasattr(sys.stdin, "isatty")
        and hasattr(sys.stdout, "isatty")
        and sys.stdin.isatty()
        and sys.stdout.isatty()
    )


def _keyboard_selector(
    title: str,
    options: Sequence[tuple[T, str]],
    default: T | None,
    ui_input=None,
    ui_output=None,
) -> T | None:
    selected_index = next(
        (index for index, (value, _) in enumerate(options) if value == default),
        0,
    )
    filter_text = ""
    matches = list(range(len(options)))

    def refresh_matches() -> None:
        nonlocal matches, selected_index
        needle = filter_text.casefold()
        matches = [
            index
            for index, (value, label) in enumerate(options)
            if needle in f"{value} {label}".casefold()
        ]
        selected_index = 0

    def fragments():
        result = [("class:title", f"{title}\n")]
        if filter_text:
            result.append(("class:hint", f"Filter: {filter_text}\n\n"))
        else:
            result.append(("class:hint", "Type to filter\n\n"))
        if not matches:
            result.append(
                ("class:empty", "No matching options. Press Ctrl+U to clear.\n")
            )
            return result
        for position, option_index in enumerate(matches):
            style = "class:selected" if position == selected_index else "class:option"
            if position == selected_index:
                result.append(("[SetCursorPosition]", ""))
                result.append((style, "> "))
            else:
                result.append((style, "  "))
            result.append((style, options[option_index][1]))
            if position + 1 < len(matches):
                result.append(("", "\n"))
        return result

    bindings = KeyBindings()

    @bindings.add("enter")
    def accept(event) -> None:
        if matches:
            event.app.exit(result=options[matches[selected_index]][0])

    @bindings.add("escape")
    def cancel(event) -> None:
        event.app.exit(result=None)

    @bindings.add("c-c")
    def interrupt(event) -> None:
        event.app.exit(exception=KeyboardInterrupt())

    @bindings.add("up")
    def move_up(event) -> None:
        if matches:
            nonlocal selected_index
            selected_index = max(0, selected_index - 1)

    @bindings.add("down")
    def move_down(event) -> None:
        if matches:
            nonlocal selected_index
            selected_index = min(len(matches) - 1, selected_index + 1)

    @bindings.add("home")
    def move_home(event) -> None:
        nonlocal selected_index
        selected_index = 0

    @bindings.add("end")
    def move_end(event) -> None:
        nonlocal selected_index
        selected_index = max(0, len(matches) - 1)

    @bindings.add("pageup")
    def move_page_up(event) -> None:
        nonlocal selected_index
        selected_index = max(0, selected_index - 8)

    @bindings.add("pagedown")
    def move_page_down(event) -> None:
        nonlocal selected_index
        selected_index = min(max(0, len(matches) - 1), selected_index + 8)

    @bindings.add("backspace")
    def erase_filter(event) -> None:
        nonlocal filter_text
        filter_text = filter_text[:-1]
        refresh_matches()

    @bindings.add("c-u")
    def clear_filter(event) -> None:
        nonlocal filter_text
        filter_text = ""
        refresh_matches()

    @bindings.add("<any>")
    def extend_filter(event) -> None:
        nonlocal filter_text
        if event.data and event.data.isprintable():
            filter_text += event.data
            refresh_matches()

    app = Application(
        layout=Layout(
            HSplit(
                [
                    Window(
                        FormattedTextControl(fragments),
                        height=Dimension(min=1, max=12),
                        always_hide_cursor=True,
                    ),
                    Window(
                        FormattedTextControl(
                            "Up/Down move  Home/End jump  Type to filter  Enter select  Esc cancel"
                        ),
                        height=1,
                        style="class:hint",
                        always_hide_cursor=True,
                    ),
                ]
            )
        ),
        key_bindings=bindings,
        style=_STYLE,
        input=ui_input,
        output=ui_output,
        full_screen=False,
    )
    return app.run()


def select_option(
    title: str,
    options: Sequence[tuple[T, str]],
    *,
    default: T | None = None,
    input_fn: Callable[[str], str] | None = None,
    output: TextIO | None = None,
    ui_input=None,
    ui_output=None,
) -> T | None:
    """Select a value with keyboard navigation on TTY and numbered fallback."""
    options = tuple(options)
    if not options:
        return None
    input_fn = input if input_fn is None else input_fn
    output = sys.stdout if output is None else output
    if not _FORCE_LINE_MODE.get() and supports_keyboard_selector():
        return _keyboard_selector(
            title,
            options,
            default,
            ui_input=ui_input,
            ui_output=ui_output,
        )

    filtered = list(options)
    filter_text = ""
    while True:
        print(title, file=output)
        if filter_text:
            print(f"Filter: {filter_text}", file=output)
        for index, (_, label) in enumerate(filtered, start=1):
            print(f"  {index}. {label}", file=output)
        print("  f. Filter options  |  c. Clear filter", file=output)
        print("  0. Cancel", file=output)
        raw = input_fn("Select> ").strip()
        if not raw:
            if default is not None and any(value == default for value, _ in filtered):
                return default
            blank_value = next(
                (value for value, _ in filtered if value == ""),
                None,
            )
            if blank_value is not None:
                return blank_value
            continue
        if raw in {"0", "/cancel"}:
            return None
        if raw.casefold() in {"f", "/filter"}:
            filter_text = input_fn("Filter> ").strip()
            needle = filter_text.casefold()
            filtered = [
                (value, label)
                for value, label in options
                if needle in f"{value} {label}".casefold()
            ]
            if not filtered:
                print("No matching options.", file=output)
            continue
        if raw.casefold() in {"c", "/clear"}:
            filter_text = ""
            filtered = list(options)
            continue
        if raw.isdigit():
            index = int(raw) - 1
            if 0 <= index < len(filtered):
                return filtered[index][0]
        for value, _ in filtered:
            if raw == str(value):
                return value
        print("Choose a listed number or value.", file=output)
