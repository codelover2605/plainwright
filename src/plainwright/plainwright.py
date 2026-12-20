"""The entry point authors use: one page, one model, and the steps they can run."""

from __future__ import annotations

from playwright.async_api import Page

from plainwright.engine.act import Act, ActionPerformer, ActResult
from plainwright.engine.parser import LlmInstructionParser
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
        print(pw.usage.summary())

    The model comes from the settings (``LLM_PROVIDER`` and ``LLM_MODEL``, in ``.env`` or the
    environment), and a missing API key fails here, not in the middle of a run. Only ``act``
    exists so far.
    """

    # Runs act steps.
    _act: Act
    # Every model call this object has made, with its tokens.
    _ledger: UsageLedger

    def __init__(
        self,
        page: Page,
        *,
        settings: LlmSettings | None = None,
        wait_seconds: float = 5.0,
        action_timeout_ms: int = 5000,
    ) -> None:
        """Run steps on ``page``.

        ``settings`` defaults to the project's. ``wait_seconds`` is how long to keep looking for
        an element that is not on the page yet, and ``action_timeout_ms`` how long Playwright may
        wait for an element to become ready for the action.
        """
        settings = settings or LlmSettings.load()
        self._ledger = UsageLedger()
        resolver = Resolver(
            LlmInstructionParser.from_settings(settings, ledger=self._ledger),
            CandidateChooser.from_settings(settings, ledger=self._ledger),
            SnapshotCapturer.for_page(page),
            wait_seconds=wait_seconds,
        )
        self._act = Act(resolver, ActionPerformer(page, timeout_ms=action_timeout_ms))

    @property
    def usage(self) -> UsageLedger:
        """The tokens spent so far, per model and stage."""
        return self._ledger

    async def act(self, sentence: str) -> ActResult:
        """Do what the sentence says: click, type into, select from or check an element."""
        return await self._act.run(sentence)
