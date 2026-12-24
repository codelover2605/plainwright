"""A sentence is read once, saved, and replayed."""

from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import reading
from llm_helpers import scripted_model
from plainwright import Plainwright
from plainwright.engine.parser import ACT_PARSING, LlmInstructionParser
from plainwright.engine.parser.readings import (
    ReadingMode,
    ReadingSettings,
    ReadingStore,
    SavedReadingParser,
)
from plainwright.errors import InstructionError, ReadingError
from plainwright.llm import LlmSettings


def saved_parser(
    path: Path, mode: ReadingMode, *readings: dict
) -> tuple[SavedReadingParser, list[str]]:
    """A parser whose model answers with ``readings``, and the prompts it was sent."""
    model, prompts = scripted_model({"readings": list(readings)})
    parser = LlmInstructionParser(model, task=ACT_PARSING)
    return SavedReadingParser(parser, ReadingStore(path), "act", mode), prompts


async def test_a_sentence_is_read_once(tmp_path: Path) -> None:
    """The second time, in any mode, no model is asked."""
    path = tmp_path / "readings.yaml"
    first, prompts = saved_parser(path, "record", reading("click", "Save"))
    read = await first.parse("click Save")
    again, later = saved_parser(path, "locked", reading("click", "Other"))
    assert (await again.parse("click Save")) == read
    assert len(prompts) == 1 and later == []


async def test_locked_mode_refuses_a_new_sentence(tmp_path: Path) -> None:
    """CI never reads a sentence nobody reviewed."""
    parser, prompts = saved_parser(tmp_path / "r.yaml", "locked", reading("click", "Save"))
    with pytest.raises(ReadingError, match="no saved reading"):
        await parser.parse("click Save")
    assert prompts == []


async def test_a_doubtful_reading_waits_for_approval(tmp_path: Path) -> None:
    """It is saved, refused, and runs once the needs_review lines are deleted."""
    path = tmp_path / "readings.yaml"
    parser, _ = saved_parser(path, "record", reading("click", "Save"))
    with pytest.raises(ReadingError, match="'blue' is ignored"):
        await parser.parse("click the blue Save button")
    text = path.read_text()
    start = text.index("  needs_review:")
    path.write_text(text[:start] + text[text.index("  recorded:") :])
    best = (await parser.parse("click the blue Save button")).best
    assert (best.action, best.target.text, best.ignored) == ("click", "Save", ("blue",))


async def test_a_reading_that_breaks_a_hard_rule_is_not_saved(tmp_path: Path) -> None:
    """There is nothing to approve."""
    path = tmp_path / "readings.yaml"
    parser, _ = saved_parser(path, "record", reading("click", "Submit"))
    with pytest.raises(InstructionError):
        await parser.parse("click Save")
    assert not path.exists()


async def test_a_hand_edit_is_held_to_the_hard_rules(tmp_path: Path) -> None:
    """A reviewer cannot type in a name the sentence does not have."""
    path = tmp_path / "readings.yaml"
    parser, _ = saved_parser(path, "record", reading("click", "Save"))
    await parser.parse("click Save")
    path.write_text(path.read_text().replace("text: Save", "text: Delete"))
    with pytest.raises(InstructionError):
        await parser.parse("click Save")


async def test_the_entry_point_records_and_replays(browser_page: Page, tmp_path: Path) -> None:
    """The settings reach the parsers."""
    path = tmp_path / "readings.yaml"
    await browser_page.set_content("<button onclick='window.done=1'>Save</button>")
    pw = Plainwright(
        browser_page,
        settings=LlmSettings(model="test"),
        readings=ReadingSettings("locked", path),
    )
    with pytest.raises(ReadingError):
        await pw.act("click Save")


@pytest.mark.parametrize("mode", ["off", "record", "locked"])
def test_the_mode_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    """A mode that is set wins, in CI or not."""
    monkeypatch.setenv("CI", "true")
    monkeypatch.setenv("PLAINWRIGHT_READINGS", mode)
    assert ReadingSettings.load().mode == mode


@pytest.mark.parametrize(
    ("ci", "mode"), [("", "record"), ("false", "record"), ("true", "locked"), ("1", "locked")]
)
def test_the_default_mode_is_locked_in_ci(
    monkeypatch: pytest.MonkeyPatch, ci: str, mode: str
) -> None:
    """A build never runs a reading nobody has seen."""
    monkeypatch.setenv("CI", ci)
    assert ReadingSettings.load().mode == mode


def test_an_unknown_mode_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    """A typing mistake must not quietly turn saved readings off."""
    monkeypatch.setenv("PLAINWRIGHT_READINGS", "lock")
    with pytest.raises(ValueError, match="lock"):
        ReadingSettings.load()
