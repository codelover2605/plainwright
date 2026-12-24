"""The entry point authors use: one page, one model, and the steps they can run."""

from __future__ import annotations

from playwright.async_api import Page

from plainwright.engine.executors.act import Act, ActResult
from plainwright.engine.executors.assertion import Assert, AssertResult
from plainwright.engine.executors.conditions import ConditionJudge
from plainwright.engine.executors.extract import Extract, ExtractResult
from plainwright.engine.executors.wait import Wait, WaitResult
from plainwright.engine.page import ActionPerformer, ElementReader, PageElements
from plainwright.engine.parser import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    LlmInstructionParser,
    ParsingTask,
)
from plainwright.engine.resolve import Resolver
from plainwright.engine.resolve.choose import CandidateChooser
from plainwright.engine.resolve.snapshot import SnapshotCapturer
from plainwright.llm import LlmSettings
from plainwright.usage import UsageLedger


class Plainwright:
    """Runs natural-language steps on a Playwright page.

    ::

        pw = Plainwright(page)
        await pw.act("type Ada into the First Name field within Individual 1")
        await pw.act("click the Save button")
        await pw.wait("Saved is displayed")
        await pw.assert_that("First Name within Individual 1 is Ada")
        name = (await pw.extract("get the First Name within Individual 1")).value
        print(pw.usage.summary())

    Every step takes a sentence and an optional ``seconds``, returns a result and raises a
    ``PlainwrightError`` when it cannot do what was asked.

    The model comes from the settings (``LLM_PROVIDER`` and ``LLM_MODEL``, in ``.env`` or the
    environment), and a missing API key fails here, not in the middle of a run.
    """

    # Runs act steps.
    _act: Act
    # Runs wait steps.
    _wait: Wait
    # Runs assert steps.
    _assert: Assert
    # Runs extract steps.
    _extract: Extract
    # Every model call this object has made, with its tokens.
    _ledger: UsageLedger

    def __init__(
        self,
        page: Page,
        *,
        settings: LlmSettings | None = None,
        act_seconds: float = 5.0,
        wait_seconds: float = 30.0,
        assert_seconds: float = 5.0,
        extract_seconds: float = 5.0,
        action_timeout_ms: int = 5000,
    ) -> None:
        """Run steps on ``page``.

        ``settings`` defaults to the project's. The ``*_seconds`` values are how long each kind
        of step keeps looking at the page before it fails, and ``action_timeout_ms`` how long
        Playwright may wait for an element to become ready for an action.
        """
        settings = settings or LlmSettings.load()
        self._ledger = UsageLedger()
        chooser = CandidateChooser.from_settings(settings, ledger=self._ledger)
        resolver = Resolver(SnapshotCapturer.for_page(page), chooser)

        elements = PageElements(page)
        performer = ActionPerformer(elements, timeout_ms=action_timeout_ms)
        reader = ElementReader(elements)
        judge = ConditionJudge(reader)

        act_parser = self._parser(settings, ACT_PARSING)
        condition_parser = self._parser(settings, CONDITION_PARSING)
        extract_parser = self._parser(settings, EXTRACT_PARSING)

        self._act = Act(act_parser, resolver, performer, seconds=act_seconds)
        self._wait = Wait(condition_parser, resolver, judge, seconds=wait_seconds)
        self._assert = Assert(condition_parser, resolver, judge, seconds=assert_seconds)
        self._extract = Extract(extract_parser, resolver, reader, seconds=extract_seconds)

    @property
    def usage(self) -> UsageLedger:
        """The tokens spent so far, per model and stage."""
        return self._ledger

    async def act(self, sentence: str, *, seconds: float | None = None) -> ActResult:
        """Do what the sentence says: click, type into, select from or check an element."""
        return await self._act.run(sentence, seconds=seconds)

    async def wait(self, sentence: str, *, seconds: float | None = None) -> WaitResult:
        """Wait until the sentence is true of the page."""
        return await self._wait.run(sentence, seconds=seconds)

    async def assert_that(self, sentence: str, *, seconds: float | None = None) -> AssertResult:
        """Fail unless the sentence is true of the page."""
        return await self._assert.run(sentence, seconds=seconds)

    async def extract(self, sentence: str, *, seconds: float | None = None) -> ExtractResult:
        """Return the value or text of the element the sentence names."""
        return await self._extract.run(sentence, seconds=seconds)

    def _parser(self, settings: LlmSettings, task: ParsingTask) -> LlmInstructionParser:
        """A parser for one kind of sentence, recording its tokens in the shared ledger."""
        return LlmInstructionParser.from_settings(settings, task=task, ledger=self._ledger)
