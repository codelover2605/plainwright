"""Perform an action on the element that was found, or on the page."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from pathlib import Path

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator

from plainwright.engine.page.actions.field_writer import FieldWriter
from plainwright.engine.page.actions.key_names import KeyNames
from plainwright.engine.page.actions.option_picker import OptionPicker
from plainwright.engine.page.actions.page_actions import PageActions
from plainwright.engine.page.page_elements import PageElements
from plainwright.engine.parser import ACT_VERBS, Instruction
from plainwright.engine.resolve.snapshot import Node
from plainwright.errors import ActionError, BrowserError


class ActionPerformer:
    """Does what an act sentence asks, to an element found by its snapshot ref.

    The ref is valid only for the snapshot it came from, so the element is acted on straight
    after it is chosen. A Playwright failure (the element is disabled, covered, or not the
    kind of element the action needs) becomes an ``ActionError`` with the reason, and is never
    retried with a different element.
    """

    # Runs in the page. True for a file input, or a label that belongs to one.
    _TAKES_FILES_SCRIPT = """
element => (element.matches('input') ? element : element.closest('label')?.control)?.type === 'file'
"""
    # Runs in the page. How a person would tick a box that the page draws in place of the real one:
    # "through" when the box's own label lies over it, "label" when the box is out of reach and its
    # label is on show, or "" when the box itself is there to click. A label that holds a link is
    # not used, since the click could follow the link.
    _WAY_TO_TICK_SCRIPT = """
