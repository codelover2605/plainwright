# How plainwright works

plainwright turns a sentence such as `type Ada into the First Name field within Guest 1`
into an action on a web page. The author writes free-form English. **The model decides what the
sentence means. Code checks facts:** what is written in the sentence, and what is on the page.

To tell where a rule belongs, ask whether a new way of saying the same thing would force an edit
to it. If so, it belongs in the prompt.

## The four executors

| Step | Call | Returns | Fails with | Default time |
| --- | --- | --- | --- | --- |
| Act | `ui.act(sentence)` | `ActResult` | `ActionError` | 5s |
| Wait | `ui.wait(sentence)` | `WaitResult` | `WaitTimeoutError` | 30s |
| Assert | `ui.expect(sentence)` | `AssertResult` | `AssertionFailedError` (also an `AssertionError`) | 5s |
| Extract | `ui.extract(sentence)` | the value, a `str` | `ExtractError` | 5s |

All four are built the same way, on `Executor`:

```
executor.run(sentence, seconds=None, values=None, index=None)
  0. check     Placeholders           every {name} has a value, and no other brace is there
  1. parse     StepCache              the saved reading, or (when recording) a new one from
               LlmInstructionParser   one model call, then DraftChecker in code
               -> ParseResult: one to three readings, best first
  2. look      Resolver.until         capture, look, and repeat until done or out of time
       capture   SnapshotCapturer     reads the page until two snapshots match
       narrow    Narrower             code only, no model
       choose    CandidateChooser     a model is asked only when two or more candidates remain
  3. finish    the executor's own part, and a StepResult
  4. save      StepCache              only now that the step has passed
```

`extract` hands the author only the value. Its `ExtractResult` still reaches the step log.

`StepResult` holds what every step reports: the sentence, the reading used, the element, how it
was chosen, the number of looks, the rejected readings, the words that were ignored and whether
the page had stopped changing. With `log_path` or `PLAINWRIGHT_LOG`, `StepLog` writes each
step, passed or failed, as one line of JSON with its time and tokens.

With `failures_path` or `PLAINWRIGHT_FAILURES`, `FailureRecorder` saves a screenshot and a Playwright
trace for each step that fails, and adds a note to the error saying where. The trace starts at the
first step, belongs to the browser context, and is shared by every `Plainwright` on it. A trace holds
what was typed and sent, so `TraceCleaner` puts each value from `values=` back as its placeholder
before the trace is written to the folder. A cancelled step is not saved. Nothing here can change a
step's outcome.

Every step takes `values={"name": secret}` to fill `{name}` in a sentence. The log, the cache
and the model that reads the sentence see only the placeholder. A placeholder in a name, such as
"Order {id}", is filled before the page is searched, so the model that chooses between several matches
sees it: use one for changing names, and keep secrets to what is typed or compared. Password fields are never repeated in a message or returned by extract.

Every step also raises `InstructionError` for a sentence that cannot be read, `AmbiguousError`
or `ChoiceError` when one element cannot be chosen, and act and extract raise `NotFoundError`.

### Following one step through the code

Read these in order to follow `ui.act("click Save within Login")`. Each file is named after its
class.

1. `plainwright.py`: builds everything once, and `act` hands the sentence to `Act`.
2. `engine/executors/shared/executor.py`: `Executor.run` has the sentence read, then calls `_execute`.
3. `engine/cache/step_cache.py`: `parse` gives the saved reading. For a new sentence,
   `engine/parser/llm_parser/llm_instruction_parser.py` asks the model, and `draft_checker.py`
   checks the answer. The result is an `Instruction`.
4. `engine/executors/act.py`: `_execute` asks the resolver for the element, then acts. An action
   on the whole page skips the search, and a drag searches twice, for the destination first.
5. `engine/resolve/resolver.py`: `look_until_done` captures the page and runs a `Search` on it.
6. `engine/resolve/element_search.py`: tries each reading: find the candidates, then choose one.
7. `engine/resolve/find/candidate_finder.py`: `find_candidates` finds every element that could be
   meant, with `target_finder.py` and `scope_finder.py`.
8. `engine/resolve/choose/candidate_chooser.py`: `choose` picks one, or fails.
9. `engine/page/actions/action_performer.py`: `perform` does the click.

Wait and Assert differ at steps 4 and 6: `conditions/condition_executor.py` and
`conditions/condition_search.py`.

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
| Act | `ACT_PARSING` | controls, and text for some verbs | each element it needs is chosen | `ActionPerformer` |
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

