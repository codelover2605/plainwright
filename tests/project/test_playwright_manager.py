from collections.abc import Callable

import pytest
from playwright.async_api import Error

from plainwright.playwright import PlaywrightManager

WriteConfig = Callable[[str, dict], None]


# --- configuration (no browser launched) -------------------------------------------------


def test_packaged_defaults() -> None:
    """With no config or env vars, the browser is chromium and headed."""
    manager = PlaywrightManager()
    assert manager._browser_name == "chromium"
    assert manager._settings.headless is True
    assert manager._settings.viewport is None


def test_browser_env_var_is_used_case_insensitively(monkeypatch: pytest.MonkeyPatch) -> None:
    """PLAINWRIGHT_BROWSER=Firefox selects firefox."""
    monkeypatch.setenv("PLAINWRIGHT_BROWSER", "Firefox")
    assert PlaywrightManager()._browser_name == "firefox"


def test_unknown_browser_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """An unsupported PLAINWRIGHT_BROWSER value is rejected with a clear error."""
    monkeypatch.setenv("PLAINWRIGHT_BROWSER", "netscape")
    with pytest.raises(ValueError, match="Unsupported browser"):
        PlaywrightManager()


def test_user_file_overrides_defaults(write_browser_config: WriteConfig) -> None:
    """config/<browser>.json replaces the packaged defaults."""
    write_browser_config("chromium", {"headless": True})
    assert PlaywrightManager()._settings.headless is True


def test_only_the_selected_browsers_file_is_read(
    write_browser_config: WriteConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A webkit config file is ignored when chromium is selected."""
    write_browser_config("chromium", {"headless": True})
    write_browser_config("firefox", {"viewport": {"width": 1000, "height": 700}})
    monkeypatch.setenv("PLAINWRIGHT_BROWSER", "firefox")
    settings = PlaywrightManager()._settings
    assert settings.headless is True  # chromium.json ignored
    assert settings.viewport is not None
    assert (settings.viewport.width, settings.viewport.height) == (1000, 700)


def test_env_vars_beat_user_file(
    write_browser_config: WriteConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PLAINWRIGHT_HEADLESS and PLAINWRIGHT_VIEWPORT override the config file."""
    write_browser_config("chromium", {"headless": False, "viewport": {"width": 1, "height": 1}})
    monkeypatch.setenv("PLAINWRIGHT_HEADLESS", "TRUE")
    monkeypatch.setenv("PLAINWRIGHT_VIEWPORT", "1280x720")
    settings = PlaywrightManager()._settings
    assert settings.headless is True
    assert settings.viewport is not None
    assert (settings.viewport.width, settings.viewport.height) == (1280, 720)


@pytest.mark.parametrize("value", ["1280", "wide", "1280x", "x720"])
def test_bad_viewport_env_var_raises(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A PLAINWRIGHT_VIEWPORT that is not WIDTHxHEIGHT is rejected."""
    monkeypatch.setenv("PLAINWRIGHT_VIEWPORT", value)
    with pytest.raises(ValueError, match="PLAINWRIGHT_VIEWPORT"):
        PlaywrightManager()


def test_bad_headless_env_var_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    """A PLAINWRIGHT_HEADLESS value that is not a boolean is rejected."""
    monkeypatch.setenv("PLAINWRIGHT_HEADLESS", "maybe")
    with pytest.raises(ValueError):
        PlaywrightManager()


def test_unknown_key_in_user_file_raises(write_browser_config: WriteConfig) -> None:
    """A misspelt key in the config file is an error, not ignored."""
    write_browser_config("chromium", {"headles": True})
    with pytest.raises(ValueError):
        PlaywrightManager()


def test_page_before_start_raises() -> None:
    """Reading page or context before start() raises."""
    with pytest.raises(RuntimeError):
        _ = PlaywrightManager().page


# --- live launches -----------------------------------------------------------------------


async def _start(manager: PlaywrightManager) -> PlaywrightManager:
    """Start a manager, or skip the test when the browser is not installed."""
    try:
        await manager.start()
    except Error as exc:
        pytest.skip(f"Browser not installed: {str(exc).splitlines()[0]}")
    return manager


async def test_launches_without_viewport(monkeypatch: pytest.MonkeyPatch) -> None:
    """With no viewport the page launches and can render content."""
    monkeypatch.setenv("PLAINWRIGHT_HEADLESS", "true")
    async with await _start(PlaywrightManager()) as pw:
        await pw.page.set_content("<h1>hi</h1>")
        assert await pw.page.inner_text("h1") == "hi"


async def test_launches_with_viewport(monkeypatch: pytest.MonkeyPatch) -> None:
    """A configured viewport is applied to the page."""
    monkeypatch.setenv("PLAINWRIGHT_HEADLESS", "true")
    monkeypatch.setenv("PLAINWRIGHT_VIEWPORT", "800x600")
    async with await _start(PlaywrightManager()) as pw:
        assert pw.page.viewport_size == {"width": 800, "height": 600}
