# Plan: saved readings

Status: built, then simplified. This records why it was first built. The word lists, the doubts and
`needs_review` described here are gone: the model now judges the wording. How it works now is in
[architecture.md](architecture.md).

## Why

The word lists try to be a grammar of English. Each review finds wrong readings they accept and
right readings they refuse. Saving each reading lets a person judge the doubtful ones once, and
lets CI replay them without asking the model again.

**What it fixes:** a sentence reads the same way on every run, a changed reading shows in a
diff, and ordinary wording the checker doubts can be approved instead of refused.

**What it does not fix:** a wrong reading that raises no doubt, and that nobody notices in the
diff, is replayed for ever. It also does not change anything about how the page is judged.

## How it works

```
sentence --> saved? --yes--> hard rules --> needs_review? --no--> run
                |                                 |
                no                               yes --> fail, say what to approve
                |
        record mode: ask the model, apply the hard rules, save
        locked mode: fail, "not recorded"
```

The file, `plainwright-readings.yaml`, is committed with the tests:

```yaml
- kind: condition
  sentence: Status is not Error
  readings:
    - {action: not_has_value, target: Status, value: Error}
  recorded: {model: "openai:gpt-6-luna", prompt: 2}

- kind: condition
  sentence: Status is Paid
  readings:
    - {action: visible, target: Paid}
  needs_review:
    - "the reading leaves out 'Status'"
  recorded: {model: "openai:gpt-6-luna", prompt: 2}
```

To approve a reading, delete its `needs_review` lines. To have it read again, delete the entry.

### Two kinds of check

| | Examples | Result |
| --- | --- | --- |
| Hard rules | names are whole words from the sentence, values are exact, the verb fits the step, comparisons such as `!=` and `>` are unsupported | never saved, never run |
| Doubts | any ignored word, anything the word lists object to today | saved with `needs_review`, not run until approved |

The word lists stop being the gate and become the thing that asks for a second look. A missed
word then costs one approval, not a code change.

### Modes

| `PLAINWRIGHT_READINGS` | Saved sentence | New sentence |
| --- | --- | --- |
| `off` | ignored | ask the model, as now |
| `record` | replayed | ask the model and save |
| `locked` | replayed | fail |

A saved reading is still replayed after the model or prompt changes, because a person has seen
it. The entry records which one read it, so stale entries can be found.

The picker is not saved: its answer depends on the page. A CI run therefore still needs a model
key for steps with several matches.

## Changes

| Part | Change |
| --- | --- |
| `engine/parser/readings/` (new) | `ReadingStore` reads and writes the file. `SavedReadingParser` has the same `parse` as `LlmInstructionParser` and wraps it |
| `checker.py`, `coverage.py` | return hard failures and doubts separately |
| `plainwright.py`, `config.py` | choose the mode and the file |
| Executors | accept `values=` in all four, not only `act` |

`values=` comes first. A sentence built with an f-string (an order number, today's date) is new
on every run, so it would never replay. It needs a placeholder instead.

## Steps

Each is one commit, reversible with `git revert`. The mode stays `off` until step 5, so nothing
behaves differently before then.

1. `values=` for wait, expect and extract. Tests: each fills, and no value reaches the log.
2. `ReadingStore`. Tests: round trip, stable order in diffs, a damaged file fails loudly, two
   writers do not corrupt it.
3. `SavedReadingParser` and the three modes. Tests: replay makes no model call, locked mode
   fails on a new sentence.
4. Split hard rules from doubts. Tests: the sentence table asserts which of the two each wrong
   reading gets.
5. Turn it on, document it, and run the live tests in `record` then `locked`.

Later, and only with evidence from the saved files: cut word lists that never raise a useful
doubt.

## Risks

| Risk | Control |
| --- | --- |
| Approving without reading | doubts are listed with their reason; keep them few |
| A secret lands in the file | sentences hold placeholders; document that literal values are saved |
| Parallel test runs lose an entry | merge and replace atomically; a lost entry is recorded again |
| The file grows stale | list entries that no run used |

## Decisions taken

A doubtful reading is blocked until approved. The default is `record` locally and `locked`
where `CI` is set. There is one file per project.
