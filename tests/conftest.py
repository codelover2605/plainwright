import json
from collections.abc import Callable
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def project_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Run each test in an empty directory with none of the config env vars set."""
    monkeypatch.chdir(tmp_path)
    for var in ("BROWSER", "HEADLESS", "VIEWPORT"):
        monkeypatch.delenv(var, raising=False)
    return tmp_path


@pytest.fixture
def write_browser_config(project_root: Path) -> Callable[[str, dict], None]:
    """Write config/<browser>.json in the test's project root."""

    def write(browser: str, settings: dict) -> None:
        """Write config/<browser>.json under the test's project root."""
        folder = project_root / "config"
        folder.mkdir(exist_ok=True)
        (folder / f"{browser}.json").write_text(json.dumps(settings))

    return write
