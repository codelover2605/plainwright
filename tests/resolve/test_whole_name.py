"""A word that the model left out of a name is put back when the page has the longer name."""

import pytest
from playwright.async_api import Page

from executor_helpers import Scripted, clicked, reading
from plainwright.engine.parser import Element, Instruction
from plainwright.engine.resolve.find import WholeName
from plainwright.engine.resolve.snapshot import SnapshotParser
from plainwright.errors import AssertionFailedError, NotFoundError


def restored(source: str, name: str, *labels: str, ignored: tuple[str, ...]) -> str:
    """The target's name after comparing it with a page that shows ``labels``."""
    lines = [f'- button "{label}" [ref=e{number}]' for number, label in enumerate(labels)]
    tree = SnapshotParser().parse("\n".join(lines))
    instruction = Instruction("visible", Element(name), source=source, ignored=ignored)
    return WholeName(tree).restore(instruction).target.text


@pytest.mark.parametrize(
    ("source", "name", "labels", "ignored", "expected"),
    [
        ("Your basket is displayed", "basket", ["Your basket"], ("your",), "Your basket"),
        ("open My saved items", "items", ["My saved items"], ("my", "saved"), "My saved items"),
        ("the basket total is shown", "basket", ["Basket total"], ("the", "total"), "basket total"),
        ("Your basket is displayed", "basket", ["Basket", "Your basket"], ("your",), "basket"),
        ("Your basket is displayed", "basket", ["Your order"], ("your",), "basket"),
        ("your new basket is shown", "basket", ["Your basket"], ("your", "new"), "basket"),
        ("your 'basket' is displayed", "basket", ["Your basket"], ("your",), "basket"),
    ],
    ids=[
        "one word",
        "two words",
        "a word after",
        "the short name is there",
        "neither is there",
        "not beside it",
        "in quotation marks",
    ],
)
def test_a_name_is_made_whole_only_from_the_words_beside_it(
    source: str, name: str, labels: list[str], ignored: tuple[str, ...], expected: str
) -> None:
    """The author's own wording decides, and only when the page agrees."""
    assert restored(source, name, *labels, ignored=ignored) == expected


async def test_a_check_finds_the_whole_name(browser_page: Page) -> None:
    """The model read "Your basket" as "basket"."""
    await browser_page.set_content("<h2>Your basket</h2>")
    await (
        Scripted(browser_page, reading("visible", "basket"))
        .expect()
        .run("Your basket is displayed")
    )
    await browser_page.set_content("<h2>Your orders</h2>")
    with pytest.raises(AssertionFailedError):
        await (
            Scripted(browser_page, reading("visible", "basket"))
            .expect()
            .run("Your basket is displayed")
        )


async def test_a_whole_label_is_not_taken_for_its_value(browser_page: Page) -> None:
    """The label must be known as the label, or "not empty" and "is not" would pass on it."""
    await browser_page.set_content("<section><p>Your total</p><p>40</p></section>")
    good = reading("has_value", "total", value="40")
    await Scripted(browser_page, good).expect().run("Your total is 40")
    wrong = reading("not_has_value", "total", value="40")
    with pytest.raises(AssertionFailedError):
        await Scripted(browser_page, wrong).expect().run("Your total is not 40")
    read = await Scripted(browser_page, reading("read", "total")).extract().run("get Your total")
    assert read.value == "40"


async def test_act_and_scopes_use_the_whole_name(browser_page: Page) -> None:
    """A region is called what the author called it."""
    await browser_page.set_content(
        """<section><h2>Your basket</h2>
        <button onclick="window.clicked = 'basket'">All items</button></section>
        <section><h2>Your orders</h2>
        <button onclick="window.clicked = 'orders'">All items</button></section>"""
    )
    act = Scripted(browser_page, reading("click", "items", "orders")).act()
    await act.run("click All items within Your orders")
    assert await clicked(browser_page) == "orders"
    act = Scripted(browser_page, reading("click", "things")).act(seconds=0.3)
    with pytest.raises(NotFoundError):
        await act.run("click All things")


async def test_hidden_still_sees_the_longer_text(browser_page: Page) -> None:
    """Cutting the name short must not make something look gone."""
    await browser_page.set_content("<h2>Your basket</h2>")
    with pytest.raises(AssertionFailedError):
        await (
            Scripted(browser_page, reading("hidden", "basket")).expect().run("Your basket is gone")
        )


def summary(verb: str, *, scope: bool = False) -> dict:
    """ "Order summary" misread as a summary called "Order"."""
    read = reading(verb, "Total", "Order") if scope else reading(verb, "Order")
    (read["scopes"][0] if scope else read["target"])["control"] = "summary"
    return read


def region(heading: str, total: int) -> str:
    """A part of the page with a total of its own."""
    return f"<section><h2>{heading}</h2><dl><dt>Total</dt><dd>{total}</dd></dl></section>"


@pytest.mark.parametrize(
    ("page", "expected"),
    [
        (region("Order", 99) + region("Order summary", 40), "40"),
        (region("Order summary", 40) + region("Order", 99), "40"),
        (region("Order", 40), "40"),
        ("<button>Order summary</button>" + region("Order", 40), "40"),
    ],
    ids=["both, short first", "both, long first", "only the short one", "the long one is a button"],
)
async def test_a_region_is_known_by_its_whole_name(
    browser_page: Page, page: str, expected: str
) -> None:
    """The value never comes from a region whose name is only the first word."""
    await browser_page.set_content(page)
    extract = Scripted(browser_page, summary("read", scope=True)).extract()
    assert (await extract.run("get the Total within Order summary")).value == expected


async def test_a_kind_word_can_belong_to_the_name(browser_page: Page) -> None:
    """The thing that is checked is found by all of its name, and is not taken to be gone."""
    await browser_page.set_content("<h2>Order summary</h2>")
    shown = Scripted(browser_page, summary("visible")).expect()
    await shown.run("Order summary is displayed")
    gone = Scripted(browser_page, summary("hidden")).expect()
    with pytest.raises(AssertionFailedError):
        await gone.run("Order summary is gone")


async def test_a_kind_word_is_only_joined_as_it_was_written(browser_page: Page) -> None:
    """ "The summary for Order" and "'Order' summary" say where the name ends."""
    await browser_page.set_content(region("Order summary", 99) + region("Order", 40))
    for sentence in ("get the Total in the summary for Order", "get the Total in 'Order' summary"):
        extract = Scripted(browser_page, summary("read", scope=True)).extract()
        assert (await extract.run(sentence)).value == "40"


async def test_a_word_that_can_be_checked_stays_a_kind(browser_page: Page) -> None:
    """ "The Save button" is never text that happens to say so."""
    await browser_page.set_content("<p>Save button</p>")
    read = reading("visible", "Save")
    read["target"]["control"] = "button"
    with pytest.raises(AssertionFailedError):
        await Scripted(browser_page, read).expect().run("the Save button is displayed")
