"""A value condition reads the value, never the label it sits beside."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, reading
from plainwright.errors import AssertionFailedError

LAYOUTS = {
    "definition list": "<dl><dt>Status</dt><dd>Pending</dd></dl>",
    "table row": "<table><tr><td>Status</td><td>Pending</td></tr></table>",
}
TRUE = [
    ("has_value", "Pending"),
    ("contains", "Pend"),
    ("not_has_value", "Status"),
    ("not_contains", "Stat"),
    ("not_empty", None),
]
FALSE = [
    ("has_value", "Status"),
    ("contains", "Stat"),
    ("not_has_value", "Pending"),
    ("not_contains", "Pend"),
    ("empty", None),
]
WORDS = {
    "has_value": "Status is {}",
    "contains": "Status contains {}",
    "not_has_value": "Status is not {}",
    "not_contains": "Status does not contain {}",
    "empty": "Status is empty",
    "not_empty": "Status is not empty",
}


async def judge(page: Page, verb: str, value: str | None) -> str:
    """Assert one condition about Status, and return what was found."""
    step = Scripted(page, reading(verb, "Status", value=value)).expect(seconds=0.2)
    return (await step.run(WORDS[verb].format(value))).actual


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize(("verb", "value"), TRUE)
async def test_the_value_beside_the_label_passes(
    browser_page: Page, layout: str, verb: str, value: str | None
) -> None:
    """Pending is what Status shows."""
    await browser_page.set_content(LAYOUTS[layout])
    assert "Pending" in await judge(browser_page, verb, value)


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize(("verb", "value"), FALSE)
async def test_a_false_condition_about_the_value_fails(
    browser_page: Page, layout: str, verb: str, value: str | None
) -> None:
    """The label never stands in for the value."""
    await browser_page.set_content(LAYOUTS[layout])
    with pytest.raises(AssertionFailedError):
        await judge(browser_page, verb, value)


@pytest.mark.parametrize("markup", ["<p>Status</p><p>Pending</p>", "<div>Status</div>"])
async def test_a_lone_label_fails_even_a_negative_condition(
    browser_page: Page, markup: str
) -> None:
    """With nothing to read, "is not Pending" cannot be shown to be true."""
    await browser_page.set_content(markup)
    with pytest.raises(AssertionFailedError, match="only a label"):
        await judge(browser_page, "not_has_value", "Pending")


@pytest.mark.parametrize("layout", LAYOUTS)
@pytest.mark.parametrize("kind", ["message", "button", "heading"])
async def test_a_kind_word_does_not_turn_a_label_into_its_own_value(
    browser_page: Page, layout: str, kind: str
) -> None:
    """Calling Status a message does not make its label the message."""
    await browser_page.set_content(LAYOUTS[layout])
    step = reading("not_has_value", "Status", value="Pending")
    step["target"]["control"] = kind
    with pytest.raises(AssertionFailedError):
        await Scripted(browser_page, step).expect(seconds=0.2).run(f"Status {kind} is not Pending")


@pytest.mark.parametrize(
    "markup",
    [
        "<h3>Status</h3><p>Pending</p>",
        "<h2>Status</h2><ul><li>Pending</li></ul>",
        "<main><button>Status</button><span>Pending</span></main>",
        "<dl><dt><a href='#'>Status</a></dt><dd>Pending</dd></dl>",
    ],
)
@pytest.mark.parametrize("verb", ["not_has_value", "not_contains", "not_empty"])
async def test_a_heading_or_button_is_not_judged_as_its_own_value(
    browser_page: Page, markup: str, verb: str
) -> None:
    """What sits beside it may be Pending, so nothing can be said."""
    await browser_page.set_content(markup)
    value = None if verb == "not_empty" else "Pending"
    with pytest.raises(AssertionFailedError, match="only a label"):
        await judge(browser_page, verb, value)
