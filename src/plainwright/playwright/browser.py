"""Playwright lifecycle management: start a browser, hand back a context and page."""

from __future__ import annotations

import json
import os
import re
from importlib import resources
from pathlib import Path
from typing import Any, Self

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    async_playwright,
)
from pydantic import BaseModel, ConfigDict

_SUPPORTED_BROWSERS = ("chromium", "firefox", "webkit")
_DEFAULT_BROWSER = "chromium"
_CONFIG_DIR = "config"  # <consumer root>/config/<browser>.json


class _Viewport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: int
    height: int


class _Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    headless: bool = False
    # None = no fixed viewport: the page fills the browser window (maximised when headed).
    viewport: _Viewport | None = None


class PlaywrightManager:
    """Owns the Playwright process, browser, context and page.

    The browser is chosen by the ``BROWSER`` env var (``chromium`` by default; also
    ``firefox`` or ``webkit``). Its settings are layered, lowest to highest:

      1. packaged defaults (``assets/browser_config.json``)
      2. ``config/<browser>.json`` in the working directory (the consumer's project root);
         top-level keys replace the defaults, so give a complete ``viewport`` if you set one
      3. ``HEADLESS`` (``true``/``false``) and ``VIEWPORT`` (``1280x720``) env vars

    Usage::

        async with PlaywrightManager() as pw:
            await pw.page.goto("https://example.com")

    or, to receive the objects directly::

        manager = PlaywrightManager()
        context, page = await manager.start()
        ...
        await manager.stop()
    """

    def __init__(self) -> None:
        self._browser_name = self._resolve_browser_name()
        self._settings = self._load_settings(self._browser_name)
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    # --- configuration -------------------------------------------------------------------

    @staticmethod
    def _resolve_browser_name() -> str:
        name = (os.environ.get("BROWSER") or _DEFAULT_BROWSER).strip().lower()
        if name not in _SUPPORTED_BROWSERS:
            supported = ", ".join(_SUPPORTED_BROWSERS)
            raise ValueError(f"Unsupported browser {name!r}. Supported: {supported}")
        return name

    @staticmethod
    def _load_settings(browser_name: str) -> _Settings:
        merged: dict[str, Any] = json.loads(
            resources.files("plainwright")
            .joinpath("assets", "browser_config.json")
            .read_text("utf-8")
        )

        user_file = Path.cwd() / _CONFIG_DIR / f"{browser_name}.json"
        if user_file.is_file():
            merged.update(json.loads(user_file.read_text("utf-8")))

        if headless := os.environ.get("HEADLESS"):
            merged["headless"] = headless  # pydantic coerces "true"/"false"/"1"/"0"/...
        if viewport := os.environ.get("VIEWPORT"):
            match = re.fullmatch(r"\s*(\d+)\s*[xX]\s*(\d+)\s*", viewport)
            if not match:
                raise ValueError(f"VIEWPORT must look like 1280x720, got {viewport!r}")
            merged["viewport"] = {"width": int(match[1]), "height": int(match[2])}

        return _Settings(**merged)

    # --- public API ----------------------------------------------------------------------

    @property
    def context(self) -> BrowserContext:
        if self._context is None:
            raise RuntimeError("PlaywrightManager not started; call start() first.")
        return self._context

    @property
    def page(self) -> Page:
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
        await self.start()
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.stop()
