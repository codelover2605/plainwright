"""A page that changes while a step is looking at it."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, clicked, reading
from plainwright.engine.resolve.choose import CandidateChooser, Pick
from plainwright.errors import AssertionFailedError

PEOPLE = """
<main>
  <section><h2>Alice</h2><button onclick="window.clicked = 'alice'">Delete</button></section>
  <section><h2>Bob</h2><button onclick="window.clicked = 'bob'">Delete</button></section>
</main>
"""


class SwappingPicker:
    """Picks the first candidate, after the page has swapped its two headings in place."""

    # The page that changes while the choice is made.
    _page: Page
    # How many times it was asked.
    calls: int

    def __init__(self, page: Page) -> None:
        """Change ``page`` on the first call."""
        self._page = page
        self.calls = 0

    async def pick(self, view_text: str, offer: object) -> Pick:
        """Answer with c1, having swapped the headings the first time."""
        self.calls += 1
        if self.calls == 1:
            await self._page.evaluate(
                "const [a, b] = document.querySelectorAll('h2');"
                "[a.textContent, b.textContent] = [b.textContent, a.textContent];"
            )
            return Pick("g1", "c1")
        # After the swap the first button is under "Bob", so Alice's is c2.
        return Pick("g1", "c2")


async def test_a_page_that_changes_during_the_choice_is_looked_at_again(
    browser_page: Page,
) -> None:
    """The answer given for the old page is not acted on."""
    await browser_page.set_content(PEOPLE)
    picker = SwappingPicker(browser_page)
    scripted = Scripted(browser_page, reading("click", "Delete"))
    scripted._resolver._chooser = CandidateChooser(picker)
    await scripted.act().run("click Delete")
    assert picker.calls == 2
    assert await browser_page.evaluate("window.clicked") == "bob"


async def test_a_duplicate_that_goes_away_does_not_fail_the_step(browser_page: Page) -> None:
    """An old copy of a button is often removed a moment after the new one appears."""
    await browser_page.set_content(
        """<button id="old">Save</button><button onclick="window.clicked = 'new'">Save</button>
        <script>setTimeout(() => document.getElementById('old').remove(), 700)</script>"""
    )
    await Scripted(browser_page, reading("click", "Save")).act().run("click Save")
    assert await browser_page.evaluate("window.clicked") == "new"


TWO_SAVES = "<main><button>Save</button><button id='extra'>Save</button></main>"


async def test_a_wait_keeps_looking_while_a_duplicate_is_on_the_page(browser_page: Page) -> None:
    """A second Save that is about to go does not end the wait."""
    await browser_page.set_content(TWO_SAVES)
    await browser_page.evaluate("setTimeout(() => document.querySelector('#extra').remove(), 500)")
    step = Scripted(browser_page, reading("enabled", "Save")).wait(seconds=5)
    assert await step.run("Save is enabled")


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
