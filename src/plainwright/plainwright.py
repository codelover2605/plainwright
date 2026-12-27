"""The entry point authors use: one page, one model, and the steps they can run."""

from __future__ import annotations

import os
from collections.abc import Coroutine, Mapping
from pathlib import Path
from typing import Any

from playwright.async_api import Page

from plainwright.engine.cache import CacheFolder, CacheSettings, Caller, SentenceCache
from plainwright.engine.executors.act import Act, ActResult
from plainwright.engine.executors.assertion import Assert, AssertResult
from plainwright.engine.executors.conditions import ConditionJudge
from plainwright.engine.executors.extract import Extract
from plainwright.engine.executors.shared.failure_recorder import FailureRecorder
from plainwright.engine.executors.shared.step_log import StepLog
from plainwright.engine.executors.wait import Wait, WaitResult
from plainwright.engine.page import ActionPerformer, ElementReader, PageElements
from plainwright.engine.parser import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    LlmInstructionParser,
)
from plainwright.engine.resolve import Resolver
from plainwright.engine.resolve.choose import CandidateChooser
from plainwright.engine.resolve.snapshot import SnapshotCapturer
from plainwright.llm import LlmSettings
from plainwright.usage import UsageLedger


class Plainwright:
    """Runs natural-language steps on a Playwright page.

    ::

        ui = Plainwright(page)
        await ui.act("type Ada into the First Name field within Individual 1")
        await ui.act("click the Save button")
        await ui.wait("Saved is displayed")
        await ui.expect("First Name within Individual 1 is Ada")
        name = await ui.extract("get the First Name within Individual 1")
        print(ui.usage.summary())

    Await every step. It takes a sentence, and optionally ``seconds``, ``values`` and ``index``. When
    several elements match, ``index=2`` means the second in page order and ``index=-1`` the
    last. A step raises a ``PlainwrightError`` when it cannot do what was asked. ``extract``
    returns the value it read. The others return a result describing what they did.

    The model comes from the settings (``LLM_PROVIDER`` and ``LLM_MODEL``, in ``.env`` or the
    environment), and a missing API key fails here, not in the middle of a run.
    """

    # The page the steps run on.
    _page: Page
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
        log_path: Path | str | None = None,
        failures_path: Path | str | None = None,
        cache: CacheSettings | None = None,
    ) -> None:
        """Run steps on ``page``.

        ``settings`` defaults to the project's. The ``*_seconds`` values are how long each kind
        of step keeps looking at the page before it fails, and ``action_timeout_ms`` how long
        Playwright may wait for an element to become ready for an action. ``log_path``, or the
        ``PLAINWRIGHT_LOG`` variable, names a file that gets one line of JSON per step.
        ``failures_path``, or ``PLAINWRIGHT_FAILURES``, names a folder that gets a screenshot and
        a Playwright trace for each step that fails.
        ``cache`` says whether what a sentence means is saved, and where.
        """
        self._page = page
        cache = cache or CacheSettings.load()
        settings = settings or LlmSettings.load(needs_model=cache.mode != "strict")
        self._ledger = UsageLedger()
        chooser = CandidateChooser.from_settings(settings, ledger=self._ledger)
        resolver = Resolver(SnapshotCapturer.for_page(page), chooser)

        elements = PageElements(page)
        performer = ActionPerformer(elements, timeout_ms=action_timeout_ms)
        reader = ElementReader(elements)
        judge = ConditionJudge(reader)

        acts, conditions, extracts = (
            LlmInstructionParser.from_settings(settings, task=task, ledger=self._ledger)
            for task in (ACT_PARSING, CONDITION_PARSING, EXTRACT_PARSING)
        )
        self._act = Act(acts, resolver, performer, seconds=act_seconds)
        self._wait = Wait(conditions, resolver, judge, seconds=wait_seconds)
        self._assert = Assert(conditions, resolver, judge, seconds=assert_seconds)
        self._extract = Extract(extracts, resolver, reader, seconds=extract_seconds)

        if cache.mode != "off":
            saved = CacheFolder(cache.folder)
            self._act.cache = SentenceCache(acts, saved, ACT_PARSING.kind, cache.mode)
            self._extract.cache = SentenceCache(extracts, saved, EXTRACT_PARSING.kind, cache.mode)
            self._wait.cache = self._assert.cache = SentenceCache(
                conditions, saved, CONDITION_PARSING.kind, cache.mode
            )

        path = log_path or os.environ.get("PLAINWRIGHT_LOG")
        folder = failures_path or os.environ.get("PLAINWRIGHT_FAILURES")
        log = StepLog(path, self._ledger) if path else None
        failures = FailureRecorder(page, folder) if folder else None
        for executor in (self._act, self._wait, self._assert, self._extract):
            executor.log = log
            executor.failures = failures

    @property
    def page(self) -> Page:
        """The Playwright page, for what a sentence cannot do."""
        return self._page

    @property
    def usage(self) -> UsageLedger:
        """The tokens spent so far, per model and stage."""
        return self._ledger

    def act(
        self,
        sentence: str,
        *,
        seconds: float | None = None,
        values: Mapping[str, str] | None = None,
        index: int | None = None,
    ) -> Coroutine[Any, Any, ActResult]:
        """Do what the sentence says. ``ACTS`` in ``verbs.py`` lists what can be done.

        ``values`` fills placeholders, keeping secrets from the model and the log. Every step
        takes it::

            await ui.act("type {pw} into Password", values={"pw": password})
        """
        return self._act.run(
            sentence, seconds=seconds, values=values, index=index, caller=Caller.find()
        )

    def wait(
        self,
        sentence: str,
        *,
        seconds: float | None = None,
        values: Mapping[str, str] | None = None,
        index: int | None = None,
    ) -> Coroutine[Any, Any, WaitResult]:
        """Wait until the sentence is true of the page."""
        return self._wait.run(
            sentence, seconds=seconds, values=values, index=index, caller=Caller.find()
        )

    def expect(
        self,
        sentence: str,
        *,
        seconds: float | None = None,
        values: Mapping[str, str] | None = None,
        index: int | None = None,
    ) -> Coroutine[Any, Any, AssertResult]:
        """Fail unless the sentence is true of the page."""
        return self._assert.run(
            sentence, seconds=seconds, values=values, index=index, caller=Caller.find()
        )

    def extract(
        self,
        sentence: str,
        *,
        seconds: float | None = None,
        values: Mapping[str, str] | None = None,
        index: int | None = None,
    ) -> Coroutine[Any, Any, str]:
        """Return the value or text of the element the sentence names."""
        return self._extract_value(
            sentence, seconds=seconds, values=values, index=index, caller=Caller.find()
        )

    async def _extract_value(self, sentence: str, **options: Any) -> str:
        """Run an extract step, and return only what it read."""
        return (await self._extract.run(sentence, **options)).value
