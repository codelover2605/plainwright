"""Read a sentence with a model, then check the reading in code.

draft.py      the structured answer the model must give: one to three readings
prompt.py     what the model is told, written from the verb tables
examples.py   the worked examples in it
tasks.py      ParsingTask: what differs between actions, conditions and extracts
sentence.py   Sentence: what is really written in it
word_order.py tells a swapped value and target
checker.py    DraftChecker: checks the facts of each reading
parser.py     LlmInstructionParser: ties them together
"""

from plainwright.engine.parser.llm_parser.checker import DraftChecker
from plainwright.engine.parser.llm_parser.draft import (
    DraftElement,
    DraftInstruction,
    DraftParseResult,
)
from plainwright.engine.parser.llm_parser.parser import LlmInstructionParser
from plainwright.engine.parser.llm_parser.tasks import (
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
