"""Shared steps can be methods of a class that holds ``ui``."""

from __future__ import annotations

from pathlib import Path

from plainwright import Flow
from plainwright.engine.cache import Caller


class RecordingUi:
    """Stands in for ``Plainwright``, and notes what was asked and from which file."""

    def __init__(self) -> None:
        """Nothing was asked yet."""
        self.asked: list[tuple[str, str]] = []

    async def act(self, sentence: str) -> None:
        """Note the step, finding its file the way ``Plainwright`` does."""
        self.asked.append((sentence, Path(Caller.find().path).name))


class NoticeFlow(Flow):
    """A flow with one step."""

    async def close_notice(self) -> None:
        """Close the notice."""
        await self.ui.act("click Close")


async def test_each_flow_uses_the_ui_it_was_made_with() -> None:
    """Two tests at once must never act on each other's page."""
    one, two = RecordingUi(), RecordingUi()
    await NoticeFlow(one).close_notice()
    assert (len(one.asked), len(two.asked)) == (1, 0)


async def test_a_step_belongs_to_the_file_the_flow_is_written_in() -> None:
    """That is where its cache entry goes, and not under the file of the base class."""
    ui = RecordingUi()
    await NoticeFlow(ui).close_notice()
    assert ui.asked == [("click Close", "test_flow.py")]
