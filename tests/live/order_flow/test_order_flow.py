"""A whole order on a real shop, written with the ``ui`` fixture as another project would use it.

The site prints its demo account under the login form. Put it in the environment, not in this
repository:

    $env:SWAGLABS_USERNAME = "<the username shown on the page>"
    $env:SWAGLABS_PASSWORD = "<the password shown on the page>"
"""

import os

import pytest

from plainwright import Plainwright

pytestmark = pytest.mark.skipif(
    not (os.environ.get("SWAGLABS_USERNAME") and os.environ.get("SWAGLABS_PASSWORD")),
    reason="set SWAGLABS_USERNAME and SWAGLABS_PASSWORD (shown on the login page) to run it",
)


async def log_in(ui: Plainwright) -> None:
    """Open the shop and log in with the demo account."""
    username, password = os.environ["SWAGLABS_USERNAME"], os.environ["SWAGLABS_PASSWORD"]
    await ui.act("open https://www.saucedemo.com")
    await ui.act("type {username} into the Username field", values={"username": username})
    await ui.act("type {password} into the Password field", values={"password": password})
    await ui.act("click the Login button")


async def add_to_cart(ui: Plainwright, product: str) -> None:
    """Add a product from its own page, and go back to the list.

    Every product in the list has the same Add to cart button, and nothing there that a scope
    could name. Its picture and its title both open its page, so either will do.
    """
    await ui.act(
        "click the 'View details for {product}' button", values={"product": product}, index=1
    )
    await ui.act("click the Add to cart button")
    await ui.expect("the Remove button is displayed")
    await ui.act("click the Back to products button")


async def enter_customer(ui: Plainwright, first: str, last: str, postcode: str) -> None:
    """Fill in who the order is for, and continue."""
    await ui.act("type {first} into the First Name field", values={"first": first})
    await ui.act("type {last} into the Last Name field", values={"last": last})
    await ui.act("type {postcode} into the Zip/Postal Code field", values={"postcode": postcode})
    await ui.act("click the Continue button")


async def test_two_products_can_be_ordered(ui: Plainwright) -> None:
    """From login to confirmation, with the right products, the right total and an empty cart."""
    await log_in(ui)
    await ui.expect("Products is displayed")

    await add_to_cart(ui, "Sauce Labs Backpack")
    await add_to_cart(ui, "Sauce Labs Bike Light")

    await ui.act("click the 'Cart, 2 items' button")
    await ui.expect("Your Cart is displayed")
    await ui.expect("Sauce Labs Backpack is displayed")
    await ui.expect("Sauce Labs Bike Light is displayed")
    await ui.expect("Sauce Labs Onesie is not displayed")

    await ui.act("click the Checkout button")
    await enter_customer(ui, "Ada", "Lovelace", "ME4 4TZ")

    await ui.expect("'Checkout: Overview' is displayed")
    await ui.expect("Sauce Labs Backpack is displayed")
    await ui.expect("Sauce Labs Bike Light is displayed")
    # $29.99 and $9.99, then 8% tax.
    await ui.expect("'Item total: $39.98' is displayed")
    await ui.expect("'Tax: $3.20' is displayed")
    await ui.expect("'Total: $43.18' is displayed")

    await ui.act("click the Finish button")
    await ui.expect("'Thank you for your order!' is displayed")

    await ui.act("click the 'Cart, empty' button")
    await ui.expect("Your Cart is displayed")
    await ui.expect("Sauce Labs Backpack is not displayed")
    await ui.expect("Sauce Labs Bike Light is not displayed")
