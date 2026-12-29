# Do something: `act`

`act` does what a person does with a mouse and a keyboard.

```python
await ui.act("click the Save button")
```

It looks for up to 5 seconds, does it, and fails if it cannot.

## What you can say

These are examples, not commands to learn. Other ways to say the same thing usually work too.

### Click and point

| To | Say |
| --- | --- |
| Click | `click the Save button`, `press the Save button`, `hit Save` |
| Open a tab, link or menu item | `open the Orders tab`, `go to Settings` |
| Double click | `double click the Invoices folder` |
| Right click | `right click the Invoices folder` |
| Hover | `hover over Help`, `move the mouse over Help` |
| Drag | `drag the Invoices card to the Archive column` |

### Type

| To | Say |
| --- | --- |
| Fill in a field | `type Ada into the First Name field`, `enter Ada in First Name`, `fill in First Name with Ada`, `set First Name to Ada` |
| Add to what is there | `add Ada to the end of Notes`, `append Ada to Notes` |
| Empty a field | `clear the Search field`, `empty the Search field` |
| Press a key in a field | `press Enter in the Search field` |
| Press a key on the page | `press Escape`, `press Ctrl+S` |

### Choose

| To | Say |
| --- | --- |
| Pick from a dropdown | `select Express in the Delivery dropdown`, `choose Express from the Delivery list`, `pick Express as the Delivery option` |
| Pick a radio button | `choose the Collect in store radio button` |
| Tick a box or turn on a switch | `tick Remember me`, `check the Remember me box`, `turn on Dark mode`, `agree to the Terms and conditions` |
| Untick or turn off | `untick Marketing`, `turn off Dark mode` |
| Upload a file | `upload files/cv.pdf to the Resume field`, `attach files/cv.pdf to Resume` |

### Move around

| To | Say |
| --- | --- |
| Open an address | `open https://example.com`, `go to https://example.com` |
| Reload | `refresh the page`, `reload the page` |
| Go back or forward | `go back`, `go forward` |
| Scroll to something | `scroll to Customer reviews`, `scroll until Customer reviews is in view` |
| Scroll the page | `scroll down`, `scroll to the bottom` |

## Give it a little help

**Several things match?** Say where:

```python
await ui.act("click the Delete button in the row for Alice")
```

If nothing else tells them apart, say which one, counting from the top of the page. `-1` is the last:

```python
await ui.act("click the Delete button", index=2)
```

**Is part of it secret, or different each time?** Pass it in `values=`:

```python
await ui.act("type {password} into the Password field", values={"password": password})
```

**Is this one slow?** Give it longer:

```python
await ui.act("click the Download button", seconds=30)
```

You can use them together. [Rules for every step](07-rules-for-every-step.md) says more about each.

## Good to know

- **Typing replaces** what is in the field. To keep it, say "add".
- **Typing is checked.** The step fails when the field did not keep what was typed. Digits may be regrouped and
  case may change.
- **Dates:** a date box takes `2027-01-31`, whatever format it shows.
- **Dropdowns** need the option's whole name. A dropdown that the page builds itself works when its options have
  a role such as `option`.
- **Files** are looked for from the folder the tests run in.
- **A renamed control heals.** The step goes on and [tells you](07-rules-for-every-step.md#when-the-page-uses-another-name).

## What it will not do

It fails and says why, instead of guessing:

| Not | Write |
| --- | --- |
| `click Save and then Close` | Two steps |
| `tick all the boxes` | A step for each box |
| `click Save if it is enabled` | An `if` in Python, or a check that it is enabled |
| `click the 2nd Delete button` | The sentence without "2nd", and `index=2` |
| `close the dialog` | What to press, such as `click the Cancel button` |

For browser alerts and anything else a sentence cannot do, use
[Playwright itself](02-good-tests.md#use-playwright-itself).
