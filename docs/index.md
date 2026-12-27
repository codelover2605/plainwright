# plainwright

Write web tests as plain sentences. No selectors.

```python
async def test_a_customer_can_log_in(ui):
    await ui.act("open https://www.saucedemo.com")
    await ui.act("type standard_user into the Username field")
    await ui.act("type {password} into the Password field", values={"password": "secret_sauce"})
    await ui.act("click the Login button")
    await ui.expect("Products is displayed")
```

**[Get started](getting-started.md)**: install it and run this test.

## How it works

1. **You write a sentence.** Say it as you would to a colleague.
2. **A model reads it, once.** What it meant is saved in [a file that you commit](cache.md) with your tests.
3. **Code does the rest.** It finds the element with [Playwright](https://playwright.dev/python/), and
   clicks, types or checks. Later runs use the saved meaning.

If a step is not sure which element you mean, it fails and says why. It does not guess.

## Find what you need

| I want to | Go to |
| --- | --- |
| Install it and run a test | [Getting started](getting-started.md) |
| Copy a step for a common task | [Common steps](common-steps.md) |
| Know everything a sentence can do | [Step reference](step-reference.md) |
| Understand and review the saved meanings | [The cache](cache.md) |
| Change options, or look into a failed step | [Running tests](running-tests.md) |
| Run tests in a build | [Running in CI](ci.md) |
| Fix an error | [Troubleshooting](troubleshooting.md) |
| Look up an option | [Settings](settings.md) |
