"""Only a control can be enabled, disabled or, without saying its kind, clicked."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.errors import AssertionFailedError, NotFoundError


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


@pytest.mark.parametrize(
    "markup",
    [
        "<h2>Checkout</h2>",
        "<section aria-label='Checkout'><button>Delete</button></section>",
        "<div aria-label='Checkout'><button>Delete</button></div>",
    ],
)
async def test_a_heading_or_container_is_not_clicked(browser_page: Page, markup: str) -> None:
    """Clicking it would do nothing, or press whatever is inside it."""
    await browser_page.set_content(
        f"<main>{markup}</main><script>onclick = () => window.hit = true</script>"
    )
    with pytest.raises(NotFoundError):
        await (
            Scripted(browser_page, reading("click", "Checkout"))
            .act(seconds=0.3)
            .run("click Checkout")
        )
    assert not await browser_page.evaluate("window.hit || false")


async def test_the_real_button_is_waited_for_past_a_heading(browser_page: Page) -> None:
    """The heading does not stand in for a button that renders a moment later."""
    await browser_page.set_content(
        "<main><h2>Checkout</h2></main><script>setTimeout(() => {"
        "const b = document.createElement('button'); b.textContent = 'Checkout';"
        "b.onclick = () => window.done = 1; document.querySelector('main').append(b)}, 600)"
        "</script>"
    )
    await Scripted(browser_page, reading("click", "Checkout")).act(seconds=5).run("click Checkout")
    assert await browser_page.evaluate("window.done") == 1


async def test_a_heading_named_as_one_is_clicked(browser_page: Page) -> None:
    """The author may ask for it."""
    await browser_page.set_content("<main><h2 onclick='window.done=1'>Billing</h2></main>")
    step = reading("click", "Billing")
    step["target"]["control"] = "heading"
    await Scripted(browser_page, step).act().run("click the Billing heading")
    assert await browser_page.evaluate("window.done") == 1
