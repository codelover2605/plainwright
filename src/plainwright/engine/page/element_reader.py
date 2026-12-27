"""Read the live state of an element found in a snapshot."""

from __future__ import annotations

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.page.page_elements import PageElements
from plainwright.engine.parser import Element
from plainwright.engine.resolve.snapshot import Node


class ElementReader:
    """Reads values and states from the elements of one page.

    Like acting, reading uses the node's snapshot ref, so it must happen before the next
    snapshot. A Playwright failure is raised as it is, for the caller to report.
    """

    # Runs in the page. What a person would read as the element's value: the chosen option of a
    # dropdown, whether a box is ticked, what a field or an editor holds, or else the visible
    # text. An element whose text is just the name that was asked for is a label: the value
    # beside it is returned, or null when there is none. A null name means that cannot be so.
    _VALUE_SCRIPT = """
(element, [name, ownWordsAreValue]) => {
  const tidy = text => text.replace(/\\s+/g, ' ').replace(/[\\s:.*]+$/, '').trim().toLowerCase();
  const standsAlone = 'a, button, h1, h2, h3, h4, h5, h6, li, option, p, ' +
    '[role=alert], [role=button], [role=heading], [role=link], [role=status], [role=tab]';
  if (element.matches('select')) {
    return Array.from(element.selectedOptions, option => option.label).join(', ');
  }
  if (element.matches('input[type=checkbox], input[type=radio]')) {
    return element.checked ? 'checked' : 'unchecked';
  }
  if (element.matches('input, textarea')) return element.value;
  if (element.matches('[role=checkbox], [role=radio], [role=switch]')) {
    return element.getAttribute('aria-checked') === 'true' ? 'checked' : 'unchecked';
  }
  const shown = element.innerText ?? element.textContent ?? '';
  if (element.isContentEditable || name === null || tidy(shown) !== tidy(name)) return shown;
  if (ownWordsAreValue && element.matches(standsAlone)) return shown;
  const next = element.nextElementSibling;
  const isTerm = element.matches('dt') && next?.matches('dd');
  const isRowLabel = element.matches('th, td') && element.parentElement.children.length === 2;
  return next && (isTerm || isRowLabel) ? next.innerText : null;
}
"""

    # Runs in the page. False for an element that is in the tree but cannot be seen. Playwright's
    # own is_visible() counts a fully transparent element as visible.
    _SHOWN_SCRIPT = """
element => element.checkVisibility({ opacityProperty: true, visibilityProperty: true })
"""

    # Runs in the page. True for an element that can be switched off: a form control, a link,
    # a label that belongs to a control, something given a control's role, or anything marked
    # or sitting inside something marked with aria-disabled. Playwright's own is_enabled() says
    # yes for any element, even a heading.
    _CONTROL_SCRIPT = """
element => Boolean(element.control) || element.matches(
  'button, input, select, textarea, option, optgroup, fieldset, a[href], summary, ' +
  '[aria-disabled], [aria-disabled] *, [role=button], [role=checkbox], [role=combobox], ' +
  '[role=link], [role=listbox], [role=menuitem], [role=menuitemcheckbox], ' +
  '[role=menuitemradio], [role=option], [role=radio], [role=searchbox], [role=slider], ' +
  '[role=spinbutton], [role=switch], [role=tab], [role=textbox], [role=treeitem]')
"""

    # Finds the live elements.
    _elements: PageElements
    # How long Playwright may wait for the element, in milliseconds.
    _timeout_ms: int

    def __init__(self, elements: PageElements, *, timeout_ms: int = 1000) -> None:
        """Read the elements found through ``elements``."""
        self._elements = elements
        self._timeout_ms = timeout_ms

    async def value_of(
        self, node: Node, target: Element, *, own_words_are_value: bool = True
    ) -> str | None:
        """The value of what the author asked for, or None when only its label was found.

        A label is never passed off as its own value. The page decides what is a label, not
        the kind word in the sentence. A fragment ("the message containing Saved") cannot be
        a label, so the element's whole text is its value.

        A button, heading or paragraph that says just what was asked for may be the thing
        wanted, which suits extract. A condition passes ``own_words_are_value=False``, since
        checking "Status" against the word Status proves nothing.

        A piece of text that has no ref cannot be located, so its snapshot text is used.
        """
        name = None if target.partial else target.text
        if node.ref is None:
            shown = (node.label or "").strip()
            is_label = name and shown.casefold().rstrip(" :.") == name.casefold()
            return None if is_label else shown
        value = await self._elements.locate(node).evaluate(
            self._VALUE_SCRIPT, [name, own_words_are_value], timeout=self._timeout_ms
        )
        return None if value is None else value.strip()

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

    async def is_control(self, node: Node) -> bool:
        """True when "enabled" or "disabled" means something for the element.

        A heading or a loose label is neither, so no condition about it may pass. Something
        with a pointer cursor counts, since that is how many custom buttons are built.
        """
        if node.is_clickable:
            return True
        return await self._elements.locate(node).evaluate(
            self._CONTROL_SCRIPT, timeout=self._timeout_ms
        )

    async def is_enabled(self, node: Node) -> bool:
        """True when the element can be used."""
        return await self._elements.locate(node).is_enabled(timeout=self._timeout_ms)

    async def is_checked(self, node: Node) -> bool:
        """True when a checkbox, radio button or switch is on."""
        return await self._elements.locate(node).is_checked(timeout=self._timeout_ms)
