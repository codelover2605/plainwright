"""The kinds of sentence the parser can read."""

from __future__ import annotations

from dataclasses import dataclass

from plainwright.engine.parser.llm_parser.coverage import (
    ACT_COVERAGE,
    CONDITION_COVERAGE,
    READ_COVERAGE,
    SentenceCoverage,
)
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
    # Which words such a sentence may use outside its names and value.
    coverage: SentenceCoverage


ACT_PARSING = ParsingTask(
    "act", "parse", DraftParseResult, PARSE_INSTRUCTIONS, PROMPT_VERSION, ACT_COVERAGE
)

CONDITION_PARSING = ParsingTask(
    "condition",
    "parse-condition",
    DraftConditionResult,
    CONDITION_INSTRUCTIONS,
    CONDITION_PROMPT_VERSION,
    CONDITION_COVERAGE,
)

EXTRACT_PARSING = ParsingTask(
    "extract",
    "parse-extract",
    DraftReadResult,
    EXTRACT_INSTRUCTIONS,
    EXTRACT_PROMPT_VERSION,
    READ_COVERAGE,
)
