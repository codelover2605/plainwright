"""What an author calls a key."""

import pytest

from plainwright.engine.page.actions.key_names import KeyNames


@pytest.mark.parametrize(
    ("written", "name"),
    [
        ("Enter", "Enter"),
        ("enter", "Enter"),
        ("return", "Enter"),
        ("ESC", "Escape"),
        ("Tab", "Tab"),
        ("Escape key", "Escape"),
        ("down arrow", "ArrowDown"),
        ("ArrowLeft", "ArrowLeft"),
        ("Page Down", "PageDown"),
        ("space bar", "Space"),
        ("F5", "F5"),
        ("a", "a"),
        ("A", "A"),
        ("+", "+"),
        ("Ctrl+S", "Control+s"),
        ("ctrl + shift + p", "Control+Shift+p"),
        ("Cmd+Enter", "Meta+Enter"),
        ("Ctrl++", "Control++"),
        ("Ctrl + +", "Control++"),
        ("Ctrl + -", "Control+-"),
    ],
)
def test_a_key_is_called_what_playwright_calls_it(written: str, name: str) -> None:
    """Case, spacing and the usual short names do not matter."""
    assert KeyNames.playwright_name(written) == name
