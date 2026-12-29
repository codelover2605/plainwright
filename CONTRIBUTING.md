# Contributing

Read [docs/architecture.md](docs/architecture.md) first. It follows one step through the code and
lists the rules that every change keeps. `tests/project/test_conventions.py` checks the ones that
a test can check.

## Set up

You need [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run playwright install chromium
uv run pytest
```

`tests/` checks plainwright itself and needs no model key. The examples need one when you change a sentence: copy
`.env.example` to `.env` and fill it in.

## In one minute

A step is a sentence. It goes through four packages in `src/plainwright/engine/`:

| Package | Question it answers | Start at |
| --- | --- | --- |
| `executors/` | What kind of step is this? | `act.py` |
| `parser/` | What does the sentence say? | `llm_parser/llm_instruction_parser.py` |
| `resolve/` | Which element on the page is that? | `resolver.py` |
| `page/` | How is it done, or read, in the browser? | `actions/action_performer.py` |

`cache/` keeps the answers of `parser/` and `resolve/` for the next run.

The model decides what the words mean. Code checks facts, and never guesses.

## Words the code uses

| Word | Meaning |
| --- | --- |
| Draft | the model's answer, not checked yet |
| Instruction | one checked reading: a verb, a target, scopes, a value |
| Target | the element the sentence is about |
| Scope | a named region that the target sits in ("within Login") |
| Kind | the author's word for a type of thing ("button", "dialog") |
| Node | one element of a page snapshot |
| Candidate | a node that the target could mean |
| Selection | the one candidate that was chosen |
| Outcome | what one look at the page found |

## Common changes

**Add an action, such as "focus"**

1. `parser/verbs.py`: add it to `ActVerb` and `ACTS`, saying what it means and what it needs.
2. `page/actions/action_performer.py`: add a method and one line in the dictionary. Nothing starts if this
   is forgotten.
3. `parser/llm_parser/parsing_prompt.py`: bump `ACT_PROMPT_VERSION`.
4. Add a test on a real page in `tests/executors/test_act_verbs.py`, and sentences in
   `tests/live/reading/test_read_acts.py`.

**A sentence is misread**

Never add a word list to the code. Describe the verb better in `verbs.py`, or add an example to
`llm_parser/examples.py`, and bump the prompt version. Run the sentence ten times on a real model,
along with the old ones: one good run proves little.

**The wrong element is found, or none**

The error has a trace with one line for each decision. Follow it in `resolve/find/`. Add the page
to a test in `tests/resolve/`.

**Add a kind of step**

Subclass `Executor` in one new file in `executors/`, and add a method to `Plainwright`.

## Before a commit

```
uv run ruff check .
uv run ruff format .
uv run pytest
```

A broken link in the documentation fails a test, and so does a sentence in a guide that the live tests do not read.

Live tests need a model key and cost a little: set `PLAINWRIGHT_LIVE=1` and run `tests/live`.

## Release a version

1. Change `__version__` in `src/plainwright/__init__.py`, and merge that to `main`.
2. On GitHub, publish a release from `main` with the tag `v` and the version, such as `v0.1.0`.

`.github/workflows/release.yml` then builds the package and publishes it to PyPI. A published version can be hidden
there, but never replaced: to fix it, release the next one.
