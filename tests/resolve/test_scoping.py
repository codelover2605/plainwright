"""Scopes on the layouts pages really use, and labels with punctuation."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, clicked, reading
from plainwright.errors import AmbiguousError, NotFoundError

CARDS = """
<main>
  <div><div><h2>Billing</h2><a href="#">Help</a></div>
    <div><button onclick="window.clicked = 'billing'">Delete</button></div></div>
  <div><div><h2>Shipping</h2><a href="#">Help</a></div>
    <div><button onclick="window.clicked = 'shipping'">Delete</button></div></div>
</main>
"""
TITLED = """
<main>
  <div><div>Billing</div><button onclick="window.clicked = 'billing'">Delete</button></div>
  <div><div>Shipping</div><button onclick="window.clicked = 'shipping'">Delete</button></div>
</main>
"""
TABLE = """
<table>
  <tr><td>Alice</td><td><button onclick="window.clicked = 'alice'">Delete</button></td></tr>
  <tr><td>Bob</td><td><button onclick="window.clicked = 'bob'">Delete</button></td></tr>
</table>
"""
BOLD = """
<main>
  <div><div><p><strong>Billing</strong></p><p><strong>Terms</strong></p><p>Read them.</p></div>
    <div><button onclick="window.clicked = 'billing'">Delete</button></div></div>
  <div><div><p><strong>Shipping</strong></p><p>Read this too.</p></div>
    <div><button onclick="window.clicked = 'shipping'">Delete</button></div></div>
</main>
"""
WRAPPED_HEADING = """
<main>
  <article><h2><p>Billing</p></h2>
    <button onclick="window.clicked = 'billing'">Delete</button></article>
  <article><h2><p>Shipping</p></h2>
    <button onclick="window.clicked = 'shipping'">Delete</button></article>
</main>
"""
DIALOG_H1 = """
<main><button onclick="window.clicked = 'page'">Close</button>
<div role="dialog"><h1>Settings</h1>
<button onclick="window.clicked = 'dialog'">Close</button></div></main>
"""


@pytest.mark.parametrize(
    ("html", "target", "scope", "expected"),
    [
        (CARDS, "Delete", "Shipping", "shipping"),
        (BOLD, "Delete", "Shipping", "shipping"),
        (BOLD, "Delete", "Billing", "billing"),
        (WRAPPED_HEADING, "Delete", "Shipping", "shipping"),
        (CARDS, "Delete", "Billing", "billing"),
        (TITLED, "Delete", "Shipping", "shipping"),
        (TABLE, "Delete", "Bob", "bob"),
        (DIALOG_H1, "Close", "Settings", "dialog"),
        (DIALOG_H1, "Close", "dialog", "dialog"),
    ],
    ids=[
        "card",
        "bold title",
        "bold title, first",
        "wrapped heading",
        "first card",
        "title",
        "table row",
        "h1 in dialog",
        "the only dialog",
    ],
)
async def test_a_scope_works_on_common_layouts(
    browser_page: Page, html: str, target: str, scope: str, expected: str
) -> None:
    """The element inside the named region is clicked, and no other."""
    await browser_page.set_content(html)
    act = Scripted(browser_page, reading("click", target, scope)).act()
    await act.run(f"click {target} within {scope}")
    assert await browser_page.evaluate("window.clicked") == expected


async def test_a_named_region_ends_a_heading_section(browser_page: Page) -> None:
    """Shipping's button does not belong to the Billing heading above it."""
    await browser_page.set_content(
        '<main><h2>Billing</h2><section aria-label="Shipping"><button>Delete</button></section>'
        "</main>"
    )
    act = Scripted(browser_page, reading("click", "Delete", "Billing")).act(seconds=0.3)
    with pytest.raises(NotFoundError):
        await act.run("click Delete within Billing")


async def test_identical_elements_are_not_left_to_the_model(browser_page: Page) -> None:
    """Nothing tells them apart, so any answer would be a guess by position."""
    await browser_page.set_content("<button>Save</button><button>Save</button>")
    pick = {"group": "g1", "candidate_id": "c1", "reason": ""}
    scripted = Scripted(browser_page, reading("click", "Save"), pick=pick)
    with pytest.raises(AmbiguousError):
        await scripted.act(seconds=0.2).run("click Save")
    assert scripted.pick_prompts == []


@pytest.mark.parametrize(
    ("label", "wanted"),
    [("Saved successfully.", "Saved successfully"), ("Name:", "Name")],
)
async def test_closing_punctuation_is_not_part_of_a_label(
    browser_page: Page, label: str, wanted: str
) -> None:
    """Authors leave the full stop or colon off."""
    await browser_page.set_content(f"<p>{label}</p>")
    await Scripted(browser_page, reading("visible", wanted)).expect().run(f"{wanted} is displayed")


async def test_a_counted_label_is_suggested(browser_page: Page) -> None:
    """A count is not ignored, but the author is told what the page says."""
    await browser_page.set_content("<button>Cart (3)</button>")
    act = Scripted(browser_page, reading("click", "Cart")).act(seconds=0.2)
    with pytest.raises(NotFoundError, match=r"Cart \(3\)"):
        await act.run("click Cart")


@pytest.mark.parametrize("wrapper", ["footer", "header"])
async def test_a_heading_does_not_claim_the_page_header_or_footer(
    browser_page: Page, wrapper: str
) -> None:
    """Even when they are its direct siblings."""
    await browser_page.set_content(
        f"<h2>Billing</h2><input aria-label='City'><{wrapper}><button>Save</button></{wrapper}>"
    )
    step = Scripted(browser_page, reading("click", "Save", "Billing")).act()
    with pytest.raises(NotFoundError):
        await step.run("click Save within Billing", seconds=0.5)


FLAT_HEADINGS = """
<main>
  <h2>Billing</h2>
  <h2>Shipping</h2>
  <button onclick="window.clicked = 'shipping'">Delete</button>
</main>
"""


async def test_a_heading_covers_only_its_own_section(browser_page: Page) -> None:
    """Side by side headings share a parent, but Shipping's button is not within Billing."""
    await browser_page.set_content(FLAT_HEADINGS)
    act = Scripted(browser_page, reading("click", "Delete", "Billing")).act(seconds=0.3)
    with pytest.raises(NotFoundError):
        await act.run("click Delete within Billing")
    assert await clicked(browser_page) is None


async def test_a_heading_section_still_holds_what_follows_it(browser_page: Page) -> None:
    """The element under its own heading is found, and lower headings stay inside."""
    await browser_page.set_content(
        """<main><h2>Billing</h2><h3>Card</h3>
        <button onclick="window.clicked = 'billing'">Delete</button>
        <h2>Shipping</h2><button onclick="window.clicked = 'shipping'">Delete</button></main>"""
    )
    act = Scripted(browser_page, reading("click", "Delete", "Billing")).act()
    await act.run("click Delete within Billing")
    assert await clicked(browser_page) == "billing"
