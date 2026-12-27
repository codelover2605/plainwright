"""Which model plainwright asks, and the one way every model call is made."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field
from pydantic_ai import Agent, RunContext
from pydantic_ai.exceptions import ModelAPIError, UnexpectedModelBehavior, UserError
from pydantic_ai.models import Model, infer_model
from pydantic_ai.usage import RunUsage

from plainwright.config import ProjectConfig
from plainwright.errors import ModelAnswerError, ModelUnavailableError
from plainwright.usage import ModelCall, UsageLedger

# What a call is given besides its prompt (the sentence, the offered ids) and what it returns.
Deps = TypeVar("Deps")
Output = TypeVar("Output", bound=BaseModel)


class LlmSettings(BaseModel):
    """The validated model settings.

    Read from ``.env`` and the environment, and from ``config/llm.json``. Environment variables
    win over the file. The model is named in one of two ways:

      - ``LLM_PROVIDER=google`` and ``LLM_MODEL=gemini-3.5-flash-lite``
      - ``LLM_MODEL=google:gemini-3.5-flash-lite``, with no provider variable

    There is no default model, so nothing is billed until the author picks one. API keys are
    never read here: the provider's own variable supplies them (``GEMINI_API_KEY``,
    ``OPENAI_API_KEY``, ``ANTHROPIC_API_KEY``, ``META_API_KEY``, ``XAI_API_KEY``).
    """

    model_config = ConfigDict(extra="forbid")

    # The model as "provider:name", such as "google:gemini-3.5-flash-lite". None when no model may
    # be asked.
    model: str | None
    # The most candidates that may be sent to the model for one step. It bounds the prompt.
    max_candidates: int = Field(default=25, ge=2)
    # How many times the model may retry after an unusable answer, before the step fails.
    retries: int = Field(default=1, ge=0)
    # The longest one model request may take, in seconds.
    timeout_seconds: float = Field(default=30.0, gt=0)

    @classmethod
    def load(cls, *, needs_model: bool = True) -> LlmSettings:
        """Read the settings. Raises ValueError, with what to do, when no model is set.

        Without ``needs_model`` the model is left out, even if one is set, so no key is needed.
        """
        ProjectConfig.load_env_file()
        merged = ProjectConfig.read_json("llm")
        for variable, key in (
            ("LLM_PROVIDER", "provider"),
            ("LLM_MODEL", "model"),
            ("LLM_MAX_CANDIDATES", "max_candidates"),
            ("LLM_TIMEOUT_SECONDS", "timeout_seconds"),
        ):
            if value := os.environ.get(variable):
                merged[key] = value  # pydantic turns "25" into 25

        provider = merged.pop("provider", None)
        name = merged.get("model")
        merged["model"] = cls._join_provider(provider, name) if needs_model else None
        return cls(**merged)

    @staticmethod
    def _join_provider(provider: str | None, model: str | None) -> str:
        """Make "provider:name" from the two parts, or accept a model that already has both."""
        if not model:
            raise ValueError(
                "No model is configured. Set LLM_PROVIDER and LLM_MODEL (for example "
                "google and gemini-3.5-flash-lite), in .env, the environment or "
                f"{ProjectConfig.describe_json('llm')}."
            )
        if ":" in model:
            return model
        if not provider:
            raise ValueError(
                f"The model {model!r} has no provider. Set LLM_PROVIDER (for example google or "
                "openai), or write the model as provider:name."
            )
        return f"{provider}:{model}"


class LlmRunner(Generic[Deps, Output]):
    """Makes one kind of model call: sends a prompt, checks the answer, records the tokens.

    The parser and the picker each own one runner. They supply what differs: the prompt, the
    shape of the answer, and a check on it. The runner supplies everything else, so every
    model call in plainwright is made, retried and counted the same way.
    """

    # Providers whose package is not installed with plainwright. Each has an extra of the same name.
    _EXTRAS = ("anthropic", "xai")

    # The Pydantic AI agent that sends the requests. None when no model may be asked.
    _agent: Agent[Deps, Output] | None
    # What the call is for, such as "parse" or "pick". Recorded with its usage.
    _stage: str
    # The version of the prompt, recorded with its usage.
    _prompt_version: int
    # The model's name, recorded with its usage.
    _model_name: str
    # Where token use is recorded. None records nothing.
    _ledger: UsageLedger | None

    def __init__(
        self,
        *,
        stage: str,
        prompt_version: int,
        model: Model | str | None,
        output_type: type[Output],
        instructions: str,
        deps_type: type[Deps],
        check: Callable[[RunContext[Deps], Output], Output],
        retries: int,
        ledger: UsageLedger | None,
        timeout: float = 30.0,
    ) -> None:
        """Set up the call.

        ``model`` is a "provider:name" string or a Pydantic AI model object. A string is turned
        into a model now, so a missing API key or package fails here, with what to do, and
        not in the middle of a test run. With None, every call fails.

        ``check`` looks at each answer. It returns the answer when it is fine, and raises
        ``ModelRetry`` with the reason when it is not, which sends the reason back to the model.
        After ``retries`` such corrections the call fails.
        """
        model_object = self._build_model(model) if isinstance(model, str) else model
        self._agent = None
        self._stage = stage
        self._prompt_version = prompt_version
        self._model_name = UsageLedger.label_of(model_object) if model_object else "none"
        self._ledger = ledger
        if model_object is None:
            return
        self._agent = Agent(
            model_object,
            output_type=output_type,
            instructions=instructions,
            deps_type=deps_type,
            retries=retries,
            model_settings={"timeout": timeout},
        )
        self._agent.output_validator(check)

    async def run(self, prompt: str, deps: Deps) -> Output:
        """Send the prompt and return the checked answer.

        Raises ``ModelAnswerError`` when the model still gives no usable answer after its
        retries, and ``ModelUnavailableError`` when the provider cannot be reached or refuses
        the request. The tokens are recorded whenever a ledger was given, failed calls included.
        """
        if self._agent is None:
            raise ModelUnavailableError("No model may be asked here.")
        usage = RunUsage()
        try:
            run = await self._agent.run(prompt, deps=deps, usage=usage)
        except UnexpectedModelBehavior as error:
            raise ModelAnswerError(str(error)) from error
        except ModelAPIError as error:
            raise ModelUnavailableError(
                f"The model {self._model_name} could not be used: {error}"
            ) from error
        finally:
            if self._ledger is not None and usage.requests:
                self._ledger.record(self._call_from(usage))
        return run.output

    @classmethod
    def _build_model(cls, name: str) -> Model:
        """Make the model from "provider:name", or raise ``ModelUnavailableError`` saying why not."""
        try:
            return infer_model(name)
        except UserError as error:
            raise ModelUnavailableError(f"The model {name} could not be used: {error}") from error
        except ImportError as error:
            provider = name.partition(":")[0]
            advice = str(error)
            if provider in cls._EXTRAS:
                advice = (
                    f"its package is not installed. Add the {provider!r} extra where your project "
                    f"lists plainwright, as in plainwright[{provider}]. ({error})"
                )
            raise ModelUnavailableError(f"The model {name} could not be used: {advice}") from error

    def _call_from(self, usage: RunUsage) -> ModelCall:
        """The ledger entry for one finished run."""
        return ModelCall(
            stage=self._stage,
            model=self._model_name,
            prompt_version=self._prompt_version,
            requests=usage.requests,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            details=dict(usage.details or {}),
        )
