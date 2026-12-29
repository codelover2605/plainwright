# Step reference

Everything a sentence can do, and the rules. For steps to copy, start with [Common steps](common-steps.md).

Write freely: "navigate to Settings" and "click Settings" mean the same. This page lists the things a
step can do, not the words it must use. A sentence that asks for anything else fails and says why.

## Actions

- **On an element:** click, double click, right click, hover, type, add to a field, clear, select, check,
  uncheck, press a key in it, upload a file, scroll to it, drag it onto another.
- **On the page:** press a key, scroll, open a web address, reload, go back, go forward.

Some of them have rules of their own:

- **Typing is checked.** A step fails when the field did not keep what was typed. Digits may be
  regrouped and case may change. A date box takes `2027-01-31`, whatever format it shows.
- **Dropdowns:** the option's whole name is needed. A dropdown that the page builds itself works
  when its options have a role such as `option`.
- **Files:** a path is looked for from the folder the tests run in.

## Conditions

`expect` and `wait` take the same ones: displayed, gone, enabled, disabled, ticked, unticked, "is X",
"is not X", "contains X", "does not contain X", empty, not empty.

A misspelt name counts as gone. Where you can, check that something is displayed before you check
that it is gone.

## Saying which element

### Names

Use the words the page shows, or the name a screen reader would say. Put quotes around a name that has
punctuation in it, so that it is read as one name:

```python
await ui.expect("'Checkout: Overview' is displayed")
```

Without the quotes, that can be read as "Overview" within "Checkout".

### When the page uses another name

"Postcode" may be "Zip code" on the page, or "Log in" may be renamed to "Sign in" one day. When the words of an
`act` step are nowhere on the page, the model is asked whether one of the controls is the same thing. If so,
the step heals: it goes on with that control, and you are told.

- **On your machine**, the new name is saved in [the cache](cache.md) as `found as`. **Check that it is right**, as
  you would any other change.
- **In a build**, nothing is saved. The end of the run lists every healed step, under "plainwright healed". To
  accept a new name, run the test on your machine and commit the cache, or use the name in your sentence.
- **If nothing is the same thing**, the step fails. A button that was taken away is a fault.

Checks, waits and `extract` never heal. "Order confirmed" that now reads "Order failed" is what a test is there to
find. Scopes, a drag and a step with `index=` do not heal either.

### Kinds

"the Save button" prefers a real button, then anything clickable called Save. A `div` or `span` that the
page shows as plain text cannot be clicked: give it `role="button"`.

### Scopes

`within Billing` looks only inside one part of the page. It can name a heading, a named region, a titled
card, a table row (by any of its cells) or the only dialog.

```python
await ui.act("type Ada into the First Name field within Guest 1")
```

### Position

When several elements match and nothing else tells them apart, pass `index=2` (second in page order) or
`index=-1` (last). "The 2nd" or "last" in the sentence does not pick. If the page reorders, the same
index means a different element.

### Cards that repeat

A list of products often has the same button on every card. When a card is titled with a heading or with
plain text, its title is a scope:

```python
await ui.act("click the Add to cart button within Travel Mug")
```

A title that is itself a button does not name its card, and the step fails because nothing matches the
scope. The error lists the nearest names on the page. Open the card first, and act on its own page:

```python
# The picture and the title are both called this, and both open the page, so either will do.
await ui.act("click the 'View details for Travel Mug' button", index=1)
await ui.act("click the Add to cart button")
```

Using `index=` on the repeated button also works, but it picks another product when the list is sorted
differently.

## Values and secrets

`values=` fills in placeholders. Every step takes it:

```python
await ui.act("type {password} into Password", values={"password": os.environ["SHOP_PASSWORD"]})
```

- **Secrets:** always put them in `values=`, and never in the sentence.
- **Changing values:** put an order number or a date in `values=` too, as `{id}`, so the sentence stays
  the same from run to run.
- **Braces** are only for placeholders, and a placeholder is one name: `{first_name}`, not
  `{guest.first_name}`. Anything else in braces fails. To type a brace, put the text in `values=`.

### What the model sees

| When | What is sent |
| --- | --- |
| A sentence is new | The sentence, with placeholders such as `{password}` not filled in |
| Several elements match | Also the names of those elements, their states and the headings around them |
| Nothing has the name, in an `act` step | The same, for up to 100 controls that could be meant |

It never sees a screenshot or the whole page. Text to type or compare is sent as its placeholder. A placeholder
in an element's **name**, such as `click Delete {customer}`, is filled in when the model has to choose. So keep
secrets out of names, and use made-up data if names on the page could be personal.

Once a sentence is in [the cache](cache.md), it is sent again only if several elements match and they are not the
same as before.

## Not supported

- Two things in one step. Write two steps.
- Browser alerts. Use Playwright: `ui.page.on("dialog", ...)`.
- Other browser tabs. Use a second `Plainwright(new_page)`.
- Neighbour words such as "next to". Use a scope or `index=`.
