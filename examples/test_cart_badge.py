"""The number on the cart button. A screen reader hears it as "Cart, 2 items"."""

from flows.shop import add_to_cart, log_in, open_product
from plainwright import Plainwright


async def test_the_badge_counts_what_is_added(ui: Plainwright) -> None:
    """It starts empty, and goes up by one for each product."""
    await log_in(ui)
    await ui.expect("the 'Cart, empty' button is displayed")

    await add_to_cart(ui, "Sauce Labs Backpack")
    # The shop does write "1 items".
    await ui.expect("the 'Cart, 1 items' button is displayed")

    await add_to_cart(ui, "Sauce Labs Bike Light")
    await ui.expect("the 'Cart, 2 items' button is displayed")


async def test_the_badge_goes_when_the_last_product_is_removed(ui: Plainwright) -> None:
    """Add a product, then remove it from its own page."""
    await log_in(ui)
    await add_to_cart(ui, "Sauce Labs Backpack")

    await open_product(ui, "Sauce Labs Backpack")
    await ui.act("click the Remove button")

    await ui.expect("the 'Cart, empty' button is displayed")
