"""Make sure a reading does not lose or change what the author wrote.

A model may drop "within Login", "2nd", "next to Alice" or "not", or read "close" as "click",
and what is left still looks like a good reading of a different step. These checks refuse such a
reading. An act must use a word that asks for its verb, and in a condition every word after the
target's name must be understood. Other words that cannot change which element is meant, such as
"blue", are ignored and reported.
"""

from __future__ import annotations

import itertools
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from plainwright.engine.parser.kinds import KINDS as KIND_TABLE
from plainwright.engine.parser.verbs import ACTS, CONDITIONS, Verb


@dataclass(frozen=True)
class CoverageReport:
    """What the check found in one reading."""

    # Why the reading cannot be used. Empty when it can.
    problems: tuple[str, ...]
    # Words that were not part of the reading and were judged harmless.
    ignored: tuple[str, ...]
    # Why no reading of this sentence can ever be used. No person can approve past these.
    refusals: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Word:
    """One word of the sentence."""

    # The word, lower-cased.
    text: str
    # True when the author wrote it with a capital letter after the start of the sentence.
    is_capitalised: bool
    # True when the author put it in quotation marks.
    is_quoted: bool


class Vocabulary:
    """The words the checks know about."""

    # Words that say what kind of thing something is. Only these may be a control word.
    KINDS = frozenset(KIND_TABLE)
    # Kinds that hold other things, so an unknown word before one names which one.
    CONTAINERS = frozenset(word for word, kind in KIND_TABLE.items() if kind.holds_others)
    # A word after one of these usually says which element, so it may not be ignored.
    POINTERS = frozenset(
        [
            "at",
            "beside",
            "by",
            "for",
            "from",
            "in",
            "inside",
            "into",
            "near",
            "of",
            "on",
            "under",
            "with",
            "within",
        ]
    )
    # Words that never carry meaning of their own.
    FILLER = frozenset(
        [
            "a",
            "an",
            "and",
            "are",
            "as",
            "at",
            "be",
            "been",
            "being",
            "by",
            "called",
            "can",
            "could",
            "do",
            "does",
            "for",
            "from",
            "has",
            "have",
            "i",
            "in",
            "inside",
            "into",
            "is",
            "it",
            "its",
            "labelled",
            "make",
            "may",
            "me",
            "must",
            "my",
            "named",
            "now",
            "of",
            "on",
            "our",
            "page",
            "please",
            "screen",
            "should",
            "text",
            "that",
            "the",
            "their",
            "then",
            "there",
            "these",
            "this",
            "those",
            "to",
            "under",
            "user",
            "value",
            "was",
            "we",
            "will",
            "with",
            "within",
            "would",
            "you",
            "your",
        ]
    )
    # Words that pick by position, order, neighbour or amount.
    SELECTING = frozenset(
        [
            "above",
            "after",
            "all",
            "another",
            "any",
            "before",
            "below",
            "beside",
            "both",
            "bottom",
            "each",
            "eighth",
            "every",
            "except",
            "fewer",
            "fifth",
            "first",
            "fourth",
            "greater",
            "last",
            "least",
            "left",
            "less",
            "lower",
            "middle",
            "most",
            "near",
            "next",
            "ninth",
            "only",
            "or",
            "other",
            "same",
            "second",
            "seventh",
            "several",
            "sixth",
            "tenth",
            "than",
            "third",
            "top",
            "twice",
            "upper",
        ]
    )
    # Words that pick one of several by where it stands. index= does that, not the sentence.
    POSITIONS = frozenset(
        [
            "first",
            "second",
            "third",
            "fourth",
            "fifth",
            "sixth",
            "seventh",
            "eighth",
            "ninth",
            "tenth",
            "last",
        ]
    )
    # Things an author may ask for that no step can do yet.
    UNSUPPORTED = frozenset(
        [
            "close",
            "dismiss",
            "double",
            "drag",
            "focus",
            "hover",
            "if",
            "right",
            "scroll",
            "unless",
            "upload",
        ]
    )
    # Keys that "press" may name, which is not a click.
    KEYS = frozenset(["backspace", "delete", "enter", "escape", "return", "space", "tab"])
    # Words that say a state is the negative one. "filled" is the negative of empty.
    NEGATIVES = frozenset(
        [
            "absent",
            "away",
            "closed",
            "disabled",
            "disappear",
            "disappeared",
            "disappears",
            "filled",
            "finish",
            "finished",
            "finishes",
            "gone",
            "grayed",
            "greyed",
            "hidden",
            "inactive",
            "invisible",
            "missing",
            "no",
            "never",
            "not",
            "off",
            "removed",
            "unavailable",
            "unchecked",
            "unselected",
            "unticked",
            "vanished",
            "vanishes",
            "without",
        ]
    )


