"""Perform an action on the element that was found."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator

from plainwright.engine.page.elements import PageElements
from plainwright.engine.parser import ACT_VERBS, Instruction
from plainwright.engine.resolve.snapshot import Node
from plainwright.errors import ActionError, BrowserError


class ActionPerformer:
    """Clicks, types into, selects from or checks an element, found by its snapshot ref.

    The ref is valid only for the snapshot it came from, so the element is acted on straight
    after it is chosen. A Playwright failure (the element is disabled, covered, or not the
    kind of element the action needs) becomes an ``ActionError`` with the reason, and is never
    retried with a different element.
    """

    # Finds the live elements.
    _elements: PageElements
    # How long Playwright may wait for the element to be ready for the action, in milliseconds.
    _timeout_ms: int
    # What each verb does with the element's locator and the instruction's value.
    _actions: dict[str, Callable[[Locator, str | None], Awaitable[None]]]

    def __init__(self, elements: PageElements, *, timeout_ms: int = 5000) -> None:
        """Act on elements, giving each action ``timeout_ms`` to become possible."""
        self._elements = elements
        self._timeout_ms = timeout_ms
        self._actions = {
            "click": self._click,
            "type": self._type,
            "select": self._select,
            "check": self._check,
            "uncheck": self._uncheck,
            "clear": self._clear,
        }
        # A verb added to the parser must be added here too, or it fails loudly at start-up.
        missing = set(ACT_VERBS) - set(self._actions)
        if missing:
            raise ValueError(f"ActionPerformer has no code for: {', '.join(sorted(missing))}")

    async def perform(self, instruction: Instruction, node: Node) -> None:
        """Do what the instruction says to the element. Raises ``ActionError`` if it cannot."""
        if node.ref is None:
            raise ActionError(instruction.action, f"{node!r} has no ref, so it cannot be located")
        locator = self._elements.locate(node)
        try:
            await self._actions[instruction.action](locator, instruction.value)
        except PlaywrightError as error:
            # Playwright's own error quotes what was typed, and a traceback would print it.
            cause = error if instruction.value is None else None
            raise ActionError(instruction.action, BrowserError.reason_of(error)) from cause

    async def _click(self, locator: Locator, value: str | None) -> None:
        """Click the element."""
        await locator.click(timeout=self._timeout_ms)

    async def _type(self, locator: Locator, value: str | None) -> None:
        """Replace the contents of a field with the value."""
        await locator.fill(value or "", timeout=self._timeout_ms)

    async def _select(self, locator: Locator, value: str | None) -> None:
        """Choose the option whose visible text is the value."""
        await locator.select_option(label=value, timeout=self._timeout_ms)

    async def _check(self, locator: Locator, value: str | None) -> None:
        """Tick a checkbox, radio button or switch."""
        await locator.check(timeout=self._timeout_ms)

    async def _uncheck(self, locator: Locator, value: str | None) -> None:
        """Untick a checkbox or switch."""
        await locator.uncheck(timeout=self._timeout_ms)

    async def _clear(self, locator: Locator, value: str | None) -> None:
        """Empty a field."""
        await locator.fill("", timeout=self._timeout_ms)
