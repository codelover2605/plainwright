"""What an instruction can ask for: an action, a condition or a read.

Each verb is described once, by its effect and never by the words that ask for it. The prompt
is written from these tables, so to teach the model a verb, describe it better here. The
``Literal`` types give the model's schema, and a test keeps them and the tables in step.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, get_args


@dataclass(frozen=True)
class Verb:
    """One verb."""

    # What it does, or what it says is true, as the model is told.
    meaning: str
    # True when it needs a value: the text to type, the option, or what is expected.
    takes_value: bool = False


# The verbs that act on an element.
ActVerb = Literal["click", "type", "select", "check", "uncheck", "clear"]

# What a wait or an assert can ask of an element.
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

# The one verb of an extract sentence.
ReadVerb = Literal["read"]

# What the model answers when no verb does what the sentence asks.
Unsupported = Literal["unsupported"]

ACTS: dict[str, Verb] = {
    "click": Verb("press, open or follow something: a button, link, tab, menu item or card"),
    "type": Verb("replace what is in a field with the given text", takes_value=True),
    "select": Verb("choose the given option from a list or dropdown", takes_value=True),
    "check": Verb(
        "leave a checkbox, radio button or switch turned on, as when agreeing to something"
    ),
    "uncheck": Verb("leave a checkbox or switch turned off"),
    "clear": Verb("leave a field with nothing in it"),
}

CONDITIONS: dict[str, Verb] = {
    "visible": Verb("it is on the page for a person to see"),
    "hidden": Verb("it is not on the page, or no longer is"),
    "enabled": Verb("a control can be used: clicked, typed into or changed"),
    "disabled": Verb("a control cannot be used: not clicked, typed into or changed"),
    "checked": Verb("a checkbox, radio button or switch is on, as when something was agreed to"),
    "unchecked": Verb("a checkbox, radio button or switch is off"),
    "has_value": Verb("its value or text is exactly the given one", takes_value=True),
    "not_has_value": Verb("its value or text is anything but the given one", takes_value=True),
    "contains": Verb("the given text is part of its value or text", takes_value=True),
    "not_contains": Verb("the given text is no part of its value or text", takes_value=True),
    "empty": Verb("a field has nothing in it"),
    "not_empty": Verb("a field has something in it"),
}

READS: dict[str, Verb] = {"read": Verb("return the value or text of one element")}

# The act verbs as a tuple, for membership tests and messages.
ACT_VERBS: tuple[str, ...] = get_args(ActVerb)

# Conditions about whether something is on the page. They need no single element.
PRESENCE_VERBS: frozenset[str] = frozenset({"visible", "hidden"})

# Verbs that need a value.
VERBS_WITH_VALUE: frozenset[str] = frozenset(
    name for name, verb in {**ACTS, **CONDITIONS}.items() if verb.takes_value
)
