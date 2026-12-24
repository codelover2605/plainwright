"""Read the live state of an element found in a snapshot."""

from __future__ import annotations

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.page.elements import PageElements
from plainwright.engine.parser import Element
from plainwright.engine.resolve.snapshot import Node


class ElementReader:
    """Reads values and states from the elements of one page.

    Like acting, reading uses the node's snapshot ref, so it must happen before the next
    snapshot. A Playwright failure is raised as it is, for the caller to report.
    """

    # Runs in the page. The value a person would see on the element: the chosen option of a
    # dropdown, whether a box is ticked, the contents of a field, or else the visible text.
    _VALUE_SCRIPT = """
element => {
  if (element instanceof HTMLSelectElement) {
    return Array.from(element.selectedOptions, option => option.label).join(', ');
  }
  if (element instanceof HTMLInputElement && ['checkbox', 'radio'].includes(element.type)) {
    return element.checked ? 'checked' : 'unchecked';
  }
  if (element instanceof HTMLInputElement || element instanceof HTMLTextAreaElement) {
    return element.value;
  }
  return element.innerText ?? element.textContent ?? '';
}
"""

    # Runs in the page. False for an element that is in the tree but cannot be seen.
    _SHOWN_SCRIPT = """
element => !element.checkVisibility
  || element.checkVisibility({ opacityProperty: true, visibilityProperty: true })
"""

    # Runs in the page, given the name the author asked for. An element whose text is just that
    # name is a label: the value beside it is returned, or null when there is none.
    _BESIDE_SCRIPT = """
(element, [name, proseIsValue]) => {
  const tidy = text => text.replace(/\\s+/g, ' ').replace(/[\\s:.*]+$/, '').trim().toLowerCase();
  const shown = element.innerText ?? element.textContent ?? '';
  const prose = proseIsValue ? 'li, p, ' : '';
  const standsAlone = prose + 'a, button, h1, h2, h3, h4, h5, h6, option, ' +
    '[role=alert], [role=button], [role=heading], [role=link], [role=status], [role=tab]';
  if (tidy(shown) !== tidy(name) || element.matches(standsAlone)) return shown;
  const next = element.nextElementSibling;
  if (next && element.matches('dt') && next.matches('dd')) return next.innerText;
  const pair = element.matches('th, td') && element.parentElement.children.length === 2;
  if (next && pair) return next.innerText;
  return null;
}
"""

    # Kinds the author may name when the thing's own text is what is wanted.
    _OWN_TEXT_KINDS = frozenset(
        {"alert", "banner", "button", "heading", "link", "message", "notification", "tab", "text"}
    )

    # Finds the live elements.
    _elements: PageElements
    # How long Playwright may wait for the element, in milliseconds.
    _timeout_ms: int

    def __init__(self, elements: PageElements, *, timeout_ms: int = 1000) -> None:
        """Read the elements found through ``elements``."""
        self._elements = elements
        self._timeout_ms = timeout_ms

    async def value(self, node: Node) -> str:
        """The element's value or text, with the space around it removed.

        A piece of text that has no ref cannot be located, so its snapshot text is returned.
        """
        if node.ref is None:
            return (node.label or "").strip()
        value = await self._elements.locate(node).evaluate(
            self._VALUE_SCRIPT, timeout=self._timeout_ms
        )
        return str(value).strip()

    async def value_of(
        self, node: Node, target: Element, *, prose_is_value: bool = True
    ) -> str | None:
        """The value of what the author asked for, or None when only its label was found.

        A label is never passed off as its own value. When the author means the thing's own
        text ("the error message", or a fragment of it), that text is the value.

        A paragraph or list item that says just what was asked for may be the thing wanted,
        which suits extract. A condition passes ``prose_is_value=False``, since checking a
        paragraph against its own words proves nothing.
        """
        kinds = set((target.control or "").casefold().split())
        if target.partial or self._OWN_TEXT_KINDS & kinds:
            return await self.value(node)
        name = target.text
        if node.ref is None:
            shown = (node.label or "").strip()
            return None if shown.casefold().rstrip(" :.") == name.casefold() else shown
        locator = self._elements.locate(node)
        is_field = await locator.evaluate(
            "element => element.matches('input, select, textarea')", timeout=self._timeout_ms
        )
        if is_field:
            return await self.value(node)
        shown = await locator.evaluate(
            self._BESIDE_SCRIPT, [name, prose_is_value], timeout=self._timeout_ms
        )
        return None if shown is None else str(shown).strip()

    async def is_secret(self, node: Node) -> bool:
        """True for a password field, whose contents must not be shown."""
        if node.ref is None:
            return False
        return await self._elements.locate(node).evaluate(
            "element => element.matches('input[type=password]')", timeout=self._timeout_ms
        )

    async def is_shown(self, node: Node) -> bool:
        """True when a person can see the element.

        A node with no ref is judged by the nearest element around it that has one. Only an
        element that has left the page counts as not shown. Any other Playwright failure, such
        as a page too busy to answer, is raised: not knowing is not the same as gone.
        """
        while node.ref is None and node.parent is not None:
            node = node.parent
        if node.ref is None:
            return True
        locator = self._elements.locate(node)
        try:
            return await locator.evaluate(self._SHOWN_SCRIPT, timeout=self._timeout_ms)
        except PlaywrightError:
            if await locator.count() == 0:
                return False  # it has gone since the snapshot
            raise

    async def is_enabled(self, node: Node) -> bool:
        """True when the element can be used."""
        return await self._elements.locate(node).is_enabled(timeout=self._timeout_ms)

    async def is_checked(self, node: Node) -> bool:
        """True when a checkbox, radio button or switch is on."""
        return await self._elements.locate(node).is_checked(timeout=self._timeout_ms)
