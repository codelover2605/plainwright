"""Say at the end of a run which steps used a renamed control."""

from __future__ import annotations

import warnings

import pytest

from plainwright.errors import HealedWarning


class HealedReport:
    """Collects every ``HealedWarning``, and lists them in a part of pytest's summary of their own.

    A test with a healed step passes, so nobody would look for one among the other warnings.
    pytest passes warnings on from the workers of a parallel run, which is why they are used here.
    """

    # What was healed, and the tests in which it was, in the order they came.
    _healed: dict[str, list[str]]

    def __init__(self) -> None:
        """Nothing was healed yet."""
        self._healed = {}

    def pytest_warning_recorded(
        self, warning_message: warnings.WarningMessage, nodeid: str
    ) -> None:
        """Note a healed step. pytest calls this for every warning."""
        if issubclass(warning_message.category, HealedWarning):
            place = f"{warning_message.filename}:{warning_message.lineno}"
            self._healed.setdefault(f"{place}\n  {warning_message.message}", []).append(nodeid)

    def pytest_terminal_summary(self, terminalreporter: pytest.TerminalReporter) -> None:
        """List them. A step that many tests share is listed once."""
        if not self._healed:
            return
        terminalreporter.section(f"plainwright healed {len(self._healed)} step(s)", yellow=True)
        for step, tests in self._healed.items():
            terminalreporter.write_line(step)
            terminalreporter.write_line(f"  Used by: {', '.join(dict.fromkeys(tests))}")
