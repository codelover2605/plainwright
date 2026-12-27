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
    ("press Enter in the Search field", "press", "search", "Enter"),
    ("double click the Save button", "double_click", "save", None),
    ("right-click the Invoices folder", "right_click", "invoices", None),
    ("hover over Save", "hover", "save", None),
    ("add Ada to the end of Notes", "append", "notes", "Ada"),
    ("upload cv.pdf to the Resume field", "upload", "resume", "cv.pdf"),
    ("attach files/cv.pdf using the Browse button", "upload", "browse", "files/cv.pdf"),
    ("scroll down to the Footer", "scroll_to", "footer", None),
]

# Sentences about the whole page, then the verb and value.
PAGE_WIDE = [
    ("press Escape", "press", "Escape"),
    ("hit Ctrl+S", "press", "Ctrl+S"),
    ("scroll down", "scroll", "down"),
    ("scroll to the bottom of the page", "scroll", "bottom"),
    ("go to https://example.com/login", "navigate", "https://example.com/login"),
    ("refresh the page", "reload", None),
    ("go back to the previous page", "go_back", None),
    ("go forward again", "go_forward", None),
]

# Sentences with a word that no step can honour, and that word. The sentence must be refused, or
# the reading must keep the word in a name so that the page search fails rather than acting on
# the plain element.
QUALIFIED = [
    ("close the Login dialog", "close"),
    ("click the 2nd Delete button", "2nd"),
    ("click the Delete button next to Alice", "next"),
    ("do not click Save", "not"),
    ("click Save if it is enabled", "if"),
    ("tick all the boxes", "all"),
    ("select everything in Orders", "everything"),
    ("press Enter twice in Search", "twice"),
]

# Sentences once read wrongly. The reading must be the verb that is meant, or be refused. None
# means only a refusal is right.
NEVER_WRONG = [
    ("close the Cart drawer", None),
    ("refresh the Orders table until Paid appears", None),
    ("avoid clicking Save", None),
    ("switch to the new tab", None),
    ("accept the browser alert", None),
]


@pytest.mark.parametrize(("sentence", "verb", "target", "value"), UNDERSTOOD)
async def test_an_action_is_understood(
    sentence: str, verb: str, target: str, value: str | None
) -> None:
    """A kind word kept in the name would find nothing."""
    best = await read(ACT_PARSING, sentence)
    assert (best.action, best.value) == (verb, value)
    assert best.target.text.casefold() == target


@pytest.mark.parametrize(("sentence", "verb", "value"), PAGE_WIDE)
async def test_an_action_on_the_whole_page_has_no_target(
    sentence: str, verb: str, value: str | None
) -> None:
    """ "page" is not the name of anything to look for."""
    best = await read(ACT_PARSING, sentence)
    assert (best.action, best.value, best.target) == (verb, value, None)


async def test_a_drag_has_two_ends() -> None:
    """The region is where the card is, and not where it goes."""
    best = await read(ACT_PARSING, "drag the Invoices card in Todo to the Done column")
    ends = best.target.text.casefold(), best.destination.text.casefold()
    assert (best.action, *ends) == ("drag", "invoices", "done")
    assert [scope.text for scope in best.scopes] == ["Todo"]


@pytest.mark.parametrize(("sentence", "word"), QUALIFIED)
async def test_a_word_that_cannot_be_honoured_is_never_dropped(sentence: str, word: str) -> None:
    """Refusing, or looking for something that is not there, is right."""
    best = await read_or_refuse(ACT_PARSING, sentence)
    if best is not None:
        named = [item.text for item in (best.target, *best.scopes) if item]
        assert word in " ".join(named).casefold()


@pytest.mark.parametrize(("sentence", "verb"), NEVER_WRONG)
async def test_an_action_is_never_read_as_something_else(sentence: str, verb: str | None) -> None:
    """Right or refused. A name may not swallow the words that say what is asked."""
    best = await read_or_refuse(ACT_PARSING, sentence)
    if best is not None:
        assert best.action == verb
        assert best.target is not None and len(best.target.text.split()) <= 2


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
