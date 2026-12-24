"""What an instruction can ask for: an action, a condition or a read.

Each verb is described once, in ``ACTS`` or ``CONDITIONS``. The ``Literal`` types give the
model's schema, and a test keeps them and the tables in step.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, get_args


@dataclass(frozen=True)
class Verb:
    """One verb, and how a sentence is allowed to ask for it."""

    # True when it needs a value: the text to type, the option, or what is expected.
    takes_value: bool = False
    # True when it says that something is not so.
    is_negative: bool = False
    # Words of which the sentence must use at least one. Empty when none is needed.
    needs: str = ""
    # Words that, when the sentence uses them, require a verb that also claims them.
    claims: str = ""


# The verbs that act on an element. The single source for the parser's schema and its checks.
ActVerb = Literal["click", "type", "select", "check", "uncheck", "clear"]

# What a wait or an assert can ask of an element. "has_value" means the element's value or text
# equals the expected one, and "contains" means the expected one is part of it.
CheckVerb = Literal[
    "visible",
    "hidden",
    "enabled",
    "disabled",
    "checked",
    "unchecked",
    "has_value",
    "not_has_value",
    "contains",
    "not_contains",
    "empty",
    "not_empty",
]

ACTS: dict[str, Verb] = {
    "click": Verb(
        claims="check choose click select",
        needs="check choose click clicks follow go hit open opens pick press presses push select tap taps toggle",
    ),
    "type": Verb(
        takes_value=True,
        claims="enter type",
        needs="enter enters fill input put set type types write",
    ),
    "select": Verb(
        takes_value=True,
        claims="choose select",
        needs="choose chooses pick picks select selects set",
    ),
    "check": Verb(
        needs="check enable mark select switch tick turn", claims="check choose select tick"
    ),
    "uncheck": Verb(needs="deselect off uncheck untick", claims="deselect off uncheck untick"),
    "clear": Verb(needs="clear empty erase wipe", claims="clear empty erase wipe"),
}

CONDITIONS: dict[str, Verb] = {
    "visible": Verb(
        claims="available begin beginning begins contain containing contains end ending ends include includes including mention mentions start starting starts"
    ),
    "hidden": Verb(
        is_negative=True,
        claims="available begin beginning begins contain containing contains end ending ends include includes including mention mentions start starting starts",
    ),
    "enabled": Verb(
        needs="active available clickable clicked disabled enabled grayed greyed inactive unavailable usable",
        claims="active available clickable clicked disabled enabled grayed greyed inactive unavailable usable",
    ),
    "disabled": Verb(
        is_negative=True,
        needs="active available clickable clicked disabled enabled grayed greyed inactive unavailable usable",
        claims="active available clickable clicked disabled enabled grayed greyed inactive unavailable usable",
    ),
    "checked": Verb(
        needs="checked off on selected ticked unchecked unselected unticked",
        claims="checked selected ticked unchecked unselected unticked",
    ),
    "unchecked": Verb(
        is_negative=True,
        needs="checked off on selected ticked unchecked unselected unticked",
        claims="checked selected ticked unchecked unselected unticked",
    ),
    "has_value": Verb(takes_value=True, claims="selected unselected"),
    "not_has_value": Verb(takes_value=True, is_negative=True, claims="selected unselected"),
    "contains": Verb(
        takes_value=True,
        needs="contain containing contains include includes including mention mentions",
        claims="contain containing contains include includes including mention mentions",
    ),
    "not_contains": Verb(
        takes_value=True,
        is_negative=True,
        needs="contain containing contains include includes including mention mentions",
        claims="contain containing contains include includes including mention mentions",
    ),
    "empty": Verb(needs="blank empty filled", claims="blank empty filled"),
    "not_empty": Verb(is_negative=True, needs="blank empty filled", claims="blank empty filled"),
}

# The act verbs as a tuple, for membership tests and messages.
ACT_VERBS: tuple[str, ...] = get_args(ActVerb)

# Conditions about whether something is on the page. They need no single element.
PRESENCE_VERBS: frozenset[str] = frozenset({"visible", "hidden"})

# The one verb of an extract sentence: read the element's value or text.
ReadVerb = Literal["read"]

# Verbs that need a value.
VERBS_WITH_VALUE: frozenset[str] = frozenset(
    name for name, verb in {**ACTS, **CONDITIONS}.items() if verb.takes_value
)
