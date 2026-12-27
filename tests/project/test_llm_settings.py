import sys

import pytest
from pydantic import ValidationError

from plainwright import Plainwright
from plainwright.errors import ModelUnavailableError
from plainwright.llm import LlmSettings

# Each provider, with the variable that holds its key and a model of its own.
PROVIDERS = [
    ("google", "GOOGLE_API_KEY", "gemini-3.5-flash-lite"),
    ("openai", "OPENAI_API_KEY", "gpt-6-luna"),
    ("anthropic", "ANTHROPIC_API_KEY", "claude-haiku-5-5"),
    ("meta", "META_API_KEY", "muse-spark-1.3"),
    ("xai", "XAI_API_KEY", "grok-4.7"),
]


def test_no_model_configured_says_what_to_do() -> None:
    """There is no default model, so nothing is billed until one is chosen."""
    with pytest.raises(ValueError, match="LLM_MODEL"):
        LlmSettings.load()


def test_env_var_sets_the_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """LLM_MODEL alone is enough, and the other settings take their defaults."""
    monkeypatch.setenv("LLM_MODEL", "openai:some-model")
    settings = LlmSettings.load()
    assert settings.model == "openai:some-model"
    assert settings.max_candidates == 25
    assert settings.retries == 1


def test_config_file_is_read(write_llm_config) -> None:
    """config/llm.json in the project root can set every field."""
    write_llm_config({"model": "openai:from-file", "max_candidates": 10, "retries": 0})
    settings = LlmSettings.load()
    assert (settings.model, settings.max_candidates, settings.retries) == (
        "openai:from-file",
        10,
        0,
    )


def test_env_vars_beat_the_file(write_llm_config, monkeypatch: pytest.MonkeyPatch) -> None:
    """Environment variables override the file, which suits CI."""
    write_llm_config({"model": "openai:from-file", "max_candidates": 10})
    monkeypatch.setenv("LLM_MODEL", "openai:from-env")
    monkeypatch.setenv("LLM_MAX_CANDIDATES", "5")
    settings = LlmSettings.load()
    assert (settings.model, settings.max_candidates) == ("openai:from-env", 5)


def test_unknown_key_is_an_error(write_llm_config) -> None:
    """A misspelt key is rejected instead of being ignored."""
    write_llm_config({"model": "openai:x", "max_candidate": 5})
    with pytest.raises(ValidationError):
        LlmSettings.load()


def test_candidate_cap_must_allow_a_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    """A cap below 2 makes no sense, since one candidate never reaches the model."""
    monkeypatch.setenv("LLM_MODEL", "openai:x")
    monkeypatch.setenv("LLM_MAX_CANDIDATES", "1")
    with pytest.raises(ValidationError):
        LlmSettings.load()


def test_provider_and_model_are_joined(monkeypatch: pytest.MonkeyPatch) -> None:
    """LLM_PROVIDER and LLM_MODEL together make the provider:name that Pydantic AI expects."""
    monkeypatch.setenv("LLM_PROVIDER", "google")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.5-flash-lite")
    assert LlmSettings.load().model == "google:gemini-3.5-flash-lite"


def test_a_model_that_already_has_a_provider_is_left_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """provider:name in LLM_MODEL wins, so there is one obvious way to be exact."""
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_MODEL", "google:gemini-3.5-flash-lite")
    assert LlmSettings.load().model == "google:gemini-3.5-flash-lite"


def test_a_model_without_a_provider_says_what_to_do(monkeypatch: pytest.MonkeyPatch) -> None:
    """A bare model name cannot be guessed at, so the error names the variable to set."""
    monkeypatch.setenv("LLM_MODEL", "gemini-3.5-flash-lite")
    with pytest.raises(ValueError, match="LLM_PROVIDER"):
        LlmSettings.load()


def test_the_env_file_is_read(project_root) -> None:
    """A .env file in the project root configures the model, so no shell setup is needed."""
    (project_root / ".env").write_text("LLM_PROVIDER=google\nLLM_MODEL=gemini-3.5-flash-lite\n")
    assert LlmSettings.load().model == "google:gemini-3.5-flash-lite"


def test_real_environment_variables_beat_the_env_file(
    project_root, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CI and the shell can override a developer's local .env."""
    (project_root / ".env").write_text("LLM_MODEL=openai:from-file\n")
    monkeypatch.setenv("LLM_MODEL", "openai:from-shell")
    assert LlmSettings.load().model == "openai:from-shell"


def test_the_provider_can_come_from_the_config_file(write_llm_config) -> None:
    """config/llm.json may split the model the same way."""
    write_llm_config({"provider": "google", "model": "gemini-3.5-flash-lite"})
    assert LlmSettings.load().model == "google:gemini-3.5-flash-lite"


def test_a_missing_api_key_is_a_plainwright_error(browser_page: object = None) -> None:
    """It says which model could not be used."""
    with pytest.raises(ModelUnavailableError, match="openai"):
        Plainwright(browser_page, settings=LlmSettings(model="openai:gpt-6-luna"))


@pytest.mark.parametrize(("provider", "key", "model"), PROVIDERS)
def test_every_provider_can_be_chosen(
    provider: str, key: str, model: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The provider, the model and the provider's own key are all it takes."""
    monkeypatch.setenv("LLM_PROVIDER", provider)
    monkeypatch.setenv("LLM_MODEL", model)
    monkeypatch.setenv(key, "test-key-not-real")
    Plainwright(None, settings=LlmSettings.load())


@pytest.mark.parametrize(("provider", "key", "model"), PROVIDERS)
def test_every_provider_names_its_missing_key(provider: str, key: str, model: str) -> None:
    """The author is told which variable to set."""
    with pytest.raises(ModelUnavailableError, match=key):
        Plainwright(None, settings=LlmSettings(model=f"{provider}:{model}"))


@pytest.mark.parametrize(("provider", "package"), [("anthropic", "anthropic"), ("xai", "xai_sdk")])
def test_a_missing_package_names_the_extra(
    provider: str, package: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A provider that is not installed is a plainwright error that says what to add."""
    # None makes the import fail, as it does when the package is not there.
    monkeypatch.setitem(sys.modules, package, None)
    monkeypatch.delitem(sys.modules, f"pydantic_ai.providers.{provider}", raising=False)
    with pytest.raises(ModelUnavailableError, match=rf"plainwright\[{provider}\]"):
        Plainwright(None, settings=LlmSettings(model=f"{provider}:some-model"))
