"""The checker holds readings to facts about the sentence, and has no opinion on its meaning."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, clicked, reading
from llm_helpers import accounted, scripted_model
from plainwright.engine.parser import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    LlmInstructionParser,
    ParseResult,
    ParsingTask,
)
from plainwright.engine.parser.llm_parser import DraftChecker
from plainwright.engine.parser.llm_parser.examples import (
    ACT_EXAMPLES,
    CONDITION_EXAMPLES,
    EXTRACT_EXAMPLES,
    Example,
)
from plainwright.engine.parser.verbs import ACTS, CONDITIONS, READS
from plainwright.errors import InstructionError

ACT, SAY, READ = ACT_PARSING, CONDITION_PARSING, EXTRACT_PARSING

EXAMPLES = [
    (task, example)
    for task, examples in (
        (ACT, ACT_EXAMPLES),
        (SAY, CONDITION_EXAMPLES),
        (READ, EXTRACT_EXAMPLES),
    )
    for example in examples
]


def check(task: ParsingTask, sentence: str, *steps: dict) -> ParseResult:
    """Check these readings of the sentence."""
    drafts = task.output_type.model_validate({"readings": list(steps)})
    return DraftChecker().check(sentence, drafts)


# --- wording is free ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("task", "sentence", "verb", "target", "value"),
    [
        (ACT, "navigate to Settings", "click", "Settings", None),
        (ACT, "sign in using the Login button", "click", "Login", None),
        (ACT, "key in Ada for First Name", "type", "First Name", "Ada"),
        (ACT, "populate First Name with Ada", "type", "First Name", "Ada"),
        (ACT, "in the Name field pop Ada", "type", "Name", "Ada"),
        (ACT, "switch Title to Dr", "select", "Title", "Dr"),
        (ACT, "accept Terms and conditions", "check", "Terms and conditions", None),
        (ACT, "opt out of Marketing", "uncheck", "Marketing", None),
        (ACT, "blank out the Search field", "clear", "Search", None),
        (SAY, "Order confirmed pops up", "visible", "Order confirmed", None),
        (SAY, "Save is ready to click", "enabled", "Save", None),
        (SAY, "Save is locked", "disabled", "Save", None),
        (SAY, "make sure Submit can't be clicked", "disabled", "Submit", None),
        (SAY, "Loading is done", "hidden", "Loading", None),
        (SAY, "Status changes to Paid", "has_value", "Status", "Paid"),
        (SAY, "Search has nothing in it", "empty", "Search", None),
        (READ, "jot down the Total", "read", "Total", None),
    ],
)
def test_any_wording_may_ask_for_a_verb(
    task: ParsingTask, sentence: str, verb: str, target: str, value: str | None
) -> None:
    """No list of words stands between the author and the action."""
    step = accounted(sentence, reading(verb, target, value=value))
    assert check(task, sentence, step).best.action == verb


# --- no word is lost ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("task", "sentence", "step", "lost"),
    [
        (ACT, "do not click Save", reading("click", "Save"), "'not'"),
        (ACT, "double click Save", reading("click", "Save"), "'double'"),
        (ACT, "click Save next to Alice", reading("click", "Save"), "'alice'"),
        (ACT, "click Save within Login", reading("click", "Save"), "'login'"),
        (ACT, "click the 2nd Save", reading("click", "Save"), "'2nd'"),
        (ACT, "click Save and click Delete", reading("click", "Save"), "'delete'"),
        (ACT, "click the Save button", reading("click", "Save"), "'button'"),
        (SAY, "click is >= 5", reading("has_value", "click", value="5"), "'>='"),
    ],
)
def test_a_skipped_word_is_named(task: ParsingTask, sentence: str, step: dict, lost: str) -> None:
    """The model hears which word it said nothing about, whatever the word is."""
    with pytest.raises(InstructionError, match="in no part of the reading") as caught:
        check(task, sentence, step | {"asked_by": ["click"], "ignored": []})
    assert lost in str(caught.value)


def test_a_small_word_is_listed_once() -> None:
    """ "the" three times over needs one mention."""
    step = reading("click", "Save", "Login") | {"asked_by": ["click"], "ignored": ["the", "in"]}
    assert check(ACT, "click the Save in the Login", step).best.ignored == ("the", "in")


def test_a_made_up_word_is_refused() -> None:
    """The evidence for a verb must be the author's."""
    step = reading("click", "Save") | {"asked_by": ["press"], "ignored": ["click"]}
    with pytest.raises(InstructionError, match="'press' is not wording"):
        check(ACT, "click Save", step)


def test_an_action_needs_a_word_that_asks_for_it() -> None:
    """A condition does not: "Products" can only ask whether it is there."""
    nothing = {"asked_by": [], "ignored": []}
    with pytest.raises(InstructionError, match="asked_by is empty"):
        check(ACT, "Save", reading("click", "Save") | nothing)
    assert check(SAY, "Products", reading("visible", "Products") | nothing)


@pytest.mark.parametrize("sentence", ["Balance is -5", "Balance is \u00a35", "Balance is 5.50"])
def test_a_value_may_not_be_cut_out_of_a_longer_one(sentence: str) -> None:
    """5 is not -5."""
    step = accounted(sentence, reading("has_value", "Balance", value="5"))
    with pytest.raises(InstructionError, match="does not appear exactly"):
        check(SAY, sentence, step)


def test_one_word_is_not_both_the_name_and_the_value() -> None:
    """ "copy the Reference" was once read as typing "Reference" into Reference."""
    step = reading("type", "Reference", value="Reference")
    with pytest.raises(InstructionError, match="are the same words"):
        check(ACT, "copy the Reference", accounted("copy the Reference", step))
    twice = "type Reference into Reference"
    assert check(ACT, twice, accounted(twice, step)).best.value == "Reference"


