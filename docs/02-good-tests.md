# How to write good tests

Write each step as you would say it to someone sitting at the screen. If they would know what to do, plainwright
usually will too.

There are four kinds of step. Each has a page with everything you can say:

| To | Use |
| --- | --- |
| Do something | [`ui.act`](03-act.md) |
| Check something | [`ui.expect`](04-expect.md) |
| Wait for something slow | [`ui.wait`](05-wait.md) |
| Read a value | [`ui.extract`](06-extract.md) |

## Five habits

**1. Use the words on the page.** If the button says "Place order", say "Place order".

| Instead of | Write |
| --- | --- |
| submit the form | `click the Place order button` |
| enter the email | `type ada@example.com into the Email field` |

**2. One step, one thing.** "Log in and open the basket" is two steps. When one fails, you know which.

**3. Say where, when there is more than one.**

```python
await ui.act("click the Delete button in the row for Alice")
await ui.act("type Leeds into the City field within Delivery address")
```

**4. Check what the customer would notice.** End with the result that matters, not only with a click.

```python
await ui.act("click the Place order button")
await ui.expect("Order confirmed is displayed")
```

**5. Keep secrets and changing values out of the sentence.** The model sees only `{password}`. The sentence also
stays the same each time, so it is learned once.

```python
await ui.act("type {password} into the Password field", values={"password": password})
```

## Give shared steps a name

When several tests need the same steps, put them in a class that extends `Flow`. It holds `ui`, so you do not pass it to every step. There are no
selectors to keep, so a page object is not needed. `flows/shop_flow.py`:

```python
from plainwright import Flow


class ShopFlow(Flow):
    async def log_in(self, *, username, password):
        await self.ui.act("open https://www.saucedemo.com")
        await self.ui.act("type {username} into the Username field", values={"username": username})
        await self.ui.act("type {password} into the Password field", values={"password": password})
        await self.ui.act("click the Login button")
```

And use it in a test. Make a new one each time, because every test has its own browser:

```python
from flows.shop_flow import ShopFlow


async def test_products_are_shown(ui):
    shop = ShopFlow(ui)
    await shop.log_in(username="standard_user", password="secret_sauce")
    await ui.expect("Products is displayed")
```

If pytest says `No module named 'flows'`, add this to `pyproject.toml`, so that tests can import your own files:

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
```

The `*` makes a test write the name of each value, so a reader sees what is sent. A plain function that takes
`ui` works too.

Keep the checks in the test, so that a reader sees what it proves.

## Use Playwright itself

For anything that a sentence cannot do, `ui.page` is the Playwright page:

```python
await ui.page.set_viewport_size({"width": 390, "height": 844})
```

## Before you commit

Open the new lines in `plainwright-cache`, and check that each meaning is what you meant. [The cache](08-cache.md)
shows what to look for. The [examples](https://github.com/codelover2605/plainwright/tree/main/examples) are whole
tests of a demo shop.
