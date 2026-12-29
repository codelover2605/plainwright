# Common steps

Copy a step and change the names. Use the words that your page shows.

There are four kinds of step:

| To | Use |
| --- | --- |
| Do something | `ui.act` |
| Check something | `ui.expect` |
| Wait for something slow | `ui.wait` |
| Read a value | `ui.extract` |

## Open a page

```python
await ui.act("open https://example.com/login")
await ui.act("refresh the page")
await ui.act("go back to the previous page")
```

## Click

```python
await ui.act("click the Save button")
await ui.act("double click the Save button")
await ui.act("hover over Save")
```

## Fill in a form

```python
await ui.act("type Ada into the First Name field")
await ui.act("clear the Search field")
await ui.act("select Dr in the Title dropdown")
await ui.act("tick Terms and conditions")
await ui.act("untick Marketing")
await ui.act("upload files/cv.pdf to the Resume field")
await ui.act("press Enter in the Search field")
```

## Type a password

Put secrets in `values=`. The [model sees](step-reference.md#what-the-model-sees) only `{password}`:

```python
import os

await ui.act("type {password} into Password", values={"password": os.environ["SHOP_PASSWORD"]})
```

Do the same with anything that changes from run to run, such as an order number.

## Check the page

```python
await ui.expect("Order confirmed is displayed")
await ui.expect("there is no error message")
await ui.expect("Status is Paid")
await ui.expect("Notes contains urgent")
await ui.expect("the Save button is disabled")
await ui.expect("Terms and conditions is ticked")
await ui.expect("the Email field is empty")
```

## Wait for something slow

`act` and `expect` already look for 5 seconds. For longer:

```python
await ui.wait("Report is displayed", seconds=60)
```

## Read a value

You get text, as the page shows it:

```python
total = await ui.extract("get the Total")
```

## Choose between things with the same name

Say where it is:

```python
await ui.act("click Save within Billing")
await ui.act("click the Delete button in the row for Alice")
```

If nothing else tells them apart, say which one, counting from the top of the page:

```python
await ui.act("click the Delete button", index=2)
```

If the page is sorted differently, that is another button. [Which element](step-reference.md#saying-which-element)
has the rules, and what to do about cards that repeat.

## Share steps between tests

Put them in a class that extends `Flow`. It holds `ui`, so you do not pass it to every step. There are no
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

## More

[Step reference](step-reference.md) lists everything a sentence can do. The
[examples](https://github.com/codelover2605/plainwright/tree/main/examples) are whole tests of a demo shop.
