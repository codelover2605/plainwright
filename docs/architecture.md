# How plainwright works

plainwright turns a sentence such as `type Ada into the First Name field within Individual 1`
into an action on a web page. The author writes free-form English. Code, not the model, decides
what is allowed to happen.

## The four executors

| Step | Call | Returns | Fails with | Default time |
| --- | --- | --- | --- | --- |
| Act | `pw.act(sentence)` | `ActResult` | `ActionError` | 5s |
| Wait | `pw.wait(sentence)` | `WaitResult` | `WaitTimeoutError` | 30s |
| Assert | `pw.expect(sentence)` | `AssertResult` | `AssertionFailedError` (also an `AssertionError`) | 5s |
| Extract | `pw.extract(sentence)` | the value, a `str` | `ExtractError` | 5s |

All four are built the same way, on `Executor`:

```
executor.run(sentence, seconds=None, values=None)
  1. parse     SavedReadingParser     the saved reading, or (when recording) a new one from
               LlmInstructionParser   one model call, then DraftChecker in code
               -> ParseResult: one to three readings, best first
  2. look      Resolver.until         capture, look, and repeat until done or out of time
       capture   SnapshotCapturer     reads the page until two snapshots match
       narrow    Narrower             code only, no model
       choose    CandidateChooser     a model is asked only when two or more candidates remain
  3. finish    the executor's own part, and a StepResult
```

`extract` hands the author only the value. Its `ExtractResult` still reaches the step log.

`StepResult` holds what every step reports: the sentence, the reading used, the element, how it
was chosen, the number of looks, the rejected readings, the words that were ignored and whether
the page had stopped changing. With `log_path` or `PLAINWRIGHT_LOG`, `StepLog` writes each
step, passed or failed, as one line of JSON with its time and tokens.

`act` takes `values={"name": secret}` to fill `{name}` in a sentence. The model and the log see
only the placeholder. Password fields are never repeated in a message or returned by extract.

Every step also raises `InstructionError` for a sentence that cannot be read, `AmbiguousError`
or `ChoiceError` when one element cannot be chosen, and act and extract raise `NotFoundError`.

### Following one step through the code

Read these in order to follow `pw.act("click Save within Login")`:

1. `plainwright.py`: builds everything once, and `act` hands the sentence to `Act`.
2. `engine/executors/base.py`: `Executor.run` parses the sentence, then calls `_execute`.
3. `engine/executors/act/act.py`: `_execute` asks the resolver for the element, then acts.
4. `engine/resolve/resolver/resolver.py`: `until` captures the page and runs a `Search` on it.
5. `engine/resolve/resolver/element_search.py`: tries each reading: match, then select.
6. `engine/resolve/find/narrower.py` and `engine/resolve/choose/chooser.py`: match and select.
7. `engine/page/action_performer.py`: performs the click.

Wait and Assert differ at steps 3 and 5: `conditions/base.py` and `conditions/search.py`.

A page can render a section a moment after it loads, so a look that is not done is repeated on a
fresh capture. The same goes for several matches that cannot be told apart, since a duplicate
may be about to disappear. After a model choice the page is captured once more, and the choice
stands only if the same element sits in the same surroundings. A step asks the model to choose
at most three times.

For act and extract only the best reading is looked for until time is up. Then the other
readings get one last look, in order, so a fallback never beats an element that is merely late.
A later reading is used only when an earlier one finds nothing, never to break a tie. Wait and
assert never fall back: a looser question must not turn a failure into a pass.

`seconds` bounds how long the page is searched. Model requests have their own limit,
`LLM_TIMEOUT_SECONDS`.

What differs between them:

| Executor | Parser task | Elements it can target | Done when | Finishes with |
| --- | --- | --- | --- | --- |
| Act | `ACT_PARSING` | controls | one element is chosen | `ActionPerformer` |
| Wait, Assert | `CONDITION_PARSING` | anything with words | the condition is true | `ConditionJudge` |
| Extract | `EXTRACT_PARSING` | anything with words | one element is chosen | `ElementReader` |

**The model never decides whether a condition is true or what a value is.** `ConditionJudge`
and `ElementReader` work from the live page.

### Conditions

`visible`, `hidden`, `enabled`, `disabled`, `checked`, `unchecked`, `has_value` (equal, ignoring
extra spaces, case kept), `not_has_value`, `contains`, `not_contains`, `empty` and `not_empty`.

`visible` and `hidden` have their own matcher, `PresenceMatcher`, and never call the picker:

