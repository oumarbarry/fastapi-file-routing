"""Nuxt/Nitro-style file-based routing for FastAPI.

Maps a directory tree to FastAPI routes::

    routes/
    ├── index.py           → /
    ├── users/
    │   ├── index.py       → /users
    │   ├── {id}.py        → /users/{id}
    │   └── {path...}.py   → /users/{path:path}   (catch-all)
    └── _utils.py          → ignored ("_" prefix)

Each route file exposes module-level functions named after HTTP methods::

    # routes/users/{id}.py
    async def get(id: int):
        return {"user": id}
"""

from __future__ import annotations

import ast
import glob
import hashlib
import importlib.util
import re
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI

__all__ = ["add_file_routes"]

_HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")


def add_file_routes(
    app: FastAPI | APIRouter, directory: str | Path, **router_kwargs: Any
) -> None:
    """Scan *directory* and register its files as routes on *app*.

    Extra keyword arguments (``prefix``, ``tags``, ``dependencies``, ...)
    are passed through to ``app.include_router``.
    """
    root = Path(directory).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"routes directory not found: {root}")

    routes: list[tuple[str, str | None, Path]] = []
    # glob skips dot files (._users.py, .ipynb_checkpoints/) and, unlike
    # Path.rglob, follows symlinked folders.
    for name in sorted(glob.iglob("**/*.py", root_dir=root, recursive=True)):
        rel = Path(name)
        if any(part.startswith("_") for part in rel.parts):
            continue
        routes.append((*_url_path(rel, root / rel), rel))

    # Starlette matches routes in registration order, so static segments must
    # be registered before mixed ones (report-{year}), before dynamic ones,
    # before catch-alls: otherwise /users/{id} would swallow /users/me.
    routes.sort(key=lambda route: [_segment_rank(s) for s in route[0].split("/")])

    router = APIRouter()
    seen: dict[tuple[str, str], Path] = {}
    for path, suffix, rel in routes:
        file = root / rel
        handlers = _find_handlers(file, rel)
        if suffix and set(handlers) != {suffix}:
            raise ValueError(
                f"{file}: a .{suffix}.py file must only define {suffix}(), "
                f"found: {', '.join(handlers)}"
            )
        # {id}.py and {slug}.py answer the same URLs: a method defined in both
        # would only ever reach the first one. Methods split between them work.
        shape = re.sub(r"\{[^}:]*", "{", path)
        for method, fn in handlers.items():
            if (other := seen.get((shape, method))) is not None:
                raise ValueError(
                    f"{file}: {method.upper()} {path} is already defined in {other}"
                )
            seen[(shape, method)] = file
            router.add_api_route(
                path, fn, methods=[method.upper()], name=f"{_name(path)}_{method}"
            )

    app.include_router(router, **router_kwargs)


def _url_path(rel: Path, file: Path) -> tuple[str, str | None]:
    """Map a file path relative to the routes root to a URL path and, for
    files such as users.delete.py, the HTTP method they are limited to."""
    parts = list(rel.with_suffix("").parts)
    base, _, suffix = parts[-1].rpartition(".")
    method = None
    if base and suffix.lower() in _HTTP_METHODS:
        if suffix != suffix.lower():
            raise ValueError(f"{file}: write the .{suffix} suffix in lowercase")
        parts[-1], method = base, suffix
    if parts[-1] == "index":
        parts.pop()
    for part in parts:
        _check_parameters(part, file)
    # {name...} → {name:path}: ":" is not a valid filename character.
    parts = [
        f"{{{part[1:-4]}:path}}"
        if part.startswith("{") and part.endswith("...}")
        else part
        for part in parts
    ]
    return "/" + "/".join(parts), method


def _check_parameters(part: str, file: Path) -> None:
    if set("{}") & set(re.sub(r"\{[^{}]*\}", "", part)):
        raise ValueError(f"{file}: unbalanced brace in parameter {part!r}")
    for name in re.findall(r"\{([^{}]*)\}", part):
        catchall = name.endswith("...")
        if catchall and part != f"{{{name}}}":
            raise ValueError(
                f"{file}: a catch-all parameter must be a whole segment: {part!r}"
            )
        name = name.removesuffix("...")
        if not name.isidentifier():
            raise ValueError(
                f"{file}: parameter {name!r} is not a valid Python identifier"
            )


def _name(path: str) -> str:
    """users_id for /users/{id}, index for /, used as the route name."""
    name = re.sub(r"\{(\w+)(:path)?\}", r"\1", path).strip("/")
    return re.sub(r"[^\w]", "_", name) or "index"


def _segment_rank(segment: str) -> tuple[int, int, str]:
    if segment.endswith(":path}"):
        return (3, 0, segment)
    text = re.sub(r"\{[^}]*\}", "", segment)
    if text == segment:
        return (0, 0, segment)
    # More text is more specific: report-{year}-summary before report-{year}.
    return (1 if text else 2, -len(text), segment)


def _find_handlers(file: Path, rel: Path) -> dict[str, Any]:
    imported, defined = _module_names(ast.parse(file.read_bytes(), str(file)))
    for method in _HTTP_METHODS:
        if method not in imported:
            continue
        # `from sqlalchemy import delete` must not become a DELETE route, nor
        # be shadowed by a delete() handler that means to call it.
        raise ValueError(
            f"{file}: the import {method!r} has the name of an HTTP handler, "
            f"rename it: import ... as {method}_"
        )
    module = _load_module(file, rel)
    handlers = {}
    for method in _HTTP_METHODS:
        fn = getattr(module, method, None)
        if not callable(fn):
            continue
        if method not in defined:
            raise ValueError(
                f"{file}: {method}() is not defined in this file (star import?), "
                f"define the handler in the route file itself"
            )
        handlers[method] = fn
    if not handlers:
        raise ValueError(
            f"{file}: no HTTP handler found (expected a module-level "
            f"function named one of: {', '.join(_HTTP_METHODS)})"
        )
    return handlers


def _module_names(tree: ast.Module) -> tuple[set[str], set[str]]:
    """Return the names a module imports, and the ones it defines itself."""
    imported: set[str] = set()
    defined: set[str] = set()
    nodes: list[ast.AST] = [tree]
    while nodes:
        node = nodes.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                imported.add(alias.asname or alias.name.partition(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
            continue  # names inside are local to it
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            defined.add(node.id)
        nodes.extend(ast.iter_child_nodes(node))
    return imported, defined


def _load_module(file: Path, rel: Path) -> Any:
    # The hash keeps apart v1/users.py and v2/users.py from two trees, or
    # a.b.py and a/b.py from one.
    digest = hashlib.sha256(str(file).encode()).hexdigest()[:8]
    name = ".".join(
        ("fastapi_file_routing._routes", digest, *rel.with_suffix("").parts)
    )
    spec = importlib.util.spec_from_file_location(name, file)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise ImportError(f"cannot load route module: {file}")
    module = importlib.util.module_from_spec(spec)
    # Registered so pydantic/typing can resolve forward refs in route files.
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[name]
        raise
    return module
