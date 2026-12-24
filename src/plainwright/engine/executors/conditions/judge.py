"""Decide in code whether an element meets a condition."""

from __future__ import annotations

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.page import ElementReader
from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose import Selection


class ConditionJudge:
    """Judges a condition about one element from its live state. No model is involved."""

    # Reads states and values from elements.
    _reader: ElementReader

    def __init__(self, reader: ElementReader) -> None:
        """Read elements with ``reader``."""
        self._reader = reader

    async def judge(self, instruction: Instruction, selection: Selection) -> tuple[bool, str]:
        """Say whether the element meets the condition, and what it shows."""
        node = selection.candidate.node
        name = selection.description
        verb = instruction.action
        try:
            if verb in ("enabled", "disabled"):
                state = "enabled" if await self._reader.is_enabled(node) else "disabled"
                return state == verb, f"{name} is {state}"
            if verb in ("checked", "unchecked"):
                state = "checked" if await self._reader.is_checked(node) else "unchecked"
                return state == verb, f"{name} is {state}"
            value = await self._reader.value(node)
        except PlaywrightError as error:
            # The element changed under us, or is not the kind this condition is about.
            return False, f"{name} could not be read: {str(error).strip().splitlines()[0]}"
        have = " ".join(value.split())
        want = " ".join((instruction.value or "").split())
        passed = have == want if verb == "has_value" else want in have
        return passed, f"{name} shows {value!r}"