- it compares the words with all the text under an element, however the markup splits it
- an element must be visible on screen. An unchosen option of a closed dropdown is not
- for `visible`, a kind word that maps to a role is enforced: "the Settings dialog" is not a
  Settings button. Kinds such as "message" or "field" cannot be checked
- `hidden` also counts text that only contains the words ("Loading..." is still loading), tries
  every reading, ignores the kind word, and needs each scope to have been on the page at some
  point in the step. An element that cannot be asked is not counted as gone.
  **A misspelt target still counts as hidden.**

Every other condition needs exactly one element. The picker is told neither the condition, the
expected value nor any element's state, so it cannot choose the one that makes it true.

### Extract

It returns the chosen option of a dropdown, `checked` or `unchecked` for a box, the contents of
a field, or else the visible text.

A label is never returned as its own value, and no value condition is judged against one. A `dt`
or a two-cell table row leads to the value beside it, and otherwise the step fails. The page
decides what is a label, never the kind word in the sentence.

Several matches that cannot be told apart are looked at again while there is time, and then
raise `AmbiguousError`, in all four executors.

Not handled yet: picking one of several matches by neighbour ("next to"; for position use
`index=`), comparisons such as "greater than", and counts.

## Saved readings

`engine/parser/readings/`. `ReadingSettings` picks the mode: `record`, `locked` or `off`.

`DraftChecker` sorts what it finds in two. A **hard rule** broken (an invented name, part of a
word, an inexact value, a `!=`) means the reading is never saved or run. A **doubt** (whatever
`SentenceCoverage` objects to, or a word it ignored) is saved in `needs_review` and blocks the
step until a person deletes it. With saved readings off, a doubt is refused outright.

A replay runs the hard rules again, not the word check, and is kept after the model or prompt
changes. The picker is not saved, because its answer depends on the page.

## Rules the code keeps

- **Only controls have a state or take a click.** A heading or a loose label is neither enabled
  nor disabled. A heading or container is clicked only when the page shows it as clickable or
  the sentence names its kind.
- **Selection, not generation.** The model reads a sentence or chooses between ids it was
  shown. It never writes a selector, a name or a value that the author did not write.
- **Code decides when it can.** No candidates is `NotFoundError`. One candidate needs no model.
  Too many candidates is `AmbiguousError`. Only the middle case asks a model.
- **Fail loudly, never guess.** Several matches are resolved by position only through `index=`. A model answer
  that names something that was not offered, or a candidate outside the group it came with,
  is sent back once and then fails.
- **Every error says what to change.** `NotFoundError` names what is missing (the target, a
  scope, or the two together) and the nearest labels on the page. `ModelUnavailableError` is
  raised as it is when the provider refuses a call (no credit, a bad key), because the sentence
  and the page are not at fault.
- **Scopes are never dropped.** "Save within Login" never becomes "every Save on the page".
- **A kind word rules things out.** "button" never means a heading, and "dialog" never means a
  named section. Clickable blocks and plain `div` regions are allowed, and so is a link for a
  button when acting. The table is `kinds.py`.
- **Words are the author's.** `DraftChecker` rejects a name that is not whole words from the
  sentence, a control word that is not a kind of thing, a scope that no word such as "within"
  introduces, and a value cut out of a longer one.
- **Nothing is lost or changed.** `SentenceCoverage` rejects a reading that drops "within Login",
  "2nd", "next to Alice" or "not", or turns "close" or "untick" into a click.
- **An act says what it does.** The sentence must use a word that asks for the verb, so
  `delete Account` and a bare `Save` are refused.
- **A condition is understood in full.** Every word after the target's name must be one the
  checker knows. Before the name, a word that cannot be naming anything ("blue") is ignored
  and reported. A verb's words are in `verbs.py` and the other lists in `coverage.py`; add one
  with a test, and a run of `tests/live/test_phrasings.py`.
