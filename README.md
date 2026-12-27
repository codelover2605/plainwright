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
- When nothing else tells several matches apart, pass `index=2`.

[Writing steps](docs/writing-steps.md) lists every action and condition, and covers
[repeated cards](docs/writing-steps.md#cards-that-repeat),
[steps used by many tests](docs/writing-steps.md#steps-used-by-many-tests) and
[what is not supported](docs/writing-steps.md#not-supported).

## The cache

The model is asked about each sentence once. What it meant is saved, and later runs use that. Commit
the `plainwright-cache` folder and review it with your tests.

Each file of tests or flows has a cache file of its own, in the same place:

```text
flows/applicants.py    ->  plainwright-cache/flows/applicants.yaml
tests/test_joint.py    ->  plainwright-cache/tests/test_joint.yaml
```

A sentence is saved with the file it is written in, so a flow is saved once, however many tests call it.

| Saved | Never saved |
| --- | --- |
| What the sentence means | Whether a step passed |
| Which element the model chose, when several matched | What was read from the page by `extract` |
| | Anything given through `values=` |

- **Only a step that passes is saved.** A sentence the model misread, and so failed, is asked about again.
- **A check is still made every time.** The saved part is the question, not the answer.
- **A choice is used only while the matches are exactly the same.** If they differ, the model is asked.
- **A failed step says how its sentence was understood.** If that is wrong, delete the entry.
- **Run the tests from the same folder each time.** Cache files are looked for from there.

`PLAINWRIGHT_CACHE` says what to do about anything that is not saved:

| Mode | A new sentence | Matches that differ | Model key |
| --- | --- | --- | --- |
| `record`, the default | asks, and saves | asks, and saves | needed |
| `locked`, the default where `CI` is set | fails | asks, and warns | needed |
| `strict` | fails | fails | not needed |
| `off` | asks | asks | needed |

So a new sentence has to pass once on your machine before it can run in CI. That includes a step that is
meant to fail, which is never saved: write the opposite check, such as "is not" or "is gone".

Two things to look out for:

- Words written in a sentence are saved as they are. Keep secrets in `values=`.
- A saved choice describes the element, with the labels around it, so that you can review it. A value
  from `values=` is shown there as its placeholder, unless it is shorter than three characters. If the labels
  could hold personal data, such as a customer's name in a table row, test with made-up data.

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
