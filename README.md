<h1 align="center">Plainwright</h1>

<p align="center"><strong>Write the test the way you'd explain it.</strong></p>

<p align="center">
  <img src="docs/images/first-test.gif" width="860" alt="A test of six sentences runs in a browser. It opens a shop, logs in, adds a backpack to the cart and checks that the cart holds one item. Each line is ticked as it passes.">
</p>

Imagine showing a new colleague how to check your shop:

> *Open the shop. Log in. Add the backpack to the cart. The cart should show one item.*

They'd understand. So does Plainwright.

## What is Plainwright?

Plainwright turns sentences like those into real browser tests. You say what to do and what should be true. It
opens the browser, follows along, and tells you whether your app did what you said.

**It learns a sentence once.** The first time, AI works out what you mean. After that, Plainwright remembers, so
your tests run fast and do the same thing every time.

**It stops rather than guesses.** If it can't tell which button you meant, the test fails and says why.

**It's just Python.** Your tests live in your project and run with pytest.

## Why Plainwright?

**Everyone can read the tests.** A tester, a developer and a product owner can look at the same test and agree on
what it checks. When someone asks "do we test that?", you can show them.

**Redesigns hurt less.** Plainwright looks for what people see: the *Login* button, the *Email* field. Move it,
restyle it or rebuild the page around it, and your test still finds it. If a button or field is renamed,
Plainwright looks for the new name, carries on and [tells you](docs/07-rules-for-every-step.md#when-the-page-uses-another-name).

**Run them as often as you like.** AI is needed when you write a new sentence, not each time you run it. A low-cost
model is all you need: in [our benchmark](tests/live/reading/benchmark.py), one read all 54 sentences correctly, ten
times out of ten. Learning a thousand new ones costs about 30 cents. Running them again is normally free.

**Failures explain themselves.** When a test fails, you see what it looked for and what it found:

```text
AssertionFailedError: Assertion failed:
  'Your Cart is displayed'.
Found: nothing matches the target
  'Your Cart' on screen
Understood as: visible "Your Cart"
```

## Write your first test

You need Python 3.11 or later.

**1. Install it**

```bash
pip install "plainwright[pytest] @ git+https://github.com/codelover2605/plainwright.git"
python -m playwright install chromium
```

**2. Add your AI key**, in a file called `.env`. Keep that file out of Git:

```ini
LLM_PROVIDER=openai
LLM_MODEL=gpt-6-luna
OPENAI_API_KEY=your-key
```

Google, Anthropic, Meta and Grok [work too](docs/12-settings.md).

**3. Write what should happen**, in `test_shop.py`:

```python
async def test_a_customer_can_log_in(ui):
    await ui.act("open https://www.saucedemo.com")
    await ui.act("type standard_user into the Username field")
    await ui.act("type {password} into the Password field", values={"password": "secret_sauce"})
    await ui.act("click the Login button")
    await ui.expect("Products is displayed")
```

**4. Run it**

```bash
pytest
```

You've just tested a real website. The first run is slower, while Plainwright learns your sentences. In our
run of this test, the next one took about 80% less time. Yours will vary with the site and the model.

What it learned is in a folder called `plainwright-cache`. [Check it](docs/08-cache.md) and commit it with your test.

The [examples](examples/README.md) are whole tests of the same shop, to copy from.

## What happens behind the scenes?

Say your test runs `click the Login button`.

![You write a sentence. Plainwright understands it and remembers it, finds the button by the name people see, and clicks it in a real browser. AI reads the sentence the first time, and helps to find the button if Plainwright isn't sure.](docs/images/behind-the-scenes.svg)

**1. Understand it.** The first time, AI reads the sentence. What it understood is saved in a file you can check:

```yaml
- act: click the Login button
  means: click button "Login"
```

**2. Find the button.** Plainwright looks at the page as it is right now, for a button called Login, much as you would.
It saves no selectors or IDs, so there's nothing to update when the page is rebuilt.

**3. Click it**, in a real browser, using [Playwright](https://playwright.dev/python/).

**When does AI help?** When a sentence is new, when several things have the same name, or when a button or field seems
to have been renamed. If it still can't tell which one you mean, the test stops and says why.

**AI never decides whether your test passed.** Code compares the page with what you said should be true.

## Four kinds of step

| To | Write | Everything you can say |
| --- | --- | --- |
| Do something | `await ui.act("click the Save button")` | [act](docs/03-act.md) |
| Check something | `await ui.expect("Status is Paid")` | [expect](docs/04-expect.md) |
| Wait for something slow | `await ui.wait("Report is displayed", seconds=60)` | [wait](docs/05-wait.md) |
| Read a value | `total = await ui.extract("get the Total")` | [extract](docs/06-extract.md) |

[How to write good tests](docs/02-good-tests.md) has five habits that make them last.

## Documentation

- [Getting started](docs/01-getting-started.md): add it to your project
- [How to write good tests](docs/02-good-tests.md): five habits, and steps that tests share
- [Rules for every step](docs/07-rules-for-every-step.md): which element is meant, values and secrets
- [The cache](docs/08-cache.md): what is saved, and how to review it
- [Running tests](docs/09-running-tests.md): options, waiting, and failed steps
- [Running in CI](docs/10-ci.md)
- [Troubleshooting](docs/11-troubleshooting.md): what an error means
- [Settings](docs/12-settings.md): every variable

[All guides, in reading order](docs/README.md).

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) says how to change Plainwright itself, and
[how it works](docs/architecture.md) follows one step through the code.

## Licence

[MIT](LICENSE): free to use, fork, change and share. Keep the copyright notice.
