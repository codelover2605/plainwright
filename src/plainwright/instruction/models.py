"""What the instruction parser hands to the rest of the pipeline.

The parser itself comes later; these models are the contract it will fill.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Term:
    """A quoted name from the instruction."""

    # The words the author wrote, such as "First Name".
    text: str
    # The control word from wording like "Login button". Matching ignores it, because authors
    # and pages do not always use the same words. The stage that chooses among candidates
    # reads it, with the real roles in front of it.
    control: str | None = None
    # True when the text is a stable fragment of a name that changes between runs.
    partial: bool = False


@dataclass(frozen=True)
class Instruction:
    """``type "Value" in "First Name" within "Individual 1" within "Applicant Details"``."""

    # The verb: click, type, select, check.
    action: str
    # The element to act on.
    target: Term
    # Regions the target must sit in, inner first: each one labels a region that contains
    # the one before it.
    scopes: tuple[Term, ...] = ()
    # The text to type or the option to select, when the action takes one.
    value: str | None = None
