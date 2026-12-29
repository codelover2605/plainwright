# Check something: `expect`

`expect` is the part of a test that proves something. If it is not true, the test fails.

```python
await ui.expect("Order confirmed is displayed")
```

It keeps looking for up to 5 seconds, so there is no need to wait first.

## What you can say

These are examples. Other ways to say the same thing usually work too.

| Is it | Say |
| --- | --- |
| There | `Order confirmed is displayed`, `Order confirmed is shown`, `I can see Order confirmed`, `the page says 'Order confirmed'` |
| Not there | `Order confirmed is not displayed`, `there is no error message`, `Loading is gone` |
| Exactly this | `Status is Paid`, `the Status shows Paid` |
| Anything but this | `Status is not Paid` |
| Partly this | `Notes contains urgent`, `Notes mentions urgent` |
| Without this | `Notes does not contain urgent` |
| Empty | `the Email field is empty`, `the Email field is blank` |
| Filled in | `the Email field is not empty` |
| Usable | `the Save button is enabled`, `the Save button can be clicked` |
| Not usable | `the Save button is disabled` |
| Ticked | `Remember me is ticked`, `Remember me is checked` |
| Not ticked | `Marketing is not ticked` |

## Give it a little help

**Is the same name in several places?** Say where:

```python
await ui.expect("Total within Basket is 40")
```

**Does the value change from run to run?** Pass it in `values=`:

```python
await ui.expect("Order number is {number}", values={"number": number})
```

`index=` and `seconds=` work too. [Rules for every step](07-rules-for-every-step.md) says more about each.

## Checking that something is gone

A misspelt name is also "not there", so that check could pass by mistake. See it first, and then check that it
went:

```python
await ui.expect("Sauce Labs Backpack is displayed")
await ui.act("click the Remove button")
await ui.expect("Sauce Labs Backpack is not displayed")
```

## Good to know

- **A check never heals.** If "Order confirmed" now reads "Order failed", that is what the test is there to find.
- **"is" means exactly.** For part of a longer text, say "contains".
- **Quote a name that has punctuation in it**, such as `'Checkout: Overview' is displayed`.

## What it will not do

| Not | Write |
| --- | --- |
| `Total is more than 40` | [Read the value](06-extract.md), and compare it in Python |
| `there are 3 rows in Orders` | A check for each row that matters |
| `the Save button is blue` | A check of what a person can do or read |
