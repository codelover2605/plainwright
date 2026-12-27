# Running tests

How to set up a run, and what to look at when a step fails. To write the steps themselves, see
[Writing steps](writing-steps.md). The settings are listed in the [README](../README.md#setup).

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

## The cache

The model is asked about each sentence once. What it meant is saved, and later runs use that. Commit
the `plainwright-cache` folder and review it with your tests.

Each file of tests or flows has a cache file of its own, in the same place:

```text
flows/applicants.py    ->  plainwright-cache/flows/applicants.yaml
tests/test_joint.py    ->  plainwright-cache/tests/test_joint.yaml
```

A sentence is saved with the file it is written in, so a flow is saved once, however many tests call it.

An entry is the sentence, and below it what the sentence means:

```yaml
- act: type {postcode} into the Postcode field
  means: type "{postcode}" in field "Postcode"
  found as: field "Zip/Postal Code"
```

`found as` is there only when the page does not use your words. See
[Names](writing-steps.md#names). `or` holds a second way to read the sentence, and `choices` the element
chosen when several matched.

| Saved | Never saved |
| --- | --- |
| What the sentence means | Whether a step passed |
| Which element the model chose, when several matched | What was read from the page by `extract` |
| What the page calls an element, when it does not use your words | Anything given through `values=` |

- **Only a step that passes is saved.** A sentence the model misread, and so failed, is asked about again.
- **A check is still made every time.** The saved part is the question, not the answer.
- **A choice is used only while the matches are exactly the same.** If they differ, the model is asked.
- **A failed step says how its sentence was understood.** If that is wrong, delete the entry.
- **Run the tests from the same folder each time.** Cache files are looked for from there.

`PLAINWRIGHT_CACHE` says what to do about anything that is not saved:

| Mode | A new sentence | Matches that differ | A name not on the page | Model key |
| --- | --- | --- | --- | --- |
| `record`, the default | asks, and saves | asks, and saves | asks, and saves | needed |
| `locked`, the default where `CI` is set | fails | asks, and warns | fails | needed |
| `strict` | fails | fails | fails | not needed |
| `off` | asks | asks | fails | needed |

So a new sentence has to pass once on your machine before it can run in CI. That includes a step that is
meant to fail, which is never saved: write the opposite check, such as "is not" or "is gone".

Two things to look out for:

- Words written in a sentence are saved as they are. Keep secrets in `values=`.
- A saved choice describes the element, with the labels around it, so that you can review it. A value
  from `values=` is shown there as its placeholder, unless it is shorter than three characters. If the labels
  could hold personal data, such as a customer's name in a table row, test with made-up data.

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
