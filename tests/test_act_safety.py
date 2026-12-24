"""What can go wrong between choosing an element and using it, and in reading it."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.resolve.choose import CandidateChooser, Pick
from plainwright.errors import AssertionFailedError, ExtractError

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


async def test_the_picker_is_not_told_the_condition_or_the_states(browser_page: Page) -> None:
    """Otherwise it would choose the button that makes "is disabled" true."""
    await browser_page.set_content(
        '<section aria-label="A"><button disabled>Save</button></section>'
        '<section aria-label="B"><button>Save</button></section>'
    )
    pick = {"group": "g1", "candidate_id": "c2", "reason": ""}
    scripted = Scripted(browser_page, reading("disabled", "Save"), pick=pick)
    with pytest.raises(AssertionFailedError):
        await scripted.assert_that().run("Save is disabled")
    prompt = scripted.pick_prompts[0]
    assert "disabled" not in prompt


async def test_a_duplicate_that_goes_away_does_not_fail_the_step(browser_page: Page) -> None:
    """An old copy of a button is often removed a moment after the new one appears."""
    await browser_page.set_content(
        """<button id="old">Save</button><button onclick="window.clicked = 'new'">Save</button>
        <script>setTimeout(() => document.getElementById('old').remove(), 700)</script>"""
    )
    await Scripted(browser_page, reading("click", "Save")).act().run("click Save")
    assert await browser_page.evaluate("window.clicked") == "new"


@pytest.mark.parametrize(
    "html",
    [
        "<dl><dt>Total</dt><dd>\u00a35</dd></dl>",
        "<table><tr><th>Total</th><td>\u00a35</td></tr></table>",
    ],
    ids=["definition list", "table row"],
)
async def test_a_label_leads_to_the_value_beside_it(browser_page: Page, html: str) -> None:
    """The label is never returned as its own value."""
    await browser_page.set_content(html)
    result = await Scripted(browser_page, reading("read", "Total")).extract().run("get the Total")
    assert result.value == "\u00a35"


async def test_a_label_with_no_value_beside_it_fails(browser_page: Page) -> None:
    """Returning "Total" for the total would look like success."""
    await browser_page.set_content("<div><span>Total</span></div>")
    with pytest.raises(ExtractError, match="only the label"):
        await Scripted(browser_page, reading("read", "Total")).extract().run("get the Total")
