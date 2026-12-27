"""The kinds of sentence the parser can read."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.parser.llm_parser.draft import (
    DraftActResult,
    DraftConditionResult,
    DraftParseResult,
    DraftReadResult,
)
from plainwright.engine.parser.llm_parser.parsing_prompt import (
    ACT_INSTRUCTIONS,
    ACT_PROMPT_VERSION,
    CONDITION_INSTRUCTIONS,
    CONDITION_PROMPT_VERSION,
    EXTRACT_INSTRUCTIONS,
    EXTRACT_PROMPT_VERSION,
)


@dataclass(frozen=True)
class ParsingTask:
    """What differs between reading an action, a condition and an extract sentence."""

    # What the sentence is for, as saved readings name it.
    kind: str
    # The name the tokens are recorded under.
    stage: str
    # The shape the model must answer with, which limits the verbs it can use.
    output_type: type[DraftParseResult]
    # What the model is told.
    instructions: str
    # The version of those instructions.
    prompt_version: int


ACT_PARSING = ParsingTask(
    kind="act",
    stage="parse",
    output_type=DraftActResult,
    instructions=ACT_INSTRUCTIONS,
    prompt_version=ACT_PROMPT_VERSION,
)

CONDITION_PARSING = ParsingTask(
    kind="condition",
    stage="parse-condition",
    output_type=DraftConditionResult,
    instructions=CONDITION_INSTRUCTIONS,
    prompt_version=CONDITION_PROMPT_VERSION,
)

EXTRACT_PARSING = ParsingTask(
    kind="extract",
    stage="parse-extract",
    output_type=DraftReadResult,
    instructions=EXTRACT_INSTRUCTIONS,
    prompt_version=EXTRACT_PROMPT_VERSION,
)
