"""The number of products on the cart button. A screen reader hears it as "Cart, 2 items"."""

from flows.shop_flow import ShopFlow
from plainwright import Plainwright


async def test_count_goes_up_with_each_product(ui: Plainwright) -> None:
    """It starts empty, and goes up by one for each product."""
    shop = ShopFlow(ui)
    await shop.log_in(username="standard_user", password="secret_sauce")
    await ui.expect("the 'Cart, empty' button is displayed")

    await shop.add_to_cart("Sauce Labs Backpack")
    # The shop does write "1 items".
    await ui.expect("the 'Cart, 1 items' button is displayed")

    await shop.add_to_cart("Sauce Labs Bike Light")
    await ui.expect("the 'Cart, 2 items' button is displayed")


async def test_count_is_gone_when_the_cart_is_empty(ui: Plainwright) -> None:
    """Add a product, then remove it from its own page."""
    shop = ShopFlow(ui)
    await shop.log_in(username="standard_user", password="secret_sauce")
    await shop.add_to_cart("Sauce Labs Backpack")

    await shop.remove_from_cart("Sauce Labs Backpack")

    await ui.expect("the 'Cart, empty' button is displayed")
