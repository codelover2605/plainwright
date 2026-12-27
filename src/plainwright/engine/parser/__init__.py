"""Turn the author's sentence into an Instruction.

instruction.py   the result: Instruction, Element and ParseResult
verbs.py         the actions and conditions there are, and what each one means
kinds.py         the words for kinds of thing that the page can be checked for
llm_parser/      a model reads the sentence and code checks the facts
saved_readings/  saves how each sentence was read, and replays it
"""

from plainwright.engine.parser.instruction import (
    Element,
    Instruction,
    InstructionParser,
    ParseResult,
)
from plainwright.engine.parser.kinds import KINDS, Kind
from plainwright.engine.parser.llm_parser import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    DraftChecker,
    DraftElement,
    DraftInstruction,
    DraftParseResult,
    LlmInstructionParser,
    ParsingTask,
)
from plainwright.engine.parser.verbs import ACT_VERBS, PRESENCE_VERBS, VERBS

__all__ = [
    "ACT_PARSING",
    "ACT_VERBS",
    "CONDITION_PARSING",
    "EXTRACT_PARSING",
    "KINDS",
    "PRESENCE_VERBS",
    "VERBS",
    "DraftChecker",
    "DraftElement",
    "DraftInstruction",
    "DraftParseResult",
    "Element",
    "Instruction",
    "InstructionParser",
    "Kind",
    "LlmInstructionParser",
    "ParseResult",
    "ParsingTask",
]
