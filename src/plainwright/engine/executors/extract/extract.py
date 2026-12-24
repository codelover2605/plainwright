"""The Extract executor: find the element a sentence means, and return what it shows."""

from __future__ import annotations

from dataclasses import dataclass

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.executors.base import Executor, StepResult
from plainwright.engine.page import ElementReader, PageElements
from plainwright.engine.parser import LlmInstructionParser, ParseResult
from plainwright.engine.resolve import Resolver
from plainwright.errors import ExtractError


@dataclass(frozen=True, kw_only=True)
class ExtractResult(StepResult):
    """What an extract step read."""

    # The value or text of the element.
    value: str


class Extract(Executor[ExtractResult]):
    """Runs one extract step: ``get the First Name within Individual 1``.

    The value is read from the element by code. The model never reports what the page says, so
    it cannot make a value up.
    """

    # Reads the element.
    _reader: ElementReader

    def __init__(
        self,
        parser: LlmInstructionParser,
        resolver: Resolver,
        reader: ElementReader,
        *,
        seconds: float = 5.0,
    ) -> None:
        """Read with ``reader``, waiting up to ``seconds`` for the element."""
        super().__init__(parser, resolver, seconds=seconds)
        self._reader = reader

    async def _execute(self, sentence: str, parsed: ParseResult, seconds: float) -> ExtractResult:
        """Find the element and read it."""
        outcome = await self._resolver.find(parsed, seconds, readable=True)
        try:
            value = await self._reader.value(outcome.selection.node)
        except PlaywrightError as error:
            raise ExtractError(PageElements.reason_of(error)) from error
        return ExtractResult(value=value, **self._step_fields(sentence, parsed, outcome))
