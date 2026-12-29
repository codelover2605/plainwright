# Troubleshooting

An error looks like this:

```text
AssertionFailedError: Assertion failed:
  'Your Cart is displayed'.
Found: nothing matches the target
  'Your Cart' on screen
Understood as: visible "Your Cart"
```

**Look at "Understood as" first.**

- If that is not what you meant, make the sentence clearer and run the test again. If the error also says "That
  is saved in" a file, delete the entry there first. A step that has never passed has none.
- If it is what you meant, the page is not as the test expects. [Save a screenshot](running-tests.md#when-a-step-fails)
  to see it.

## What each error means

| Error | Meaning | What to do |
| --- | --- | --- |
| `NotFoundError` | Nothing on the page has that name | Use the page's own words. If it is slow to appear, pass `seconds=` |
| `AmbiguousError` | Several things match | [Say where it is](common-steps.md#choose-between-things-with-the-same-name), or pass `index=` |
| `InstructionError` | The sentence cannot be read | Follow the message. Often it asks for two things: write two steps |
| `AssertionFailedError` | The check is not true | "Found" says what is on the page |
| `WaitTimeoutError` | It did not happen in time | Pass a longer `seconds=` |
| `ActionError` | The element was found, but the action failed | Follow the message. The element may be covered or disabled, or a field may have changed what was typed |
| `ExtractError` | There is no value to read | Name the element that holds the value. Passwords are never read |
| `CacheError` | The sentence is not saved, or its entry is broken | Run the test on your machine and commit the cache. If the entry is broken, delete it |
| `ModelUnavailableError` | The model could not be reached | Check the key, your credit and the network |
| `ModelAnswerError`, `ChoiceError` | The model gave no useful answer | Run it again. If it keeps happening, say where the element is |
| `BrowserError`, `SnapshotParseError` | The page could not be read | Check that the page was not closed |

## Common problems

**"These steps never ran."** Write `await` before the step.

**"its package is not installed."** Anthropic and Grok need an extra. See
[Choosing a provider](settings.md#choosing-a-provider).

**"No model is configured."** Add the model to `.env`, in the folder that you run the tests from. See
[Getting started](getting-started.md#2-add-your-model-key).

**"async def functions are not natively supported."** The test does not use `ui`, so plainwright leaves it alone.
Add `asyncio_mode = "auto"` under `[tool.pytest.ini_options]` in `pyproject.toml`. Do the same if you write
`async` fixtures of your own.

**A click on something visible fails with `NotFoundError`.** The page may show it to the browser as plain
text. Give it `role="button"`.

**A check passes, and should not.** Look at its meaning in the cache. A misspelt name counts as gone, so
check that something is displayed before you check that it is gone.

**The run ends with "plainwright healed 1 step(s)".** A control was renamed, and the step went on with its new
name. The same message is a `HealedWarning`. See
[When the page uses another name](step-reference.md#when-the-page-uses-another-name).