class SentenceCoverage:
    """Checks one reading of one kind of sentence against the sentence."""

    # Words that say one thing is another, as in "Status is Paid".
    _LINKS = frozenset(["are", "is", "reads", "says", "shows"])
    # Ordinals written with digits, such as "2nd".
    _ORDINAL = re.compile(r"\d+(st|nd|rd|th)")
    # A word, keeping apostrophes out.
    _WORD = re.compile(r"\w+")
    # Text the author put in quotation marks. A quote beside a letter is an apostrophe.
    _QUOTED = re.compile(r"(?<!\w)[\"'\u2018\u201c](.+?)[\"'\u2019\u201d](?!\w)")

    # The verbs such a sentence can ask for.
    _verbs: Mapping[str, Verb]
    # Each verb that needs a word saying so, with those words.
    _required: dict[str, frozenset[str]]
    # Each word that says what is asked, with the verbs it can mean.
    _means: dict[str, frozenset[str]]
    # Words this kind of sentence uses freely.
    _filler: frozenset[str]
    # True for conditions, where negations must agree with the verb.
    _is_condition: bool

    def __init__(
        self, *, filler: str, verbs: Mapping[str, Verb], is_condition: bool = False
    ) -> None:
        """Check sentences that ask for one of ``verbs``, using ``filler`` words freely."""
        self._filler = Vocabulary.FILLER | frozenset(filler.split())
        self._verbs = verbs
        self._required = {
            name: frozenset(verb.needs.split()) for name, verb in verbs.items() if verb.needs
        }
        self._means = {}
        for name, verb in verbs.items():
            for word in verb.claims.split():
                self._means[word] = self._means.get(word, frozenset()) | {name}
        self._is_condition = is_condition

    @property
    def is_condition(self) -> bool:
        """True when these sentences ask what is true of the page."""
        return self._is_condition

    def check(
        self, sentence: str, verb: str, names: Sequence[str], value: str | None
    ) -> CoverageReport:
        """Say whether a reading made of these parts can be used."""
        words = self._words(sentence)
        covered = [False] * len(words)
        parts = [*names, value] if value else list(names)
        # Longest first, so a short name cannot take words that belong to a longer one.
        for part in sorted(parts, key=len, reverse=True):
            self._cover(words, covered, [word.text for word in self._words(part)])

        lost: list[str] = []
        ignored: list[str] = []
        for position, word in enumerate(words):
            if covered[position] or self._is_judged_elsewhere(word.text):
                continue
            # After the target's name, a condition says what is asked, so no word is harmless.
            asks = self._is_condition and any(covered[:position])
            # A word straight after a name or value may be the rest of it: "Delete draft".
            extends = position > 0 and covered[position - 1]
            if asks or extends or self._says_which_one(words, covered, position):
                lost.append(word.text)
            else:
                ignored.append(word.text)

        problems = []
        lost.extend(self._meaningful(words, covered))
        # "Status is Paid" read as "Paid is displayed": the words before "is" are not harmless.
        first = covered.index(True) if True in covered else 0
        if verb in ("visible", "hidden") and first and words[first - 1].text in self._LINKS:
            lost.extend(ignored)
        if lost:
            missing = " ".join(dict.fromkeys(lost))
            problems.append(
                f"the reading leaves out or changes {missing!r}. If those words say which "
                "element is meant, give them as a scope. Words that are part of a name belong in the "
                "name, and no other words do."
            )
        outside = [word.text for word, taken in zip(words, covered, strict=True) if not taken]
        problems.extend(self._verb_problems(verb, outside))
        # "press Enter" asks for a key. It is only a click when Enter names a control.
        pressed = [
            after.text
            for before, after in itertools.pairwise(words)
            if before.text == "press" and after.text in Vocabulary.KEYS
        ]
        if pressed and verb != "click":
            problems.append(f"pressing the {pressed[0]} key is not supported.")
        refusals = tuple(
            f"{word!r} picks by position. Leave it out of the sentence and pass index=, for "
            "example index=2, or index=-1 for the last."
            for word in outside
            if word in Vocabulary.POSITIONS or self._ORDINAL.fullmatch(word)
        )
        return CoverageReport(tuple(problems), tuple(ignored), refusals)

    def _is_judged_elsewhere(self, word: str) -> bool:
        """True for a filler word, or one that another rule looks at."""
        return (
            word in self._filler
            or word in self._means
            or word in Vocabulary.KINDS
            or word in Vocabulary.SELECTING
            or word in Vocabulary.UNSUPPORTED
            or word in Vocabulary.NEGATIVES
        )

    def _says_which_one(self, words: list[_Word], covered: list[bool], position: int) -> bool:
        """True when an unknown word looks like a name, so it may not be ignored."""
        word = words[position]
        if word.is_capitalised or word.is_quoted:
            return True
        # "in the alice row": skip back over articles and kinds to the pointer.
        before = position - 1
        while before >= 0 and not covered[before]:
            if words[before].text in Vocabulary.POINTERS:
                return True
            if words[before].text not in self._filler | Vocabulary.KINDS:
                break
            before -= 1
        after = position + 1
        return after < len(words) and words[after].text in Vocabulary.CONTAINERS

    def _meaningful(self, words: list[_Word], covered: list[bool]) -> list[str]:
        """Words left out that change which element is meant or what is done."""
        found = []
        for position, word in enumerate(words):
            text = word.text
            if covered[position] or text in self._means or text in self._filler:
                continue
            is_number = text.isdigit() or self._ORDINAL.fullmatch(text)
            is_key = text in Vocabulary.KEYS and position and words[position - 1].text == "press"
            is_negation = not self._is_condition and text in Vocabulary.NEGATIVES
            if (
                is_number
                or is_key
                or is_negation
                or text in Vocabulary.SELECTING
                or text in Vocabulary.UNSUPPORTED
            ):
                found.append(text)
        return found

    def _verb_problems(self, verb: str, outside: list[str]) -> list[str]:
        """The verb must agree with the words that say what is asked."""
        for word in outside:
            if word in self._means and verb not in self._means[word]:
                return [f"{word!r} does not mean {verb!r}."]
        cues = self._required.get(verb)
        if cues and not cues & set(outside):
            return [f"nothing in the sentence asks for {verb!r}."]
        if not self._is_condition:
            return []
        # "Dark mode is on" is about a state. Elsewhere "on" is filler: "shown on the page".
        if outside[-1:] in (["on"], ["off"]) and verb not in ("checked", "unchecked"):
            return [f"'{outside[-1]}' at the end does not mean {verb!r}."]
        negated = sum(word in Vocabulary.NEGATIVES for word in outside) % 2 == 1
        if negated != self._verbs[verb].is_negative:
            return [f"the condition {verb!r} does not agree with how the sentence is negated."]
        return []

    def _words(self, text: str) -> list[_Word]:
        """The words of a text, with "isn't" read as "is not"."""
        plain = text.replace("\u2019", "'").replace("can't", "can not").replace("n't", " not")
        plain = re.sub(r"\b([Cc])annot\b", r"\1an not", plain)
        quoted = [match.span(1) for match in self._QUOTED.finditer(plain)]
        words = []
        for number, match in enumerate(self._WORD.finditer(plain)):
            raw = match.group()
            words.append(
                _Word(
                    raw.casefold(),
                    number > 0 and raw[0].isupper() and raw != "I",
                    any(start <= match.start() < end for start, end in quoted),
                )
            )
        return words

    @staticmethod
    def _cover(words: list[_Word], covered: list[bool], part: list[str]) -> None:
        """Mark the first place the part appears that nothing else has taken."""
        size = len(part)
        for start in range(len(words) - size + 1):
            span = slice(start, start + size)
            if size and [word.text for word in words[span]] == part and not any(covered[span]):
                covered[span] = [True] * size
                return


ACT_COVERAGE = SentenceCoverage(
    filler="containing contains ending ends fill go hit input mark open out pick press put "
    "starting starts tap turn up write",
    verbs=ACTS,
)

CONDITION_COVERAGE = SentenceCoverage(
    filler="anymore appear appeared appears assert become becomes check confirm display "
    "displayed displays ensure equal goes up equals exist exists expect load loaded loads longer "
    "message more out present read reads say says saying see set show showing shown shows "
    "still sure till until verify visible wait yet default",
    verbs=CONDITIONS,
    is_condition=True,
)

READ_COVERAGE = SentenceCoverage(
    filler="capture copy current displayed extract fetch find get grab message note read "
    "retrieve return selected shown store take what",
    verbs={},
)
