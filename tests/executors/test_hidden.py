"""``hidden`` passes only when the thing is known to be gone."""

import pytest
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.engine.page import ElementReader, PageElements
from plainwright.errors import AssertionFailedError


async def test_a_kind_word_does_not_make_visible_words_count_as_gone(browser_page: Page) -> None:
    """A dialog built from a plain div is still on screen."""
    await browser_page.set_content('<div class="modal"><div>Settings</div></div>')
    step = reading("hidden", "Settings")
    step["target"]["control"] = "dialog"
    with pytest.raises(AssertionFailedError, match="on screen"):
        await Scripted(browser_page, step).expect(seconds=0.2).run("the Settings dialog is gone")


async def test_a_page_too_busy_to_answer_is_not_gone(
    browser_page: Page, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Playwright failure means unknown, which never passes."""

    async def busy(self: ElementReader, node: object) -> bool:
        """Stand in for an element that cannot be asked."""
        raise PlaywrightError("Timeout 1000ms exceeded.")

    monkeypatch.setattr(ElementReader, "is_shown", busy)
    await browser_page.set_content("<p>Loading</p>")
    step = Scripted(browser_page, reading("hidden", "Loading")).expect(seconds=0.2)
    with pytest.raises(AssertionFailedError, match="could not tell"):
        await step.run("Loading is gone")


async def test_an_element_that_has_left_the_page_is_not_shown(browser_page: Page) -> None:
    """Removal is the one failure that does mean gone."""
    await browser_page.set_content("<button>Save</button>")
    snapshot = await browser_page.aria_snapshot(mode="ai")
    ref = snapshot.split("[ref=")[1].split("]")[0]
    await browser_page.evaluate("document.querySelector('button').remove()")

    class Gone:
        """The least a node needs for the reader."""

        ref = None
        parent = None

    node = Gone()
    node.ref = ref
    assert await ElementReader(PageElements(browser_page)).is_shown(node) is False


async def test_hidden_fails_while_the_text_is_part_of_a_longer_one(browser_page: Page) -> None:
    """ "Loading" has not gone while the page says "Loading..."."""
    await browser_page.set_content("<p>Loading...</p>")
    scripted = Scripted(browser_page, reading("hidden", "loading"))
    with pytest.raises(AssertionFailedError):
        await scripted.expect().run("loading has disappeared")


async def test_hidden_fails_when_the_scope_is_not_there(browser_page: Page) -> None:
    """A misspelt region must not turn a visible error into a pass."""
    await browser_page.set_content('<section aria-label="Login"><p>Wrong password</p></section>')
    scripted = Scripted(browser_page, reading("hidden", "Wrong password", "Logon"))
    with pytest.raises(AssertionFailedError, match="Logon"):
        await scripted.expect().run("Wrong password within Logon is gone")
