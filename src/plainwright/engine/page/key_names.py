"""The names of keys."""

from __future__ import annotations

import re
from typing import ClassVar


class KeyNames:
    """Turns what an author calls a key into what Playwright calls it."""

    # Names that differ from Playwright's. Any other is passed on, and Playwright refuses one
    # that does not exist.
    _NAMES: ClassVar[dict[str, str]] = {
        "return": "Enter",
        "esc": "Escape",
        "del": "Delete",
        "ins": "Insert",
        "spacebar": "Space",
        "pageup": "PageUp",
        "pgup": "PageUp",
        "pagedown": "PageDown",
        "pgdn": "PageDown",
        "ctrl": "Control",
        "cmd": "Meta",
        "command": "Meta",
        "windows": "Meta",
        "win": "Meta",
        "option": "Alt",
        **{
            name: f"Arrow{way.title()}"
            for way in ("up", "down", "left", "right")
            for name in (way, f"{way}arrow", f"arrow{way}")
        },
    }

    @classmethod
    def playwright_name(cls, written: str) -> str:
        """Such as ``Control+s`` for "Ctrl + S", or ``ArrowDown`` for "down arrow"."""
        # A "+" on its own is a key, and so is the last one in "Ctrl++".
        name = re.sub(r"\s+key$", "", written.strip(), flags=re.IGNORECASE)
        parts = re.findall(r"[^+]+|\+(?=$)", name)
        keys = [cls._one(part) for part in parts]
        if len(keys) > 1 and len(keys[-1]) == 1:
            keys[-1] = keys[-1].lower()  # "Ctrl+S" does not mean that Shift is held
        return "+".join(keys)

    @classmethod
    def _one(cls, part: str) -> str:
        """One key."""
        if len(part.strip()) == 1:
            return part.strip()
        joined = re.sub(r"[\s_-]", "", part)
        known = cls._NAMES.get(joined.casefold())
        return known or joined[0].upper() + (joined[1:].lower() if joined.isupper() else joined[1:])
