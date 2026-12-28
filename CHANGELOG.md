# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.2] - 2026-12-28

### Changed

- The source distribution is now a pax tar archive, the format PyPI will
  require for new uploads. Building needs `uv_build` 0.13.

## [0.2.1] - 2026-12-24

### Changed

- Releases now run the tests and check that the tag matches the package
  version before publishing. Tests, build and upload run in separate jobs,
  without any cache, and only the upload job can publish to PyPI.

## [0.2.0] - 2026-12-24

### Added

- One file per method, as in Nitro: `users/{id}.delete.py` only answers
  `DELETE /users/{id}` and must define `delete()`. It mixes with files that
  hold several methods.
- Routes are named after their path and method (`users_id_get`), for
  `url_path_for` and readable summaries in the docs. This also changes the
  generated OpenAPI operation ids.
- Parameter names are checked at startup: `{bad-name}.py`, `{}.py` or an
  unbalanced brace raise a `ValueError` instead of becoming literal text.

### Fixed

- A module-level import named after an HTTP method, such as
  `from sqlalchemy import delete`, no longer becomes a route or gets shadowed
  by the handler: startup fails with a `ValueError` asking to rename it. A
  handler that is not defined in the route file itself (star import) is
  refused the same way.
- Route modules get a unique name in `sys.modules`: two route trees with the
  same file names (`v1/users.py`, `v2/users.py`), or `a.b.py` next to
  `a/b.py`, no longer replace each other.
- A route file that raises while loading is removed from `sys.modules` and
  the original error is raised.
- Dot files and folders, such as macOS `._users.py` files or
  `.ipynb_checkpoints/`, are ignored instead of loaded as routes.
- Symlinked folders inside the routes directory are followed instead of
  silently skipped.
- Segments that mix text and parameters are ordered after static segments
  and before plain parameters, more text first: `{year}-report.py` is no
  longer shadowed by `{id}.py`, nor `report-{year}-summary.py` by
  `report-{year}.py`.
- `{id}.py` and `{slug}.py` defining the same method fail at startup instead
  of leaving one handler unreachable.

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

[Unreleased]: https://github.com/oumarbarry/fastapi-file-routing/compare/v0.2.2...HEAD
[0.2.2]: https://github.com/oumarbarry/fastapi-file-routing/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/oumarbarry/fastapi-file-routing/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/oumarbarry/fastapi-file-routing/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/oumarbarry/fastapi-file-routing/releases/tag/v0.1.0
