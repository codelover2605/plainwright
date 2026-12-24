# plainwright

Natural-language web automation on top of Playwright. Early development.

```python
from plainwright import Plainwright
from plainwright.playwright import PlaywrightManager

async with PlaywrightManager() as browser:
    await browser.page.goto("https://www.saucedemo.com")
    pw = Plainwright(browser.page, log_path="logs/steps.jsonl")

    await pw.act("type standard_user into the Username field")
    await pw.act("type {password} into Password", values={"password": password})
    await pw.act("click the Login button")
    await pw.wait("Products is displayed")
    await pw.assert_that("the Add to cart button within Sauce Labs Backpack is enabled")
    title = await pw.extract("get the Sauce Labs Backpack link")
    print(pw.usage.summary())
```

A step that cannot be sure fails: nothing is chosen by position.

## Writing steps

- **Actions:** click, type, select, check, uncheck, clear.
- **Conditions:** displayed, gone, enabled, disabled, ticked, unticked, "is X", "is not X",
  "contains X", "does not contain X", empty, not empty.
- **Scopes:** `within Billing` names a heading, a named region, a titled card, a table row (by
  any of its cells) or the only dialog.
- **Secrets:** put them in `values=`. A sentence is sent to the model provider as written.
- Position and neighbour words ("the 2nd", "next to") are refused for now, not guessed.

## Setup

Copy `.env.example` to `.env`, set `LLM_PROVIDER`, `LLM_MODEL` and your provider's API key.

| Variable | Meaning |
| --- | --- |
| `LLM_TIMEOUT_SECONDS` | Longest wait for one model request (30) |
| `PLAINWRIGHT_LOG` | File that gets one line of JSON per step |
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
