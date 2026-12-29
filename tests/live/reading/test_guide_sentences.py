"""Is every sentence in the guides understood as they say?"""

from __future__ import annotations

import pytest
from benchmark import judge
from guide_sentences import ACT, CONDITION, EXTRACT
from sentences import read_or_refuse

from plainwright.engine.parser import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    ParsingTask,
)

SENTENCES = [
    pytest.param(task, sentence, meant, id=sentence)
    for task, group in (
        (ACT_PARSING, ACT),
        (CONDITION_PARSING, CONDITION),
        (EXTRACT_PARSING, EXTRACT),
    )
    for sentence, meant in group
]


@pytest.mark.parametrize(("task", "sentence", "meant"), SENTENCES)
async def test_a_guide_sentence_is_understood(
    task: ParsingTask, sentence: str, meant: tuple | None
) -> None:
    """It is read as meant, or refused where the guide says so."""
    best = await read_or_refuse(task, sentence)
    assert judge(best, meant) == "right", best and best.described


async def test_a_drag_ends_where_the_guide_says() -> None:
    """The one step with a second element."""
    best = await read_or_refuse(ACT_PARSING, "drag the Invoices card to the Archive column")
    assert best is not None
    assert best.destination is not None
    assert best.destination.text == "Archive"
