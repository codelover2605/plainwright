"""Read a sentence with a model, then check the reading in code.

llm_instruction_parser.py  LlmInstructionParser: ties the rest together. Start here
parsing_task.py            ParsingTask: what differs between actions, conditions and extracts
parsing_prompt.py          what the model is told, written from the verb tables
examples.py                the worked examples in it
draft.py                   the structured answer the model must give: one to three readings
draft_checker.py           DraftChecker: checks the facts of each reading
meaning_reader.py          MeaningReader: reads back the line that the cache saves
sentence.py                Sentence: what is really written in it
"""

from plainwright.engine.parser.llm_parser.draft import (
    DraftElement,
    DraftInstruction,
    DraftParseResult,
)
from plainwright.engine.parser.llm_parser.draft_checker import DraftChecker
from plainwright.engine.parser.llm_parser.llm_instruction_parser import LlmInstructionParser
from plainwright.engine.parser.llm_parser.parsing_task import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    ParsingTask,
)

__all__ = [
    "ACT_PARSING",
    "CONDITION_PARSING",
    "EXTRACT_PARSING",
    "DraftChecker",
    "DraftElement",
    "DraftInstruction",
    "DraftParseResult",
    "LlmInstructionParser",
    "ParsingTask",
]
