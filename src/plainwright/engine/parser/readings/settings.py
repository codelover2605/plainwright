"""Which mode saved readings are in, and which file holds them."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import get_args

from plainwright.config import ProjectConfig
from plainwright.engine.parser.readings.parser import ReadingMode


@dataclass(frozen=True)
class ReadingSettings:
    """Read from ``PLAINWRIGHT_READINGS`` and ``PLAINWRIGHT_READINGS_FILE``."""

    # "record", "locked", or "off" to ask the model every time.
    mode: str
    # The file of saved readings.
    path: Path

    @classmethod
    def load(cls) -> ReadingSettings:
        """The project's settings. Raises ``ValueError`` for a mode that does not exist."""
        ProjectConfig.load_env_file()
        mode = os.environ.get("PLAINWRIGHT_READINGS") or "off"
        modes = ("off", *get_args(ReadingMode))
        if mode not in modes:
            raise ValueError(f"PLAINWRIGHT_READINGS is {mode!r}. Use one of {', '.join(modes)}.")
        path = os.environ.get("PLAINWRIGHT_READINGS_FILE") or "plainwright-readings.yaml"
        return cls(mode, Path(path))
