# CLAUDE.md

Read `docs/architecture.md` first. It holds the flow, the rules the code keeps and the
conventions, and they apply to every change.

Before a change is done: `uv run ruff check .`, `uv run ruff format .` and `uv run pytest`.
Do not read or print `.env`: it holds an API key. `.env.example` lists the variable names.
