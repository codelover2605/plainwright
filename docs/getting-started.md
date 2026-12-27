# Getting started

Add plainwright to your project and run a first test.

You need:

- Python 3.11 or later, and [uv](https://docs.astral.sh/uv/)
- an API key for Google, OpenAI, Anthropic, Meta or xAI (Grok)

## 1. Install

Open a terminal in your project's folder. For a **new project**, make an empty folder and run this in it first:

```powershell
uv init --bare
```

Then, for any project:

```powershell
uv add "plainwright[pytest] @ git+https://github.com/codelover2605/plainwright.git"
```

```powershell
uv run playwright install chromium
```

## 2. Set up pytest

Add this to the end of `pyproject.toml`. If it has a `[tool.pytest.ini_options]` part already, add the three
lines to that:

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
pythonpath = ["."]
```

The first two let pytest run `async` tests. The last lets tests import your own files.

## 3. Add your model key

Create a file called `.env` in the same folder. For Google:

```ini
LLM_PROVIDER=google
LLM_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=your-key
```

Or for OpenAI:

```ini
LLM_PROVIDER=openai
LLM_MODEL=gpt-6-luna
OPENAI_API_KEY=your-key
```

For Anthropic, Meta or Grok, see [Choosing a provider](settings.md#choosing-a-provider). Anthropic and Grok need
one more package.

Then add these lines to `.gitignore`, so that the key is never committed. Create the file if there is none:

```text
.env
failures/
plainwright-cache/**/*.lock
plainwright-cache/**/*.tmp
```

**What is sent to the provider:** your sentences, and sometimes the names of a few things on the page. Never a
screenshot or the page itself. Secrets stay out when you put them in `values=`, as the test below does. See
[What the model sees](step-reference.md#what-the-model-sees).

## 4. Write a test

Save this as `tests/test_shop.py`. The site is a public demo, and shows this login on its own page.

```python
async def test_a_customer_can_log_in(ui):
    await ui.act("open https://www.saucedemo.com")
    await ui.act("type standard_user into the Username field")
    await ui.act("type {password} into the Password field", values={"password": "secret_sauce"})
    await ui.act("click the Login button")
    await ui.expect("Products is displayed")
```

There is nothing to import: pytest finds `ui` by itself. **Write `await` before every step**, or it does not
run.

## 5. Run it

```powershell
uv run pytest
```

It ends like this:

```text
tests/test_shop.py .                                    [100%]
===================== 1 passed in 20.69s =====================
```

The first run is the slow one, because the model reads each sentence. Later runs take a few seconds.

**If it failed**, see [Troubleshooting](troubleshooting.md). To watch the browser, add
`PLAINWRIGHT_HEADLESS=false` to `.env`.

## 6. Commit the cache

The run made a folder called `plainwright-cache`. It holds what each sentence was taken to mean:

```yaml
- act: click the Login button
  means: click button "Login"
```

Check that the meanings are right, and commit the folder with your test. If one is wrong, delete the entry, make
the sentence clearer and run the test again. [The cache](cache.md) says more.

## Next

- [Common steps](common-steps.md): copy what you need.
- [Running in CI](ci.md): run the test in a build.
