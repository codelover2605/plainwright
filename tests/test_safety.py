"""Cases where a step once acted on the wrong element or passed when it should not have."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.errors import (
    AssertionFailedError,
    InstructionError,
    NotFoundError,
)

FLAT_HEADINGS = """
<main>
  <h2>Billing</h2>
  <h2>Shipping</h2>
  <button onclick="window.clicked = 'shipping'">Delete</button>
</main>
"""


async def clicked(page: Page) -> str | None:
    """What the page recorded as clicked."""
    return await page.evaluate("window.clicked || null")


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


@pytest.mark.parametrize(
    ("sentence", "step"),
    [
        ("click Delete within Login", reading("click", "Delete")),
        ("click the 2nd Delete", reading("click", "Delete")),
        ("click Delete next to Alice", reading("click", "Delete")),
        ("do not click Delete", reading("click", "Delete")),
    ],
)
async def test_a_reading_that_drops_words_is_refused(
    browser_page: Page, sentence: str, step: dict
) -> None:
    """The model may not leave out part of what the author wrote."""
    await browser_page.set_content('<button onclick="window.clicked = 1">Delete</button>')
    with pytest.raises(InstructionError):
        await Scripted(browser_page, step | {"asked_by": ["click"]}).act().run(sentence)
    assert await clicked(browser_page) is None


async def test_a_dropped_negation_is_refused(browser_page: Page) -> None:
    """ "is not ticked" read as ticked would pass on the opposite state."""
    await browser_page.set_content('<label><input type="checkbox" checked> News</label>')
    step = reading("checked", "News") | {"asked_by": ["is", "ticked"]}
    scripted = Scripted(browser_page, step)
    with pytest.raises(InstructionError):
        await scripted.expect().run("News is not ticked")


async def test_hidden_fails_while_the_text_is_part_of_a_longer_one(browser_page: Page) -> None:
    """ "Loading" has not gone while the page says "Loading..."."""
    await browser_page.set_content("<p>Loading...</p>")
    scripted = Scripted(browser_page, reading("hidden", "loading"))
    with pytest.raises(AssertionFailedError):
        await scripted.expect().run("loading has disappeared")


async def test_hidden_fails_when_the_scope_is_not_there(browser_page: Page) -> None:
    """A misspelt region must not turn a visible error into a pass."""
    await browser_page.set_content('<section aria-label="Login"><p>Wrong password</p></section>')
    scripted = Scripted(browser_page, reading("hidden", "Wrong password", "Logon"))
    with pytest.raises(AssertionFailedError, match="Logon"):
        await scripted.expect().run("Wrong password within Logon is gone")


async def test_a_late_element_wins_over_a_fallback_reading(browser_page: Page) -> None:
    """ "Save all" renders after a moment. "Save" plus the word "all" must not be clicked first."""
    await browser_page.set_content(
        """<button onclick="window.clicked = 'save'">Save</button><div id="x"></div>
        <script>setTimeout(() => {
          const b = document.createElement('button'); b.textContent = 'Save all';
          b.onclick = () => window.clicked = 'save all';
          document.getElementById('x').append(b);
        }, 800)</script>"""
    )
    fallback = reading("click", "Save")
    fallback["target"]["control"] = "all"
    act = Scripted(browser_page, reading("click", "Save all"), fallback).act()
    result = await act.run("click Save all")
    assert result.reading_rank == 1
    assert await clicked(browser_page) == "save all"


async def test_a_reused_pick_follows_the_element_when_sections_swap(browser_page: Page) -> None:
    """The model picks Bob's field. After the sections swap, Alice's must not be read."""
    await browser_page.set_content(
        """<main>
        <section id="a"><h2>Alice</h2><label>Amount <input value="100"></label></section>
        <section id="b"><h2>Bob</h2><label>Amount <input value="0"></label></section>
        </main>
        <script>setTimeout(() => {
          document.querySelector('main').prepend(document.getElementById('b'));
        }, 500)</script>"""
    )
    scripted = Scripted(
        browser_page,
        reading("has_value", "Amount", value="100"),
        pick={"group": "g1", "candidate_id": "c2", "reason": ""},
    )
    with pytest.raises(AssertionFailedError):
        await scripted.expect(seconds=1.5).run("Amount is 100")


@pytest.mark.parametrize(("wanted", "label"), [("C#", "C"), ("C", "C#")])
async def test_a_symbol_in_a_name_is_part_of_the_name(
    browser_page: Page, wanted: str, label: str
) -> None:
    """C and C# are different buttons."""
    await browser_page.set_content(f"<button>{label}</button>")
    with pytest.raises(NotFoundError):
        await (
            Scripted(browser_page, reading("click", wanted)).act(seconds=0.3).run(f"click {wanted}")
        )
