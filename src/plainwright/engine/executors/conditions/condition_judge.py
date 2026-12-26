"""Decide in code whether an element meets a condition."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.page import ElementReader
from plainwright.engine.parser import Instruction
from plainwright.engine.resolve.choose import Selection
from plainwright.engine.resolve.snapshot import Node
from plainwright.errors import BrowserError


class ConditionJudge:
    """Judges a condition about one element from its live state. No model is involved."""

    # What is said of an element that has no enabled or disabled state.
    _NOT_A_CONTROL = "is not a control, so it is neither enabled nor disabled"

    # Reads states and values from elements.
    _reader: ElementReader
    # How each condition about a state is judged: whether it is met and what the element shows.
    _state_checks: dict[str, Callable[[Node], Awaitable[tuple[bool, str]]]]
    # How each condition about a value is judged, given the value and the expected one.
    _value_checks: dict[str, Callable[[str, str], bool]]

    def __init__(self, reader: ElementReader) -> None:
        """Read elements with ``reader``."""
        self._reader = reader
        self._state_checks = {
            "enabled": self._enabled,
            "disabled": self._disabled,
            "checked": self._checked,
            "unchecked": self._unchecked,
        }
        self._value_checks = {
            "has_value": self._has_value,
            "contains": self._contains,
            "not_has_value": self._not_has_value,
            "not_contains": self._not_contains,
            "empty": self._empty,
            "not_empty": self._not_empty,
        }

    async def judge(self, instruction: Instruction, selection: Selection) -> tuple[bool, str]:
        """Say whether the element meets the condition, and describe what it shows."""
        try:
            if instruction.action in self._state_checks:
                passed, shows = await self._state_checks[instruction.action](selection.node)
            else:
                passed, shows = await self._judge_value(instruction, selection.node)
        except PlaywrightError as error:
            # The element changed under us, or is not the kind this condition is about.
            return False, (
                f"{selection.description} could not be read: {BrowserError.reason_of(error)}"
            )
        return passed, f"{selection.description} {shows}"

    async def any_shown(self, nodes: tuple[Node, ...]) -> bool:
        """True when at least one of the elements can be seen.

        Raises the first Playwright failure when none is seen and one could not be checked.
        """
        failure: PlaywrightError | None = None
        for node in nodes:
            try:
                if await self._reader.is_shown(node):
                    return True
            except PlaywrightError as error:
                failure = failure or error
        if failure is not None:
            raise failure
        return False

    async def _judge_value(self, instruction: Instruction, node: Node) -> tuple[bool, str]:
        """Judge a condition about a value. With only a label to read, every one is false."""
        value = await self._reader.value_of(node, instruction.target, own_words_are_value=False)
        if value is None:
            return False, "is only a label, with no value beside it"
        check = self._value_checks[instruction.action]
        return check(value, instruction.value or ""), await self._showing(node, value)

    async def _enabled(self, node: Node) -> tuple[bool, str]:
        """The element is a control that can be used."""
        if not await self._reader.is_control(node):
            return False, self._NOT_A_CONTROL
        enabled = await self._reader.is_enabled(node)
        return enabled, "is enabled" if enabled else "is disabled"

    async def _disabled(self, node: Node) -> tuple[bool, str]:
        """The element is a control that cannot be used."""
        enabled, shows = await self._enabled(node)
        return not enabled and shows != self._NOT_A_CONTROL, shows

    async def _checked(self, node: Node) -> tuple[bool, str]:
        """The box, radio button or switch is on."""
        checked = await self._reader.is_checked(node)
        return checked, "is checked" if checked else "is unchecked"

    async def _unchecked(self, node: Node) -> tuple[bool, str]:
        """It is off."""
        checked, shows = await self._checked(node)
        return not checked, shows

    def _has_value(self, value: str, expected: str) -> bool:
        """The value equals the expected one, ignoring extra spaces."""
        return self._spaced_once(value) == self._spaced_once(expected)

    def _contains(self, value: str, expected: str) -> bool:
        """The expected text is part of the value, ignoring extra spaces."""
        return self._spaced_once(expected) in self._spaced_once(value)

    def _not_has_value(self, value: str, expected: str) -> bool:
        """The value is something else."""
        return not self._has_value(value, expected)

    def _not_contains(self, value: str, expected: str) -> bool:
        """The text is not part of the value."""
        return not self._contains(value, expected)

    def _empty(self, value: str, expected: str) -> bool:
        """There is nothing in the element."""
        return not value.strip()

    def _not_empty(self, value: str, expected: str) -> bool:
        """There is something in the element."""
        return not self._empty(value, expected)

    async def _showing(self, node: Node, value: str) -> str:
        """What the element shows, for a message. A password is never repeated."""
        if await self._reader.is_secret(node):
            return "shows a hidden value"
        return f"shows {value!r}"

    @staticmethod
    def _spaced_once(text: str) -> str:
        """The text with every run of space replaced by one."""
        return " ".join(text.split())
