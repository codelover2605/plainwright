"""The two questions that the model is asked about elements."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.resolve.choose.picking_prompt import (
    NAMING_INSTRUCTIONS,
    NAMING_PROMPT_VERSION,
    PICKING_INSTRUCTIONS,
    PICKING_PROMPT_VERSION,
)


@dataclass(frozen=True)
class PickingTask:
    """One of the two questions."""

    # The name the tokens are recorded under.
    stage: str
    # What the model is told.
    instructions: str
    # The version of those instructions.
    prompt_version: int


# Which of several matches is meant?
PICKING = PickingTask("pick", PICKING_INSTRUCTIONS, PICKING_PROMPT_VERSION)

# What does the page call a target that nothing matches?
NAMING = PickingTask("name", NAMING_INSTRUCTIONS, NAMING_PROMPT_VERSION)
