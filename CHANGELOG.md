# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed

- A module-level import named after an HTTP method, such as
  `from sqlalchemy import delete`, no longer becomes a route or gets shadowed
  by the handler: startup fails with a `ValueError` asking to rename it. A
  handler that is not defined in the route file itself (star import) is
  refused the same way.

## [0.1.0] - 2026-08-29

### Added

- `add_file_routes(app, directory, **router_kwargs)`: maps a directory tree to
  FastAPI routes and forwards keyword arguments (`prefix`, `tags`,
  `dependencies`, ...) to `include_router`.
- File conventions: `index.py` for a directory root, `{name}.py` for a path
  parameter, `{name...}.py` for a catch-all segment, `_`-prefixed files and
  directories ignored.
- Handlers are module-level functions named `get`, `post`, `put`, `patch`,
  `delete`, `head` or `options`, sync or async.
- Static segments are registered before dynamic ones and dynamic before
  catch-all, so `/users/me` is never shadowed by `/users/{id}`.
- Startup errors for a missing directory, a route file without handlers, and
  two files mapping to the same method and path.
- Python 3.10 to 3.14, FastAPI 0.110 and later, `py.typed` included.

[Unreleased]: https://github.com/oumarbarry/fastapi-file-routing/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/oumarbarry/fastapi-file-routing/releases/tag/v0.1.0
