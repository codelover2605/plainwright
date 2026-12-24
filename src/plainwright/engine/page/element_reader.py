"""Read the live state of an element found in a snapshot."""

from __future__ import annotations

from plainwright.engine.page.elements import PageElements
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

    async def is_enabled(self, node: Node) -> bool:
        """True when the element can be used."""
        return await self._elements.locate(node).is_enabled(timeout=self._timeout_ms)

    async def is_checked(self, node: Node) -> bool:
        """True when a checkbox, radio button or switch is on."""
        return await self._elements.locate(node).is_checked(timeout=self._timeout_ms)
