"""The Extract executor: find the element a sentence means, and return what it shows."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from playwright.async_api import Error as PlaywrightError

from plainwright.engine.executors.base import Executor, StepResult
from plainwright.engine.page import ElementReader, PageElements
from plainwright.engine.parser import Element, LlmInstructionParser, ParseResult
from plainwright.engine.resolve import Resolver
from plainwright.engine.resolve.snapshot import Node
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

    # Kinds the author may name when the thing's own text is what is wanted.
    _OWN_TEXT_KINDS = frozenset(
        {"alert", "banner", "button", "heading", "link", "message", "notification", "tab", "text"}
    )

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

    async def _execute(
        self, sentence: str, parsed: ParseResult, seconds: float, values: Mapping[str, str]
    ) -> ExtractResult:
        """Find the element and read it."""
        outcome = await self._resolver.find(parsed, seconds, readable=True)
        value = await self._read(outcome.selection.node, outcome.instruction.target)
        return ExtractResult(value=value, **self._step_fields(sentence, parsed, outcome))

    async def _read(self, node: Node, target: Element) -> str:
        """Read the element, never passing its label off as its value."""
        wants_own_text = target.partial or bool(
            self._OWN_TEXT_KINDS & set((target.control or "").casefold().split())
        )
        try:
            if await self._reader.is_secret(node):
                raise ExtractError("password fields are not read.")
            if wants_own_text:
                return await self._reader.value(node)
            value = await self._reader.value_of(node, target.text)
        except PlaywrightError as error:
            raise ExtractError(PageElements.reason_of(error)) from error
        if value is None:
            raise ExtractError(f"found only the label {target.text!r}, with no value beside it.")
        return value
