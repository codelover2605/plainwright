import pytest
from pydantic import ValidationError

from plainwright.llm import LlmSettings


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
