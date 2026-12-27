"""The Extract executor: find the element a sentence means, and return what it shows."""

from __future__ import annotations

from dataclasses import dataclass

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.executors.shared.executor import Executor, StepResult
from plainwright.engine.executors.shared.step_options import StepOptions
from plainwright.engine.page import ElementReader
from plainwright.engine.parser import Element, InstructionParser, ParseResult
from plainwright.engine.resolve import Resolver
from plainwright.engine.resolve.snapshot import Node
from plainwright.errors import BrowserError, ExtractError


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
        parser: InstructionParser,
        resolver: Resolver,
        reader: ElementReader,
        *,
        seconds: float,
    ) -> None:
        """Read with ``reader``, waiting up to ``seconds`` for the element."""
        super().__init__(parser, resolver, seconds=seconds)
        self._reader = reader

    async def _execute(
        self, sentence: str, parsed: ParseResult, options: StepOptions
    ) -> ExtractResult:
        """Find the element and read it."""
        outcome = await self._resolver.find_element(
            parsed,
            options.seconds,
            include_text=True,
            index=options.index,
            choices=options.choices,
        )
        value = await self._read(outcome.selection.node, outcome.instruction.target)
        return ExtractResult(value=value, **self._step_fields(sentence, parsed, outcome))

    async def _read(self, node: Node, target: Element) -> str:
        """Read the element, never passing its label off as its value."""
        try:
            if await self._reader.is_secret(node):
                raise ExtractError("password fields are not read.")
            value = await self._reader.value_of(node, target)
        except PlaywrightError as error:
            raise ExtractError(BrowserError.reason_of(error)) from error
        if value is None:
            raise ExtractError(f"found only the label {target.text!r}, with no value beside it.")
        return value
