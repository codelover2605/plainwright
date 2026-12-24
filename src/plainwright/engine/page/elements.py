"""Find the live element behind a snapshot node."""

from __future__ import annotations

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Locator, Page

from plainwright.engine.resolve.snapshot import Node


class PageElements:
    """The one way from a snapshot node to a live element.

    A node's ref belongs to the snapshot it came from, so the element must be used before the
    page is captured again.
    """

    # The page the elements are on.
    _page: Page

    def __init__(self, page: Page) -> None:
        """Locate elements of ``page``."""
        self._page = page

    def locate(self, node: Node) -> Locator:
        """The live element for a node.

        Raises Playwright's own error, which every caller already reports, for a node with no
        ref, such as an option that shares its label with something else.
        """
        if node.ref is None:
            raise PlaywrightError(f"the {node.role} {node.label!r} cannot be reached on its own")
        return self._page.locator(f"aria-ref={node.ref}")

    @staticmethod
    def reason_of(error: PlaywrightError) -> str:
        """The first line of a Playwright error, which says what went wrong without the log."""
        return str(error).strip().splitlines()[0]
