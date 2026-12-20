from collections.abc import AsyncIterator

import pytest
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright

from plainwright.engine.resolve.snapshot.capture import SnapshotCapturer
from snapshot_helpers import find


def scripted(*texts: str):
    """A take_text that returns each text once, then repeats the last."""
    remaining = list(texts)

    async def take() -> str:
        """Return each scripted text once, then keep repeating the last."""
        return remaining.pop(0) if len(remaining) > 1 else remaining[0]

    return take


async def test_stable_page_takes_two_snapshots() -> None:
    """A page that is already stable settles after two snapshots."""
    capturer = SnapshotCapturer(scripted('- button "A" [ref=e1]'), interval=0)
    captured = await capturer.capture()
    assert captured.attempts == 2
    assert captured.settled
    assert captured.tree.nodes[0].name == "A"


async def test_waits_until_the_page_stops_changing() -> None:
    """Capture keeps going until two snapshots in a row match."""
    capturer = SnapshotCapturer(
        scripted('- button "A" [ref=e1]', '- button "B" [ref=e1]', '- button "C" [ref=e1]'),
        interval=0,
    )
    captured = await capturer.capture()
    assert captured.tree.nodes[0].name == "C"
    assert captured.attempts == 4
    assert captured.settled


async def test_page_that_never_settles_returns_latest_after_timeout() -> None:
    """A page that never settles still returns its latest snapshot."""
    counter = 0

    async def take() -> str:
        """Return a snapshot that is different on every call."""
        nonlocal counter
        counter += 1
        return f'- button "tick {counter}" [ref=e1]'

    capturer = SnapshotCapturer(take, timeout=0.05, interval=0.01)
    captured = await capturer.capture()
    assert not captured.settled
    assert captured.tree.nodes[0].name.startswith("tick")
    assert "tick" in captured.text


@pytest.fixture
async def browser_page() -> AsyncIterator:
    """A headless chromium page, or skip when chromium is not installed."""
    async with async_playwright() as pw:
        try:
            browser = await pw.chromium.launch(headless=True)
        except PlaywrightError:
            pytest.skip("chromium is not installed")
        page = await browser.new_page()
        yield page
        await browser.close()


async def test_captures_a_live_page(browser_page) -> None:
    """Capturing a real page finds its button with a ref."""
    await browser_page.set_content("<h1>Hi</h1><button>Go</button>")
    captured = await SnapshotCapturer.for_page(browser_page, interval=0.01).capture()
    assert find(captured.tree, "button", "Go").ref is not None
    assert captured.settled


async def test_refs_resolve_to_the_same_element(browser_page) -> None:
    """A ref from the snapshot locates the element it described."""
    await browser_page.set_content("<button>One</button><button>Two</button>")
    captured = await SnapshotCapturer.for_page(browser_page, interval=0.01).capture()
    ref = find(captured.tree, "button", "Two").ref
    assert await browser_page.locator(f"aria-ref={ref}").text_content() == "Two"
