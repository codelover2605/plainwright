"""Live tests use a real model and a real website, so they run only on purpose.

Run them with `PLAINWRIGHT_LIVE=1`, after setting the model and its key in `.env`. Without it,
every test in this folder is skipped.

    $env:PLAINWRIGHT_LIVE = "1"; uv run pytest tests/live

reading/    does the model understand a sentence? No page. Run it after changing a prompt or model
swag_labs/  does each kind of step work on a real page?
order_flow/ does a whole journey work, with the ui fixture that other projects use?

Tests that log in use the public account in demo_account.py.
"""

import os
from pathlib import Path

import pytest

# The repository root, where .env and config/ live.
REPO_ROOT = Path(__file__).resolve().parents[2]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip this whole folder unless live tests were asked for."""
    if os.environ.get("PLAINWRIGHT_LIVE") == "1":
        return
    here = Path(__file__).parent
    skip = pytest.mark.skip(reason="live test: set PLAINWRIGHT_LIVE=1 to run it")
    for item in items:
        if here in item.path.parents:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def project_root(monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run from the repository root with the real environment, so .env is found.

    This replaces the fixture of the same name in tests/conftest.py, which runs each offline
    test in an empty folder with no settings.
    """
    monkeypatch.chdir(REPO_ROOT)
    # A replayed reading would not test the model, and a recorded one would land in the repository.
    monkeypatch.setenv("PLAINWRIGHT_CACHE", "off")
    monkeypatch.setenv("PYDANTIC_AI_NO_BANNER", "1")
    monkeypatch.setenv("PYDANTIC_AI_NO_VERSION_CHECK", "1")
    return REPO_ROOT
