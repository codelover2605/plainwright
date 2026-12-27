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
    # Whether it is done to an element. "none" is for what is done to the whole page.
    target: Literal["needed", "optional", "none"] = "needed"
    # True when it also needs a second element, to end on.
    takes_destination: bool = False
    # True when it can be done to plain text, and not only to a control.
    works_on_text: bool = False
    # True when it changes what a control holds, which a piece of text cannot do.
    changes_control: bool = False


# The verbs that act on an element or on the page.
ActVerb = Literal[
    "click",
    "double_click",
    "right_click",
    "hover",
    "drag",
    "type",
    "append",
    "clear",
    "press",
    "select",
    "check",
    "uncheck",
    "upload",
    "scroll_to",
    "scroll",
    "navigate",
    "reload",
    "go_back",
    "go_forward",
]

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
    "double_click": Verb("click something twice, quickly", works_on_text=True),
    "right_click": Verb(
        "click something with the right button, to open its context menu", works_on_text=True
    ),
    "hover": Verb("leave the mouse pointer over something", works_on_text=True),
    "drag": Verb(
        "drag the target and drop it on the destination",
        takes_destination=True,
        works_on_text=True,
    ),
    "type": Verb(
        "replace what is in a field with the given text", takes_value=True, changes_control=True
    ),
    "append": Verb(
        "add the given text to the end of what a field holds",
        takes_value=True,
        changes_control=True,
    ),
    "clear": Verb("leave a field with nothing in it", changes_control=True),
    "press": Verb(
        "press the given key of the keyboard, such as Enter or Ctrl+S. The target is the element "
        "it is pressed in, or null when none is named",
        takes_value=True,
        target="optional",
    ),
    "select": Verb(
        "choose the given option from a list or dropdown", takes_value=True, changes_control=True
    ),
    "check": Verb(
        "leave a checkbox, radio button or switch turned on, as when agreeing to something",
        changes_control=True,
    ),
    "uncheck": Verb("leave a checkbox or switch turned off", changes_control=True),
    "upload": Verb("give the file at the given path to a file field or button", takes_value=True),
    "scroll_to": Verb("scroll until the target can be seen", works_on_text=True),
    "scroll": Verb(
        "scroll the page itself: the value is the word up, down, top or bottom",
        takes_value=True,
        target="none",
    ),
    "navigate": Verb(
        "open the given web address, such as https://example.com or /login",
        takes_value=True,
        target="none",
    ),
    "reload": Verb("load the whole page again", target="none"),
    "go_back": Verb("return to the previous page of the browser's history", target="none"),
    "go_forward": Verb("undo going back in the browser's history", target="none"),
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

# Every verb there is.
VERBS: dict[str, Verb] = {**ACTS, **CONDITIONS, **READS}
