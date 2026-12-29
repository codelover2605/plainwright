"""What is in the cart."""

from flows.shop_flow import ShopFlow
from plainwright import Plainwright


async def test_cart_shows_only_the_products_added(ui: Plainwright) -> None:
    """Two products are added, and a third is not."""
    shop = ShopFlow(ui)
    await shop.log_in(username="standard_user", password="secret_sauce")
    await shop.add_to_cart("Sauce Labs Backpack")
    await shop.add_to_cart("Sauce Labs Bike Light")

    await ui.act("click the 'Cart, 2 items' button")

    await ui.expect("Your Cart is displayed")
    await ui.expect("Sauce Labs Backpack is displayed")
    await ui.expect("Sauce Labs Bike Light is displayed")
    await ui.expect("Sauce Labs Onesie is not displayed")


async def test_removing_one_product_keeps_the_other(ui: Plainwright) -> None:
    """Remove one of two products from its own page."""
    shop = ShopFlow(ui)
    await shop.log_in(username="standard_user", password="secret_sauce")
    await shop.add_to_cart("Sauce Labs Backpack")
    await shop.add_to_cart("Sauce Labs Bike Light")

    await shop.remove_from_cart("Sauce Labs Backpack")
    # The shop does write "1 items".
    await ui.act("click the 'Cart, 1 items' button")

    await ui.expect("Your Cart is displayed")
    await ui.expect("Sauce Labs Bike Light is displayed")
    await ui.expect("Sauce Labs Backpack is not displayed")


async def test_cart_is_kept_when_shopping_continues(ui: Plainwright) -> None:
    """Leave the cart and come back to it."""
    shop = ShopFlow(ui)
    await shop.log_in(username="standard_user", password="secret_sauce")
    await shop.add_to_cart("Sauce Labs Backpack")

    await ui.act("click the 'Cart, 1 items' button")
    await ui.act("click the Continue Shopping button")
    await ui.expect("Products is displayed")
    await ui.act("click the 'Cart, 1 items' button")

    await ui.expect("Your Cart is displayed")
    await ui.expect("Sauce Labs Backpack is displayed")
