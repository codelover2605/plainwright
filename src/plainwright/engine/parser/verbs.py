"""What an instruction can ask for: an action, a condition or a read."""

from __future__ import annotations

from typing import Literal, get_args

# The verbs that act on an element. The single source for the parser's schema and its checks.
ActVerb = Literal["click", "type", "select", "check", "uncheck", "clear"]

# The same verbs as a tuple, for membership tests and messages.
ACT_VERBS: tuple[str, ...] = get_args(ActVerb)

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

# Conditions about whether something is on the page. They need no single element.
PRESENCE_VERBS: frozenset[str] = frozenset({"visible", "hidden"})

# Conditions that say something is not so.
NEGATIVE_VERBS: frozenset[str] = frozenset(
    {"hidden", "disabled", "unchecked", "not_has_value", "not_contains", "not_empty"}
)

# The one verb of an extract sentence: read the element's value or text.
ReadVerb = Literal["read"]

# Verbs that need a value: the text to type, the option to select, or what is expected.
VERBS_WITH_VALUE: frozenset[str] = frozenset(
    {"type", "select", "has_value", "not_has_value", "contains", "not_contains"}
)
