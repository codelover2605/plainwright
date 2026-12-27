"""Where a sentence is written."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Caller:
    """The line of the author's code that runs a step. In a flow, that is the flow's line."""

    # The folder of this package. Its own code is never the author's.
    _PACKAGE = str(Path(__file__).parents[2]) + os.sep

    # The file, as Python names it.
    path: str
    # The line in it.
    line: int
    # The name the file was imported under, such as "flows.applicants".
    module: str

    @classmethod
    def find(cls) -> Caller:
        """The nearest caller outside plainwright.

        Ask while the author's own call is being made. Once a step is awaited through something
        like ``asyncio.wait_for``, the author's code is no longer on the stack.
        """
        frame = sys._getframe(1)
        while frame.f_back and frame.f_code.co_filename.startswith(cls._PACKAGE):
            frame = frame.f_back
        module = frame.f_globals.get("__name__", "__main__")
        return cls(frame.f_code.co_filename, frame.f_lineno, module)
