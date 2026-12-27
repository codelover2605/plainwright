"""Build executors with scripted models, the same way for all four."""

from __future__ import annotations

from pathlib import Path

from playwright.async_api import Page

from llm_helpers import scripted_model
from plainwright.engine.executors.act import Act
from plainwright.engine.executors.assertion import Assert
from plainwright.engine.executors.conditions import ConditionJudge
from plainwright.engine.executors.extract import Extract
from plainwright.engine.executors.wait import Wait
from plainwright.engine.page import ActionPerformer, ElementReader, PageElements
from plainwright.engine.parser import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    LlmInstructionParser,
)
from plainwright.engine.resolve import Resolver
from plainwright.engine.resolve.choose import CandidateChooser, LlmCandidatePicker
from plainwright.engine.resolve.choose.picking_task import NAMING
from plainwright.engine.resolve.snapshot import SnapshotCapturer
from plainwright.usage import UsageLedger

PAGES = Path(__file__).parent / "fixtures" / "pages"


def reading(verb: str, target: str, *scopes: str, value: str | None = None) -> dict:
    """One reading of a sentence, as the model would answer it."""
    return {
        "action": verb,
        "target": {"text": target, "control": None, "partial": False},
        "scopes": [{"text": scope, "control": None, "partial": False} for scope in scopes],
        "value": value,
    }


async def open_page(page: Page, name: str) -> None:
    """Load one of the fixture pages."""
    await page.set_content((PAGES / f"{name}.html").read_text(encoding="utf-8"))


async def clicked(page: Page) -> str | None:
    """What the page recorded as clicked."""
    return await page.evaluate("window.clicked || null")


class Scripted:
    """Executors on one page whose parser and picker give scripted answers."""

    # The page under test.
    _page: Page
    # The parser's model.
    _parse_model: object
    # Looks at the page.
    _resolver: Resolver
    # What the picker was sent, one entry per call.
    pick_prompts: list[str]
    # What the namer was sent, one entry per call.
    name_prompts: list[str]
    # Where the parser records its tokens.
    _ledger: UsageLedger | None

    def __init__(
        self,
        page: Page,
        *readings: dict,
        pick: dict | None = None,
        name: dict | None = None,
        ledger: UsageLedger | None = None,
    ) -> None:
        """The parser answers with ``readings``, the picker, if any, with ``pick``, and the
        namer, if any, with ``name``."""
        self._page = page
        self._ledger = ledger
        self._parse_model, _ = scripted_model({"readings": list(readings)})
        picker, self.pick_prompts = None, []
        if pick is not None:
            pick_model, self.pick_prompts = scripted_model(pick)
            picker = LlmCandidatePicker(pick_model)
        namer, self.name_prompts = None, []
        if name is not None:
            name_model, self.name_prompts = scripted_model(name)
            namer = LlmCandidatePicker(name_model, task=NAMING)
        self._resolver = Resolver(
            SnapshotCapturer.for_page(page, interval=0.05),
            CandidateChooser(picker, namer=namer),
            poll_seconds=0.1,
        )

    def act(self, *, seconds: float = 3.0, action_timeout_ms: int = 1000) -> Act:
        """An Act executor."""
        performer = ActionPerformer(PageElements(self._page), timeout_ms=action_timeout_ms)
        return Act(self._parser(ACT_PARSING), self._resolver, performer, seconds=seconds)

    def wait(self, *, seconds: float = 4.0) -> Wait:
        """A Wait executor."""
        return Wait(self._parser(CONDITION_PARSING), self._resolver, self._judge(), seconds=seconds)

    def expect(self, *, seconds: float = 0.3) -> Assert:
        """An Assert executor."""
        return Assert(
            self._parser(CONDITION_PARSING), self._resolver, self._judge(), seconds=seconds
        )

    def extract(self, *, seconds: float = 0.2) -> Extract:
        """An Extract executor."""
        reader = ElementReader(PageElements(self._page))
        return Extract(self._parser(EXTRACT_PARSING), self._resolver, reader, seconds=seconds)

    def _parser(self, task: object) -> LlmInstructionParser:
        """A parser for this kind of sentence."""
        return LlmInstructionParser(self._parse_model, task=task, ledger=self._ledger)

    def _judge(self) -> ConditionJudge:
        """A judge for this page."""
        return ConditionJudge(ElementReader(PageElements(self._page)))
