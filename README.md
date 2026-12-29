# plainwright

Write web tests as plain sentences, on top of Playwright. No selectors. Early development.

```python
async def test_a_customer_can_log_in(ui):
    await ui.act("open https://www.saucedemo.com")
    await ui.act("type standard_user into the Username field")
    await ui.act("type {password} into the Password field", values={"password": "secret_sauce"})
    await ui.act("click the Login button")
    await ui.expect("Products is displayed")
```

A model reads each sentence once. What it meant is saved in a file that you review and commit, and later runs
use that. A step that is not sure which element you mean fails, and says why.

**[Get started](docs/getting-started.md)**: install it and run this test.

**[See the examples](examples/README.md)**: whole tests of a demo shop, to copy from.

## Documentation

- [Getting started](docs/getting-started.md): add it to your project
- [Common steps](docs/common-steps.md): steps to copy
- [Step reference](docs/step-reference.md): everything a sentence can do
- [The cache](docs/cache.md): what is saved, and how to review it
- [Running tests](docs/running-tests.md): options, waiting, and failed steps
- [Running in CI](docs/ci.md)
- [Troubleshooting](docs/troubleshooting.md): what an error means
- [Settings](docs/settings.md): every variable

These pages start at [docs/index.md](docs/index.md).

## Development

`tests/` checks plainwright itself. To change plainwright, read [CONTRIBUTING.md](CONTRIBUTING.md) and [how it works](docs/architecture.md).

```powershell
uv sync
uv run playwright install chromium
uv run pytest
```

These tests need no model key. The examples do when you change a sentence: copy `.env.example` to `.env` and
fill it in.

## Licence

[MIT](LICENSE): free to use, fork, change and share. Keep the copyright notice.
