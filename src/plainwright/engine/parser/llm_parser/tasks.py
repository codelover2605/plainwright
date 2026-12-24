"""The kinds of sentence the parser can read."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.parser.llm_parser.draft import (
    DraftConditionResult,
    DraftParseResult,
    DraftReadResult,
)
from plainwright.engine.parser.llm_parser.prompt import (
    CONDITION_INSTRUCTIONS,
    CONDITION_PROMPT_VERSION,
    EXTRACT_INSTRUCTIONS,
    EXTRACT_PROMPT_VERSION,
    PARSE_INSTRUCTIONS,
    PROMPT_VERSION,
)


@dataclass(frozen=True)
class ParsingTask:
    """What differs between reading an action, a condition and an extract sentence."""

    # The name the tokens are recorded under.
    stage: str
    # The shape the model must answer with, which limits the verbs it can use.
    output_type: type[DraftParseResult]
    # What the model is told.
    instructions: str
    # The version of those instructions.
    prompt_version: int


ACT_PARSING = ParsingTask("parse", DraftParseResult, PARSE_INSTRUCTIONS, PROMPT_VERSION)

CONDITION_PARSING = ParsingTask(
    "parse-condition", DraftConditionResult, CONDITION_INSTRUCTIONS, CONDITION_PROMPT_VERSION
)

EXTRACT_PARSING = ParsingTask(
    "parse-extract", DraftReadResult, EXTRACT_INSTRUCTIONS, EXTRACT_PROMPT_VERSION
)
