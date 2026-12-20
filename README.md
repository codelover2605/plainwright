# plainwright

Natural-language web automation on top of Playwright. Early development.

## Setup

Copy `.env.example` to `.env`, set `LLM_PROVIDER`, `LLM_MODEL` and your provider's API key.
How it works: [docs/architecture.md](docs/architecture.md).

## Development

```powershell
uv sync
uv run playwright install chromium
uv run pytest
```