- **What labels a region:** a heading (its own section only, never the page's banner or footer), legend, caption, the name of a
  container, a title heading one of several like cards, a cell of a table row, or a kind alone
  ("the dialog") when there is exactly one.
- **Symbols the author wrote are part of the name.** "C#" is not "C". A required-field marker
  and a closing full stop or colon are ignored.
- **What a reading may not do:** swap the value and the target (`WordOrder` reads the linking
  word), or drop a kind word written straight after a name (`DraftChecker` adds it back).
- **Position:** `index=` is a step option, never part of a reading or the saved file. It counts
  the narrowed candidates in page order and skips the picker. A position word left outside every
  name is a hard rule. The model usually keeps it inside the name ("2nd Delete"), which then fails
  to match with a hint to use `index=`, so that "Last Name" stays usable. `displayed` and `gone` take no index.

## Where things live

| Package | What it does |
| --- | --- |
| `engine/parser/` | `models.py` (`Instruction`, `Element`, `ParseResult`), `verbs.py`, `kinds.py`, and `llm_parser/` (draft, prompt, checker, coverage, parser) |
| `engine/resolve/snapshot/` | Capture a page and parse the snapshot text into `Node`s |
| `engine/resolve/find/` | `Narrower`, `TextMatcher` (how labels match) and `ScopeMarkers` (what labels a region) |
| `engine/resolve/choose/` | `CandidateChooser`, `PickMemory`, the YAML view, `Offer`, and `llm_picker/` |
| `engine/resolve/resolver/` | `Resolver` (capture and look until done), the `Search` interface, `ElementSearch`, `PageView`, `Outcome` |
| `engine/page/` | Everything that touches a live element: `PageElements`, `ElementReader`, `ActionPerformer` |
| `engine/executors/base.py` | `Executor` and `StepResult`: the shape of every executor |
| `engine/executors/act/` | `Act` and `ActResult` |
| `engine/executors/wait/` | `Wait` and `WaitResult` |
| `engine/executors/assertion/` | `Assert` and `AssertResult` (`assert` is a Python keyword) |
| `engine/executors/extract/` | `Extract` and `ExtractResult` |
| `engine/executors/conditions/` | What Wait and Assert share: `ConditionExecutor`, `ConditionSearch`, `PresenceMatcher`, `ConditionJudge` |
| `engine/executors/step_log.py` | `StepLog`: one line of JSON per step |
| `plainwright.py` | `Plainwright`: the entry point authors use |
| `llm.py` | `LlmSettings` (which model) and `LlmRunner` (the one way every model call is made) |
| `usage.py` | `UsageLedger`: tokens per model, stage and prompt version |
| `config.py` | Reads `.env` and `config/*.json` for every settings class |
| `playwright/` | `PlaywrightManager`: starts the browser, context and page |

## Configuration

Set in `.env`, the environment, or `config/llm.json`, with the environment winning. See
`.env.example`.

| Variable | Meaning |
| --- | --- |
| `LLM_PROVIDER`, `LLM_MODEL` | The model, for example `google` and `gemini-3.5-flash-lite`. Or write `LLM_MODEL=google:gemini-3.5-flash-lite` |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | The provider's key. Read by the provider's library, never by plainwright |
| `PLAINWRIGHT_READINGS`, `PLAINWRIGHT_READINGS_FILE` | Saved readings: the mode and the file |
| `LLM_TIMEOUT_SECONDS` | Longest wait for one model request (default 30) |
| `PLAINWRIGHT_LOG` | File for the step log |
| `LLM_MAX_CANDIDATES` | Most candidates shown to the model for one step (default 25) |
| `PLAINWRIGHT_BROWSER`, `PLAINWRIGHT_HEADLESS`, `PLAINWRIGHT_VIEWPORT` | Browser, window mode and size |

There is no default model, so nothing is billed until one is chosen.

## Conventions

- One class per concern. Source code has no module-level functions.
- A new executor subclasses `Executor`, returns a `StepResult` subclass, raises a
  `PlainwrightError` and takes `seconds`. It lives in its own package
  under `engine/executors/`.
- Every method has a docstring and every class field has a comment above it.
- Public methods come first and private ones (leading underscore) last.
- A constant used by one class is a class attribute. One shared by several modules is a
  module-level constant.
- Behaviour that depends on a verb is a dictionary from verb to method, not an `if` chain.
- `tests/test_conventions.py` checks the structure rules, so they cannot drift.
- ARIA roles are read from Playwright's own types. The exceptions are the few roles that define
  a rule, held in `kinds.py` and as class attributes of `ScopeMarkers`.
- No regular expressions in the snapshot parser.
- A new model call is an `LlmRunner`: give it a prompt, an answer type and a check, and it is
  retried and counted like every other call. Bump the prompt's version number when its
  wording changes, so token use can be compared before and after.
- Tests use scripted models and fixture pages in real Chromium, so they need no network and no
  key. A request to a real model raises unless the test is a live one.
  `tests/test_sentence_table.py` tries every verb against ordinary sentences. A pair the checker
  gets wrong goes in its `KNOWN_GAPS` until fixed.
  Run `uv run ruff check .`, `uv run ruff format .` and `uv run pytest` before a commit.
- `tests/live/` uses the real model and a real site (Swag Labs). It is skipped unless
  `PLAINWRIGHT_LIVE=1`, and its login test reads the demo account from the environment.
