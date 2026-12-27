import json
import os
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import pytest
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page, async_playwright
from pydantic_ai import models

# Every variable plainwright, or the providers it uses, reads.
_ENVIRONMENT = (
    "PLAINWRIGHT_BROWSER",
    "PLAINWRIGHT_HEADLESS",
    "PLAINWRIGHT_VIEWPORT",
    "PLAINWRIGHT_CACHE",
    "PLAINWRIGHT_CACHE_FOLDER",
    "PLAINWRIGHT_LOG",
    "PLAINWRIGHT_FAILURES",
    "LLM_PROVIDER",
    "LLM_MODEL",
    "LLM_MAX_CANDIDATES",
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "ANTHROPIC_API_KEY",
    "META_API_KEY",
    "XAI_API_KEY",
)


@pytest.fixture(autouse=True)
def project_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run each test in an empty directory with none of the config env vars set."""
    monkeypatch.chdir(tmp_path)
    # A request to a real model raises, whatever keys the machine has.
    monkeypatch.setattr(models, "ALLOW_MODEL_REQUESTS", False)
    for var in _ENVIRONMENT:
        # Setting first makes pytest restore the variable afterwards, even if a test's
        # .env file adds it again.
        monkeypatch.setenv(var, "")
        monkeypatch.delenv(var)
    # Pydantic AI prints a banner and checks for updates online unless told not to.
    monkeypatch.setenv("PYDANTIC_AI_NO_BANNER", "1")
    monkeypatch.setenv("PYDANTIC_AI_NO_VERSION_CHECK", "1")
    return tmp_path


@pytest.fixture
def write_llm_config(project_root: Path) -> Callable[[dict], None]:
    """Write config/llm.json in the test's project root."""

    def write(settings: dict) -> None:
        """Write config/llm.json under the test's project root."""
        folder = project_root / "config"
        folder.mkdir(exist_ok=True)
        (folder / "llm.json").write_text(json.dumps(settings))

    return write


@pytest.fixture
def write_browser_config(project_root: Path) -> Callable[[str, dict], None]:
    """Write config/<browser>.json in the test's project root."""

    def write(browser: str, settings: dict) -> None:
        """Write config/<browser>.json under the test's project root."""
        folder = project_root / "config"
        folder.mkdir(exist_ok=True)
        (folder / f"{browser}.json").write_text(json.dumps(settings))

    return write


@pytest.fixture
async def browser_page() -> AsyncIterator[Page]:
    """A headless chromium page, or skip the test when chromium is not installed."""
    async with async_playwright() as pw:
        try:
            browser = await pw.chromium.launch(headless=True)
        except PlaywrightError:
            if os.environ.get("CI"):
                raise  # a skipped browser test must never look like a pass in CI
            pytest.skip("chromium is not installed")
        page = await browser.new_page()
        yield page
        await browser.close()
