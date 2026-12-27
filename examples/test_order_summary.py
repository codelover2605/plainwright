"""One whole journey, from login to the order summary."""

from flows.shop import add_to_cart, enter_customer, log_in
from plainwright import Plainwright


async def test_the_summary_shows_the_products_and_the_total(ui: Plainwright) -> None:
    """Order two products, and check what the customer is asked to pay."""
    await log_in(ui)
    await add_to_cart(ui, "Sauce Labs Backpack")
    await add_to_cart(ui, "Sauce Labs Bike Light")

    await ui.act("click the 'Cart, 2 items' button")
    await ui.act("click the Checkout button")
    await enter_customer(ui, "Ada", "Lovelace", "ME4 4TZ")

    await ui.expect("'Checkout: Overview' is displayed")
    await ui.expect("Sauce Labs Backpack is displayed")
    await ui.expect("Sauce Labs Bike Light is displayed")
    # $29.99 and $9.99, then 8% tax.
    await ui.expect("'Item total: $39.98' is displayed")
    await ui.expect("'Tax: $3.20' is displayed")
    await ui.expect("'Total: $43.18' is displayed")
