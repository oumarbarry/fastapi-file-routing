# Contributing

## Setup

The project uses [uv](https://docs.astral.sh/uv/):

```bash
uv sync
```

## Checks

CI runs these on every PR (tests on Python 3.10 through 3.14), so run them
locally first:

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

## Guidelines

- The library maps files to routes and nothing more. Middleware, auth,
  validation and docs go through FastAPI's own mechanisms, so features that
  duplicate them will be declined.
- Bug fixes and features need a test in `tests/`. The suite drives a real
  FastAPI app through `TestClient`, so test the behavior a user would see.
- No new runtime dependencies.
- Update the Unreleased section of `CHANGELOG.md` when you change public
  behavior.

## Commits

Commits follow [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):
`feat:`, `fix:`, `docs:`, `test:`, `chore:`. PRs target `main`.
