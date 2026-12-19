"""Scripted models for tests that must never touch the network."""

from __future__ import annotations

from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel


def scripted_model(*answers: dict) -> tuple[FunctionModel, list[str]]:
    """A model that gives each answer in turn and records every prompt it was sent.

    When the answers run out, the last one is repeated, so a model that stays wrong can be
    scripted with a single answer.
    """
    prompts: list[str] = []
    remaining = list(answers)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        """Return the next scripted answer as the structured output."""
        prompts.append(str(messages[-1]))
        args = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])

    return FunctionModel(respond), prompts
