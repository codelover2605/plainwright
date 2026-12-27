# Running in CI

Run a new test on your machine first, and commit the `plainwright-cache` folder. The build then uses the saved
meanings, and needs no model key.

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
      PLAINWRIGHT_CACHE: strict
      SHOP_PASSWORD: ${{ secrets.SHOP_PASSWORD }}
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv sync --locked
      - run: uv run playwright install --with-deps chromium
      - run: uv run pytest
```

`strict` means that the model is never asked.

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

`locked` may ask the model when a page has changed, so it needs the model settings and key in the build. See
[the cache modes](cache.md#modes).
