"""What is in the cart."""

from flows.shop import add_to_cart, log_in, open_product
from plainwright import Plainwright


async def test_the_cart_lists_only_what_was_added(ui: Plainwright) -> None:
    """Two products are added, and a third is not."""
    await log_in(ui)
    await add_to_cart(ui, "Sauce Labs Backpack")
    await add_to_cart(ui, "Sauce Labs Bike Light")

    await ui.act("click the 'Cart, 2 items' button")

    await ui.expect("Your Cart is displayed")
    await ui.expect("Sauce Labs Backpack is displayed")
    await ui.expect("Sauce Labs Bike Light is displayed")
    await ui.expect("Sauce Labs Onesie is not displayed")


async def test_removing_a_product_leaves_the_other(ui: Plainwright) -> None:
    """Remove one of two products from its own page."""
    await log_in(ui)
    await add_to_cart(ui, "Sauce Labs Backpack")
    await add_to_cart(ui, "Sauce Labs Bike Light")

    await open_product(ui, "Sauce Labs Backpack")
    await ui.act("click the Remove button")
    # The shop does write "1 items".
    await ui.act("click the 'Cart, 1 items' button")

    await ui.expect("Your Cart is displayed")
    await ui.expect("Sauce Labs Bike Light is displayed")
    await ui.expect("Sauce Labs Backpack is not displayed")


async def test_the_cart_is_kept_while_shopping_goes_on(ui: Plainwright) -> None:
    """Leave the cart and come back to it."""
    await log_in(ui)
    await add_to_cart(ui, "Sauce Labs Backpack")

    await ui.act("click the 'Cart, 1 items' button")
    await ui.act("click the Continue Shopping button")
    await ui.expect("Products is displayed")
    await ui.act("click the 'Cart, 1 items' button")

    await ui.expect("Your Cart is displayed")
    await ui.expect("Sauce Labs Backpack is displayed")
