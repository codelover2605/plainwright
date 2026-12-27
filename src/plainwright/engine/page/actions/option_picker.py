"""Choose an option from a dropdown, however the page builds one."""

from __future__ import annotations

import asyncio
import time
from typing import Any

from playwright.async_api import Frame, Locator

from plainwright.errors import ActionError


class OptionPicker:
    """Chooses an option in a native dropdown, a custom one, or a box that suggests as you type.

    A custom dropdown is opened, and the option is looked for by its role and exact name among
    what that brings up. Several with the same name are never guessed between.
    """

    # Runs in the page. What kind of dropdown this is. A label stands for its field.
    _ABOUT_SCRIPT = """
element => {
  const field = element.matches('label') ? element.control ?? element : element;
  const isTextBox = field.matches('input') && !field.readOnly;
  return {
    options: field.matches('select') ? Array.from(field.options, option => option.label) : null,
    suggestions: field.list ? Array.from(field.list.options, option => option.value) : null,
    filters: isTextBox && field.matches('[role=combobox], [role=searchbox], [aria-autocomplete]'),
    isList: field.matches('[role=listbox], [role=menu], [role=radiogroup], [role=tree]'),
    isOpen: field.getAttribute('aria-expanded') === 'true',
    popup: field.getAttribute('aria-controls') ?? field.getAttribute('aria-owns'),
  };
}
"""
    # The roles that an entry of a dropdown may have.
    _ROLES = ("option", "menuitem", "menuitemradio", "treeitem", "radio")
    # The pause between two looks for the option, in seconds.
    _PAUSE = 0.1

    # How long the option may take to appear, in milliseconds.
    _timeout_ms: int

    def __init__(self, *, timeout_ms: int) -> None:
        """Give each action ``timeout_ms`` to become possible."""
        self._timeout_ms = timeout_ms

    async def pick(self, locator: Locator, value: str) -> None:
        """Choose the option whose visible text is the value."""
        about = await self._about(locator)
        if about["options"] is not None:
            same = [label.split() for label in about["options"]].count(value.split())
            if same > 1:
                raise ActionError("select", f"{same} options have that name.")
            await locator.select_option(label=value, timeout=self._timeout_ms)
        elif about["suggestions"] is not None:
            if value not in about["suggestions"]:
                raise ActionError("select", "the field suggests no such option.")
            await locator.fill(value, timeout=self._timeout_ms)
        else:
            await self._pick_custom(locator, value, about)

    async def _pick_custom(self, locator: Locator, value: str, about: dict[str, Any]) -> None:
        """Open the dropdown, unless it is open, and click the option."""
        if about["isList"]:
            option = await self._wait_for(locator, value)
            await option.click(timeout=self._timeout_ms)
            return
        handle = await locator.element_handle(timeout=self._timeout_ms)
        frame = await handle.owner_frame()
        if not about["isOpen"]:
            if await self._matches(frame, value):
                raise ActionError("select", "another list on the page already shows that option.")
            await locator.click(timeout=self._timeout_ms)
        if about["filters"]:
            await locator.fill(value, timeout=self._timeout_ms)
        option = await self._wait_for(frame, value, dropdown=locator)
        await option.click(timeout=self._timeout_ms)

    async def _wait_for(
        self, place: Frame | Locator, value: str, *, dropdown: Locator | None = None
    ) -> Locator:
        """The one option with this name in ``place``, once it is on screen.

        What ``dropdown`` says is its own list is looked in first. It may say so only once open.
        """
        deadline = time.monotonic() + self._timeout_ms / 1000
        while True:
            found: list[Locator] = []
            popup = (await self._about(dropdown))["popup"] if dropdown else None
            if popup:
                found = await self._matches(place.locator(f'[id="{popup}"]'), value)
            found = found or await self._matches(place, value)
            if len(found) == 1:
                return found[0]
            if time.monotonic() > deadline:
                break
            await asyncio.sleep(self._PAUSE)
        if found:
            raise ActionError("select", f"{len(found)} options on screen have that name.")
        raise ActionError(
            "select",
            "no option with exactly that name appeared. An option needs a role, such as option, "
            "to be recognised.",
        )

    async def _matches(self, place: Frame | Locator, value: str) -> list[Locator]:
        """The options on screen with this name."""
        for role in self._ROLES:
            options = place.get_by_role(role, name=value, exact=True).filter(visible=True)
            if found := await options.all():
                return found
        return []

    async def _about(self, locator: Locator) -> dict[str, Any]:
        """What kind of dropdown this is, and whether it is open."""
        return await locator.evaluate(self._ABOUT_SCRIPT, timeout=self._timeout_ms)
