# The cache

A model reads each sentence once. What it meant is saved in the `plainwright-cache` folder, and later runs use
that. So they are faster, cost nothing for that sentence and mean the same every time.

**Commit the folder, and review it like code.**

## What to look for

Each entry is a sentence, and below it what the sentence means. Check that the two agree:

```yaml
- act: click the Login button
  means: click button "Login"

- act: type {postcode} into the Postcode field
  means: type "{postcode}" in field "Postcode"
  found as: field "Zip/Postal Code"
```

An entry may have more lines:

| Line | Meaning |
| --- | --- |
| `found as` | What the page calls the element, when it [does not use your words](07-rules-for-every-step.md#when-the-page-uses-another-name). Check that it is the same thing |
| `or` | A second way to read the sentence, tried when the first finds nothing |
| `choices` | The element that the model chose when several matched |

**If something is wrong**, delete the entry, make the sentence clearer and run the test again.

## Where it is

Each file of tests or shared steps has a cache file of its own, in the same place:

```text
flows/guests.py          ->  plainwright-cache/flows/guests.yaml
tests/test_booking.py    ->  plainwright-cache/tests/test_booking.yaml
```

Shared steps are saved once, however many tests call them. Run the tests from the same folder each time, because
cache files are looked for from there.

## What is saved

| Saved | Never saved |
| --- | --- |
| What the sentence means | Whether a step passed |
| Which element the model chose, when several matched | What was read from the page by `extract` |
| What the page calls an element, when it does not use your words | Anything given through `values=` |

- **Only a step that passes is saved.** The model is asked again about one that failed.
- **A check is still made every time.** The saved part is the question, not the answer.
- **A choice is used only while the matches are exactly the same.** If they differ, the model is asked.

## Modes

`PLAINWRIGHT_CACHE` says what to do about anything that is not saved:

| Mode | A new sentence | Matches that differ | A name not on the page | Model key |
| --- | --- | --- | --- | --- |
| `record`, the default | asks, and saves | asks, and saves | asks, and saves | needed |
| `locked`, the default where `CI` is set | fails | asks, and warns | asks, and [tells you](07-rules-for-every-step.md#when-the-page-uses-another-name) | needed |
| `strict` | fails | fails | fails | not needed |
| `off` | asks | asks | fails | needed |

So a new sentence has to pass once on your machine before it can run in CI. That includes a step that is
meant to fail, which is never saved: write the opposite check, such as "is not" or "is gone".

## Private data

- Words written in a sentence are saved as they are. Keep secrets in `values=`.
- A saved choice describes the element, with the labels around it, so that you can review it. A value
  from `values=` is shown there as its placeholder, unless it is shorter than three characters. If the labels
  could hold personal data, such as a customer's name in a table row, test with made-up data.
