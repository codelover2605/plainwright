# Plainwright guides

Read the first two in order. After that, open a page when you need it.

**Start here**

1. [Getting started](01-getting-started.md): install it, write a test and run it
2. [How to write good tests](02-good-tests.md): five habits, and steps that tests share

**The four kinds of step**

3. [Do something: `act`](03-act.md)
4. [Check something: `expect`](04-expect.md)
5. [Wait for something slow: `wait`](05-wait.md)
6. [Read a value: `extract`](06-extract.md)
7. [Rules for every step](07-rules-for-every-step.md): say exactly which element, and pass values

**Running your tests**

8. [The cache](08-cache.md): what plainwright learned, and how to review it
9. [Running tests](09-running-tests.md): options, and what to look at when a step fails
10. [Running in CI](10-ci.md)

**Look something up**

11. [Troubleshooting](11-troubleshooting.md): what an error means
12. [Settings](12-settings.md): every option

## How it works

1. **You write a sentence**, as you would say it to a colleague.
2. **A model reads it, once.** What it meant is saved in [a file that you commit](08-cache.md) with your tests.
3. **Code does the rest.** It finds the element with [Playwright](https://playwright.dev/python/), and clicks,
   types or checks. Later runs use the saved meaning.

If a step is not sure which element you mean, it fails and says why. It does not guess.
