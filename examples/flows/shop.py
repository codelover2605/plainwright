"""What a customer does in the shop. Each flow is plain sentences, shared by the tests."""

from plainwright import Plainwright

# The site prints this demo account under its login form, for anyone to use.
# Take a real account from the environment, and never write it in a test.
USERNAME = "standard_user"
PASSWORD = "secret_sauce"


async def log_in(ui: Plainwright) -> None:
    """Open the shop and log in with the demo account."""
    await ui.act("open https://www.saucedemo.com")
    await ui.act("type {username} into the Username field", values={"username": USERNAME})
    await ui.act("type {password} into the Password field", values={"password": PASSWORD})
    await ui.act("click the Login button")


async def open_product(ui: Plainwright, product: str) -> None:
    """Go from the list to a product's own page.

    The picture and the title are both called this, and both open the page, so either will do.
    """
    await ui.act(
        "click the 'View details for {product}' button", values={"product": product}, index=1
    )


async def add_to_cart(ui: Plainwright, product: str) -> None:
    """Add a product from its own page, and go back to the list.

    Every product in the list has the same "Add to cart" button. On its own page there is only one.
    """
    await open_product(ui, product)
    await ui.act("click the Add to cart button")
    await ui.act("click the Back to products button")


async def enter_customer(ui: Plainwright, first: str, last: str, postcode: str) -> None:
    """Fill in who the order is for, and continue.

    The page says "Zip/Postal Code". That was found when the step was first run, and is saved in
    the cache as "found as".
    """
    await ui.act("type {first} into the First Name field", values={"first": first})
    await ui.act("type {last} into the Last Name field", values={"last": last})
    await ui.act("type {postcode} into the Postcode field", values={"postcode": postcode})
    await ui.act("click the Continue button")
