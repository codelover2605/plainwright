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
            "not_has_value": self._not_has_value,
            "not_contains": self._not_contains,
            "empty": self._empty,
            "not_empty": self._not_empty,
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

    async def any_shown(self, nodes: tuple[Node, ...]) -> bool:
        """True when at least one of the elements can be seen."""
        for node in nodes:
            if await self._reader.is_shown(node):
                return True
        return False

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
        equal = self._spaced_once(value) == self._spaced_once(expected)
        return equal, await self._showing(node, value)

    async def _contains(self, node: Node, expected: str) -> tuple[bool, str]:
        """The expected text is part of the value, ignoring extra spaces."""
        value = await self._reader.value(node)
        contained = self._spaced_once(expected) in self._spaced_once(value)
        return contained, await self._showing(node, value)

    async def _not_has_value(self, node: Node, expected: str) -> tuple[bool, str]:
        """The value is something else."""
        equal, shows = await self._has_value(node, expected)
        return not equal, shows

    async def _not_contains(self, node: Node, expected: str) -> tuple[bool, str]:
        """The text is not part of the value."""
        contained, shows = await self._contains(node, expected)
        return not contained, shows

    async def _empty(self, node: Node, expected: str) -> tuple[bool, str]:
        """There is nothing in the element."""
        value = await self._reader.value(node)
        return not value.strip(), await self._showing(node, value)

    async def _not_empty(self, node: Node, expected: str) -> tuple[bool, str]:
        """There is something in the element."""
        empty, shows = await self._empty(node, expected)
        return not empty, shows

    async def _showing(self, node: Node, value: str) -> str:
        """What the element shows, for a message. A password is never repeated."""
        if await self._reader.is_secret(node):
            return "shows a hidden value"
        return f"shows {value!r}"

    @staticmethod
    def _spaced_once(text: str) -> str:
        """The text with every run of space replaced by one."""
        return " ".join(text.split())
