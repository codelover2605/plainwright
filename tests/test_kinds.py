"""The author's kind word rules out what is clearly something else."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.errors import AssertionFailedError, NotFoundError


def named(verb: str, target: str, control: str | None, *scope: str) -> dict:
    """A reading with a kind word on its target, or on its scope as ``name, kind``."""
    step = reading(verb, target, *scope[:1])
    step["target"]["control"] = control
    if scope:
        step["scopes"][0]["control"] = scope[1]
    return step


async def test_a_heading_is_not_an_enabled_button(browser_page: Page) -> None:
    """The words alone are not enough."""
    await browser_page.set_content("<h2>Export</h2>")
    step = Scripted(browser_page, named("enabled", "Export", "button")).expect(seconds=0.2)
    with pytest.raises(AssertionFailedError, match="something else"):
        await step.run("the Export button is enabled")


async def test_a_plain_region_is_not_a_dialog(browser_page: Page) -> None:
    """With no Login dialog open, the Login section may not stand in for it."""
    await browser_page.set_content("<section aria-label='Login'><button>Save</button></section>")
    step = Scripted(browser_page, named("click", "Save", None, "Login", "dialog")).act(seconds=0.3)
    with pytest.raises(NotFoundError):
        await step.run("click Save within the Login dialog")


@pytest.mark.parametrize(
    "markup",
    [
        "<button onclick='window.done=1'>Export</button>",
        "<a href='#' onclick='window.done=1'>Export</a>",
        "<main><div style='cursor:pointer' onclick='window.done=1'>Export</div></main>",
        "<h2>Export</h2><button onclick='window.done=1'>Export</button>",
    ],
)
async def test_what_can_pass_for_a_button_is_clicked(browser_page: Page, markup: str) -> None:
    """Links and clickable blocks count, and a heading of the same name is passed over."""
    await browser_page.set_content(markup)
    await (
        Scripted(browser_page, named("click", "Export", "button"))
        .act()
        .run("click the Export button")
    )
    assert await browser_page.evaluate("window.done") == 1
