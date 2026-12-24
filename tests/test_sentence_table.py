"""Every verb tried against ordinary sentences: only the right reading may be accepted.

A scripted model usually gives the right reading, so it cannot show what the checker would let
through if a real one did not. This table does. A pair listed in ``KNOWN_GAPS`` is one the
checker gets wrong today: it either accepts a wrong verb or refuses the right one. Those tests
are expected to fail, and fail the run once they start passing, so the list can only be kept
up to date.
"""

from typing import get_args

import pytest

from executor_helpers import reading
from plainwright.engine.parser.llm_parser.checker import DraftChecker
from plainwright.engine.parser.llm_parser.coverage import ACT_COVERAGE, CONDITION_COVERAGE
from plainwright.engine.parser.llm_parser.draft import DraftConditionResult, DraftParseResult
from plainwright.engine.parser.verbs import ActVerb, CheckVerb
from plainwright.errors import InstructionError

# Verbs that take a value.
_VALUED = {"type", "select", "has_value", "contains", "not_has_value", "not_contains"}

# Sentence, target, value, and the verbs that mean what it says. An empty set means the
# sentence asks for something no verb does, so every reading must be refused.
ACTS: list[tuple[str, str, str | None, set[str]]] = [
    ("click Save", "Save", None, {"click"}),
    ("press the Save button", "Save", None, {"click"}),
    ("tick News", "News", None, {"check"}),
    ("untick News", "News", None, {"uncheck"}),
    ("clear Search", "Search", None, {"clear"}),
    ("type Ada into Name", "Name", "Ada", {"type"}),
    ("select Ms in Title", "Title", "Ms", {"select"}),
    ("delete Account", "Account", None, set()),
    ("rename Account", "Account", None, set()),
    ("archive Account", "Account", None, set()),
    ("expand Details", "Details", None, set()),
    ("disable Alerts", "Alerts", None, set()),
    ("cancel Order", "Order", None, set()),
    ("avoid clicking Save", "Save", None, set()),
    ("rename Account to Bob", "Account", "Bob", set()),
    ("remove Ms from Title", "Title", "Ms", set()),
]
CONDITIONS: list[tuple[str, str, str | None, set[str]]] = [
    ("Save is displayed", "Save", None, {"visible"}),
    ("Save is gone", "Save", None, {"hidden"}),
    ("the Save button is missing", "Save", None, {"hidden"}),
    ("Loading goes away", "Loading", None, {"hidden"}),
    ("Loading has finished", "Loading", None, {"hidden"}),
    ("Save is enabled", "Save", None, {"enabled"}),
    ("Save is disabled", "Save", None, {"disabled"}),
    ("Save cannot be clicked", "Save", None, {"disabled"}),
    ("the Save button is unavailable", "Save", None, {"disabled"}),
    ("News is ticked", "News", None, {"checked"}),
    ("News is not ticked", "News", None, {"unchecked"}),
    ("Name is Ada", "Name", "Ada", {"has_value"}),
    ("Name is not Ada", "Name", "Ada", {"not_has_value"}),
    ("Name contains Ada", "Name", "Ada", {"contains"}),
    ("Name does not contain Ada", "Name", "Ada", {"not_contains"}),
    ("Title does not start with Welcome", "Title", "Welcome", set()),
    ("Status is partially approved", "Status", "approved", set()),
    ("Name is empty", "Name", None, {"empty"}),
    ("Name is not empty", "Name", None, {"not_empty"}),
    ("Save is greyish", "Save", None, set()),
    ("Status is approved wrongly", "Status", "approved", set()),
    ("Save is animating", "Save", None, set()),
    ("Dark mode is on", "Dark mode", None, {"checked"}),
    ("Dark mode is off", "Dark mode", None, {"unchecked"}),
    ("Save is not greyed out", "Save", None, {"enabled"}),
    ("Save is greyed out", "Save", None, {"disabled"}),
    ("Save is not inactive", "Save", None, {"enabled"}),
    ("Save is available", "Save", None, {"visible", "enabled"}),
    ("Email is filled in", "Email", None, {"not_empty"}),
    ("Email is not filled in", "Email", None, {"empty"}),
    ("Status != Failed", "Status", "Failed", set()),
    ("Total > 5", "Total", "5", set()),
    ("Total is >= 5", "Total", "5", set()),
]

# Pairs of sentence and verb that the checker gets wrong today.
KNOWN_GAPS: set[tuple[str, str]] = set()


def cases(table: list[tuple], verbs: tuple[str, ...]) -> list:
    """One test for every sentence and verb, marked when it is a known gap."""
    found = []
    for sentence, target, value, right in table:
        for verb in verbs:
            gap = (sentence, verb) in KNOWN_GAPS
            marks = [pytest.mark.xfail(strict=True, reason="known gap")] if gap else []
            values = (sentence, verb, target, value if verb in _VALUED else None, verb in right)
            found.append(pytest.param(*values, marks=marks, id=f"{sentence}-{verb}"))
    return found


def accepted(coverage: object, answer: type, sentence: str, step: dict) -> bool:
    """True when the checker lets this reading of the sentence through."""
    draft = answer.model_validate({"readings": [step]})
    try:
        DraftChecker(coverage).check_result(sentence, draft)
    except InstructionError:
        return False
    return True


@pytest.mark.parametrize(
    ("sentence", "verb", "target", "value", "right"), cases(ACTS, get_args(ActVerb))
)
def test_an_act_sentence_allows_only_its_own_verb(
    sentence: str, verb: str, target: str, value: str | None, right: bool
) -> None:
    """A wrong verb does the wrong thing to the page."""
    step = reading(verb, target, value=value)
    assert accepted(ACT_COVERAGE, DraftParseResult, sentence, step) == right


@pytest.mark.parametrize(
    ("sentence", "verb", "target", "value", "right"), cases(CONDITIONS, get_args(CheckVerb))
)
def test_a_condition_sentence_allows_only_its_own_verb(
    sentence: str, verb: str, target: str, value: str | None, right: bool
) -> None:
    """A wrong condition passes a test that should fail."""
    step = reading(verb, target, value=value)
    assert accepted(CONDITION_COVERAGE, DraftConditionResult, sentence, step) == right
