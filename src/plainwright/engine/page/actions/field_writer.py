"""Write in a field, and make sure the field kept it."""

from __future__ import annotations

import asyncio
import re
from typing import ClassVar

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator

from plainwright.errors import ActionError


class FieldWriter:
    """Types into fields, adds to them and empties them.

    A field may quietly refuse what is typed: a date box takes only one format, a limit cuts text
    short, and a page may strip or replace it. So the field is read back after every change. No
    message repeats what was typed or what the field holds, since either may be a secret.
    """

    # Runs in the page. What the field holds, and its type. A label stands for its field.
    _READ_SCRIPT = """
element => {
  const isField = element.matches('input, textarea') || element.isContentEditable;
  const field = isField ? element : element.closest('label')?.control ?? element;
  return [field.value ?? field.innerText ?? '', field.type ?? ''];
}
"""
    # Runs in the page. Puts the caret after the last character of a rich text editor.
    _CARET_TO_END_SCRIPT = """
element => {
  if (!element.isContentEditable) return false;
  element.focus();
  getSelection().selectAllChildren(element);
  getSelection().collapseToEnd();
  return true;
}
"""
    # How a value must be written for the inputs that take one format only.
    _FORMATS: ClassVar[dict[str, str]] = {
        "date": "2027-01-31",
        "time": "14:30",
        "datetime-local": "2027-01-31T14:30",
        "month": "2027-01",
        "week": "2027-W04",
    }
    # How often, and how long apart, to look before saying that the text was not kept. Some
    # pages tidy a value a moment after it is typed.
    _LOOKS, _PAUSE = 6, 0.1

    # How long Playwright may wait for the field, in milliseconds.
    _timeout_ms: int

    def __init__(self, *, timeout_ms: int) -> None:
        """Give each action ``timeout_ms`` to become possible."""
        self._timeout_ms = timeout_ms

    async def type(self, locator: Locator, value: str) -> None:
        """Replace what is in the field."""
        await locator.fill(value, timeout=self._timeout_ms)
        await self._confirm("type", locator, value)

    async def append(self, locator: Locator, value: str) -> None:
        """Add to the end of what is in the field."""
        before, _ = await self._read(locator)
        if await locator.evaluate(self._CARET_TO_END_SCRIPT, timeout=self._timeout_ms):
            await locator.page.keyboard.insert_text(value)
        else:
            await locator.fill(before + value, timeout=self._timeout_ms)
        await self._confirm("append", locator, before + value)

    async def clear(self, locator: Locator, value: str) -> None:
        """Leave nothing in the field. An amount that goes back to zero counts."""
        await locator.fill("", timeout=self._timeout_ms)
        await self._confirm("clear", locator, "")

    @classmethod
    def keeps(cls, typed: str, held: str) -> bool:
        """True when the field holds what was typed, however the page has laid it out.

        "0207" may become "02 07", "1000" may become "£1,000.00" and "sw1a" may become "SW1A".
        Anything lost, added or changed is not the same text.
        """
        if not typed:
            return not held.strip(" 0.,£$€\n")
        if re.search(r"\d", typed) and not re.search(r"[^\W\d_]", typed):
            numbers = cls._number(typed), cls._number(held)
            if None not in numbers and not typed.startswith("0"):
                return numbers[0] == numbers[1]
            return re.sub(r"\D", "", typed) == re.sub(r"\D", "", held)
        text, kept = ("".join(part.casefold().split()) for part in (typed, held))
        return text in (kept, re.sub(r"[-./()]", "", kept))

    async def _confirm(self, action: str, locator: Locator, expected: str) -> None:
        """Raise ``ActionError`` unless the field holds the text."""
        for look in range(self._LOOKS):
            if look:
                await asyncio.sleep(self._PAUSE)
            try:
                held, kind = await self._read(locator)
            except PlaywrightError:
                if await locator.count() == 0:
                    return  # the page took the text and moved on, as a one-time code box does
                raise
            if self.keeps(expected, held):
                return
        reason = (
            "the field is still empty" if not held.strip() else "the field holds something else"
        )
        if kind in self._FORMATS:
            reason += f". A {kind} field takes a value written like {self._FORMATS[kind]}"
        raise ActionError(action, f"{reason}. The page did not keep the text as given.")

    async def _read(self, locator: Locator) -> tuple[str, str]:
        """What the field holds, and the type of input it is."""
        held, kind = await locator.evaluate(self._READ_SCRIPT, timeout=self._timeout_ms)
        return held, kind

    @staticmethod
    def _number(text: str) -> float | None:
        """The number in the text, without its currency and grouping, or None."""
        digits = re.sub(r"[^\d.\-]", "", text.replace("(", "-"))
        try:
            return float(digits)
        except ValueError:
            return None
