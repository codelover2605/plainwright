# Examples

Tests of a [demo shop](https://www.saucedemo.com), written as they would be in a project of your own.

| File | What it shows |
| --- | --- |
| `flows/shop.py` | Steps that many tests share, as functions |
| `test_order_summary.py` | One whole journey, from login to the order summary |
| `test_cart.py` | Short tests of one page |
| `test_cart_badge.py` | Checking a number that changes |

Set up the project and the model as the [README](../README.md#setup) says. Then run them from the
repository's own folder:

```powershell
uv run pytest examples
```

Set `PLAINWRIGHT_HEADLESS=false` to watch the browser.

What each sentence means is already saved in `plainwright-cache/examples`, so the model is asked only about
sentences you change. With `PLAINWRIGHT_CACHE=strict` it is never asked, and you need no model key. See
[the cache](../docs/running-tests.md#the-cache).

`uv run pytest` on its own does not run these, because they need the internet.
