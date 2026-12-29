"""The base for steps that several tests share."""

from __future__ import annotations

from plainwright.plainwright import Plainwright


class Flow:
    """Holds ``ui``, so that shared steps need not be handed it on every call.

    ::

        class ShopFlow(Flow):
            async def log_in(self, *, username):
                await self.ui.act("type {name} into Username", values={"name": username})


        async def test_products_are_shown(ui):
            shop = ShopFlow(ui)
            await shop.log_in(username="Ada")
            await ui.expect("Products is displayed")

    Make a new one in each test. It belongs to that test's browser, which closes when the test ends.
    """

    # The steps of the test that made this flow.
    ui: Plainwright

    def __init__(self, ui: Plainwright) -> None:
        """Run the steps with this test's ``ui``."""
        self.ui = ui
