# How plainwright works

plainwright turns a sentence such as `type Ada into the First Name field within Individual 1`
into an action on a web page. The author writes free-form English. Code, not the model, decides
what is allowed to happen.

## The four executors

| Step | Call | Returns | Fails with | Default time |
| --- | --- | --- | --- | --- |
| Act | `pw.act(sentence)` | `ActResult` | `ActionError` | 5s |
| Wait | `pw.wait(sentence)` | `WaitResult` | `WaitTimeoutError` | 30s |
| Assert | `pw.assert_that(sentence)` | `AssertResult` | `AssertionFailedError` (also an `AssertionError`) | 5s |
| Extract | `pw.extract(sentence)` | `ExtractResult` | `ExtractError` | 5s |

All four are built the same way, on `Executor`:

```
executor.run(sentence, seconds=None)
  1. parse     LlmInstructionParser   one model call, then DraftChecker in code
               -> ParseResult: one to three readings, best first
  2. look      Resolver.until         capture, look, and repeat until done or out of time
       capture   SnapshotCapturer     reads the page until two snapshots match
       narrow    Narrower             code only, no model
       choose    CandidateChooser     a model is asked only when two or more candidates remain
  3. finish    the executor's own part, and a StepResult
```

`StepResult` holds what every step reports: the sentence, the reading used, the element, how it
was chosen, the number of looks and the rejected readings.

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

Readings are tried in order, best first. A later one is used only when an earlier one finds
nothing, never to break a tie. A page can render a section a moment after it loads, so a look
that is not done is repeated on a fresh capture.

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
extra spaces, case kept) and `contains`.

- `visible` and `hidden` need no single element, so they never call the picker. `hidden` passes
  when no reading finds anything, so **a misspelt name also counts as hidden**.
- Every other condition needs exactly one element. The expected value is removed from what the
  picker sees, so it cannot choose the element that makes the condition true. Its choice is
  reused while the same elements are on the page.

### Extract

It returns the chosen option of a dropdown, `checked` or `unchecked` for a box, the contents of
a field, or else the visible text.

Not handled yet: a value identified only by what is next to it (the price beside a product
name), comparisons such as "greater than", counts, and table rows.

## Rules the code keeps

- **Selection, not generation.** The model reads a sentence or chooses between ids it was
  shown. It never writes a selector, a name or a value that the author did not write.
- **Code decides when it can.** No candidates is `NotFoundError`. One candidate needs no model.
  Too many candidates is `AmbiguousError`. Only the middle case asks a model.
- **Fail loudly, never guess.** Several matches are never resolved by position. A model answer
  that names something that was not offered, or a candidate outside the group it came with,
  is sent back once and then fails.
- **Every error says what to change.** `NotFoundError` names what is missing (the target, a
  scope, or the two together) and the nearest labels on the page. `ModelUnavailableError` is
  raised as it is when the provider refuses a call (no credit, a bad key), because the sentence
  and the page are not at fault.
- **Scopes are never dropped.** "Save within Login" never becomes "every Save on the page".
- **Words are the author's.** `DraftChecker` rejects any name or control word that is not
  wording from the sentence, so a model that paraphrases cannot reach the page.

## Where things live

| Package | What it does |
| --- | --- |
| `engine/parser/` | `models.py` (`Instruction`, `Element`, `ParseResult`), `verbs.py`, and `llm_parser/` (draft, prompt, checker, parser) |
| `engine/resolve/snapshot/` | Capture a page and parse the snapshot text into `Node`s |
| `engine/resolve/find/` | `Narrower`, `TextMatcher` (how labels match) and `ScopeMarkers` (what labels a region) |
| `engine/resolve/choose/` | `CandidateChooser`, the YAML view, `Offer`, and `llm_picker/` |
| `engine/resolve/resolver/` | `Resolver` (capture and look until done), the `Search` interface, `ElementSearch`, `PageView`, `Outcome` |
| `engine/page/` | Everything that touches a live element: `PageElements`, `ElementReader`, `ActionPerformer` |
| `engine/executors/base.py` | `Executor` and `StepResult`: the shape of every executor |
| `engine/executors/act/` | `Act` and `ActResult` |
| `engine/executors/wait/` | `Wait` and `WaitResult` |
| `engine/executors/assertion/` | `Assert` and `AssertResult` (`assert` is a Python keyword) |
| `engine/executors/extract/` | `Extract` and `ExtractResult` |
| `engine/executors/conditions/` | What Wait and Assert share: `ConditionExecutor`, `ConditionSearch`, `ConditionJudge` |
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
| `LLM_MAX_CANDIDATES` | Most candidates shown to the model for one step (default 25) |
| `BROWSER`, `HEADLESS`, `VIEWPORT` | Browser, window mode and size |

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
- No hardcoded lists of ARIA roles. They are read from Playwright's own types.
- No regular expressions in the snapshot parser.
- A new model call is an `LlmRunner`: give it a prompt, an answer type and a check, and it is
  retried and counted like every other call. Bump the prompt's version number when its
  wording changes, so token use can be compared before and after.
- Tests use scripted models and fixture pages in real Chromium, so they need no network and no
  key. Run `uv run ruff check .`, `uv run ruff format .` and `uv run pytest` before a commit.
- `tests/live/` uses the real model and a real site (Swag Labs). It is skipped unless
  `PLAINWRIGHT_LIVE=1`, and its login test reads the demo account from the environment.
