"""The word check accepts ordinary wording and refuses readings that lose or change it."""

import pytest

from executor_helpers import reading
from plainwright.engine.parser.llm_parser.checker import DraftChecker
from plainwright.engine.parser.llm_parser.coverage import (
    ACT_COVERAGE,
    CONDITION_COVERAGE,
    READ_COVERAGE,
    SentenceCoverage,
)
from plainwright.engine.parser.llm_parser.draft import DraftConditionResult, DraftParseResult
from plainwright.errors import InstructionError

ACT, SAY, READ = ACT_COVERAGE, CONDITION_COVERAGE, READ_COVERAGE

ORDINARY = [
    (ACT, "please click on the Save button", "click", ["Save"], None),
    (ACT, "go to the Settings tab", "click", ["Settings"], None),
    (ACT, "select the Express option in Delivery", "select", ["Delivery"], "Express"),
    (ACT, "tick the box for Remember me", "check", ["Remember me"], None),
    (ACT, "click Save to continue", "click", ["Save"], None),
    (ACT, "click my Orders link", "click", ["Orders"], None),
    (ACT, "click the blue Save button", "click", ["Save"], None),
    (ACT, "untick News", "uncheck", ["News"], None),
    (ACT, "clear the Search field", "clear", ["Search"], None),
    (ACT, "press the Delete button", "click", ["Delete"], None),
    (SAY, "Save should no longer be greyed out", "enabled", ["Save"], None),
    (SAY, "make sure Submit can't be clicked", "disabled", ["Submit"], None),
    (SAY, "the spinner is no longer displayed", "hidden", ["spinner"], None),
    (SAY, "the Email field must be empty", "empty", ["Email"], None),
    (SAY, "the Email field is not blank", "not_empty", ["Email"], None),
    (SAY, "the Email field is filled in", "not_empty", ["Email"], None),
    (SAY, "I should see Paid on the screen", "visible", ["Paid"], None),
    (SAY, "wait for Products to load", "visible", ["Products"], None),
    (SAY, "the user should see Products", "visible", ["Products"], None),
    (SAY, "there are no errors", "hidden", ["errors"], None),
    (SAY, "Status is not Error", "not_has_value", ["Status"], "Error"),
    (READ, "get me the text of the Status field", "read", ["Status"], None),
    (ACT, "the user clicks Save", "click", ["Save"], None),
    (ACT, "set Quantity to 2", "type", ["Quantity"], "2"),
    (ACT, "pick Ms from Title", "select", ["Title"], "Ms"),
    (SAY, "the Submit button is not yet enabled", "disabled", ["Submit"], None),
    (SAY, "the dialog titled Settings is closed", "hidden", ["Settings"], None),
    (SAY, "the Remember me checkbox is checked by default", "checked", ["Remember me"], None),
]

LOSSY = [
    (ACT, "click Save at the bottom of the form", "click", ["Save"]),
    (ACT, "click the last Delete", "click", ["Delete"]),
    (ACT, "click the 2nd Delete", "click", ["Delete"]),
    (ACT, "click Delete for Alice", "click", ["Delete"]),
    (ACT, "click Delete in the alice row", "click", ["Delete"]),
    (ACT, "click Delete next to Alice", "click", ["Delete"]),
    (ACT, "click Delete within Login", "click", ["Delete"]),
    (ACT, 'click Delete for "alice"', "click", ["Delete"]),
    (ACT, "click the Delete dialog", "click", ["Save"]),
    (ACT, "do not click Delete", "click", ["Delete"]),
    (ACT, "close the Login dialog", "click", ["Login"]),
    (ACT, "press Enter in the Search field", "click", ["Search"]),
    (ACT, "double click Save", "click", ["Save"]),
    (ACT, "untick News", "check", ["News"]),
    (ACT, "clear the Search field", "click", ["Search"]),
    (SAY, "News is not ticked", "checked", ["News"]),
    (SAY, "Save is enabled", "visible", ["Save"]),
    (SAY, "Save is displayed", "enabled", ["Save"]),
    (SAY, "Name contains Ada", "has_value", ["Name"]),
    (SAY, "Total shows more than 3", "contains", ["Total"]),
]


@pytest.mark.parametrize(("coverage", "sentence", "verb", "names", "value"), ORDINARY)
def test_ordinary_wording_is_accepted(
    coverage: SentenceCoverage, sentence: str, verb: str, names: list[str], value: str | None
) -> None:
    """Filler words are not treated as something left out."""
    assert coverage.check(sentence, verb, names, value).problems == ()


