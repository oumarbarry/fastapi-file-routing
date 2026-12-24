# fastapi-file-routing

[![CI](https://github.com/oumarbarry/fastapi-file-routing/actions/workflows/ci.yml/badge.svg)](https://github.com/oumarbarry/fastapi-file-routing/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/fastapi-file-routing.svg)](https://pypi.org/project/fastapi-file-routing/)

Nuxt/Nitro-style file-based routing for FastAPI. The layout of a `routes/`
directory becomes your URL structure; each file exposes plain `get`, `post`,
... functions.

```bash
uv add fastapi-file-routing   # or: pip install fastapi-file-routing
```

## Usage

```python
# main.py
from fastapi import FastAPI
from fastapi_file_routing import add_file_routes

app = FastAPI()
add_file_routes(app, "routes")
```

```
routes/
├── index.py           → /
├── users/
│   ├── index.py       → /users
│   ├── me.py          → /users/me
│   ├── {id}.py        → /users/{id}
│   └── {path...}.py   → /users/{path:path}   (catch-all)
└── _utils.py          → ignored ("_" prefix = private helper)
```

Files and folders starting with `_` or `.` are ignored. Symlinked folders
are followed.

Each route file exposes module-level functions named after HTTP methods
(`get`, `post`, `put`, `patch`, `delete`, `head`, `options`), sync or async:

```python
# routes/users/{id}.py
async def get(id: int):
    return {"user": id}


def delete(id: int):
    return {"deleted": id}
```

As in Nitro, a file can also hold a single method, named in the file name.
The function keeps the name of the method:

```python
# routes/users/{id}.delete.py
def delete(id: int):
    return {"deleted": id}
```

Both styles mix: `users/{id}.py` with `get` and `users/{id}.delete.py` make
one URL with two methods.

Each route is named after its path and method, such as `users_id_get`, so
`app.url_path_for("users_id_get", id=3)` works and the docs show readable
summaries.

These are ordinary FastAPI endpoint functions: typing, `Depends`,
response models and OpenAPI docs work as usual. Static routes are
registered before dynamic ones (`/users/me` wins over `/users/{id}`),
and `uvicorn main:app --reload` picks up route file changes out of the box.

A segment can mix text and parameters, such as `report-{year}.py`. It comes
after static segments and before plain `{id}` ones, and among mixed segments
the one with more text wins: `report-{year}-summary.py` before
`report-{year}.py`.

> [!NOTE]
> Route files are loaded from their file path, not imported as a package:
> use absolute imports (`from myapp.db import ...`), not relative ones
> (`from .db import ...`). See [examples/basic](examples/basic) for a
> working layout.

## Middleware, auth and the rest

The library does one thing: map files to routes. Cross-cutting concerns
use FastAPI's own mechanisms:

- global middleware: `app.add_middleware(...)`
- per-route logic: `Depends(...)` in the handler signature
- per-tree config: `add_file_routes(app, "routes", prefix="/api", tags=["v1"], dependencies=[...])`
  (keyword arguments are forwarded to `include_router`)

## Errors at startup

`add_file_routes` raises before the app serves a single request when:

- the directory does not exist (`FileNotFoundError`)
- a route file defines no HTTP handler (`ValueError`)
- a route file imports a name such as `get` or `delete` at module level, for
  example `from sqlalchemy import delete` (`ValueError`): rename it with
  `import ... as delete_` so it is not taken for a handler. Handlers must be
  defined in the route file itself, not star-imported
- two files map to the same method and path, for example `users.py` and
  `users/index.py`, or `{id}.py` and `{slug}.py` that both define `get`
  (`ValueError`). Splitting methods between `{id}.py` and `{slug}.py` works,
  since each request still has a single handler

## Development

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run ty check
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT
