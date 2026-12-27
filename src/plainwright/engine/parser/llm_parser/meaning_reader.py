"""Read back the line that says what a sentence means."""

from __future__ import annotations

import json
from typing import Any

from plainwright.engine.parser.verbs import VERBS


class MeaningReader:
    """Reads what ``Instruction.described`` writes, from left to right.

    ``type "Ada" in field "First Name" within "Applicant 1"`` is a verb, its value if it takes
    one, then the elements. Everything the author wrote is in quotation marks, so a name such as
    "Sign in" cannot be taken for one of the words between them.
    """

    # What marks a name that is only part of the one on the page.
    PART = " (part of the name)"

    # The line.
    _line: str
    # What has not been read yet.
    _rest: str

    def __init__(self, line: str) -> None:
        """Read ``line``."""
        self._line = line
        self._rest = line

    def instruction(self) -> dict[str, Any]:
        """The parts of a whole reading, named as in ``DraftInstruction``.

        Raises ``ValueError`` when the line does not say one thing clearly.
        """
        action = self._action()
        found: dict[str, Any] = {"action": action, "target": None, "scopes": []}
        if VERBS[action].takes_value:
            self._expect(" ")
            found["value"] = self._text()
            if self._skip(" in "):
                found["target"] = self._element()
        elif self._skip(" "):
            found["target"] = self._element()
        if self._skip(" to "):
            found["destination"] = self._element()
        while self._skip(" within "):
            found["scopes"].append(self._element())
        self._finish()
        return found

    def element(self) -> dict[str, Any]:
        """The parts of one element, such as ``button "Save"``. Raises ``ValueError``."""
        found = self._element()
        self._finish()
        return found

    def _action(self) -> str:
        """The verb at the start. The longest that fits, so "scroll to" is not "scroll"."""
        for action in sorted(VERBS, key=len, reverse=True):
            words = action.replace("_", " ")
            if self._rest == words or self._rest.startswith(f"{words} "):
                self._rest = self._rest[len(words) :]
                return action
        raise self._unclear("a known action or condition")

    def _element(self) -> dict[str, Any]:
        """A kind, if there is one, then a name."""
        kind, quote, _ = self._rest.partition('"')
        if not quote or (kind and not kind.endswith(" ")):
            raise self._unclear("a name in quotation marks")
        self._rest = self._rest[len(kind) :]
        text = self._text()
        return {"text": text, "control": kind.strip() or None, "partial": self._skip(self.PART)}

    def _text(self) -> str:
        """Something in quotation marks."""
        try:
            text, end = json.JSONDecoder().raw_decode(self._rest)
        except json.JSONDecodeError as error:
            raise self._unclear("text in quotation marks") from error
        if not isinstance(text, str):
            raise self._unclear("text in quotation marks")
        self._rest = self._rest[end:]
        return text

    def _skip(self, words: str) -> bool:
        """Pass over these words, if they are next."""
        if not self._rest.startswith(words):
            return False
        self._rest = self._rest[len(words) :]
        return True

    def _expect(self, words: str) -> None:
        """Pass over these words, which must be next."""
        if not self._skip(words):
            raise self._unclear("a value")

    def _finish(self) -> None:
        """Nothing may be left."""
        if self._rest:
            raise self._unclear("nothing more")

    def _unclear(self, wanted: str) -> ValueError:
        """The error for a line that goes on differently from what is ``wanted``."""
        return ValueError(f"{self._line!r}: expected {wanted} at {self._rest!r}")
