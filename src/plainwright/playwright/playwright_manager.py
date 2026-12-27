"""Playwright lifecycle management: start a browser, hand back a context and page."""

from __future__ import annotations

import json
import os
import re
from importlib import resources
from typing import Any, Self

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    async_playwright,
)
from pydantic import BaseModel, ConfigDict

from plainwright.config import ProjectConfig


class _Viewport(BaseModel):
    """A fixed browser viewport size."""

    model_config = ConfigDict(extra="forbid")

    # Width in pixels.
    width: int
    # Height in pixels.
    height: int


class _Settings(BaseModel):
    """The validated browser settings."""

    model_config = ConfigDict(extra="forbid")

    # Run without a visible window.
    headless: bool = True
    # None = no fixed viewport: the page fills the browser window (maximised when headed).
    viewport: _Viewport | None = None


class PlaywrightManager:
    """Owns the Playwright process, browser, context and page.

    The browser is chosen by the ``PLAINWRIGHT_BROWSER`` env var (``chromium`` by default; also
    ``firefox`` or ``webkit``). Its settings are layered, lowest to highest:

      1. packaged defaults (``assets/browser_config.json``)
      2. ``config/<browser>.json`` in the working directory (the consumer's project root);
         top-level keys replace the defaults, so give a complete ``viewport`` if you set one
      3. ``PLAINWRIGHT_HEADLESS`` (``true``/``false``) and ``PLAINWRIGHT_VIEWPORT`` (``1280x720``) env vars, which can
         also be set in a ``.env`` file in the working directory

    Usage::

        async with PlaywrightManager() as browser:
            await browser.page.goto("https://example.com")

    or, to receive the objects directly::

        manager = PlaywrightManager()
        context, page = await manager.start()
        ...
        await manager.stop()
    """

    # The browsers that can be asked for, and the one used when none is.
    _SUPPORTED_BROWSERS = ("chromium", "firefox", "webkit")
    _DEFAULT_BROWSER = "chromium"

    # chromium, firefox or webkit, from the PLAINWRIGHT_BROWSER env var.
    _browser_name: str
    # Headless and viewport after layering defaults, the config file and env vars.
    _settings: _Settings
    # The Playwright driver process. Set by start(), cleared by stop().
    _playwright: Playwright | None
    # The launched browser.
    _browser: Browser | None
    # The browser context the page lives in.
    _context: BrowserContext | None
    # The page tests drive.
    _page: Page | None

    def __init__(self) -> None:
        """Read the browser name and settings. Nothing is launched until start()."""
        ProjectConfig.load_env_file()
        self._browser_name = self._resolve_browser_name()
        self._settings = self._load_settings(self._browser_name)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    @property
    def context(self) -> BrowserContext:
        """The browser context. Raises if start() has not run."""
        if self._context is None:
            raise RuntimeError("PlaywrightManager not started; call start() first.")
        return self._context

    @property
    def page(self) -> Page:
        """The page. Raises if start() has not run."""
        if self._page is None:
            raise RuntimeError("PlaywrightManager not started; call start() first.")
        return self._page

    async def start(self) -> tuple[BrowserContext, Page]:
        """Launch the browser and return a fresh (context, page). Idempotent."""
        if self._context is not None and self._page is not None:
            return self._context, self._page

        settings = self._settings
        self._playwright = await async_playwright().start()
        try:
            engine = getattr(self._playwright, self._browser_name)
            launch_args: dict = {"headless": settings.headless}
            if self._browser_name == "chromium" and not settings.headless:
                launch_args["args"] = ["--start-maximized"]
            self._browser = await engine.launch(**launch_args)

            if settings.viewport is None:
                self._context = await self._browser.new_context(no_viewport=True)
            else:
                self._context = await self._browser.new_context(
                    viewport=settings.viewport.model_dump()
                )
            self._page = await self._context.new_page()
        except Exception:
            await self.stop()
            raise
        return self._context, self._page

    async def stop(self) -> None:
        """Close everything that was opened. Safe to call more than once."""
        for closer in (self._context, self._browser):
            if closer is not None:
                await closer.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._context = self._browser = self._page = self._playwright = None

    async def __aenter__(self) -> Self:
        """Start the browser when entering ``async with``."""
        await self.start()
        return self

    async def __aexit__(self, *_: object) -> None:
        """Stop the browser when leaving ``async with``, even after an error."""
        await self.stop()

    @classmethod
    def _resolve_browser_name(cls) -> str:
        """Pick the browser from PLAINWRIGHT_BROWSER (default chromium) and reject unknown names."""
        name = (os.environ.get("PLAINWRIGHT_BROWSER") or cls._DEFAULT_BROWSER).strip().lower()
        if name not in cls._SUPPORTED_BROWSERS:
            supported = ", ".join(cls._SUPPORTED_BROWSERS)
            raise ValueError(f"Unsupported browser {name!r}. Supported: {supported}")
        return name

    @staticmethod
    def _load_settings(browser_name: str) -> _Settings:
        """Layer packaged defaults, config/<browser>.json and env vars, then validate."""
        merged: dict[str, Any] = json.loads(
            resources.files("plainwright.playwright")
            .joinpath("assets", "browser_config.json")
            .read_text("utf-8")
        )

        merged.update(ProjectConfig.read_json(browser_name))

        if headless := os.environ.get("PLAINWRIGHT_HEADLESS"):
            merged["headless"] = headless  # pydantic coerces "true"/"false"/"1"/"0"/...
        if viewport := os.environ.get("PLAINWRIGHT_VIEWPORT"):
            match = re.fullmatch(r"\s*(\d+)\s*[xX]\s*(\d+)\s*", viewport)
            if not match:
                raise ValueError(f"PLAINWRIGHT_VIEWPORT must look like 1280x720, got {viewport!r}")
            merged["viewport"] = {"width": int(match[1]), "height": int(match[2])}

        return _Settings(**merged)