# --- unsupported --------------------------------------------------------------------------------

UNSUPPORTED = {
    "asked_by": ["hover", "over"],
    "action": "unsupported",
    "target": None,
    "ignored": ["Save"],
    "reason": "hovering is not supported.",
}


async def test_unsupported_ends_the_step_with_the_reason() -> None:
    """It is an answer, so the model is not pushed to give another."""
    model, prompts = scripted_model({"readings": [UNSUPPORTED]})
    with pytest.raises(InstructionError, match="hovering is not supported"):
        await LlmInstructionParser(model).parse("hover over Save")
    assert len(prompts) == 1


def test_a_fallback_never_overrides_unsupported() -> None:
    """The second choice would do something the author did not ask for."""
    click = accounted("hover over Save", reading("click", "Save"))
    with pytest.raises(InstructionError, match="not supported"):
        check(ACT, "hover over Save", UNSUPPORTED, click)
    assert len(check(ACT, "hover over Save", click, UNSUPPORTED).instructions) == 1


async def test_a_skipped_word_gets_one_correction() -> None:
    """Told about "not", the model may change its mind."""
    careless = reading("click", "Save") | {"asked_by": ["click"], "ignored": []}
    model, prompts = scripted_model({"readings": [careless]}, {"readings": [UNSUPPORTED]})
    with pytest.raises(InstructionError, match="not supported"):
        await LlmInstructionParser(model).parse("do not click Save")
    assert len(prompts) == 2 and "'not'" in prompts[1]


# --- the prompts --------------------------------------------------------------------------------


@pytest.mark.parametrize(("task", "example"), EXAMPLES, ids=[item.sentence for _, item in EXAMPLES])
def test_every_example_keeps_the_rules_it_teaches(task: ParsingTask, example: Example) -> None:
    """An example the checker would refuse teaches the model to fail."""
    assert example.render() in task.instructions
    steps = [item.model_dump() for item in example.readings]
    if steps[0]["action"] == "unsupported":
        assert steps[0]["reason"]
        with pytest.raises(InstructionError, match="not supported"):
            check(task, example.sentence, *steps)
    else:
        assert check(task, example.sentence, *steps).rejected == ()


@pytest.mark.parametrize(("task", "verbs"), [(ACT, ACTS), (SAY, CONDITIONS), (READ, READS)])
def test_the_prompt_describes_every_verb(task: ParsingTask, verbs: dict) -> None:
    """A verb is taught by what it means."""
    for name, verb in verbs.items():
        assert f"  {name}: {verb.meaning}\n" in task.instructions
    assert "  unsupported: " in task.instructions


# --- kind words ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "ignored", "target", "scope"),
    [
        ("click the Save button", ["the", "button"], "button", None),
        ("click the 'Save' button", ["the", "button"], "button", None),
        ("click the button Save", ["the", "button"], "button", None),
        ("click the Save check-box", ["the", "check-box"], "check-box", None),
        ("click Save in the Login dialog", ["in", "the", "dialog"], None, "dialog"),
        ("on the Login dialog Save button click", ["on", "the", "dialog", "button"], "button", "dialog"),
        ("on the Login dialog Save click", ["on", "the", "dialog"], None, "dialog"),
        ("click the Save page", ["the", "page"], None, None),
        ("click the Save tile", ["the", "tile"], None, None),
        ("click Save by the button", ["by", "the", "button"], None, None),
    ],
)  # fmt: skip
def test_an_ignored_kind_word_is_put_back(
    sentence: str, ignored: list[str], target: str | None, scope: str | None
) -> None:
    """Only one the page can be checked for, and only right beside the name."""
    scopes = ["Login"] if "Login" in sentence else []
    step = reading("click", "Save", *scopes) | {"asked_by": ["click"], "ignored": ignored}
    best = check(ACT, sentence, step).best
    assert best.target.control == target
    assert [item.control for item in best.scopes] == [scope for _ in scopes]
    assert not {target, scope} & set(best.ignored)


def test_a_verb_that_is_also_a_kind_is_left_alone() -> None:
    """In "switch Title to Dr", "switch" is what asks."""
    step = reading("select", "Title", value="Dr") | {"asked_by": ["switch"], "ignored": ["to"]}
    assert check(ACT, "switch Title to Dr", step).best.target.control is None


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


# --- the elements a verb needs ------------------------------------------------------------------

DONE = {"text": "Done", "control": None, "partial": False}


@pytest.mark.parametrize(
    ("sentence", "step", "problem"),
    [
        ("drag Card to Done", reading("drag", "Card"), "needs a destination"),
        ("click Card to Done", reading("click", "Card") | {"destination": DONE}, "takes no dest"),
        ("scroll down Orders", reading("scroll", "Orders", value="down"), "whole page"),
        ("click", reading("click", "") | {"target": None}, "no action and target"),
        ("press Esc in Login", reading("press", "", "Login", value="Esc") | {"target": None}, "scope"),
        ("drag Card to Finished", reading("drag", "Card") | {"destination": DONE}, "not wording"),
    ],
)  # fmt: skip
def test_a_verb_has_the_elements_it_needs(sentence: str, step: dict, problem: str) -> None:
    """No more and no fewer."""
    with pytest.raises(InstructionError, match=problem):
        check(ACT, sentence, accounted(sentence, step))


def test_the_destination_is_part_of_the_reading() -> None:
    """Its words are accounted for, and its kind is put back like any other."""
    step = reading("drag", "Card") | {
        "destination": DONE, "asked_by": ["drag", "to"], "ignored": ["the", "table"]
    }  # fmt: skip
    best = check(ACT, "drag Card to the Done table", step).best
    assert (best.target.text, best.destination.text) == ("Card", "Done")
    assert best.destination.control == "table"
