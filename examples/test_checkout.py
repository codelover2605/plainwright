"""One whole journey, from login to the order summary."""

from flows.shop_flow import ShopFlow
from plainwright import Plainwright


async def test_order_summary_shows_the_products_and_total(ui: Plainwright) -> None:
    """Order two products, and check what the customer is asked to pay."""
    shop = ShopFlow(ui)
    await shop.log_in(username="standard_user", password="secret_sauce")
    await shop.add_to_cart("Sauce Labs Backpack")
    await shop.add_to_cart("Sauce Labs Bike Light")

    await ui.act("click the 'Cart, 2 items' button")
    await ui.act("click the Checkout button")
    await shop.enter_customer_details(first_name="Ada", last_name="Lovelace", postcode="ME4 4TZ")

    await ui.expect("'Checkout: Overview' is displayed")
    await ui.expect("Sauce Labs Backpack is displayed")
    await ui.expect("Sauce Labs Bike Light is displayed")
    # $29.99 and $9.99, then 8% tax.
    await ui.expect("'Item total: $39.98' is displayed")
    await ui.expect("'Tax: $3.20' is displayed")
    await ui.expect("'Total: $43.18' is displayed")
