"""The actions beyond clicking and filling in, each on a real page."""

import traceback
from pathlib import Path

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, clicked, reading
from plainwright.errors import ActionError, InstructionError, NotFoundError

BOARD = """
<section aria-label="Todo"><ul><li draggable=true
  ondragstart="event.dataTransfer.setData('text', 'todo')">Card A</li></ul></section>
<section aria-label="Later"><ul><li draggable=true
  ondragstart="event.dataTransfer.setData('text', 'later')">Card A</li></ul></section>
<section style="height:90px" ondragover="event.preventDefault()"
  ondrop="window.clicked = event.dataTransfer.getData('text')"><h2>Done</h2></section>
"""


def pagewide(verb: str, value: str | None = None) -> dict:
    """A reading with no element."""
    return reading(verb, "", value=value) | {"target": None}


@pytest.mark.parametrize(
    ("verb", "event", "sentence"),
    [
        ("double_click", "dblclick", "double click Report"),
        ("right_click", "contextmenu", "right click Report"),
        ("hover", "mouseenter", "hover over Report"),
    ],
)
@pytest.mark.parametrize("tag", ["button", "p"])
async def test_the_mouse_does_more_than_click(
    browser_page: Page, tag: str, verb: str, event: str, sentence: str
) -> None:
    """On a control, and on plain text such as a file name in a list."""
    await browser_page.set_content(f"<{tag} on{event}='window.clicked = 1'>Report</{tag}>")
    await Scripted(browser_page, reading(verb, "Report")).act().run(sentence)
    assert await clicked(browser_page) == 1


async def test_a_control_is_preferred_to_text(browser_page: Page) -> None:
    """The heading says the same words, and is not what is hovered over."""
    await browser_page.set_content(
        "<h2>Report</h2><button onmouseenter='window.clicked = 1'>Report</button>"
    )
    await Scripted(browser_page, reading("hover", "Report")).act().run("hover over Report")
    assert await clicked(browser_page) == 1


async def test_drag_takes_the_card_in_the_scope_to_the_destination(browser_page: Page) -> None:
    """The scope is about the card, and not about where it goes."""
    await browser_page.set_content(BOARD)
    step = reading("drag", "Card A", "Later") | {"destination": {"text": "Done"}}
    await Scripted(browser_page, step).act().run("drag Card A within Later to Done")
    assert await clicked(browser_page) == "later"


async def test_a_drag_with_nowhere_to_go_does_nothing(browser_page: Page) -> None:
    """The destination is looked for first, and its name is given."""
    await browser_page.set_content(BOARD)
    step = reading("drag", "Card A", "Later") | {"destination": {"text": "Finished"}}
    with pytest.raises(NotFoundError, match="Finished"):
        await (
            Scripted(browser_page, step)
            .act(seconds=0.3)
            .run("drag Card A within Later to Finished")
        )


async def test_a_key_is_pressed_in_the_element_named(browser_page: Page) -> None:
    """Enter in a search box."""
    await browser_page.set_content(
        "<label>Search <input onkeydown='window.clicked = event.key'></label>"
    )
    step = reading("press", "Search", value="enter")
    await Scripted(browser_page, step).act().run("hit enter in Search")
    assert await clicked(browser_page) == "Enter"


async def test_a_key_may_be_pressed_with_no_element(browser_page: Page) -> None:
    """Escape closes whatever is open."""
    await browser_page.set_content(
        "<script>onkeydown = event => window.clicked = event.key</script>"
    )
    result = await Scripted(browser_page, pagewide("press", "Esc")).act().run("press Esc")
    assert await clicked(browser_page) == "Escape"
    assert result.element is None and result.how is None


async def test_a_key_that_does_not_exist_fails(browser_page: Page) -> None:
    """Playwright names it."""
    with pytest.raises(ActionError, match="Unknown key"):
        await Scripted(browser_page, pagewide("press", "Bananas")).act().run("press Bananas")


