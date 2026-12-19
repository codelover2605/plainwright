"""The verbs an instruction may start with."""

from __future__ import annotations

from typing import Literal, get_args

# The verbs that act on an element. The single source for the parser's schema and its checks.
ActVerb = Literal["click", "type", "select", "check"]

# The same verbs as a tuple, for membership tests and messages.
ACT_VERBS: tuple[str, ...] = get_args(ActVerb)

# Verbs that need a value: the text to type or the option to select.
VERBS_WITH_VALUE: frozenset[str] = frozenset({"type", "select"})
