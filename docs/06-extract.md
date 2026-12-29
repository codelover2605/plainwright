# Read a value: `extract`

`extract` gives you what the page shows, to use later in the test.

```python
number = await ui.extract("get the Order number")
```

It looks for up to 5 seconds, and fails if there is nothing to read.

## What you can say

| To read | Say |
| --- | --- |
| A value | `get the Total`, `read the Total`, `what is the Total`, `the value of Order number` |
| A value in one part of the page | `get the Total within Basket` |

`index=`, `values=` and `seconds=` work as they do in every step. See [Rules for every step](07-rules-for-every-step.md).

## Use what you read

```python
number = await ui.extract("get the Order number")
await ui.act("type {number} into the Search field", values={"number": number})
await ui.expect("Order number is {number}", values={"number": number})
```

You always get text, as the page shows it. To compare numbers, turn it into one:

```python
total = await ui.extract("get the Total")
assert float(total.removeprefix("£")) > 40
```

## Good to know

- **Code reads the value, not the model**, so it cannot be made up.
- **A dropdown** gives the chosen option. **A checkbox** gives `checked` or `unchecked`.
- **To check a value, use [`expect`](04-expect.md).** It keeps looking until the value is right. `extract` reads once.
- **A read never heals.** A value from the wrong place is worse than none.

## What it will not do

| Not | Write |
| --- | --- |
| `get all the prices` | A step for each one, with `index=` |
| `count the rows in Orders` | [Playwright itself](02-good-tests.md#use-playwright-itself) |
