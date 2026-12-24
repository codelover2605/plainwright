"""``index=`` says which of several matches is meant. A sentence cannot."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.parser import ACT_PARSING
from plainwright.engine.parser.llm_parser import DraftChecker
from plainwright.errors import AmbiguousError, InstructionError, NotFoundError

PAGE = """<main>
<button onclick="window.hit='a'">Delete</button>
<button onclick="window.hit='b'">Delete</button>
<button onclick="window.hit='c'">Delete</button>
<label>Qty <input value="1"></label><label>Qty <input value="2"></label>
</main>"""


async def test_without_an_index_identical_matches_fail(browser_page: Page) -> None:
    """And the message says what to do."""
    await browser_page.set_content(PAGE)
    with pytest.raises(AmbiguousError, match="index="):
        await (
            Scripted(browser_page, reading("click", "Delete")).act().run("click Delete", seconds=0)
        )


@pytest.mark.parametrize(("index", "hit"), [(1, "a"), (2, "b"), (3, "c"), (-1, "c"), (-3, "a")])
async def test_index_counts_in_page_order(browser_page: Page, index: int, hit: str) -> None:
    """From 1, or from the end."""
    await browser_page.set_content(PAGE)
    step = Scripted(browser_page, reading("click", "Delete")).act()
    result = await step.run("click Delete", index=index)
    assert await browser_page.evaluate("window.hit") == hit
    assert result.how == "index"


@pytest.mark.parametrize("index", [4, -4])
async def test_an_index_beyond_the_matches_fails(browser_page: Page, index: int) -> None:
    """It never falls back to the first or the last."""
    await browser_page.set_content(PAGE)
    step = Scripted(browser_page, reading("click", "Delete")).act()
    with pytest.raises(NotFoundError, match="only 3 match"):
        await step.run("click Delete", seconds=0, index=index)


async def test_zero_is_not_an_index(browser_page: Page) -> None:
    """A mistake in the test code, so nothing is looked for."""
    with pytest.raises(ValueError, match="counts from 1"):
        await Scripted(browser_page, reading("click", "Delete")).act().run("click Delete", index=0)


async def test_index_waits_for_the_match_to_arrive(browser_page: Page) -> None:
    """A row that renders late is still the second row."""
    await browser_page.set_content("<main><button>Delete</button></main>")
    await browser_page.evaluate(
        "setTimeout(() => document.querySelector('main').insertAdjacentHTML('beforeend',"
        " \"<button onclick='window.hit=1'>Delete</button>\"), 700)"
    )
    await Scripted(browser_page, reading("click", "Delete")).act().run("click Delete", index=2)
    assert await browser_page.evaluate("window.hit") == 1


async def test_extract_and_conditions_take_index(browser_page: Page) -> None:
    """The second quantity is 2."""
    await browser_page.set_content(PAGE)
    extract = Scripted(browser_page, reading("read", "Qty")).extract()
    assert (await extract.run("get Qty", index=2)).value == "2"
    expect = Scripted(browser_page, reading("has_value", "Qty", value="2")).expect()
    assert await expect.run("Qty is 2", index=2)


async def test_displayed_takes_no_index(browser_page: Page) -> None:
    """It does not ask for one element."""
    await browser_page.set_content(PAGE)
    step = Scripted(browser_page, reading("visible", "Delete")).expect()
    with pytest.raises(InstructionError, match="index="):
        await step.run("Delete is displayed", index=2)


@pytest.mark.parametrize("word", ["2nd", "second", "last", "21st"])
def test_a_position_word_can_never_be_approved(word: str) -> None:
    """Not a doubt: with saved readings on it is still refused."""
    drafts = ACT_PARSING.output_type.model_validate(
        {"readings": [{"action": "click", "target": {"text": "Delete"}}]}
    )
    checker = DraftChecker(ACT_PARSING.coverage)
    for judge in (checker.review, checker.check_result):
        with pytest.raises(InstructionError, match="index="):
            judge(f"click the {word} Delete button", drafts)


def test_a_position_word_inside_a_name_is_allowed() -> None:
    """ "First Name" is a label."""
    drafts = ACT_PARSING.output_type.model_validate(
        {"readings": [{"action": "click", "target": {"text": "First Name"}}]}
    )
    assert DraftChecker(ACT_PARSING.coverage).check_result("click First Name", drafts)
