"""Which model plainwright asks, and how many candidates it may be shown."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# <consumer root>/config/llm.json
_CONFIG_FILE = Path("config") / "llm.json"


class LlmSettings(BaseModel):
    """The validated model settings.

    Layered, lowest to highest: ``config/llm.json`` in the working directory (the consumer's
    project root), then the ``LLM_MODEL`` and ``LLM_MAX_CANDIDATES`` environment variables.
    There is no default model, so nothing is billed until the author picks one.
    API keys are never read here. The provider's own environment variable supplies them
    (for OpenAI, ``OPENAI_API_KEY``).
    """

    model_config = ConfigDict(extra="forbid")

    # The model as "provider:name", such as "openai:<model name>".
    model: str
    # The most candidates that may be sent to the model for one step. It bounds the prompt.
    max_candidates: int = Field(default=25, ge=2)
    # How many times the model may retry after an unusable answer, before the step fails.
    retries: int = Field(default=1, ge=0)

    @classmethod
    def load(cls) -> LlmSettings:
        """Read the settings. Raises ValueError, with what to do, when no model is set."""
        merged: dict[str, Any] = {}
        user_file = Path.cwd() / _CONFIG_FILE
        if user_file.is_file():
            merged.update(json.loads(user_file.read_text("utf-8")))
        if model := os.environ.get("LLM_MODEL"):
            merged["model"] = model
        if max_candidates := os.environ.get("LLM_MAX_CANDIDATES"):
            merged["max_candidates"] = max_candidates  # pydantic turns "25" into 25
        if not merged.get("model"):
            raise ValueError(
                "No model is configured. Set LLM_MODEL (for example openai:<model name>) "
                f"or add a 'model' to {_CONFIG_FILE.as_posix()}."
            )
        return cls(**merged)