A label is never returned as its own value, and no value condition is judged against one. A label
leads to the value beside it when it is a `dt` with its `dd`, or when the two are all that their parent
holds, as in a two-cell table row or `<div><p>Status</p><p>Delivered</p></div>`. A heading, or a
neighbour that is or holds a control, is no such pair. Otherwise the step fails. The page decides what is a
label, never the kind word in the sentence.

Several matches that cannot be told apart are looked at again while there is time, and then
raise `AmbiguousError`, in all four executors.

## Reading a sentence

The model answers with one to three readings, best first. Each one holds:

| Part | What it is |
| --- | --- |
| `asked_by` | the author's words that ask for the verb, such as "navigate to" |
| `action` | a verb from `verbs.py`, or `unsupported` with a `reason` |
| `target`, `scopes`, `value` | copied from the sentence |
| `destination` | where a drag ends. Only an act reading has it |
| `ignored` | every other word. A saved reading does not say, so there it is every word in no other part |

`verbs.py` also says what each verb needs: a value, a target (or none, for the whole page), a
destination. `DraftChecker` checks that a reading has exactly those, that names and control words are whole words of the sentence, that the
value is exact and not the same words as the target, and that every word is in some part. If no reading passes, the reasons go back to the model once.

`unsupported` ends the step with the model's reason. It is never retried, and no other reading is
tried in its place.

**What this does not catch:** a model that misunderstands a verb, swaps the value and the target, or
lists a word that matters as ignored. Compare the sentence with its meaning in the cache or the step log.

To fix a misreading, first describe the verb better in `verbs.py` or add an example to
`examples.py`, then bump the prompt version. Every example is run through the checker by a test. A model does not
answer the same way every time, so judge a change on ten runs of a sentence, not one.

Not handled yet: picking one of several matches by neighbour ("next to"; for position use
`index=`), comparisons such as "greater than", and counts.

## The cache

`engine/cache/`. It keeps three answers of the model's: what a sentence means, which element was meant when
several matched, and what the page calls an element when it does not use the author's words. `CacheSettings` picks the mode: `record`, `locked`, `strict` or `off`.

- **Where:** `Caller` finds the file that the sentence is written in, while the author's own call is being
  made. That is why `Plainwright.act` is a plain method that returns a coroutine. `CacheFolder` gives
  that file a cache file in the same place. Code from a package, or from outside the project, goes under
  `_packages` by its import name.
- **When:** `StepCache` holds anything new until the step has passed. A step that fails neither adds an
  entry nor removes one: asking again could find a meaning that hides a fault in the page.
- **A meaning** is kept after the model or prompt changes. Its names and values are checked against the
  sentence on every run, so a slip in a hand edit is caught. In `record` mode a sentence that is new to a
  file is first looked for in the others, so moving one costs nothing.
- **It is written** as one line, by `Instruction.described`, and read back by `MeaningReader`. Errors use the
  same line. The words in no part of it are not saved. They are worked out again from the sentence, because
  `longer_labels` needs them.
- **A name** (`found as`) comes from `ElementSearch`, once time is up and nothing matched. Only an act step
  asks, in `record` and `locked` mode, and only when the author's words label nothing on the page. The answer is one of the
  controls offered, and only its label is used: it is looked for on a fresh capture like any other. The
  author's words are always tried first. At most 3 are kept for a sentence. In `locked` mode nothing is saved.
  Both modes give a `HealedWarning`, and `HealedReport` lists those at the end of the run. If the model cannot be
  reached, the step still fails with `NotFoundError`, because the missing control is what the author must know.
- **A choice** is found by a fingerprint of everything the model was shown: the sentence, the task and every
  match with its surroundings. If anything differs, it is another choice. Only one that a second look at the
  page confirmed is saved. A sentence keeps at most 20, so a page that always differs does not change the
  file on every run.
- **Writing** merges with what is on disk, behind a lock file. A file is read once for the whole process, and
  again only when it has changed.

`strict` never builds a model, so it needs no key.

## Rules the code keeps

- **Only controls have a state or take a click.** A heading or a loose label is neither enabled
  nor disabled. A heading or container is clicked only when the page shows it as clickable or
  the sentence names its kind.
- **Some actions work on text.** Hover, scroll to, drag, double click and right click look at plain
  text when no control matches (`works_on_text` in `verbs.py`).
- **Typing is read back.** `FieldWriter` fails the step when the field did not keep the text.
  Layout may change ("1000" to "£1,000.00"), but nothing may be lost, added or altered. A page that
  rewrites a date in another order, or completes the text, therefore fails.
