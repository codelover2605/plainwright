"""What one step takes from the cache, and what it adds."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from dataclasses import replace

from plainwright.engine.cache.cache_entry import CacheEntry, SavedChoice
from plainwright.engine.cache.cache_file import CacheFile
from plainwright.engine.cache.cache_folder import CacheFolder
from plainwright.engine.cache.cache_settings import CacheMode
from plainwright.engine.cache.caller import Caller
from plainwright.engine.parser import Element, LlmInstructionParser, ParseResult
from plainwright.errors import CacheError, CacheWarning, HealedWarning


class StepCache:
    """Gives a step the saved meaning of its sentence and the saved choice of element.

    Anything new is held back until ``save``, which is called only when the step has passed. A
    meaning that was wrong, and so made the step fail, is then never kept.
    """

    # Reads a new sentence, and checks saved readings.
    _parser: LlmInstructionParser
    # Every cache file.
    _folder: CacheFolder
    # What kind of sentence it is.
    _kind: str
    # What to do about anything that is not saved.
    _mode: CacheMode
    # The sentence, with its placeholders.
    _sentence: str
    # Where it is written.
    _caller: Caller
    # The cache file for that place.
    _file: CacheFile
    # The entry in use. None until the sentence has been read.
    _entry: CacheEntry | None
    # True when that entry came from this step's own file.
    _is_saved: bool
    # The choices this step made that its file does not have, by fingerprint.
    _new_choices: dict[str, SavedChoice]
    # What the page called the target, if this step had to ask.
    _new_name: Element | None

    def __init__(
        self,
        parser: LlmInstructionParser,
        folder: CacheFolder,
        kind: str,
        mode: CacheMode,
        sentence: str,
        caller: Caller,
    ) -> None:
        """Open the cache for one sentence, written at ``caller``."""
        self._parser = parser
        self._folder = folder
        self._kind = kind
        self._mode = mode
        self._sentence = sentence
        self._caller = caller
        self._file = folder.file_for(caller)
        self._entry = None
        self._is_saved = False
        self._new_choices = {}
        self._new_name = None

    async def parse(self) -> ParseResult:
        """The saved reading of the sentence, or a new one when the mode allows it.

        The names and values are checked against the sentence each time, so a slip in a hand edit
        is caught. Raises ``CacheError`` for a sentence that is not saved and may not be read.
        """
        self._entry = self._file.get(self._kind, self._sentence)
        self._is_saved = self._entry is not None
        if self._entry is None:
            self._entry = await self._read()
        entry = self._entry
        return self._parser.restore(self._sentence, entry.means, entry.found_as)

    @property
    def saved_in(self) -> str | None:
        """The file that the meaning came from, or None when it is new."""
        return self._file.path.as_posix() if self._is_saved else None

    @property
    def new_name(self) -> Element | None:
        """What the model has just said the page calls the target, or None."""
        return self._new_name

    def recall(self, shown: str) -> str | None:
        """The id chosen before, when the model was shown exactly this."""
        fingerprint = SavedChoice.fingerprint(shown)
        choice = self._entry.choices.get(fingerprint) if self._entry else None
        if choice is None:
            return None
        if not self._is_saved:
            # From another file, so this one needs it too.
            self._new_choices[fingerprint] = choice
        return choice.candidate

    def may_ask(self) -> bool:
        """True unless the model must never be asked."""
        return self._mode != "strict"

    def keep(self, shown: str, candidate: str, element: str) -> None:
        """Note a choice of the model's that a second look confirmed."""
        self._new_choices[SavedChoice.fingerprint(shown)] = SavedChoice(candidate, element)

    def may_ask_for_name(self) -> bool:
        """True unless the model must never be asked. ``save`` tells a person what it answered."""
        return self._mode != "strict"

    def keep_name(self, name: Element) -> None:
        """Note what the page calls the target, as the model recognised it."""
        self._new_name = name

    def save(self, hide: Callable[[str], str]) -> None:
        """Save what is new. Call this only when the step has passed.

        ``hide`` puts placeholders back where the step's values were filled in.
        """
        choices = {
            fingerprint: replace(choice, element=hide(choice.element))
            for fingerprint, choice in self._new_choices.items()
        }
        # Hidden before it is put in quotation marks, which would change a value that has some.
        name = self._new_name
        name = replace(name, text=hide(name.text)).described if name else None
        if self._entry is None or (self._is_saved and not choices and not name):
            return
        if self._mode != "record":
            self._report_unsaved(choices, name)
            return
        found_as = self._entry.found_as + ((name,) if name else ())
        if not self._file.add(replace(self._entry, choices=choices, found_as=found_as)):
            self._warn(
                f"{self._sentence!r} has matched too many different things to save them all, so "
                "the model is asked each time. Use the page's own words, or say which one is "
                "meant with a scope, such as 'within Billing'."
            )
        elif name:
            self._warn(
                f"Nothing on the page has the name in {self._sentence!r}, so the model was asked "
                f"what is meant. It found {name}, which is now saved in "
                f"{self._file.path.as_posix()}. Check that it is right.",
                HealedWarning,
            )

    def _report_unsaved(self, choices: dict[str, SavedChoice], name: str | None) -> None:
        """Say what the model answered in a build, where nothing is saved."""
        if name:
            self._warn(
                f"Nothing on the page has the name in {self._sentence!r}, so the model was asked "
                f"what is meant. It found {name}, and the step went on. If that is right, run the "
                "test locally and commit the cache, or use the new name in the sentence.",
                HealedWarning,
            )
        if choices:
            elements = ", ".join(choice.element for choice in choices.values())
            self._warn(
                f"The matches for {self._sentence!r} are not the ones saved in "
                f"{self._file.path.as_posix()}, so the model was asked. It chose {elements}. "
                "Run the test locally and commit the cache to save this."
            )

    async def _read(self) -> CacheEntry:
        """Find the sentence in another file, or ask the model."""
        if self._mode != "record":
            raise CacheError(
                f"{self._sentence!r} is not saved in {self._file.path.as_posix()}. Run the test "
                "locally until it passes, then review the file and commit it."
            )
        known = self._folder.find(self._kind, self._sentence)
        if known is not None:
            return known
        return CacheEntry(
            kind=self._kind,
            sentence=self._sentence,
            means=await self._parser.read(self._sentence),
        )

    def _warn(self, message: str, kind: type[CacheWarning] = CacheWarning) -> None:
        """Warn about the author's line, not about this one."""
        warnings.warn_explicit(message, kind, self._caller.path, self._caller.line)
