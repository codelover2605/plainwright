"""Read a sentence once, save how it was read, and replay it after."""

from __future__ import annotations

from typing import Literal

from plainwright.engine.parser.instruction import ParseResult
from plainwright.engine.parser.llm_parser import LlmInstructionParser
from plainwright.engine.parser.saved_readings.reading_store import ReadingStore, SavedReading
from plainwright.errors import ReadingError

# "record" reads and saves new sentences. "locked" refuses them.
ReadingMode = Literal["record", "locked"]


class SavedReadingParser:
    """An ``LlmInstructionParser`` that asks the model only about sentences it has not seen.

    A saved reading's names and values are checked against the sentence each time, so a mistake
    made when editing the file by hand is caught.
    """

    # Reads new sentences, and checks saved ones.
    _parser: LlmInstructionParser
    # The file of saved readings.
    _store: ReadingStore
    # What kind of sentence this reads: "act", "condition" or "extract".
    _kind: str
    # Whether a new sentence may be read.
    _mode: ReadingMode

    def __init__(
        self, parser: LlmInstructionParser, store: ReadingStore, kind: str, mode: ReadingMode
    ) -> None:
        """Save readings of ``kind`` sentences in ``store``."""
        self._parser = parser
        self._store = store
        self._kind = kind
        self._mode = mode

    async def parse(self, text: str) -> ParseResult:
        """The saved reading of the sentence, reading and saving it first when allowed.

        Raises ``ReadingError`` for a sentence that is not recorded in locked mode.
        """
        saved = self._store.get(self._kind, text)
        if saved is None:
            saved = await self._record(text)
        return self._parser.restore(text, saved.readings)

    async def _record(self, text: str) -> SavedReading:
        """Ask the model and save what it says."""
        if self._mode == "locked":
            raise ReadingError(
                f"{text!r} has no saved reading in {self._store.path}. Run the tests with "
                "PLAINWRIGHT_READINGS=record, review the file and commit it."
            )
        saved = SavedReading(
            kind=self._kind,
            sentence=text,
            readings=await self._parser.read(text),
            model=self._parser.model_name,
            prompt=self._parser.prompt_version,
        )
        self._store.put(saved)
        return saved
