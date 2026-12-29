"""What a customer does in the shop. The tests share these steps."""

from plainwright import Flow


class ShopFlow(Flow):
    """One customer's visit to the shop."""

    async def log_in(self, *, username: str, password: str) -> None:
        """Open the shop and log in."""
        await self.ui.act("open https://www.saucedemo.com")
        await self.ui.act("type {username} into the Username field", values={"username": username})
        await self.ui.act("type {password} into the Password field", values={"password": password})
        await self.ui.act("click the Login button")

    async def open_product_page(self, product: str) -> None:
        """Go from the list to a product's own page.

        The picture and the title are both called this, and both open the page, so either will do.
        """
        await self.ui.act(
            "click the 'View details for {product}' button",
            values={"product": product},
            index=1,
        )

    async def add_to_cart(self, product: str) -> None:
        """Add a product from its own page, and go back to the list.

        Every product in the list has the same "Add to cart" button. On its own page there is only
        one.
        """
        await self.open_product_page(product)
        await self.ui.act("click the Add to cart button")
        await self.ui.act("click the Back to products button")

    async def remove_from_cart(self, product: str) -> None:
        """Remove a product from its own page, and stay there."""
        await self.open_product_page(product)
        await self.ui.act("click the Remove button")

    async def enter_customer_details(
        self, *, first_name: str, last_name: str, postcode: str
    ) -> None:
        """Fill in who the order is for, and continue.

        The page says "Zip/Postal Code". That was found when the step was first run, and is saved in
        the cache as "found as".
        """
        await self.ui.act(
            "type {first_name} into the First Name field",
            values={"first_name": first_name},
        )
        await self.ui.act(
            "type {last_name} into the Last Name field", values={"last_name": last_name}
        )
        await self.ui.act("type {postcode} into the Postcode field", values={"postcode": postcode})
        await self.ui.act("click the Continue button")
