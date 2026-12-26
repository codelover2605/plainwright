"""Ask the configured model how it reads one sentence."""

from plainwright.engine.parser import Instruction, LlmInstructionParser, ParsingTask
from plainwright.errors import InstructionError
from plainwright.llm import LlmSettings


async def read(task: ParsingTask, sentence: str) -> Instruction:
    """The best reading. Raises ``InstructionError`` when the sentence is refused."""
    parser = LlmInstructionParser.from_settings(LlmSettings.load(), task=task)
    return (await parser.parse(sentence)).best


async def read_or_refuse(task: ParsingTask, sentence: str) -> Instruction | None:
    """The best reading, or None when the sentence is refused."""
    try:
        return await read(task, sentence)
    except InstructionError:
        return None
