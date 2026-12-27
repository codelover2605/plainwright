"""Scripted models for tests that must never touch the network."""

from __future__ import annotations

from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from plainwright.engine.parser.llm_parser.sentence import Sentence


def accounted(sentence: str, reading: dict) -> dict:
    """The reading with every leftover word of the sentence put in ``asked_by``.

    Most tests are about something else, so they leave those parts out. One that gives
    ``asked_by`` itself gets the reading back as it is.
    """
    if "asked_by" in reading:
        return {"ignored": [], **reading}
    elements = [
        reading["target"] or {},
        reading.get("destination") or {},
        *reading.get("scopes", []),
    ]
    parts = [item.get(key) for item in elements for key in ("text", "control")]
    parts = [part for part in [*parts, reading.get("value")] if part]
    left = Sentence(sentence).unaccounted(parts, [], [])
    return {**reading, "asked_by": left or Sentence.words(sentence)[:1], "ignored": left}


def scripted_model(*answers: dict) -> tuple[FunctionModel, list[str]]:
    """A model that gives each answer in turn and records every prompt it was sent.

    When the answers run out, the last one is repeated, so a model that stays wrong can be
    scripted with a single answer. Readings are completed by ``accounted``.
    """
    prompts: list[str] = []
    remaining = list(answers)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        """Return the next scripted answer as the structured output."""
        prompts.append(str(messages[-1]))
        args = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        if "readings" in args:
            sentence = str(messages[0].parts[-1].content)
            args = {"readings": [accounted(sentence, item) for item in args["readings"]]}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    return FunctionModel(respond), prompts
