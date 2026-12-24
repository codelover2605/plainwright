"""A name is what the author wrote: whole words, with nothing quietly left off."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.parser.llm_parser.checker import DraftChecker
from plainwright.engine.parser.llm_parser.coverage import ACT_COVERAGE
from plainwright.engine.parser.llm_parser.draft import DraftParseResult
from plainwright.errors import AmbiguousError, InstructionError


def check(sentence: str, step: dict) -> object:
    """Run one reading through the checker."""
    draft = DraftParseResult.model_validate({"readings": [step]})
    return DraftChecker(ACT_COVERAGE).check_result(sentence, draft).best


@pytest.mark.parametrize(
    ("sentence", "step"),
    [
        ("click C#", reading("click", "C")),
        ("click e-mail", reading("click", "mail")),
        ("click delete draft", reading("click", "delete")),
        ("click Save today", reading("click", "Save")),
        ("type hello world into Note", reading("type", "Note", value="hello")),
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


def test_only_the_name_the_sentence_calls_partial_is_partial() -> None:
    """One "containing" does not loosen every name."""
    step = reading("click", "Delete", "Ord")
    step["target"]["partial"] = True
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
        await step.run("click delete draft")
