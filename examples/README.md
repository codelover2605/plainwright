# Examples

Tests of a [demo shop](https://www.saucedemo.com), written as they would be in a project of your own.

| File | What it shows |
| --- | --- |
| `test_checkout.py` | One whole journey, from login to the order summary. Start here |
| `test_cart_contents.py` | Short tests of one page |
| `test_cart_count.py` | Checking a number that changes |
| `flows/shop_flow.py` | Steps that many tests share, as a `Flow` class |

The shop prints its demo login on its own page, so the tests can too. Take a real login from the environment,
and never write it in a test.

Set up the project as [CONTRIBUTING](../CONTRIBUTING.md#set-up) says. Then run them from the
repository's own folder:

```powershell
uv run pytest examples
```

Set `PLAINWRIGHT_HEADLESS=false` to watch the browser.

What each sentence means is already saved in `plainwright-cache/examples`, so the model is asked only about
sentences you change. With `PLAINWRIGHT_CACHE=strict` it is never asked, and you need no model key. See
[the cache](../docs/08-cache.md#modes).

`uv run pytest` on its own does not run these, because they need the internet.
