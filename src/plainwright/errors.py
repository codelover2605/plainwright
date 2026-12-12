"""Exceptions raised by plainwright."""

from __future__ import annotations


class PlainwrightError(Exception):
    """Base class for every error plainwright raises on purpose."""


class SnapshotParseError(PlainwrightError):
    """The snapshot text is not in a shape the parser understands."""

    # The 1-based line number in the snapshot text.
    line_no: int
    # The line that could not be read.
    line: str
    # Why it could not be read.
    reason: str

    def __init__(self, line_no: int, line: str, reason: str) -> None:
        """Build the message from the line number, the line and the reason."""
        super().__init__(f"snapshot line {line_no}: {reason}: {line!r}")
        self.line_no = line_no
        self.line = line
        self.reason = reason
