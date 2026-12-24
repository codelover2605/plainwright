"""The Wait executor: wait until something is true of the page."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.executors.conditions import (
    ConditionExecutor,
    ConditionJudge,
    ConditionResult,
)
from plainwright.engine.parser import LlmInstructionParser
from plainwright.engine.resolve import Resolver
from plainwright.errors import WaitTimeoutError


@dataclass(frozen=True, kw_only=True)
class WaitResult(ConditionResult):
    """What a wait step waited for."""


class Wait(ConditionExecutor[WaitResult]):
    """Runs one wait step: ``the Late action button is displayed``."""

    result_type = WaitResult

    def __init__(
        self,
        parser: LlmInstructionParser,
        resolver: Resolver,
        judge: ConditionJudge,
        *,
        seconds: float = 30.0,
    ) -> None:
        """Wait up to ``seconds`` for a condition."""
        super().__init__(parser, resolver, judge, seconds=seconds)

    def _failure(self, sentence: str, seconds: float, actual: str) -> WaitTimeoutError:
        """The condition did not become true in time."""
        return WaitTimeoutError(sentence, seconds, actual)
