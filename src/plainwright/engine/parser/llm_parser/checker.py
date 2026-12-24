"""Check the model's readings of an instruction against what the author actually wrote."""

from __future__ import annotations

from plainwright.engine.parser.llm_parser.draft import (
    DraftElement,
    DraftInstruction,
    DraftParseResult,
)
from plainwright.engine.parser.models import Element, Instruction, ParseResult
from plainwright.engine.parser.verbs import VERBS_WITH_VALUE
from plainwright.errors import InstructionError


class DraftChecker:
    """Turns the model's readings into ``Instruction``s, or says exactly what is wrong.

    The model is allowed to read a sentence, but never to add to it. Every name it returns must
    be wording the author wrote, so a model that invents a label, "fixes" a typo or paraphrases
    is caught here, in code, and not discovered later as a click on the wrong thing.

    The rules for each reading:
      - the name and the control word of the target and of each scope must appear in the
        sentence. Case and spacing are ignored, because the page match ignores them too
      - the value must appear exactly, including case, because it is typed or selected as given
      - ``type``, ``select``, ``has_value`` and ``contains`` need a value, and no other verb
        may have one

    Authors are free to use quotation marks or not. If the model leaves the marks around a
    name, they are removed here: that is a mistake code can fix, so it costs no second call.

    With several readings, one that breaks a rule is rejected and the rest are kept. Only when
    every reading is invalid does the checker raise.
    """

    # Characters that wrap a name in the author's sentence but are not part of the name.
    _QUOTES = "\"'`\u2018\u2019\u201c\u201d"

    def check_result(self, raw: str, drafts: DraftParseResult) -> ParseResult:
        """Return the valid readings, best first. Raises ``InstructionError`` if none is valid."""
        valid: list[Instruction] = []
        rejected: list[str] = []
        for number, draft in enumerate(drafts.readings, start=1):
            try:
                instruction = self.check_instruction(raw, draft)
            except InstructionError as error:
                rejected.extend(f"reading {number}: {problem}" for problem in error.problems)
                continue
            if instruction not in valid:
                valid.append(instruction)
        if not valid:
            raise InstructionError(raw, rejected)
        return ParseResult(tuple(valid), tuple(rejected))

    def check_instruction(self, raw: str, draft: DraftInstruction) -> Instruction:
        """Return one reading as an instruction, or raise ``InstructionError`` listing the problems."""
        problems: list[str] = []
        sentence = self._fold(raw)
        target = self._clean(draft.target)
        scopes = [self._clean(scope) for scope in draft.scopes]

        self._check_element("target", target, sentence, problems)
        for scope in scopes:
            self._check_element("scope", scope, sentence, problems)
        self._check_value(raw, draft, problems)

        if problems:
            raise InstructionError(raw, problems)
        return Instruction(
            action=draft.action,
            target=self._to_element(target),
            scopes=tuple(self._to_element(scope) for scope in scopes),
            value=draft.value,
            source=raw,
        )

    def _clean(self, element: DraftElement) -> DraftElement:
        """Remove one pair of surrounding quotation marks from the name and the control word."""
        control = self._strip_quotes(element.control) if element.control is not None else None
        return element.model_copy(
            update={"text": self._strip_quotes(element.text), "control": control or None}
        )

    def _check_element(
        self, label: str, element: DraftElement, sentence: str, problems: list[str]
    ) -> None:
        """An element's name, and its control word if it has one, must be wording from the sentence."""
        self._check_name(label, element.text, sentence, problems)
        if element.control is not None:
            self._check_name(f"{label}'s control word", element.control, sentence, problems)

    def _check_name(self, label: str, text: str, sentence: str, problems: list[str]) -> None:
        """A name must be non-empty and wording from the sentence."""
        if not text.strip():
            problems.append(f"the {label} is empty.")
        elif self._fold(text) not in sentence:
            problems.append(
                f"the {label} {text!r} is not wording from the instruction. "
                "Copy it exactly, and do not invent or correct names."
            )

    @staticmethod
    def _to_element(draft: DraftElement) -> Element:
        """The checked draft element as the Element the rest of the pipeline uses."""
        return Element(draft.text, control=draft.control, partial=draft.partial)

    @staticmethod
    def _check_value(raw: str, draft: DraftInstruction, problems: list[str]) -> None:
        """The value must be present when the verb takes one, absent otherwise, and exact."""
        needs_value = draft.action in VERBS_WITH_VALUE
        if needs_value and not draft.value:
            problems.append(f"{draft.action} needs a value, and none was given.")
        elif not needs_value and draft.value is not None:
            problems.append(f"{draft.action} takes no value, but {draft.value!r} was given.")
        elif draft.value is not None and draft.value not in raw:
            problems.append(
                f"the value {draft.value!r} does not appear exactly in the instruction. "
                "Copy it exactly, including case."
            )

    @classmethod
    def _strip_quotes(cls, text: str) -> str:
        """Remove one pair of surrounding quotation marks, and the space just inside them."""
        stripped = text.strip()
        if len(stripped) >= 2 and stripped[0] in cls._QUOTES and stripped[-1] in cls._QUOTES:
            return stripped[1:-1].strip()
        return stripped

    @staticmethod
    def _fold(text: str) -> str:
        """Lower-case the text and collapse runs of whitespace, for a lenient name comparison."""
        return " ".join(text.split()).casefold()
