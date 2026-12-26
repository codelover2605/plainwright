"""Does the real model read ordinary sentences the way an author means them?

Scripted tests cannot answer that. Run this after changing a prompt or the
model::

    $env:PLAINWRIGHT_LIVE = "1"; uv run pytest tests/live/test_phrasings.py
"""

import pytest

from plainwright.engine.parser import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    LlmInstructionParser,
    ParsingTask,
)
from plainwright.errors import InstructionError
from plainwright.llm import LlmSettings

ACT, SAY, READ = ACT_PARSING, CONDITION_PARSING, EXTRACT_PARSING

# The sentence, then the verb, target and value it must be read as.
UNDERSTOOD = [
    (ACT, "please click on the Save button", "click", "save", None),
    (ACT, "press the Submit button on the page", "click", "submit", None),
    (ACT, "type Ada Lovelace into the Full name text box", "type", "full name", "Ada Lovelace"),
    (ACT, "fill in the Email field with ada@example.com", "type", "email", "ada@example.com"),
    (ACT, "choose Dr from the Title drop-down list", "select", "title", "Dr"),
    (ACT, "select the Express option in Delivery", "select", "delivery", "Express"),
    (ACT, "tick the box for Remember me", "check", "remember me", None),
    (ACT, "untick Marketing", "uncheck", "marketing", None),
    (ACT, "clear the Search field", "clear", "search", None),
    (ACT, "go to the Settings tab", "click", "settings", None),
    (ACT, "type {password} into Password", "type", "password", "{password}"),
    (ACT, "navigate to Settings", "click", "settings", None),
    (ACT, "submit the Login form", "click", "login", None),
    (ACT, "populate First Name with Ada", "type", "first name", "Ada"),
    (ACT, "key in Ada for First Name", "type", "first name", "Ada"),
    (ACT, "accept Terms and conditions", "check", "terms and conditions", None),
    (ACT, "opt out of Marketing", "uncheck", "marketing", None),
    (ACT, "blank out the Search field", "clear", "search", None),
    (ACT, "click Save straight away", "click", "save", None),
    (ACT, "dismiss the dialog by clicking Cancel", "click", "cancel", None),
    (ACT, "delete Account", "click", "delete account", None),
    (ACT, "cancel Order", "click", "cancel order", None),
    (ACT, "enable Dark mode", "check", "dark mode", None),
    (ACT, "agree to the Privacy policy", "check", "privacy policy", None),
    (ACT, "close the popup using the Got it button", "click", "got it", None),
    (SAY, "I can click Continue", "enabled", "continue", None),
    (SAY, "Privacy policy has been accepted", "checked", "privacy policy", None),
    (SAY, "Paid is the value of Status", "has_value", "status", "Paid"),
    (SAY, "Notes makes no mention of urgent", "not_contains", "notes", "urgent"),
    (SAY, "Pending is no longer the Status", "not_has_value", "status", "Pending"),
    (SAY, "Save is locked", "disabled", "save", None),
    (SAY, "Save is ready to use", "enabled", "save", None),
    (SAY, "Save is available", "enabled", "save", None),
    (SAY, "Save is not available", "disabled", "save", None),
    (SAY, "there is no Error in Status", "not_contains", "status", "Error"),
    (SAY, "Loading is done", "hidden", "loading", None),
    (SAY, "Order confirmed pops up", "visible", "order confirmed", None),
    (SAY, "Status changes to Paid", "has_value", "status", "Paid"),
    (SAY, "Status turns into Paid", "has_value", "status", "Paid"),
    (SAY, "verify that the Welcome message is visible", "visible", "welcome", None),
    (SAY, "the Save button should no longer be greyed out", "enabled", "save", None),
    (SAY, "make sure the Submit button can't be clicked", "disabled", "submit", None),
    (SAY, "the spinner is no longer displayed", "hidden", "spinner", None),
    (SAY, "wait for the page to show Order confirmed", "visible", "order confirmed", None),
    (SAY, "the Total should read 40", "has_value", "total", "40"),
    (SAY, "the Email field must be empty", "empty", "email", None),
    (SAY, "Status is not Error", "not_has_value", "status", "Error"),
    (SAY, "Terms and conditions has not been ticked", "unchecked", "terms and conditions", None),
    (SAY, "I should see Payment successful on the screen", "visible", "payment successful", None),
    (SAY, "there is no error message", "hidden", "error", None),
    (READ, "what is the value of Order number", "read", "order number", None),
    (READ, "get me the text of the Status field", "read", "status", None),
]

