"""Live tests use a real model and a real website, so they run only on purpose.

Run them with `PLAINWRIGHT_LIVE=1`, after setting the model and its key in `.env`.
"""

from pathlib import Path

import pytest

# The repository root, where .env and config/ live.
REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def project_root(monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run from the repository root with the real environment, so .env is found.

    This replaces the fixture of the same name in tests/conftest.py, which runs each offline
    test in an empty folder with no settings.
    """
    monkeypatch.chdir(REPO_ROOT)
    monkeypatch.setenv("PYDANTIC_AI_NO_BANNER", "1")
    monkeypatch.setenv("PYDANTIC_AI_NO_VERSION_CHECK", "1")
    return REPO_ROOT