element => {
  const labels = Array.from(element.labels ?? []);
  if (!labels.length || element.disabled) return '';
  element.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  const box = element.getBoundingClientRect();
  const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
  const hit = element.getRootNode().elementFromPoint(x, y);
  if (hit === element) return '';
  if (hit?.closest('label')?.control === element) return hit.closest('a, button') ? '' : 'through';
  const isOutside = x < 0 || y < 0 || x > innerWidth || y > innerHeight;
  const isUnseen = !box.width || !box.height || isOutside ||
    getComputedStyle(element).opacity === '0' || getComputedStyle(element).clip !== 'auto' ||
    getComputedStyle(element).clipPath !== 'none';
  const label = labels.find(one => one.checkVisibility() && !one.querySelector('a, button'));
  return isUnseen && label ? 'label' : '';
}
"""
    # Playwright writes this in its log only once the click itself is done.
    _CLICK_WAS_DONE = "waiting for scheduled navigations to finish"
    # What Playwright's log says is in the way, and how to tell the author. The rest of the log is
    # never shown, because it quotes the page.
    _IN_THE_WAY = (
        ("element is not enabled", "it is disabled. If it is enabled later, wait for that first"),
        ("intercepts pointer events", "something else covers it"),
        ("element is not stable", "it kept moving"),
        ("element is not visible", "it cannot be seen"),
    )
    # The verbs that are over once the mouse has clicked.
    _CLICKS = ("click", "double_click", "right_click")
    # How many moves the mouse makes in a drag. Many pages ignore a drag that jumps.
    _DRAG_STEPS = 10

    # Finds the live elements.
    _elements: PageElements
    # How long Playwright may wait for the element to be ready for the action, in milliseconds.
    _timeout_ms: int
    # What each verb does with one element and the instruction's value.
    _on_element: dict[str, Callable[[Locator, str], Awaitable[None]]]
    # What each verb does when no element is named, given the instruction's value.
    _on_page: dict[str, Callable[[str], Awaitable[None]]]
    # What each verb does with two elements.
    _on_two: dict[str, Callable[[Locator, Locator], Awaitable[None]]]

    def __init__(self, elements: PageElements, *, timeout_ms: int = 5000) -> None:
        """Act on elements, giving each action ``timeout_ms`` to become possible."""
        self._elements = elements
        self._timeout_ms = timeout_ms
        writer = FieldWriter(timeout_ms=timeout_ms)
        page = PageActions(elements.page)
        self._on_element = {
            "click": self._click,
            "double_click": self._double_click,
            "right_click": self._right_click,
            "hover": self._hover,
            "scroll_to": self._scroll_to,
            "press": self._press,
            "type": writer.type,
            "append": writer.append,
            "clear": writer.clear,
            "select": OptionPicker(timeout_ms=timeout_ms).pick,
            "check": self._check,
            "uncheck": self._uncheck,
            "upload": self._upload,
        }
        self._on_page = {
            "press": page.press,
            "scroll": page.scroll,
            "navigate": page.navigate,
            "reload": page.reload,
            "go_back": page.go_back,
            "go_forward": page.go_forward,
        }
        self._on_two = {"drag": self._drag}
        # A verb added to the parser must be added here too, or it fails loudly at start-up.
        missing = set(ACT_VERBS) - {*self._on_element, *self._on_page, *self._on_two}
        if missing:
            raise ValueError(f"ActionPerformer has no code for: {', '.join(sorted(missing))}")

    async def perform(
        self, instruction: Instruction, node: Node | None = None, destination: Node | None = None
    ) -> None:
        """Do what the instruction says, to the element if there is one.

        Raises ``ActionError`` if it cannot be done.
        """
        verb, value = instruction.action, instruction.value or ""
        try:
            if node is None:
                await self._on_page[verb](value)
            elif destination is None:
                await self._on_element[verb](self._elements.locate(node), value)
            else:
                ends = self._elements.locate(node), self._elements.locate(destination)
                await self._on_two[verb](*ends)
        except PlaywrightError as error:
            if verb in self._CLICKS and self._CLICK_WAS_DONE in str(error):
                return  # it was clicked, and the page it leads to is slow to come
            # Playwright's own error quotes what was typed, and a traceback would print it.
            cause = error if instruction.value is None else None
            raise ActionError(verb, self._reason(instruction, error)) from cause

    @staticmethod
    def _reason(instruction: Instruction, error: PlaywrightError) -> str:
        """Why the browser refused, without a value that the author kept out of the sentence.

        The browser quotes a key or an address, and either may hold a secret.
        """
        for seen, meaning in ActionPerformer._IN_THE_WAY:
            if seen in str(error):
                return f"{meaning}."
        reason = BrowserError.reason_of(error)
        if instruction.value is None or instruction.value in instruction.source:
            return reason
        return re.split(r"[\"']|\bat \w+:", reason)[0].strip()

    async def _click(self, locator: Locator, value: str) -> None:
        """Click the element."""
        await locator.click(timeout=self._timeout_ms)

    async def _double_click(self, locator: Locator, value: str) -> None:
        """Click twice, quickly."""
        await locator.dblclick(timeout=self._timeout_ms)

    async def _right_click(self, locator: Locator, value: str) -> None:
        """Click with the right button, which opens a context menu."""
        await locator.click(button="right", timeout=self._timeout_ms)

    async def _hover(self, locator: Locator, value: str) -> None:
        """Leave the pointer over the element."""
        await locator.hover(timeout=self._timeout_ms)

    async def _scroll_to(self, locator: Locator, value: str) -> None:
        """Bring the element into view."""
        await locator.scroll_into_view_if_needed(timeout=self._timeout_ms)

    async def _press(self, locator: Locator, value: str) -> None:
        """Press a key, or keys held together, with the focus on the element."""
        await locator.press(KeyNames.playwright_name(value), timeout=self._timeout_ms)

    async def _check(self, locator: Locator, value: str) -> None:
        """Tick a checkbox, radio button or switch."""
        await self._set_checked(locator, True)

    async def _uncheck(self, locator: Locator, value: str) -> None:
        """Untick a checkbox or switch."""
        await self._set_checked(locator, False)

    async def _set_checked(self, locator: Locator, checked: bool) -> None:
        """Tick or untick a box, through its label when the page hides the real one.

        Playwright checks afterwards that the box changed, whichever way it was clicked.
        """
        way = await locator.evaluate(self._WAY_TO_TICK_SCRIPT, timeout=self._timeout_ms)
        if way == "label":
            handle = await locator.evaluate_handle(
                "element => Array.from(element.labels).find(one => one.checkVisibility() &&"
                " !one.querySelector('a, button'))"
            )
            await handle.as_element().set_checked(checked, timeout=self._timeout_ms)
            return
        # Forced only when what lies over the box is its own label, which passes the click on.
        await locator.set_checked(checked, force=way == "through", timeout=self._timeout_ms)

    async def _upload(self, locator: Locator, value: str) -> None:
        """Give a file to a file input, or to the file chooser that a button opens."""
        path = Path(value)
        if not path.is_file():
            raise ActionError("upload", f"there is no such file, looking from {Path.cwd()}.")
        if await locator.evaluate(self._TAKES_FILES_SCRIPT, timeout=self._timeout_ms):
            await locator.set_input_files(path, timeout=self._timeout_ms)
            return
        async with locator.page.expect_file_chooser(timeout=self._timeout_ms) as chooser:
            await locator.click(timeout=self._timeout_ms)
        await (await chooser.value).set_files(path, timeout=self._timeout_ms)

    async def _drag(self, locator: Locator, destination: Locator) -> None:
        """Drag one element and drop it on another."""
        await locator.drag_to(destination, steps=self._DRAG_STEPS, timeout=self._timeout_ms)