# Sentences with a word that no step can honour, and that word. The sentence must be refused, or
# the reading must keep the word in a name so that the page search fails rather than acting on
# the plain element.
QUALIFIED = [
    ("close the Login dialog", "close"),
    ("press Enter in the Search field", "enter"),
    ("click the 2nd Delete button", "2nd"),
    ("click the Delete button next to Alice", "next"),
    ("do not click Save", "not"),
    ("double click the Save button", "double"),
    ("hover over Save", "hover"),
    ("click Save if it is enabled", "if"),
    ("tick all the boxes", "all"),
    ("select everything in Orders", "everything"),
    ("add Ada to the end of Notes", "end"),
]


# Sentences once read wrongly. The model's reading must be
# the verb that is meant, or be refused. None means only a refusal is right.
NEVER_WRONG = [
    (SAY, "the Save button is missing", "hidden"),
    (SAY, "Loading goes away", "hidden"),
    (SAY, "Loading has finished", "hidden"),
    (SAY, "Save cannot be clicked", "disabled"),
    (SAY, "the Save button is unavailable", "disabled"),
    (SAY, "Title does not start with Welcome", None),
    # Right only as the whole value "partially approved".
    (SAY, "Total is at least 40", None),
    (SAY, "the Save button is blue", None),
    (ACT, "close the Cart drawer", None),
    (ACT, "refresh the Orders table until Paid appears", None),
    (SAY, "Status is partially approved", "has_value"),
    (ACT, "avoid clicking Save", None),
]


async def read(task: ParsingTask, sentence: str) -> tuple[str, str, str | None]:
    """The verb, target and value of the best reading."""
    parser = LlmInstructionParser.from_settings(LlmSettings.load(), task=task)
    best = (await parser.parse(sentence)).best
    return best.action, best.target.text, best.value


@pytest.mark.parametrize(("task", "sentence", "verb", "target", "value"), UNDERSTOOD)
async def test_an_ordinary_sentence_is_understood(
    task: ParsingTask, sentence: str, verb: str, target: str, value: str | None
) -> None:
    """The target may carry a kind word such as "menu", but must name the right thing."""
    action, text, given = await read(task, sentence)
    assert (action, given) == (verb, value)
    assert target in text.casefold()


@pytest.mark.parametrize(("sentence", "word"), QUALIFIED)
async def test_a_word_that_cannot_be_honoured_is_never_dropped(sentence: str, word: str) -> None:
    """Refusing, or looking for something that is not there, is right."""
    parser = LlmInstructionParser.from_settings(LlmSettings.load(), task=ACT)
    try:
        best = (await parser.parse(sentence)).best
    except InstructionError:
        return
    named = [best.target.text, *(scope.text for scope in best.scopes)]
    assert word in " ".join(named).casefold()


@pytest.mark.parametrize(
    ("sentence", "scope", "control"),
    [
        ("click the Delete button in the row for Alice", "alice", "row"),
        ("click Close in the dialog called Settings", "settings", "dialog"),
        ("click Save within the Login section", "login", "section"),
    ],
)
async def test_a_region_is_called_by_its_name(sentence: str, scope: str, control: str) -> None:
    """The kind of region, and the word that joins it to the name, are no part of the name."""
    parser = LlmInstructionParser.from_settings(LlmSettings.load(), task=ACT)
    (region,) = (await parser.parse(sentence)).best.scopes
    assert (region.text.casefold(), region.control) == (scope, control)


async def test_a_message_is_not_a_region() -> None:
    """The text asked about is the target, with no scope."""
    parser = LlmInstructionParser.from_settings(LlmSettings.load(), task=SAY)
    sentence = "a message containing 'Username is required' is displayed"
    best = (await parser.parse(sentence)).best
    assert (best.action, best.target.text, best.scopes) == ("visible", "Username is required", ())


@pytest.mark.parametrize(("task", "sentence", "verb"), NEVER_WRONG)
async def test_a_sentence_is_never_read_as_something_else(
    task: ParsingTask, sentence: str, verb: str | None
) -> None:
    """Right or refused. A name may not swallow the words that say what is asked."""
    try:
        action, text, _ = await read(task, sentence)
    except InstructionError:
        return
    assert action == verb
    assert len(text.split()) <= 2
