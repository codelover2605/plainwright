"""Check the model's readings of a sentence against what the author actually wrote."""

from __future__ import annotations

from plainwright.engine.parser.instruction import Element, Instruction, ParseResult
from plainwright.engine.parser.kinds import Kind
from plainwright.engine.parser.llm_parser.draft import (
    DraftAct,
    DraftElement,
    DraftInstruction,
    DraftParseResult,
)
from plainwright.engine.parser.llm_parser.sentence import Sentence
from plainwright.engine.parser.verbs import ACTS, VERBS
from plainwright.errors import InstructionError


class DraftChecker:
    """Turns the model's readings into ``Instruction``s, or says exactly what is wrong.

    The model decides what the sentence means. Code checks only facts, so a model that invents a
    label, "fixes" a typo or loses a word is caught here, and not discovered later as a click on
    the wrong thing. The rules for each reading:

      - every name and control word is in the sentence, as whole words
      - the value is in the sentence exactly, including case, and is there only when the verb
        takes one. It is not the same words as the target
      - there is a target, a destination or neither, as the verb needs
      - every word of the sentence is in some part of the reading (new readings only)
      - an action says which words asked for it

    A word for a kind of thing that the model ignored is put back, with no second call.

    With several readings, one that breaks a rule is rejected and the rest are kept. Only when
    every reading is invalid does the checker raise. A best reading of "unsupported" ends the
    step whatever the others say: a fallback must not do what the author did not ask for.
    """

    # Characters that wrap a name in the author's sentence but are not part of the name.
    _QUOTES = "\"'`\u2018\u2019\u201c\u201d"

    def check(self, raw: str, drafts: DraftParseResult) -> ParseResult:
        """The valid readings, best first. Raises ``InstructionError`` if none is valid."""
        kept, rejected = self._split_valid(raw, drafts)
        instructions = dict.fromkeys(instruction for _, instruction in kept)
        return ParseResult(tuple(instructions), tuple(rejected))

    def valid_drafts(self, raw: str, drafts: DraftParseResult) -> list[DraftInstruction]:
        """The drafts that pass, best first, to be saved. Raises as ``check`` does."""
        return [draft for draft, _ in self._split_valid(raw, drafts)[0]]

    def check_saved(self, raw: str, drafts: DraftParseResult) -> ParseResult:
        """Saved readings as instructions. Their words were accounted for when they were new."""
        self._refuse_unsupported(raw, drafts)
        return ParseResult(
            tuple(self._instruction(raw, draft, is_new=False) for draft in drafts.readings)
        )

    @staticmethod
    def _refuse_unsupported(raw: str, drafts: DraftParseResult) -> None:
        """Raise ``InstructionError`` with the model's reason when it says no verb fits."""
        best = drafts.readings[0]
        if best.action == "unsupported":
            raise InstructionError(raw, [f"not supported: {best.reason or 'no action does this.'}"])

    def _split_valid(
        self, raw: str, drafts: DraftParseResult
    ) -> tuple[list[tuple[DraftInstruction, Instruction]], list[str]]:
        """The drafts that pass, each with its instruction, and what is wrong with the rest."""
        self._refuse_unsupported(raw, drafts)
        kept: list[tuple[DraftInstruction, Instruction]] = []
        rejected: list[str] = []
        for number, draft in enumerate(drafts.readings, start=1):
            try:
                kept.append((draft, self._instruction(raw, draft, is_new=True)))
            except InstructionError as error:
                rejected.extend(f"reading {number}: {problem}" for problem in error.problems)
        if not kept:
            raise InstructionError(raw, rejected)
        return kept, rejected

    def _instruction(self, raw: str, draft: DraftInstruction, *, is_new: bool) -> Instruction:
        """One reading as an instruction. Raises ``InstructionError`` listing every problem."""
        problems = self._shape_problems(draft)
        if problems:
            raise InstructionError(raw, problems)
        sentence = Sentence(raw)
        destination = draft.destination if isinstance(draft, DraftAct) else None
        named = [("target", draft.target), ("destination", destination)]
        named += [("scope", scope) for scope in draft.scopes]
        labels = [label for label, element in named if element]
        elements = [self._clean(element) for _, element in named if element]
        elements, ignored = self._with_kinds(elements, draft.ignored, sentence)

        for label, element in zip(labels, elements, strict=True):
            problems += self._element_problems(label, element, sentence)
        target = elements[0] if draft.target else None
        problems += self._value_problems(draft, target, sentence)
        if is_new:
            problems += self._word_problems(draft, elements, sentence)
        if problems:
            raise InstructionError(raw, problems)
        parts = [self._element(element) for element in elements]
        return Instruction(
            action=draft.action,
            target=parts[0] if target else None,
            destination=parts[1] if destination else None,
            scopes=tuple(parts[len(parts) - len(draft.scopes) :]),
            value=draft.value,
            source=raw,
            asked_by=tuple(draft.asked_by),
            ignored=tuple(ignored),
        )

    @staticmethod
    def _shape_problems(draft: DraftInstruction) -> list[str]:
        """The verb must have the elements it needs, and no others."""
        name, verb = draft.action, VERBS.get(draft.action)
        if verb is None or (draft.target is None and verb.target == "needed"):
            return ["it names no action and target."]
        problems = []
        if draft.target and verb.target == "none":
            problems.append(f"{name} is done to the whole page, so target must be null.")
        if draft.scopes and draft.target is None:
            problems.append("a scope needs a target inside it.")
        has_destination = isinstance(draft, DraftAct) and draft.destination is not None
        if verb.takes_destination and not has_destination:
            problems.append(f"{name} needs a destination, and none was given.")
        if has_destination and not verb.takes_destination:
            problems.append(f"{name} takes no destination.")
        return problems

    @staticmethod
    def _with_kinds(
        elements: list[DraftElement], ignored: list[str], sentence: Sentence
    ) -> tuple[list[DraftElement], list[str]]:
        """The elements with any kind word the model ignored put back, and what is still ignored.

        "the Save button" read without "button" could click a link called Save. Only a word the
        page can be checked for, written right beside the name, is put back.
        """
        left = [word for text in ignored for word in text.casefold().split()]
        kinds = [word for word in left if Kind.named(word, acting=True)]
        whole = list(elements)
        # After every name first: in "the Login dialog Save button", "dialog" belongs to Login.
        for words_beside in (sentence.words_after, sentence.words_before):
            for position, element in enumerate(whole):
                if element.control or not element.text:
                    continue
                for word in words_beside(element.text):
                    if word in kinds:
                        whole[position] = element.model_copy(update={"control": word})
                        kinds.remove(word)
                        left.remove(word)
                        break
        return whole, left

    @staticmethod
    def _element_problems(label: str, element: DraftElement, sentence: Sentence) -> list[str]:
        """An element's name, and its control word if it has one, must be in the sentence."""
        problems = []
        if not element.text:
            problems.append(f"the {label} is empty.")
        elif not sentence.has_name(element.text, fragment=element.partial):
            problems.append(
                f"the {label} {element.text!r} is not wording from the instruction. "
                "Copy it exactly, and do not invent or correct names."
            )
        if element.control and not sentence.has_name(element.control):
            problems.append(
                f"the {label}'s control word {element.control!r} is not wording from the "
                "instruction."
            )
        return problems

    @staticmethod
    def _value_problems(
        draft: DraftInstruction, target: DraftElement | None, sentence: Sentence
    ) -> list[str]:
        """The value must be there when the verb takes one, absent otherwise, and exact."""
        verb, value = draft.action, draft.value
        if not VERBS[verb].takes_value:
            return [] if value is None else [f"{verb} takes no value, but {value!r} was given."]
        if not value:
            return [f"{verb} needs a value, and none was given."]
        if not sentence.has_value(value):
            problem = f"the value {value!r} does not appear exactly in the instruction."
            return [f"{problem} Copy it exactly, including case."]
        if target and not target.partial and not sentence.has_both(target.text, value):
            return [f"the value {value!r} and the target {target.text!r} are the same words."]
        return []

    @staticmethod
    def _word_problems(
        draft: DraftInstruction, elements: list[DraftElement], sentence: Sentence
    ) -> list[str]:
        """Every word of the sentence must be in the reading, and none made up."""
        problems = []
        if draft.action in ACTS and not draft.asked_by:
            problems.append(f"asked_by is empty: nothing in the sentence asks for {draft.action}.")
        invented = sentence.unwritten([*draft.asked_by, *draft.ignored])
        if invented:
            problems.append(f"{' '.join(invented)!r} is not wording from the instruction.")
        parts = [element.text for element in elements]
        parts += [element.control for element in elements if element.control]
        parts += [draft.value] if draft.value else []
        missing = sentence.unaccounted(parts, draft.asked_by, draft.ignored)
        if missing:
            problems.append(
                f"these words are in no part of the reading: {', '.join(map(repr, missing))}. "
                "List them in ignored only if they change nothing about what is asked. If they "
                "do and no action allows for them, answer unsupported."
            )
        return problems

    @classmethod
    def _clean(cls, element: DraftElement) -> DraftElement:
        """Remove quotation marks left around the name and the control word."""
        control = cls._strip_quotes(element.control or "")
        return element.model_copy(
            update={"text": cls._strip_quotes(element.text), "control": control or None}
        )

    @classmethod
    def _strip_quotes(cls, text: str) -> str:
        """Remove one pair of surrounding quotation marks, and the space just inside them."""
        stripped = text.strip()
        if len(stripped) >= 2 and stripped[0] in cls._QUOTES and stripped[-1] in cls._QUOTES:
            return stripped[1:-1].strip()
        return stripped

    @staticmethod
    def _element(draft: DraftElement) -> Element:
        """The checked draft element as the Element the rest of the pipeline uses."""
        return Element(draft.text, control=draft.control, partial=draft.partial)
