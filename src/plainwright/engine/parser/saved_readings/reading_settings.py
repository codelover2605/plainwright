"""Which mode saved readings are in, and which file holds them."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

from plainwright.config import ProjectConfig
from plainwright.engine.parser.saved_readings.saved_reading_parser import ReadingMode


@dataclass(frozen=True)
class ReadingSettings:
    """Read from ``PLAINWRIGHT_READINGS`` and ``PLAINWRIGHT_READINGS_FILE``.

    With no mode set, it is "locked" where ``CI`` is set, so a build never runs a reading
    nobody has seen, and "record" elsewhere.
    """

    # "record", "locked", or "off" to ask the model every time.
    mode: str
    # The file of saved readings.
    path: Path

    @classmethod
    def load(cls) -> ReadingSettings:
        """The project's settings. Raises ``ValueError`` for a mode that does not exist."""
        ProjectConfig.load_env_file()
        mode = os.environ.get("PLAINWRIGHT_READINGS") or cls._default_mode()
        modes = ("off", *get_args(ReadingMode))
        if mode not in modes:
            raise ValueError(f"PLAINWRIGHT_READINGS is {mode!r}. Use one of {', '.join(modes)}.")
        path = os.environ.get("PLAINWRIGHT_READINGS_FILE") or "plainwright-readings.yaml"
        return cls(mode, Path(path))

    @staticmethod
    def _default_mode() -> str:
        """The mode when none is asked for."""
        in_ci = os.environ.get("CI", "").casefold() not in ("", "0", "false")
        return "locked" if in_ci else "record"
