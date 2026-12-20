# How plainwright works

plainwright turns a sentence such as `type Ada into the First Name field within Individual 1`
into an action on a web page. The author writes free-form English. Code, not the model, decides
what is allowed to happen.

## The flow

```
sentence
  1. parse     LlmInstructionParser   one model call, then DraftChecker in code
               -> ParseResult: one to three readings, best first
  2. capture   SnapshotCapturer       reads the page until two snapshots match
               -> CapturedSnapshot: the page as a tree of nodes
  3. narrow    Narrower               code only, no model
               -> NarrowResult: candidates in groups, one group per set of scope regions
  4. choose    CandidateChooser       a model is asked only when two or more candidates remain
               -> Selection: the one node, and the group (so the scopes) it sits in
  5. act       ActionPerformer        click, type, select or check the selected node, by its ref
               -> ActResult: the reading used, the element, how it was chosen, the rounds
```

`Resolver` runs stages 1 to 4 and `Act` adds stage 5. `Plainwright(page).act("...")` is the entry
point, and it also owns the usage ledger.

Stages 2 to 4 are tried for each reading, best first. A later reading is used only when an
earlier one finds nothing. It is never used to break a tie. When no reading finds anything, the
page is captured again until the wait (5 seconds by default) is over, because a section can render
a moment after the page loads. Only "nothing found" is retried.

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
| `engine/resolve/resolver.py` | `Resolver`: sentence to one element, with reading fallback and the wait |
| `engine/act/` | `Act`, `ActResult` and `ActionPerformer` |
| `plainwright.py` | `Plainwright`: the entry point authors use |
| `llm.py` | `LlmSettings` (which model) and `LlmRunner` (the one way every model call is made) |
| `usage.py` | `UsageLedger`: tokens per model, stage and prompt version |
| `config.py` | Reads `.env` and `config/*.json` for every settings class |
| `playwright/` | `PlaywrightManager`: browser, context and page |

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
- Every method has a docstring and every class field has a comment above it.
- Public methods come first and private ones (leading underscore) last.
- No hardcoded lists of ARIA roles. They are read from Playwright's own types.
- No regular expressions in the snapshot parser.
- A new model call is an `LlmRunner`: give it a prompt, an answer type and a check, and it is
  retried and counted like every other call. Bump the prompt's `PROMPT_VERSION` when its
  wording changes, so token use can be compared before and after.
- Tests use scripted models and fixture pages in real Chromium, so they need no network and no
  key. Run `uv run ruff check .`, `uv run ruff format .` and `uv run pytest` before a commit.
- `tests/live/` uses the real model and a real site (Swag Labs). It is skipped unless
  `PLAINWRIGHT_LIVE=1`, and its login test reads the demo account from the environment.
