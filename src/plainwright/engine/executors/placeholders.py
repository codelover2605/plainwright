"""Values kept out of the sentence, written as ``{name}`` and filled in by code.

A secret then never reaches the model or the log, and a sentence with a changing value, such as
an order number, stays the same from run to run.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace

from plainwright.engine.parser import Element, Instruction, ParseResult
from plainwright.errors import InstructionError


class Placeholders:
    """The values one step was given, and where its sentence asks for them."""

    # A placeholder, such as {password}.
    _PATTERN = re.compile(r"\{(\w+)\}")
    # A shorter value is left in the log: replacing every "1" would garble the line.
    _SHORTEST_HIDDEN = 3

    # The value for each placeholder name.
    _values: Mapping[str, str]

    def __init__(self, values: Mapping[str, str] | None) -> None:
        """Fill with ``values``."""
        self._values = values or {}

    def check(self, sentence: str, parsed: ParseResult) -> None:
        """Raise ``InstructionError`` unless every value is used and every placeholder has one.

        A placeholder left as written would be typed literally, and "is not {name}" would be
        true of anything.
        """
        unused = [name for name in self._values if f"{{{name}}}" not in sentence]
        if unused:
            raise InstructionError(sentence, [f"values has {unused}, not found as {{name}}."])
        unfilled = [
            name
            for instruction in parsed.instructions
            for text in self._texts(instruction)
            for name in self._PATTERN.findall(text)
            if name not in self._values
        ]
        if unfilled:
            names = list(dict.fromkeys(unfilled))
            raise InstructionError(sentence, [f"no value was given for {names} in values=."])

    def fill_names(self, parsed: ParseResult) -> ParseResult:
        """The readings with the target and scopes filled, ready to be looked for."""
        readings = tuple(
            replace(
                instruction,
                target=self._element(instruction.target),
                destination=self._element(instruction.destination),
                scopes=tuple(self._element(scope) for scope in instruction.scopes),
            )
            for instruction in parsed.instructions
        )
        return replace(parsed, instructions=readings)

    def fill_value(self, instruction: Instruction) -> Instruction:
        """The instruction with its value filled. Do this only where no model will see it."""
        if instruction.value is None:
            return instruction
        return replace(instruction, value=self._fill(instruction.value))

    def hide(self, text: str) -> str:
        """The text with each value put back as its placeholder, for the log."""
        for name, value in self._values.items():
            if len(value) >= self._SHORTEST_HIDDEN:
                text = text.replace(value, f"{{{name}}}")
        return text

    def _element(self, element: Element | None) -> Element | None:
        """The element, if there is one, with its name filled."""
        return element and replace(element, text=self._fill(element.text))

    def _fill(self, text: str) -> str:
        """The text with every placeholder replaced by its value."""
        return self._PATTERN.sub(lambda match: self._values[match[1]], text)

    @staticmethod
    def _texts(instruction: Instruction) -> list[str]:
        """Every part of a reading that may hold a placeholder."""
        elements = [instruction.target, instruction.destination, *instruction.scopes]
        return [*(element.text for element in elements if element), instruction.value or ""]
