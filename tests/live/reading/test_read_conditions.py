"""Does the model understand what a wait or expect sentence says is true?"""

import pytest
from sentences import read, read_or_refuse

from plainwright.engine.parser import CONDITION_PARSING

# The sentence, then the condition, target and value it must be read as.
UNDERSTOOD = [
    ("I can click Continue", "enabled", "continue", None),
    ("Privacy policy has been accepted", "checked", "privacy policy", None),
    ("Paid is the value of Status", "has_value", "status", "Paid"),
    ("Notes makes no mention of urgent", "not_contains", "notes", "urgent"),
    ("Pending is no longer the Status", "not_has_value", "status", "Pending"),
    ("Save is locked", "disabled", "save", None),
    ("Save is ready to use", "enabled", "save", None),
    ("Save is available", "enabled", "save", None),
    ("Save is not available", "disabled", "save", None),
    ("there is no Error in Status", "not_contains", "status", "Error"),
    ("Loading is done", "hidden", "loading", None),
    ("Order confirmed pops up", "visible", "order confirmed", None),
    ("Status changes to Paid", "has_value", "status", "Paid"),
    ("Status turns into Paid", "has_value", "status", "Paid"),
    ("verify that the Welcome message is visible", "visible", "welcome", None),
    ("the Save button should no longer be greyed out", "enabled", "save", None),
    ("make sure the Submit button can't be clicked", "disabled", "submit", None),
    ("the spinner is no longer displayed", "hidden", "spinner", None),
    ("wait for the page to show Order confirmed", "visible", "order confirmed", None),
    ("the Total should read 40", "has_value", "total", "40"),
    ("the Email field must be empty", "empty", "email", None),
    ("Status is not Error", "not_has_value", "status", "Error"),
    ("Terms and conditions has not been ticked", "unchecked", "terms and conditions", None),
    ("I should see Payment successful on the screen", "visible", "payment successful", None),
    ("there is no error message", "hidden", "error", None),
]

# Sentences once read wrongly. The reading must be the verb that is meant, or be refused. None
# means only a refusal is right.
NEVER_WRONG = [
    ("the Save button is missing", "hidden"),
    ("Loading goes away", "hidden"),
    ("Loading has finished", "hidden"),
    ("Save cannot be clicked", "disabled"),
    ("the Save button is unavailable", "disabled"),
    ("Title does not start with Welcome", None),
    ("Total is at least 40", None),
    ("the Save button is blue", None),
    ("Status is partially approved", "has_value"),
]


@pytest.mark.parametrize(("sentence", "verb", "target", "value"), UNDERSTOOD)
async def test_a_condition_is_understood(
    sentence: str, verb: str, target: str, value: str | None
) -> None:
    """A kind word kept in the name would find nothing, and "gone" is true of nothing."""
    best = await read(CONDITION_PARSING, sentence)
    assert (best.action, best.value) == (verb, value)
    assert best.target.text.casefold() == target


@pytest.mark.parametrize(("sentence", "verb"), NEVER_WRONG)
async def test_a_condition_is_never_read_as_something_else(sentence: str, verb: str | None) -> None:
    """Right or refused. A name may not swallow the words that say what is asked."""
    best = await read_or_refuse(CONDITION_PARSING, sentence)
    if best is not None:
        assert best.action == verb
        assert len(best.target.text.split()) <= 2


async def test_a_message_is_not_a_region() -> None:
    """The text asked about is the target, with no scope."""
    sentence = "a message containing 'Username is required' is displayed"
    best = await read(CONDITION_PARSING, sentence)
    assert (best.action, best.target.text, best.scopes) == ("visible", "Username is required", ())


async def test_a_kind_word_is_not_part_of_the_name_of_a_place() -> None:
    """A check has no second reading to fall back on, so the first must be right."""
    best = await read(CONDITION_PARSING, "Username within the Login form reads someone")
    assert [(scope.text, scope.control) for scope in best.scopes] == [("Login", "form")]
