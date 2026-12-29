# Running tests

Options for a run, how long a step waits, and what to look at when one fails. To write the steps, see
[How to write good tests](02-good-tests.md). For the saved meanings, see [The cache](08-cache.md). The variables are listed in
[Settings](12-settings.md).

## The `ui` fixture

Each test that takes `ui` gets a new browser, which is closed at the end. A step written without `await`
does not run, and the fixture reports it as an error.

Set options for all tests in `conftest.py`:

```python
import pytest


@pytest.fixture
def plainwright_options():
    return {"wait_seconds": 60, "failures_path": "failures"}
```

They are the keyword arguments of `Plainwright`.

## How long a step waits

`wait` keeps looking for 30 seconds, and the other steps for 5. Change it for one step with `seconds=`,
or for all of them with `act_seconds`, `wait_seconds`, `assert_seconds` and `extract_seconds` in the
options.

This bounds how long the page is searched. Model calls are timed separately, by `LLM_TIMEOUT_SECONDS`.

## Without pytest

```python
from plainwright import Plainwright
from plainwright.playwright import PlaywrightManager

async with PlaywrightManager() as browser:
    ui = Plainwright(browser.page, log_path="logs/steps.jsonl")
    await ui.act("open https://www.saucedemo.com")
    print(ui.usage.summary())
```

`ui.usage.summary()` says how many tokens were used.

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

For every step, passed or failed, set `PLAINWRIGHT_LOG` to a file. It gets one line of JSON per step.
