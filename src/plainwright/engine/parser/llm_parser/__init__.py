"""Read a sentence with a model, then check the reading in code.

draft.py    the structured answer the model must give: one to three readings
prompt.py   what the model is told
checker.py  checks every part of each reading against the sentence
parser.py   LlmInstructionParser: ties the three together
"""

from plainwright.engine.parser.llm_parser.checker import DraftChecker
from plainwright.engine.parser.llm_parser.draft import (
    DraftElement,
    DraftInstruction,
    DraftParseResult,
)
from plainwright.engine.parser.llm_parser.parser import LlmInstructionParser

__all__ = [
    "DraftChecker",
    "DraftElement",
    "DraftInstruction",
    "DraftParseResult",
    "LlmInstructionParser",
]
