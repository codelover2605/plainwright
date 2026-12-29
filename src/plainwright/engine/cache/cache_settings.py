"""Which mode the cache is in, and where it is."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, get_args

from plainwright.config import ProjectConfig

# How new sentences and new pages are treated:
#   record  ask the model, and save its answer once the step passes
#   locked  refuse a new sentence. Ask about a page that differs, warn, and save nothing
#   strict  never ask the model
#   off     ask every time and save nothing
CacheMode = Literal["record", "locked", "strict", "off"]


@dataclass(frozen=True)
class CacheSettings:
    """Read from ``PLAINWRIGHT_CACHE`` and ``PLAINWRIGHT_CACHE_FOLDER``.

    With no mode set, it is "locked" where ``CI`` is set, so a build never runs a sentence whose
    meaning nobody has seen, and "record" elsewhere.
    """

    # What to do about anything that is not saved.
    mode: CacheMode
    # The folder of cache files.
    folder: Path

    @classmethod
    def load(cls) -> CacheSettings:
        """The project's settings. Raises ``ValueError`` for a mode that does not exist."""
        ProjectConfig.load_env_file()
        mode = os.environ.get("PLAINWRIGHT_CACHE") or cls._default_mode()
        modes = get_args(CacheMode)
        if mode not in modes:
            raise ValueError(f"PLAINWRIGHT_CACHE is {mode!r}. Use one of {', '.join(modes)}.")
        folder = os.environ.get("PLAINWRIGHT_CACHE_FOLDER") or "plainwright-cache"
        return cls(mode, Path(folder))

    @staticmethod
    def _default_mode() -> str:
        """The mode when none is asked for."""
        in_ci = os.environ.get("CI", "").casefold() not in ("", "0", "false")
        return "locked" if in_ci else "record"
