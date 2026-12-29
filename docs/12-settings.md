# Settings

Settings come from three places. A later one wins:

1. a JSON file in the `config` folder
2. the `.env` file
3. the environment, such as the shell or CI

All are looked for in the folder that the tests run in. Most projects need only `.env`.

## The model

| Variable | Meaning | Default |
| --- | --- | --- |
| `LLM_PROVIDER` | `google`, `openai`, `anthropic`, `meta` or `xai` (Grok) | none |
| `LLM_MODEL` | The model's name, for example `gemini-3.5-flash-lite` | none |
| `GEMINI_API_KEY` | The key for Google. `GOOGLE_API_KEY` works too | none |
| `OPENAI_API_KEY` | The key for OpenAI | none |
| `ANTHROPIC_API_KEY` | The key for Anthropic | none |
| `META_API_KEY` | The key for Meta | none |
| `XAI_API_KEY` | The key for xAI, which makes Grok | none |
| `LLM_TIMEOUT_SECONDS` | Longest wait for one model request | 30 |
| `LLM_MAX_CANDIDATES` | Most matches that the model may be asked to choose between | 25 |

`LLM_MODEL=google:gemini-3.5-flash-lite` sets the provider and the model in one. There is no default model, so
nothing is billed until you choose one. The key is read by the provider's own library, never by plainwright.

### Choosing a provider

Set the provider, a model that your account offers, and that provider's key. You need only one provider.

| Provider | `LLM_PROVIDER` | Example of `LLM_MODEL` | Install |
| --- | --- | --- | --- |
| Google | `google` | `gemini-3.5-flash-lite` | `plainwright` |
| OpenAI | `openai` | `gpt-6-luna` | `plainwright` |
| Meta | `meta` | `muse-spark-1.3` | `plainwright` |
| Anthropic | `anthropic` | `claude-haiku-5-5` | `plainwright[anthropic]` |
| xAI (Grok) | `xai` | `grok-4.7` | `plainwright[xai]` |

Anthropic and xAI need a package that plainwright does not install by itself. Once plainwright is
[installed](01-getting-started.md#1-install), add the name in brackets:

```powershell
uv add "plainwright[pytest,anthropic]"
```

`meta` is Meta's own API, with its Muse models. It does not serve Llama.

Models differ in how well they read a sentence. After changing the model, check what new sentences are taken to
mean in [the cache](08-cache.md). Meanings already saved there are kept.

### Sharing the choice

To share the choice with a team, commit it in `config/llm.json`. Never put a key there:

```json
{
  "provider": "google",
  "model": "gemini-3.5-flash-lite",
  "max_candidates": 25,
  "timeout_seconds": 30,
  "retries": 1
}
```

`retries` is how often the model may correct an answer that cannot be used. It has no variable.

## The cache

| Variable | Meaning | Default |
| --- | --- | --- |
| `PLAINWRIGHT_CACHE` | `record`, `locked`, `strict` or `off` | `locked` where `CI` is set, otherwise `record` |
| `PLAINWRIGHT_CACHE_FOLDER` | Where the cache is | `plainwright-cache` |

[The cache](08-cache.md#modes) says what each mode does.

## The browser

These are read by the `ui` fixture and by `PlaywrightManager`.

| Variable | Meaning | Default |
| --- | --- | --- |
| `PLAINWRIGHT_BROWSER` | `chromium`, `firefox` or `webkit` | `chromium` |
| `PLAINWRIGHT_HEADLESS` | `false` to watch the browser | `true` |
| `PLAINWRIGHT_VIEWPORT` | The size of the page, for example `1280x720` | the size of the window |

Install a browser before you use it, for example `uv run playwright install firefox`.

The same can be set for each browser in a file named after it, such as `config/chromium.json`:

```json
{
  "headless": true,
  "viewport": { "width": 1280, "height": 720 }
}
```

Set a viewport when tests must see the same layout on every machine.

## Logs and failures

| Variable | Meaning | Default |
| --- | --- | --- |
| `PLAINWRIGHT_LOG` | File that gets one line of JSON per step | none |
| `PLAINWRIGHT_FAILURES` | Folder for [a screenshot and a trace](09-running-tests.md#when-a-step-fails) of each step that fails | none |

## Options in code

Return these from a `plainwright_options` fixture, as [Running tests](09-running-tests.md#the-ui-fixture) shows:

| Option | Meaning | Default |
| --- | --- | --- |
| `act_seconds`, `assert_seconds`, `extract_seconds` | How long these steps look at the page | 5 |
| `wait_seconds` | How long a wait looks at the page | 30 |
| `action_timeout_ms` | How long the browser may take to make an element ready | 5000 |
| `log_path`, `failures_path` | The same as the two variables above | none |

Any step takes `seconds=` for itself alone.
