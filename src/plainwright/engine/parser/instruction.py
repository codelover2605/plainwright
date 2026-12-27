"""What the instruction parser hands to the rest of the pipeline."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class Element:
    """Something on the page the author named: the element to act on, or a region around it."""

    # The words the author wrote, such as "First Name" or "Applicant Details".
    text: str
    # The author's word for the kind of thing it is, from wording like "Login button" or
    # "Login dialog". See kinds.py for the words that the page is checked for. Any other is only
    # read by the stage that chooses among candidates.
    control: str | None = None
    # True when the text is a stable fragment of a name that changes between runs.
    partial: bool = False

    @property
    def described(self) -> str:
        """The element in words, such as ``button "Save"``. ``MeaningReader`` reads it back."""
        kind = f"{self.control} " if self.control else ""
        part = " (part of the name)" if self.partial else ""
        return kind + json.dumps(self.text, ensure_ascii=False) + part


@dataclass(frozen=True)
class Instruction:
    """``type "Ada" into "First Name" within "Individual 1" within "Applicant Details"``."""

    # What is asked: an action (click), a condition (enabled) or a read. See verbs.py.
    action: str
    # The element to act on. None only for an action on the whole page, such as scrolling.
    target: Element | None
    # The regions the target must sit inside, in any order. The resolver finds each one around
    # the target and arranges them by their real nesting on the page.
    scopes: tuple[Element, ...] = ()
    # The text to type, the option to select or the expected value, when the verb takes one.
    value: str | None = None
    # The second element, for an action that ends on one, such as a drag.
    destination: Element | None = None
    # The sentence the author wrote, so a later stage can read the intent as worded. It is left
    # out of comparisons: two readings with the same parts are the same instruction.
    source: str = field(default="", compare=False)
    # The words that ask for the action. For a saved reading, which does not say, every phrase
    # that is in no other part.
    asked_by: tuple[str, ...] = field(default=(), compare=False)
    # The words that change nothing. For a saved reading, every word that is in no other part.
    ignored: tuple[str, ...] = field(default=(), compare=False)

    @property
    def described(self) -> str:
        """The instruction in words, such as ``has value "Paid" in "Status"``.

        Errors show it and the cache saves it. ``MeaningReader`` reads it back.
        """
        text = self.action.replace("_", " ")
        if self.value is not None:
            text += f" {json.dumps(self.value, ensure_ascii=False)}"
        if self.target:
            text += " in " if self.value is not None else " "
            text += self.target.described
        if self.destination:
            text += f" to {self.destination.described}"
        for scope in self.scopes:
            text += f" within {scope.described}"
        return text


@dataclass(frozen=True)
class ParseResult:
    """The ways one sentence may be read, best first.

    Free-form wording can be read more than one way: "save changes button in billing" may name
    "save changes" or just "save". The resolver tries the readings in order and uses the first
    whose target is found on the page. A later reading is a fallback for "nothing found", never
    a way to choose between several matches.
    """

    # Every valid reading, best first. Never empty.
    instructions: tuple[Instruction, ...]
    # Why any reading the model offered was rejected, for the step trace.
    rejected: tuple[str, ...] = ()
    # What the page has called the best reading's target, when it did not use the author's words.
    found_as: tuple[Element, ...] = ()

    @property
    def best(self) -> Instruction:
        """The reading the model thought most likely."""
        return self.instructions[0]


class InstructionParser(Protocol):
    """Anything that turns a sentence into ranked readings."""

    async def parse(self, text: str) -> ParseResult:
        """Read the sentence, or raise a ``PlainwrightError``."""
        ...