@pytest.mark.parametrize(
    "html",
    [
        "<label>CV <input type=file></label>",
        "<p>Apply</p><label style='cursor:pointer'>CV<input type=file hidden></label>",
        "<button onclick='f.click()'>CV</button><input type=file id=f hidden>",
    ],
    ids=["file field", "styled label", "button that opens a chooser"],
)
async def test_a_file_is_uploaded(browser_page: Page, html: str, project_root: Path) -> None:
    """However the page asks for it. The path is looked for from the working folder."""
    (project_root / "cv.pdf").write_text("made up")
    await browser_page.set_content(html)
    step = reading("upload", "CV", value="cv.pdf")
    await Scripted(browser_page, step).act().run("upload cv.pdf to CV")
    name = "document.querySelector('input').files[0].name"
    assert await browser_page.evaluate(name) == "cv.pdf"


async def test_a_file_that_is_not_there_is_not_uploaded(browser_page: Page) -> None:
    """The message says where it was looked for."""
    await browser_page.set_content("<label>CV <input type=file></label>")
    with pytest.raises(ActionError, match="no such file"):
        await (
            Scripted(browser_page, reading("upload", "CV", value="cv.pdf"))
            .act()
            .run("upload cv.pdf to CV")
        )


@pytest.mark.parametrize("inner", [False, True], ids=["page", "scrolling part"])
async def test_scrolling(browser_page: Page, inner: bool) -> None:
    """Many apps scroll a part of the page, and the page itself not at all."""
    style = "height:300px;overflow:auto" if inner else ""
    await browser_page.set_content(
        f"<main id=m style='{style}'><div style='height:5000px'></div><p>Footer</p></main>"
    )
    box = "m" if inner else "document.scrollingElement"

    async def run(step: dict, sentence: str) -> float:
        """How far down the page is after the step."""
        await Scripted(browser_page, step).act().run(sentence)
        return await browser_page.evaluate(f"{box}.scrollTop")

    down = await run(pagewide("scroll", "down"), "scroll down")
    bottom = await run(pagewide("scroll", "bottom"), "scroll to the bottom")
    assert 0 < down < bottom
    assert await run(pagewide("scroll", "top"), "scroll to the top") == 0
    assert await run(reading("scroll_to", "Footer"), "scroll to Footer") > down


async def test_moving_between_pages(browser_page: Page) -> None:
    """Open, reload, back and forward."""
    await browser_page.route(
        "http://shop.test/*",
        lambda route: route.fulfill(content_type="text/html", body=route.request.url),
    )

    async def run(verb: str, sentence: str, value: str | None = None) -> str:
        """The address after the step."""
        await Scripted(browser_page, pagewide(verb, value)).act().run(sentence)
        return browser_page.url

    assert await run("navigate", "open http://shop.test/a", "http://shop.test/a")
    assert await run("navigate", "open /b", "/b") == "http://shop.test/b"
    assert await run("go_back", "go back") == "http://shop.test/a"
    assert await run("go_forward", "go forward") == "http://shop.test/b"
    await browser_page.evaluate("window.clicked = 1")
    await run("reload", "refresh the page")
    assert await clicked(browser_page) is None


async def test_going_back_from_the_first_page_fails(browser_page: Page) -> None:
    """Playwright does nothing and says nothing."""
    with pytest.raises(ActionError, match="no page to go to"):
        await Scripted(browser_page, pagewide("go_back")).act().run("go back")


async def test_a_page_wide_action_takes_no_index(browser_page: Page) -> None:
    """There is nothing to count."""
    with pytest.raises(InstructionError, match="index="):
        await Scripted(browser_page, pagewide("reload")).act().run("refresh the page", index=2)


@pytest.mark.parametrize(
    ("verb", "value"), [("navigate", "http://localhost:1/?t={token}"), ("press", "{token}")]
)
async def test_a_refusal_does_not_quote_a_secret(browser_page: Page, verb: str, value: str) -> None:
    """The browser's own message has the address or the key in it."""
    act = Scripted(browser_page, pagewide(verb, value)).act()
    secret = "made-up"  # not written in the call, since a traceback shows that line
    with pytest.raises(ActionError) as caught:
        await act.run(f"{verb} {value}", values={"token": secret})
    assert secret not in "".join(traceback.format_exception(caught.value))
