"""Only a control can be enabled, disabled or, without saying its kind, clicked."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.errors import AssertionFailedError


async def expect(page: Page, markup: str, verb: str, target: str) -> None:
    """Assert one state about the target."""
    await page.set_content(f"<main>{markup}</main>")
    await Scripted(page, reading(verb, target)).expect(seconds=0.2).run(f"{target} is {verb}")


@pytest.mark.parametrize("verb", ["enabled", "disabled"])
@pytest.mark.parametrize(
    "markup", ["<h2>Email</h2>", "<label>Email</label><input disabled>", "<p>Email</p>"]
)
async def test_something_that_is_not_a_control_has_no_state(
    browser_page: Page, markup: str, verb: str
) -> None:
    """A loose label beside a disabled field is not an enabled field."""
    with pytest.raises(AssertionFailedError, match="not a control"):
        await expect(browser_page, markup, verb, "Email")


@pytest.mark.parametrize(
    ("markup", "verb"),
    [
        ("<button>Email</button>", "enabled"),
        ("<button disabled>Email</button>", "disabled"),
        ("<label for='e'>Email</label><input id='e' disabled>", "disabled"),
        ("<label>Email <input></label>", "enabled"),
        ("<div role='button' aria-disabled='true'>Email</div>", "disabled"),
        ("<div style='cursor:pointer'>Email</div>", "enabled"),
    ],
)
async def test_a_control_has_a_state(browser_page: Page, markup: str, verb: str) -> None:
    """Native controls, linked labels and custom buttons are all judged."""
    await expect(browser_page, markup, verb, "Email")
