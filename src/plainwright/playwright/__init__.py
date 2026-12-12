"""Abstraction layer over Playwright. All direct Playwright usage lives in this package."""

from plainwright.playwright.browser import PlaywrightManager

__all__ = ["PlaywrightManager"]
