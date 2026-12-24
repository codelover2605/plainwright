"""Decide in code whether an element meets a condition."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.page import ElementReader, PageElements
from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose import Selection
from plainwright.engine.resolve.snapshot import Node


class ConditionJudge:
    """Judges a condition about one element from its live state. No model is involved."""

    # Reads states and values from elements.
    _reader: ElementReader
    # How each condition is judged: given the element and the expected value, whether it is
    # met and what the element shows.
    _checks: dict[str, Callable[[Node, str], Awaitable[tuple[bool, str]]]]

    def __init__(self, reader: ElementReader) -> None:
        """Read elements with ``reader``."""
        self._reader = reader
        self._checks = {
            "enabled": self._enabled,
            "disabled": self._disabled,
            "checked": self._checked,
            "unchecked": self._unchecked,
            "has_value": self._has_value,
            "contains": self._contains,
        }

    async def judge(self, instruction: Instruction, selection: Selection) -> tuple[bool, str]:
        """Say whether the element meets the condition, and describe what it shows."""
        check = self._checks[instruction.action]
        try:
            passed, shows = await check(selection.node, instruction.value or "")
        except PlaywrightError as error:
            # The element changed under us, or is not the kind this condition is about.
            return False, (
                f"{selection.description} could not be read: {PageElements.reason_of(error)}"
            )
        return passed, f"{selection.description} {shows}"

    async def _enabled(self, node: Node, expected: str) -> tuple[bool, str]:
        """The element can be used."""
        enabled = await self._reader.is_enabled(node)
        return enabled, "is enabled" if enabled else "is disabled"

    async def _disabled(self, node: Node, expected: str) -> tuple[bool, str]:
        """The element cannot be used."""
        enabled, shows = await self._enabled(node, expected)
        return not enabled, shows

    async def _checked(self, node: Node, expected: str) -> tuple[bool, str]:
        """The box, radio button or switch is on."""
        checked = await self._reader.is_checked(node)
        return checked, "is checked" if checked else "is unchecked"

    async def _unchecked(self, node: Node, expected: str) -> tuple[bool, str]:
        """It is off."""
        checked, shows = await self._checked(node, expected)
        return not checked, shows

    async def _has_value(self, node: Node, expected: str) -> tuple[bool, str]:
        """The value equals the expected one, ignoring extra spaces."""
        value = await self._reader.value(node)
        return self._spaced_once(value) == self._spaced_once(expected), f"shows {value!r}"

    async def _contains(self, node: Node, expected: str) -> tuple[bool, str]:
        """The expected text is part of the value, ignoring extra spaces."""
        value = await self._reader.value(node)
        return self._spaced_once(expected) in self._spaced_once(value), f"shows {value!r}"

    @staticmethod
    def _spaced_once(text: str) -> str:
        """The text with every run of space replaced by one."""
        return " ".join(text.split())
