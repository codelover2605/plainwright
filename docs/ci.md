# Running in CI

Run a new test on your machine first, and commit the `plainwright-cache` folder. The build then uses the saved
meanings. Choose whether it may also ask the model when the page has changed:

| `PLAINWRIGHT_CACHE` | When a control was renamed | Model key |
| --- | --- | --- |
| `locked`, the default in a build | [The step heals](step-reference.md#when-the-page-uses-another-name), and the end of the run lists it | needed |
| `strict` | The step fails | not needed |

Neither asks about a new sentence, and neither saves anything.

## GitHub Actions

Save this as `.github/workflows/ui-tests.yml`:

```yaml
name: ui-tests

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    env:
      LLM_PROVIDER: openai
      LLM_MODEL: gpt-6-luna
      OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
      SHOP_PASSWORD: ${{ secrets.SHOP_PASSWORD }}
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv sync --locked
      - run: uv run playwright install --with-deps chromium
      - run: uv run pytest
```

For a build with no model, put `PLAINWRIGHT_CACHE: strict` in place of the three model lines. Do that for a
public repository, where pull requests from forks are not given the key.

To make a build fail when a step was healed, so that nobody misses it, run
`uv run pytest -W error::plainwright.errors.HealedWarning`.

## Keep files from a failed run

A screenshot and a trace show what went wrong. Add `PLAINWRIGHT_FAILURES: failures` under `env`, and this
step at the end:

```yaml
      - uses: actions/upload-artifact@v4
        if: failure()
        with:
          name: failures
          path: failures
          retention-days: 5
```

**These files can show private data**, to anyone who can read the repository. Use made-up test data.

## If it fails only in the build

| Error | What to do |
| --- | --- |
| "is not saved" | Run the test on your machine, and commit `plainwright-cache` |
| "these matches are not in the cache" | The page shows other data in the build. Make the sentence more exact, or set `PLAINWRIGHT_CACHE` to `locked` |
| A timeout | The site is slower there. Pass `seconds=` |

See also [the cache modes](cache.md#modes).