@pytest.mark.parametrize(("coverage", "sentence", "verb", "names"), LOSSY)
def test_a_lost_or_changed_meaning_is_refused(
    coverage: SentenceCoverage, sentence: str, verb: str, names: list[str]
) -> None:
    """Position, neighbours, negations and the action itself may not change."""
    value = "Ada" if "Ada" in sentence else "3" if "3" in sentence else None
    assert coverage.check(sentence, verb, names, value).problems


def test_harmless_words_are_reported() -> None:
    """What was ignored is visible to the author."""
    assert ACT.check("click the blue Save button", "click", ["Save"], None).ignored == ("blue",)


@pytest.mark.parametrize("word", ["page", "screen"])
def test_the_page_itself_is_not_a_scope(word: str) -> None:
    """Saying "on the page" narrows nothing, so it is removed rather than searched for."""
    draft = DraftParseResult.model_validate({"readings": [reading("click", "Submit", word)]})
    result = DraftChecker(ACT).check_result(f"press Submit on the {word}", draft)
    assert result.best.scopes == ()


def test_partial_is_ignored_unless_the_sentence_says_so() -> None:
    """The model may not turn "Delete" into "anything containing Delete"."""
    step = reading("click", "Delete")
    step["target"]["partial"] = True
    draft = DraftParseResult.model_validate({"readings": [step]})
    assert DraftChecker(ACT).check_result("click Delete", draft).best.target.partial is False


@pytest.mark.parametrize("sentence", ["Balance is -5", "Balance is \u00a35", "Balance is 5.50"])
def test_a_value_may_not_be_cut_out_of_a_longer_one(sentence: str) -> None:
    """5 is not -5."""
    draft = DraftConditionResult.model_validate(
        {"readings": [reading("has_value", "Balance", value="5")]}
    )
    with pytest.raises(InstructionError):
        DraftChecker(SAY).check_result(sentence, draft)


@pytest.mark.parametrize(
    ("sentence", "scope"),
    [
        ("do not click Save", "not"),
        ("double click Save", "double"),
        ("click Save next to Alice", "next to Alice"),
    ],
)
def test_words_cannot_pose_as_a_scope(sentence: str, scope: str) -> None:
    """A model can hide a word it does not understand in a scope."""
    draft = DraftParseResult.model_validate({"readings": [reading("click", "Save", scope)]})
    with pytest.raises(InstructionError, match="region"):
        DraftChecker(ACT).check_result(sentence, draft)


def test_pressing_a_key_is_not_typing_its_name() -> None:
    """Reading "press Enter in Search" as typing "Enter" would change the field."""
    report = ACT.check("press Enter in the Search field", "type", ["Search"], "Enter")
    assert any("key" in problem for problem in report.problems)


def test_review_saves_a_doubtful_reading_with_its_reasons() -> None:
    """A word the check ignores is for a person to judge."""
    draft = DraftParseResult.model_validate({"readings": [reading("click", "Save")]})
    readings, doubts = DraftChecker(ACT).review("click the blue Save button", draft)
    assert len(readings) == 1 and doubts == ["the word 'blue' is ignored"]


def test_review_keeps_only_the_readings_without_doubts() -> None:
    """A doubtful fallback adds nothing when a clean reading exists."""
    drafts = DraftParseResult.model_validate(
        {"readings": [reading("click", "Save"), reading("click", "blue Save")]}
    )
    readings, doubts = DraftChecker(ACT).review("click the blue Save button", drafts)
    assert [item.target.text for item in readings] == ["blue Save"] and doubts == []


def test_review_never_saves_a_reading_that_breaks_a_hard_rule() -> None:
    """An invented name is refused outright."""
    draft = DraftParseResult.model_validate({"readings": [reading("click", "Submit")]})
    with pytest.raises(InstructionError):
        DraftChecker(ACT).review("click Save", draft)


@pytest.mark.parametrize("word", ["drop-down", "drop-down list", "check-box"])
def test_a_hyphenated_kind_of_thing_is_understood(word: str) -> None:
    """The model copies the word as the author wrote it."""
    sentence = f"click the Title {word}"
    element = {"text": "Title", "control": word}
    draft = DraftParseResult.model_validate({"readings": [{"action": "click", "target": element}]})
    assert DraftChecker(ACT).check_result(sentence, draft).best.target.control == word
