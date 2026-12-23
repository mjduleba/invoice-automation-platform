# Invoicing backend

FastAPI + SQLAlchemy + Alembic on Python 3.15, managed with [uv](https://docs.astral.sh/uv/).
See the [root README](../README.md) for the local stack, migrations, code layout and CI.

```bash
uv sync                 # install Python 3.15 (if needed) and all dependencies
uv run ruff check .     # lint
uv run ruff format .    # format
uv run mypy             # strict type check
uv run pytest           # tests (needs: docker compose up -d db)
```
