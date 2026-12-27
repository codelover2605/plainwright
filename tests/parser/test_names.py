"""A name is what the author wrote: whole words, with nothing quietly left off."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from llm_helpers import accounted
from plainwright.engine.parser.llm_parser.draft import DraftParseResult
from plainwright.engine.parser.llm_parser.draft_checker import DraftChecker
from plainwright.errors import AmbiguousError, InstructionError, NotFoundError


def check(sentence: str, step: dict) -> object:
    """Run one reading through the checker."""
    draft = DraftParseResult.model_validate({"readings": [accounted(sentence, step)]})
    return DraftChecker().check(sentence, draft).best


@pytest.mark.parametrize(
    ("sentence", "step"),
    [
        ("click C#", reading("click", "C")),
        ("click e-mail", reading("click", "mail")),
        ("click Saved", reading("click", "Save")),
        ("type 50 into Note", reading("type", "Note", value="5")),
    ],
)
def test_part_of_a_name_or_value_is_refused(sentence: str, step: dict) -> None:
    """Cutting a name short picks a different thing."""
    with pytest.raises(InstructionError):
        check(sentence, step)


@pytest.mark.parametrize(
    ("sentence", "name"),
    [("click C#", "C#"), ("click Save.", "Save"), ("click 'Order #'", "Order #")],
)
def test_a_whole_name_is_accepted(sentence: str, name: str) -> None:
    """Symbols and closing punctuation are handled."""
    assert check(sentence, reading("click", name)).target.text == name


def test_partial_belongs_to_one_name() -> None:
    """A fragment of a region's name does not loosen the target's."""
    step = reading("click", "Delete", "Ord")
    step["scopes"][0]["partial"] = True
    best = check("click Delete within the section containing Ord", step)
    assert (best.target.partial, best.scopes[0].partial) == (False, True)


async def test_a_word_dropped_before_a_name_stops_a_click_on_the_shorter_label(
    browser_page: Page,
) -> None:
    """With both "draft" and "Delete draft" on the page, clicking "draft" would be a guess."""
    await browser_page.set_content("<button>draft</button><button>Delete draft</button>")
    step = Scripted(browser_page, reading("click", "draft")).act(seconds=0.3)
    with pytest.raises(AmbiguousError, match="Delete draft"):
        await step.run("delete draft")


async def test_a_word_that_is_in_no_button_does_not_stop_a_click(browser_page: Page) -> None:
    """A heading called "The Team" is no reason to doubt the link called "Team"."""
    await browser_page.set_content("<h2>The Team</h2><a href='#' onclick='window.done=1'>Team</a>")
    await Scripted(browser_page, reading("click", "Team")).act().run("click the Team")
    assert await browser_page.evaluate("window.done") == 1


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
