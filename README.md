# plainwright

Natural-language web automation on top of Playwright. Early development.

```python
import os


async def test_products_are_shown(ui):
    await ui.act("open https://www.saucedemo.com")
    await ui.act("type standard_user into the Username field")
    await ui.act("type {password} into Password", values={"password": os.environ["SHOP_PASSWORD"]})
    await ui.act("click the Login button")
    await ui.expect("Products is displayed")
    await ui.expect("the 'Cart, empty' button is displayed")
```

A step that cannot be sure fails: nothing is chosen by position unless you pass `index=`.

To change plainwright itself, start with [CONTRIBUTING.md](CONTRIBUTING.md).

To see whole tests, look in [examples](examples/README.md).

## Writing a test

Install `plainwright[pytest]`, and tell pytest to run async tests in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
```

Then give a test the `ui` fixture. There is nothing to import. Each test gets a new browser, which is
closed at the end.

| To | Write |
| --- | --- |
| Do something | `await ui.act("click Save")` |
| Check something | `await ui.expect("Saved is displayed")` |
| Wait for something slow | `await ui.wait("Report is displayed", seconds=60)` |
| Read a value | `total = await ui.extract("get the Total")` |
| Use Playwright itself | `ui.page` |

**Every step needs `await`.** Without it the step does not run. The fixture reports that as an error.

More in [Running tests](docs/running-tests.md): options for all tests, how long a step waits, and use
without pytest.

## Writing steps

Write freely: "navigate to Settings" and "click Settings" mean the same. A sentence that asks for
something a step cannot do fails and says why.

- Say where with a scope: `click Save within Billing`.
- Put secrets, and values that change, in `values=`. A sentence is sent to the model provider as written.
- Use the page's words. If an `act` step does not, the model may recognise the control the first time.
- When nothing else tells several matches apart, pass `index=2`.

[Writing steps](docs/writing-steps.md) lists every action and condition, and covers
[repeated cards](docs/writing-steps.md#cards-that-repeat),
[steps used by many tests](docs/writing-steps.md#steps-used-by-many-tests) and
[what is not supported](docs/writing-steps.md#not-supported).

## The cache

The model is asked about each sentence once. What it meant is saved when the step passes, in
`plainwright-cache`. Commit that folder, and review it with your tests.

- A check is still made on the page every time. The question is saved, never the answer.
- A new sentence has to pass on your machine before it can run where `CI` is set.
- If a sentence was misunderstood, delete its entry.

[The cache](docs/running-tests.md#the-cache) says what is saved, and how to run without a model key.

## When a step fails

Set `PLAINWRIGHT_FAILURES=failures` to save a screenshot and a Playwright trace for each step that fails.
They can show private data, so keep the folder out of Git. See
[When a step fails](docs/running-tests.md#when-a-step-fails).

## Setup

Copy `.env.example` to `.env`, set `LLM_PROVIDER`, `LLM_MODEL` and your provider's API key.

| Variable | Meaning |
| --- | --- |
| `LLM_TIMEOUT_SECONDS` | Longest wait for one model request (30) |
| `PLAINWRIGHT_CACHE` | `record`, `locked`, `strict` or `off` |
| `PLAINWRIGHT_CACHE_FOLDER` | Where the cache is (`plainwright-cache`) |
| `PLAINWRIGHT_LOG` | File that gets one line of JSON per step |
| `PLAINWRIGHT_FAILURES` | Folder for a screenshot and a trace of each step that fails |
| `PLAINWRIGHT_BROWSER` | `chromium` (default), `firefox` or `webkit` |
| `PLAINWRIGHT_HEADLESS` | `false` to watch the browser |
| `PLAINWRIGHT_VIEWPORT` | For example `1280x720` |

How it works: [docs/architecture.md](docs/architecture.md).

## Development

```powershell
uv sync
uv run playwright install chromium
uv run pytest
```
