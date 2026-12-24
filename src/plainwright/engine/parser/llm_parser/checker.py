"""Check the model's readings of an instruction against what the author actually wrote."""

from __future__ import annotations

import re

from plainwright.engine.parser.llm_parser.coverage import (
    ACT_COVERAGE,
    SentenceCoverage,
    Vocabulary,
)
from plainwright.engine.parser.llm_parser.draft import (
    DraftElement,
    DraftInstruction,
    DraftParseResult,
)
from plainwright.engine.parser.llm_parser.word_order import WordOrder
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
        sentence, as whole words: "C" is not a name in "click C#". Case and runs of spaces are
        ignored, because the page match ignores them too
      - the value must appear exactly, including case, because it is typed or selected as given
      - ``type``, ``select``, ``has_value`` and ``contains`` need a value, and no other verb
        may have one
      - "the page", "the screen" and "a message" are not scopes, so they are removed
      - a scope must be introduced by a word such as "within", or followed by a kind of
        container such as "row", so that "not" or "double" cannot pose as one
      - a control word must be a word for a kind of thing, never "not" or "next to Alice".
        One written straight after a name is added when the model left it out
      - the value and the target must not be the wrong way round (``WordOrder``)
      - a name is partial only when the sentence says so about that name, such as
        "containing 'Ord'"
      - a word that picks by position, such as "2nd" or "last", must be part of a name
      - nothing the sentence says may be lost or changed (``SentenceCoverage``)

    Authors are free to use quotation marks or not. If the model leaves the marks around a
    name, they are removed here: that is a mistake code can fix, so it costs no second call.

    These are two kinds of finding. A hard rule broken means the reading is never used. A doubt
    is what the word check objects to, or a word it ignored: ``check_result`` rejects a doubtful
    reading, and ``review`` hands the doubts to a person instead.

    With several readings, one that breaks a rule is rejected and the rest are kept. Only when
    every reading is invalid does the checker raise.
    """

    # Comparisons no verb can express, such as "!=" and ">". Read without them, "Total > 5"
    # would become "Total is 5".
    _COMPARISON = re.compile(r"!=|>=|<=|==|\u2260|\u2265|\u2264|(?<!\S)[<>=](?!\S)")

    # Characters that wrap a name in the author's sentence but are not part of the name.
    _QUOTES = "\"'`\u2018\u2019\u201c\u201d"

    # Scopes that only mean "here" or name what is being looked for, so they narrow nothing.
    _NOT_REGIONS = frozenset({"message", "page", "screen", "text"})

    # What comes before a region's name, as in "within the Login dialog".
    _INTRODUCES_SCOPE = (
        r"\b(at|for|from|in|inside|of|on|under|within)\s+((a|an|my|our|the|this)\s+)?"
    )

    # Words that say a name is only a fragment.
    _PARTIAL_CUES = (
        r"\b(contain|containing|contains|start|starting|starts|begin|"
        r"beginning|begins|end|ending|ends|like|partial)\b"
    )

    # What may stand between such a word and the fragment, as in "starting with the text".
    _BEFORE_FRAGMENT = r"\s+((a|an|in|of|text|the|with|word|words)\s+)*[\"'\u2018\u201c]?"

    # Words that follow a name without saying what kind of thing it is.
    _NOT_KINDS = frozenset({"message", "page", "screen", "text"})

    # Which words a sentence of this kind may use outside its names and value.
    _coverage: SentenceCoverage
    # Tells a swapped value and target.
    _order: WordOrder

    def __init__(self, coverage: SentenceCoverage = ACT_COVERAGE) -> None:
        """Check sentences of the kind ``coverage`` describes."""
        self._coverage = coverage
        self._order = WordOrder(is_condition=coverage.is_condition, kinds=Vocabulary.KINDS)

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
        """One reading as an instruction. Raises ``InstructionError`` on a problem or a doubt."""
        instruction, doubts = self.assess(raw, draft)
        if doubts:
            raise InstructionError(raw, doubts)
        return instruction

    def review(
        self, raw: str, drafts: DraftParseResult
    ) -> tuple[list[DraftInstruction], list[str]]:
        """The readings worth saving, and why a person must look before they run.

        When some reading raises no doubt, only such readings are kept and the list is empty.
        Otherwise every reading that passes the hard rules is kept, with its doubts. Raises
        ``InstructionError`` when none passes them.
        """
        clean: list[DraftInstruction] = []
        doubtful: list[DraftInstruction] = []
        reasons: list[str] = []
        rejected: list[str] = []
        for number, draft in enumerate(drafts.readings, start=1):
            try:
                instruction, doubts = self.assess(raw, draft)
            except InstructionError as error:
                rejected.extend(f"reading {number}: {problem}" for problem in error.problems)
                continue
            doubts = doubts + [f"the word {word!r} is ignored" for word in instruction.ignored]
            if doubts:
                doubtful.append(draft)
                reasons.extend(doubts)
            else:
                clean.append(draft)
        if clean:
            return clean, []
        if not doubtful:
            raise InstructionError(raw, rejected)
        return doubtful, list(dict.fromkeys(reasons))

    def accept(self, raw: str, drafts: DraftParseResult) -> ParseResult:
        """Saved readings as instructions: hard rules only, their doubts already dealt with."""
        readings = tuple(self.assess(raw, draft)[0] for draft in drafts.readings)
        return ParseResult(readings)

    def assess(self, raw: str, draft: DraftInstruction) -> tuple[Instruction, list[str]]:
        """One reading as an instruction, with what the word check doubts about it.

        Raises ``InstructionError``, listing the problems, when a hard rule is broken.
        """
        problems: list[str] = []
        sentence = self._fold(raw)
        target = self._with_kind(self._clean(draft.target), sentence)
        scopes = [self._with_kind(self._clean(scope), sentence) for scope in draft.scopes]
        # "on the page" means here, so it is not a region to look inside.
        scopes = [scope for scope in scopes if scope.text.casefold() not in self._NOT_REGIONS]

        self._check_element("target", target, sentence, problems)
        for scope in scopes:
            self._check_element("scope", scope, sentence, problems)
            if self._fold(scope.text) in sentence:
                self._check_introduced(scope.text, sentence, problems)
        self._check_value(raw, draft, problems)
        self._check_comparisons(sentence, [target, *scopes], draft.value, problems)
        if draft.value and self._order.is_swapped(
            sentence, self._fold(target.text), self._fold(draft.value)
        ):
            problems.append(
                f"the value {draft.value!r} and the target {target.text!r} are the wrong way round."
            )
        doubts: list[str] = []
        ignored: tuple[str, ...] = ()
        if not problems:
            elements = [target, *scopes]
            names = [element.text for element in elements]
            names += [element.control for element in elements if element.control]
            report = self._coverage.check(raw, draft.action, names, draft.value)
            problems += report.refusals
            doubts += report.problems
            ignored = report.ignored

        if problems:
            raise InstructionError(raw, problems)
        instruction = Instruction(
            action=draft.action,
            target=self._to_element(target, sentence),
            scopes=tuple(self._to_element(scope, sentence) for scope in scopes),
            value=draft.value,
            source=raw,
            ignored=ignored,
        )
        return instruction, doubts

    def _clean(self, element: DraftElement) -> DraftElement:
        """Remove one pair of surrounding quotation marks from the name and the control word."""
        control = self._strip_quotes(element.control) if element.control is not None else None
        return element.model_copy(
            update={"text": self._strip_quotes(element.text), "control": control or None}
        )

    def _with_kind(self, element: DraftElement, sentence: str) -> DraftElement:
        """Add the kind of thing written straight after the name, when the model left it out.

        "click the Save button" read without "button" would click a link called Save.
        """
        if element.control is not None or not element.text.strip():
            return element
        name = re.escape(self._fold(element.text))
        found = re.search(rf"(?<![\w-]){name}(?![\w-])[\"'\u2019\u201d]?", sentence)
        if not found:
            return element
        kinds: list[str] = []
        for word in sentence[found.end() :].split():
            bare = word.rstrip(".,;:!?").replace("-", "")
            if bare not in Vocabulary.KINDS or bare in self._NOT_KINDS:
                break
            kinds.append(word.rstrip(".,;:!?"))
            if word != word.rstrip(".,;:!?"):
                break
        return element.model_copy(update={"control": " ".join(kinds) or None})

    def _check_element(
        self, label: str, element: DraftElement, sentence: str, problems: list[str]
    ) -> None:
        """An element's name, and its control word if it has one, must be wording from the sentence."""
        fragment = element.partial and self._is_called_partial(element.text, sentence)
        self._check_name(label, element.text, sentence, problems, fragment=fragment)
        if element.control is None:
            return
        self._check_name(f"{label}'s control word", element.control, sentence, problems)
        others = [
            word
            for word in element.control.casefold().split()
            if word.replace("-", "") not in Vocabulary.KINDS
        ]
        if others:
            problems.append(
                f"the {label}'s control word {element.control!r} is not a kind of thing."
            )

    def _check_name(
        self,
        label: str,
        text: str,
        sentence: str,
        problems: list[str],
        *,
        fragment: bool = False,
    ) -> None:
        """A name must be non-empty and whole words from the sentence, unless a ``fragment``."""
        if not text.strip():
            problems.append(f"the {label} is empty.")
        elif not self._is_written(self._fold(text), sentence, fragment=fragment):
            problems.append(
                f"the {label} {text!r} is not wording from the instruction. "
                "Copy it exactly, and do not invent or correct names."
            )

    def _check_comparisons(
        self,
        sentence: str,
        elements: list[DraftElement],
        value: str | None,
        problems: list[str],
    ) -> None:
        """A comparison sign outside the names and the value asks for something no verb does."""
        rest = sentence
        for written in [value or "", *(element.text for element in elements)]:
            if written:
                rest = rest.replace(self._fold(written), " ")
        found = self._COMPARISON.search(rest)
        if found:
            problems.append(f"comparing with {found[0]!r} is not supported.")

    def _check_introduced(self, scope: str, sentence: str, problems: list[str]) -> None:
        """The sentence must present the scope's words as a region."""
        name = re.escape(self._fold(scope))
        quote = "[\"'\u2018\u2019\u201c\u201d]?"
        containers = "|".join(sorted(Vocabulary.CONTAINERS))
        # "within the section containing Alice" introduces Alice.
        described = rf"(({'|'.join(sorted(Vocabulary.KINDS))})\s+)?"
        fragment = rf"(({self._PARTIAL_CUES})\s+)?"
        before = rf"{self._INTRODUCES_SCOPE}{described}{fragment}{quote}{name}(?!\w)"
        after = rf"(?<!\w){name}{quote}\s+({containers})\b"
        if not re.search(before, sentence) and not re.search(after, sentence):
            problems.append(
                f"the sentence does not present {scope!r} as a region. Words such as "
                "within or in introduce one."
            )

    def _is_called_partial(self, name: str, sentence: str) -> bool:
        """True when the sentence says this name is only a fragment."""
        written = re.escape(self._fold(name))
        return bool(re.search(self._PARTIAL_CUES + self._BEFORE_FRAGMENT + written, sentence))

    @staticmethod
    def _is_written(name: str, sentence: str, *, fragment: bool) -> bool:
        """True when the name is in the sentence and, unless a fragment, is not cut out of a word."""
        if fragment:
            return name in sentence
        pattern = rf"(?<![\w\-+#]){re.escape(name)}(?![\w\-+#%])"
        return re.search(pattern, sentence) is not None

    def _to_element(self, draft: DraftElement, sentence: str) -> Element:
        """The checked draft element as the Element the rest of the pipeline uses."""
        partial = draft.partial and self._is_called_partial(draft.text, sentence)
        return Element(draft.text, control=draft.control, partial=partial)

    @staticmethod
    def _check_value(raw: str, draft: DraftInstruction, problems: list[str]) -> None:
        """The value must be present when the verb takes one, absent otherwise, and exact."""
        needs_value = draft.action in VERBS_WITH_VALUE
        if needs_value and not draft.value:
            problems.append(f"{draft.action} needs a value, and none was given.")
        elif not needs_value and draft.value is not None:
            problems.append(f"{draft.action} takes no value, but {draft.value!r} was given.")
        elif draft.value is not None and not DraftChecker._is_whole_in(draft.value, raw):
            problems.append(
                f"the value {draft.value!r} does not appear exactly in the instruction. "
                "Copy it exactly, including case."
            )

    @staticmethod
    def _is_whole_in(value: str, raw: str) -> bool:
        """True when the value is written in the sentence and not cut out of something longer.

        "5" is not a value of "Balance is -5" or of "Total is £5".
        """
        pattern = rf"(?<![\w\-+\u00a3$\u20ac.,]){re.escape(value)}(?![\w%]|[.,]\d)"
        return re.search(pattern, raw) is not None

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