- **A hidden box is ticked the way a person ticks it.** Many pages hide the real checkbox and draw their
  own. The click then goes through the box's own label, never through anything else that covers it, and
  never on a label that holds a link. Playwright checks that the real box changed.
- **A click that was done is not a failure.** When the click has landed and only the next page is slow, the
  step passes, and the next step waits for what it needs. This reads a line of Playwright's own log, and a
  test fails if Playwright changes it.
- **An option is matched by its whole name.** In a dropdown the page builds, `OptionPicker` opens it
  and clicks the one option with that name. Two, or one already on show in another list, fail.
- **Selection, not generation.** The model reads a sentence or chooses between ids it was
  shown. It never writes a selector, a name or a value. The one name that is not the author's, `found as`, is
  copied by code from the control the model chose, for a person to review.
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
- **The page settles where a scope's name ends.** "the Login form" is read as a form called "Login". With no
  such region, one labelled "Login form" is looked for, and nothing looser.
- **A kind word rules things out.** "button" never means a heading, and "dialog" never means a
  named section. The table is `kinds.py`. Any other word, such as "tile", rules nothing out.
- **When acting, a kind word is a preference.** Among equally good names inside the scopes, a
  real button wins. With none, a stand-in (a link) or anything with a pointer cursor will do,
  whatever its role, unless the role is itself a control: a link is never a checkbox.
  Conditions stay strict. "page" is no kind to act on: "open the Settings page" is about the link.
- **Text loses to a control.** For a verb that changes what a control holds (`changes_control` in
  `verbs.py`), a column title called "Country" gives way to a dropdown called "Country".
- **Plain text is never clicked.** Playwright's snapshot shows a `div` with a click handler but no
  role or pointer cursor as text. So is an inline element, such as a `span`, that holds only
  text, even with a pointer cursor. The error says what the page lacks.
- **Words are the author's.** A name is whole words from the sentence, and a value is exact.
- **Nothing is lost silently.** Every word is in a name, the value, `asked_by` or `ignored`. The
  checker does not know what "not" means, only that nothing was said about it. A word from
  `kinds.py` that the model ignored right beside a name is put back as its kind.
- **A name is not cut short.** "delete draft" may not click "draft" while there is also a
  "Delete draft" of the same role (`CandidateFinder.longer_labels`). When nothing is called by the short
  name, a word the model left out right beside it is put back if the page then has the name: "basket"
  becomes "Your basket" (`WholeName`). Only the author's own neighbouring words are used, so a check gets
  stricter and never looser. If the page has the short name and not the long one, the slip is not seen.
  The same goes for a last word read as a kind of thing: "Order summary" is not a summary called "Order". For a
  scope the whole name comes first, because the page may have a region called "Order" too.
