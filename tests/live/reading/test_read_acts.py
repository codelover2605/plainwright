"""Does the model understand what an action sentence asks for?"""

import pytest
from sentences import read, read_or_refuse

from plainwright.engine.parser import ACT_PARSING

# The sentence, then the verb, target and value it must be read as.
UNDERSTOOD = [
    ("please click on the Save button", "click", "save", None),
    ("press the Submit button on the page", "click", "submit", None),
    ("type Ada Lovelace into the Full name text box", "type", "full name", "Ada Lovelace"),
    ("fill in the Email field with ada@example.com", "type", "email", "ada@example.com"),
    ("choose Dr from the Title drop-down list", "select", "title", "Dr"),
    ("select the Express option in Delivery", "select", "delivery", "Express"),
    ("tick the box for Remember me", "check", "remember me", None),
    ("untick Marketing", "uncheck", "marketing", None),
    ("clear the Search field", "clear", "search", None),
    ("go to the Settings tab", "click", "settings", None),
    ("type {password} into Password", "type", "password", "{password}"),
    ("navigate to Settings", "click", "settings", None),
    ("submit the Login form", "click", "login", None),
    ("populate First Name with Ada", "type", "first name", "Ada"),
    ("key in Ada for First Name", "type", "first name", "Ada"),
    ("accept Terms and conditions", "check", "terms and conditions", None),
    ("opt out of Marketing", "uncheck", "marketing", None),
    ("blank out the Search field", "clear", "search", None),
    ("click Save straight away", "click", "save", None),
    ("dismiss the dialog by clicking Cancel", "click", "cancel", None),
    ("delete Account", "click", "delete account", None),
    ("cancel Order", "click", "cancel order", None),
    ("enable Dark mode", "check", "dark mode", None),
    ("agree to the Privacy policy", "check", "privacy policy", None),
    ("close the popup using the Got it button", "click", "got it", None),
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

# Sentences once read wrongly. The reading must be the verb that is meant, or be refused. None
# means only a refusal is right.
NEVER_WRONG = [
    ("close the Cart drawer", None),
    ("refresh the Orders table until Paid appears", None),
    ("avoid clicking Save", None),
]


@pytest.mark.parametrize(("sentence", "verb", "target", "value"), UNDERSTOOD)
async def test_an_action_is_understood(
    sentence: str, verb: str, target: str, value: str | None
) -> None:
    """A kind word kept in the name would find nothing."""
    best = await read(ACT_PARSING, sentence)
    assert (best.action, best.value) == (verb, value)
    assert best.target.text.casefold() == target


@pytest.mark.parametrize(("sentence", "word"), QUALIFIED)
async def test_a_word_that_cannot_be_honoured_is_never_dropped(sentence: str, word: str) -> None:
    """Refusing, or looking for something that is not there, is right."""
    best = await read_or_refuse(ACT_PARSING, sentence)
    if best is not None:
        named = [best.target.text, *(scope.text for scope in best.scopes)]
        assert word in " ".join(named).casefold()


@pytest.mark.parametrize(("sentence", "verb"), NEVER_WRONG)
async def test_an_action_is_never_read_as_something_else(sentence: str, verb: str | None) -> None:
    """Right or refused. A name may not swallow the words that say what is asked."""
    best = await read_or_refuse(ACT_PARSING, sentence)
    if best is not None:
        assert best.action == verb
        assert len(best.target.text.split()) <= 2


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
    (region,) = (await read(ACT_PARSING, sentence)).scopes
    assert (region.text.casefold(), region.control) == (scope, control)
