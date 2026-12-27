"""The cache for one kind of sentence."""

from __future__ import annotations

from plainwright.engine.cache.cache_folder import CacheFolder
from plainwright.engine.cache.cache_settings import CacheMode
from plainwright.engine.cache.caller import Caller
from plainwright.engine.cache.step_cache import StepCache
from plainwright.engine.parser import LlmInstructionParser


class SentenceCache:
    """Opens the cache for each step that an executor runs."""

    # Reads new sentences, and checks saved readings.
    _parser: LlmInstructionParser
    # Every cache file.
    _folder: CacheFolder
    # What kind of sentence this is for: "act", "condition" or "extract".
    _kind: str
    # What to do about anything that is not saved.
    _mode: CacheMode

    def __init__(
        self, parser: LlmInstructionParser, folder: CacheFolder, kind: str, mode: CacheMode
    ) -> None:
        """Save ``kind`` sentences in ``folder``, reading new ones with ``parser``."""
        self._parser = parser
        self._folder = folder
        self._kind = kind
        self._mode = mode

    def open(self, sentence: str, caller: Caller) -> StepCache:
        """The cache for one step."""
        return StepCache(self._parser, self._folder, self._kind, self._mode, sentence, caller)
