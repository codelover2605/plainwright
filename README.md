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
    await ui.expect("the Add to cart button within Sauce Labs Backpack is enabled")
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

Set options for all tests in `conftest.py`:

```python
import pytest


@pytest.fixture
def plainwright_options():
    return {"wait_seconds": 60, "failures_path": "failures"}
```

### Steps used by many tests

Put them in a function that takes `ui`. There are no selectors to keep, so a page object is not needed.
Name it after what the user does, and pass in what changes:

```python
# flows/applicants.py
async def add_applicant(ui, name, email):
    await ui.act("click Add applicant")
    await ui.act("type {name} into Full name", values={"name": name})
    await ui.act("type {email} into Email", values={"email": email})
    await ui.act("click Save and continue")
```

```python
from flows.applicants import add_applicant


async def test_two_applicants(ui):
    for name, email in [("Ada", "ada@example.com"), ("Alan", "alan@example.com")]:
        await add_applicant(ui, name, email)
    await ui.expect("Applicants added is 2")
```

Keep the checks in the test, so that a reader sees what it proves.

### Without pytest

```python
from plainwright import Plainwright
from plainwright.playwright import PlaywrightManager

async with PlaywrightManager() as browser:
    ui = Plainwright(browser.page, log_path="logs/steps.jsonl")
    await ui.act("open https://www.saucedemo.com")
    print(ui.usage.summary())
```

## Writing steps

Write freely: "navigate to Settings" and "click Settings" mean the same. These are the things a
step can do, not the words it must use. A sentence that asks for anything else fails and says why.

- **Actions on an element:** click, double click, right click, hover, type, add to a field, clear,
  select, check, uncheck, press a key in it, upload a file, scroll to it, drag it onto another.
- **Actions on the page:** press a key, scroll, open a web address, reload, go back, go forward.
- **Typing is checked.** A step fails when the field did not keep what was typed. Digits may be
  regrouped and case may change. A date box takes `2027-01-31`, whatever format it shows.
- **Dropdowns:** the option's whole name is needed. A dropdown that the page builds itself works
  when its options have a role such as `option`.
- **Files:** a path is looked for from the folder the tests run in.
- **Not supported:** browser alerts, other browser tabs, and doing two things in one step. Use
  Playwright for these: `page.on("dialog", ...)`, or a second `Plainwright(new_page)`.
- **Conditions:** displayed, gone, enabled, disabled, ticked, unticked, "is X", "is not X",
  "contains X", "does not contain X", empty, not empty.
- **Scopes:** `within Billing` names a heading, a named region, a titled card, a table row (by
  any of its cells) or the only dialog.
- **Kinds:** "the Save button" prefers a real button, then anything clickable called Save. A
  `div` or `span` that the page shows as plain text cannot be clicked: give it `role="button"`.
- **Secrets:** put them in `values=`. A sentence is sent to the model provider as written.
- **Changing values:** put an order number or a date in `values=` too, as `{id}`, so the
  sentence stays the same from run to run. Every step takes it.
- **Braces** are only for placeholders, and a placeholder is one name: `{first_name}`, not
  `{applicant.first_name}`. Anything else in braces fails. To type a brace, put the text in `values=`.
- **Position:** when several elements match and nothing else tells them apart, pass `index=2`
  (second in page order) or `index=-1` (last). "The 2nd" or "last" in
  the sentence does not pick.
  If the page reorders, the same index means a different element.
- Neighbour words such as "next to" are not supported.

## Saved readings

Each sentence is read by the model once. The reading is saved in `plainwright-readings.yaml`,
which you commit and review with your tests.

- On your machine a new sentence is read and saved. Where `CI` is set, a new sentence fails.
- A new reading runs straight away. Review the file's diff to see how each sentence was understood.
- To read a sentence again, delete its entry.
- Literal values in a sentence are written to the file. Keep secrets in `values=`.

CI still needs a model key: choosing between several matches is not saved.

## When a step fails

Set `PLAINWRIGHT_FAILURES=failures`, or pass `failures_path=`, to save a screenshot and a Playwright
trace for each step that fails. The error names the folder. Open a trace with:

```powershell
uv run playwright show-trace failures/<folder>/trace.zip
```

- The trace covers everything since the first step, or since the last failure.
- Values from `values=` are taken out of the trace, except those shorter than three characters and
  any the page has encoded in an unusual way. A screenshot, and the pictures in a trace, show whatever
  the page showed.
- So treat the folder as private: keep it out of Git, and limit who can download it from CI.
- If you already record your own trace, yours is left alone and only the screenshot is saved.

## Setup

Copy `.env.example` to `.env`, set `LLM_PROVIDER`, `LLM_MODEL` and your provider's API key.

| Variable | Meaning |
| --- | --- |
| `LLM_TIMEOUT_SECONDS` | Longest wait for one model request (30) |
| `PLAINWRIGHT_READINGS` | `record`, `locked` or `off` (ask the model every time) |
| `PLAINWRIGHT_READINGS_FILE` | Where readings are saved (`plainwright-readings.yaml`) |
| `PLAINWRIGHT_LOG` | File that gets one line of JSON per step |
| `PLAINWRIGHT_FAILURES` | Folder for a screenshot and a trace of each step that fails |
| `PLAINWRIGHT_BROWSER` | `chromium` (default), `firefox` or `webkit` |
| `PLAINWRIGHT_HEADLESS` | `false` to watch the browser |
| `PLAINWRIGHT_VIEWPORT` | For example `1280x720` |

A step's `seconds` bounds how long the page is searched. Model calls are timed separately.

How it works: [docs/architecture.md](docs/architecture.md).

## Development

```powershell
uv sync
uv run playwright install chromium
uv run pytest
```