- **What labels a region:** a heading (its own section only, never the page's banner or footer), legend, caption, the name of a
  container, a plain or bold title heading one of several like cards, a cell of a table row, or a kind alone
  ("the dialog") when there is exactly one.
- **Symbols the author wrote are part of the name.** "C#" is not "C". A required-field marker
  and a closing full stop or colon are ignored.
- **Position:** `index=` is a step option, never part of a reading or the cache. It counts
  the candidates in page order and skips the picker. The prompt tells the model to answer
  `unsupported` for a position word, and one kept inside a name ("2nd Delete") fails to match with
  a hint to use `index=`. `visible` and `hidden` take no index.

## Where things live

| Package | What it does |
| --- | --- |
| `engine/parser/` | `instruction.py` (`Instruction`, `Element`, `ParseResult`), `verbs.py`, `kinds.py` and `llm_parser/` (a model reads the sentence) |
| `engine/cache/` | What sentences mean and which elements were chosen, kept for the next run |
| `engine/resolve/snapshot/` | Capture a page and parse the snapshot text into `Node`s |
| `engine/resolve/find/` | `CandidateFinder`, made of `TargetFinder` and `ScopeFinder`, with `TextMatcher` (how labels match), `WholeName` (a name the model cut short) and `ScopeMarkers` (what labels a region) |
| `engine/resolve/choose/` | `CandidateChooser`, `PickMemory`, `CandidateView`, `YamlViewRenderer`, `Offer` and `LlmCandidatePicker` |
| `engine/resolve/` | `Resolver` (capture and look until done), the `Search` interface, `ElementSearch`, `PageView`, `Outcome` |
| `engine/page/` | Everything that touches a live element: `PageElements`, `ElementReader`, and in `actions/` `ActionPerformer` with its helpers `FieldWriter`, `OptionPicker`, `PageActions` and `KeyNames` |
| `engine/executors/shared/` | What every step has: `Executor` and `StepResult`, `StepOptions`, `Placeholders`, `StepLog`, `FailureRecorder`, `TraceCleaner` |
| `engine/executors/act.py` | `Act` and `ActResult` |
| `engine/executors/wait.py` | `Wait` and `WaitResult` |
| `engine/executors/assertion.py` | `Assert` and `AssertResult` (`assert` is a Python keyword) |
| `engine/executors/extract.py` | `Extract` and `ExtractResult` |
| `engine/executors/conditions/` | What Wait and Assert share: `ConditionExecutor`, `ConditionSearch`, `PresenceMatcher`, `ConditionJudge` |
| `plainwright.py` | `Plainwright`: the entry point authors use |
| `flow.py` | `Flow`: the base class for steps that an author's tests share. It only holds `ui` |
| `llm.py` | `LlmSettings` (which model) and `LlmRunner` (the one way every model call is made) |
| `usage.py` | `UsageLedger`: tokens per model, stage and prompt version |
| `config.py` | Reads `.env` and `config/*.json` for every settings class |
| `testing/` | The `ui` fixture for pytest, the hook that lets plain `pytest` run a test that uses it, `HealedReport`, which lists healed steps, and `AwaitChecker`, which finds a step that never ran because `await` is missing |
| `playwright/` | `PlaywrightManager`: starts the browser, context and page |

## Configuration

[Settings](12-settings.md) lists every variable and file. `ProjectConfig` reads them, with the environment
winning, and each settings class checks its own.

## Conventions

- One class per concern. Source code has no module-level functions, except `testing/pytest_plugin.py`,
  because pytest needs fixtures to be functions.
- A file is named after its class: `CandidateFinder` is in `candidate_finder.py`. A file that holds
  a table or a family of small classes is named after what it holds, such as `verbs.py`.
- Each package's `__init__.py` lists its files and says where to start.
- The README stays short. What a test author needs in detail is in the other pages of `docs/`, and
  each rule is written in one place. A test checks the links.
- The pages of `docs/` are read on GitHub, so use plain Markdown. They are for people who use plainwright, and
  are numbered in reading order, which `docs/README.md` lists. This page is the exception, and has no number.
- A sentence that a guide shows is also in `tests/live/reading/guide_sentences.py`, so that a real model reads it.
- No generators: use a plain loop and return a list. (A pytest fixture must still use `yield`.)
- A new executor subclasses `Executor`, returns a `StepResult` subclass, raises a
  `PlainwrightError` and takes `seconds`. It is one file in `engine/executors/`. How long each
  kind of step waits by default is set in `Plainwright` only.
- Every method has a docstring and every class field has a comment above it.
- Public methods come first and private ones (leading underscore) last.
- A constant used by one class is a class attribute. One shared by several modules is a
  module-level constant.
- Behaviour that depends on a verb is a dictionary from verb to method, not an `if` chain.
- `tests/project/test_conventions.py` checks the structure rules, so they cannot drift.
- ARIA roles are read from Playwright's own types. The exceptions are the few roles that define
  a rule, held in `kinds.py` and as class attributes of `ScopeMarkers`.
- No regular expressions in the snapshot parser.
- A new model call is an `LlmRunner`: give it a prompt, an answer type and a check, and it is
  retried and counted like every other call. Bump the prompt's version number when its
  wording changes, so token use can be compared before and after.
- Tests sit in the folder named after the code they test: `cache/`, `parser/`, `resolve/`, `page/`, `executors/`, and
  `project/` for settings, usage and conventions. A regression goes with its subject.
- Tests use scripted models and fixture pages in real Chromium, so they need no network and no
  key. A request to a real model raises unless the test is a live one.
  They cannot show whether a real model understands a sentence: only `tests/live/` can.
  Run `uv run ruff check .`, `uv run ruff format .` and `uv run pytest` before a commit.
- `tests/live/` uses the real model, and is skipped unless `PLAINWRIGHT_LIVE=1`. `reading/` asks
  whether it understands a sentence, with no page, and `reading/benchmark.py` compares models on the same
  sentences, several times each. Run it before changing the prompt or recommending a model. `swag_labs/` runs each kind of step on a real
  site. Its login test uses the public account in `tests/live/demo_account.py`.
- `examples/` holds whole journeys there, written with the `ui` fixture as another project would write
  them. `uv run pytest examples` runs them, and their cache is committed.
