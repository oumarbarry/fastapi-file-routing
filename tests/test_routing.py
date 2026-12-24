import re
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from fastapi_file_routing import add_file_routes

ROUTES = Path(__file__).parent / "routes"


@pytest.fixture
def client() -> TestClient:
    app = FastAPI()
    add_file_routes(app, ROUTES)
    return TestClient(app)


def test_root_index(client: TestClient):
    assert client.get("/").json() == {"page": "home"}


def test_directory_index(client: TestClient):
    assert client.get("/users").json() == {"users": ["a", "b"]}
    assert client.post("/users").json() == {"created": True}


def test_dynamic_segment(client: TestClient):
    assert client.get("/users/42").json() == {"user": 42}


def test_static_beats_dynamic(client: TestClient):
    assert client.get("/users/me").json() == {"user": "me"}


def test_sync_handler(client: TestClient):
    assert client.delete("/users/42").json() == {"deleted": 42}


def test_catch_all(client: TestClient):
    assert client.get("/files/a/b/c.txt").json() == {"path": "a/b/c.txt"}


def test_unknown_method_is_405(client: TestClient):
    assert client.put("/users").status_code == 405


def test_path_param_validation(client: TestClient):
    assert client.get("/users/not-an-int").status_code == 422


def test_openapi_has_path_params(client: TestClient):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/users/{id}" in paths
    assert paths["/users/{id}"]["get"]["parameters"][0]["name"] == "id"


def test_router_kwargs_are_forwarded():
    app = FastAPI()
    add_file_routes(app, ROUTES, prefix="/api", tags=["v1"])
    client = TestClient(app)
    assert client.get("/api/users/me").json() == {"user": "me"}
    assert client.get("/users/me").status_code == 404


def test_missing_directory():
    with pytest.raises(FileNotFoundError):
        add_file_routes(FastAPI(), "does-not-exist")


def test_file_without_handler(tmp_path: Path):
    (tmp_path / "empty.py").write_text("x = 1\n")
    with pytest.raises(ValueError, match="no HTTP handler"):
        add_file_routes(FastAPI(), tmp_path)


def test_duplicate_route(tmp_path: Path):
    # users.py and users/index.py both map to /users
    (tmp_path / "users.py").write_text("def get():\n    return 1\n")
    (tmp_path / "users").mkdir()
    (tmp_path / "users" / "index.py").write_text("def get():\n    return 2\n")
    with pytest.raises(ValueError, match="already defined"):
        add_file_routes(FastAPI(), tmp_path)


@pytest.mark.parametrize(
    "source",
    [
        # An import that happens to be named after a method is not a handler.
        "from textwrap import dedent as get\n\ndef post():\n    return 1\n",
        # Shadowed by the handler, which would then call itself.
        "from textwrap import dedent as get\n\ndef get():\n    return get('x')\n",
    ],
    ids=["unused", "shadowed"],
)
def test_import_named_after_method(tmp_path: Path, source: str):
    file = tmp_path / "items.py"
    file.write_text(source)
    with pytest.raises(ValueError, match=f"^{re.escape(str(file))}: .*rename"):
        add_file_routes(FastAPI(), tmp_path)


def test_star_imported_handler(tmp_path: Path):
    # webbrowser.__all__ includes get()
    file = tmp_path / "items.py"
    file.write_text("from webbrowser import *\n\ndef post():\n    return 1\n")
    with pytest.raises(ValueError, match=f"^{re.escape(str(file))}: .*not defined"):
        add_file_routes(FastAPI(), tmp_path)


OWN_MODULE = (
    "import sys\n\ndef get():\n    return sys.modules[__name__].__file__ == __file__\n"
)


def test_module_names_are_unique(tmp_path: Path):
    # Same relative path in two trees, and a.b.py next to a/b.py in one tree.
    for name in ("v1/users.py", "v2/users.py", "v2/a.b.py", "v2/a/b.py"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(OWN_MODULE)
    app = FastAPI()
    add_file_routes(app, tmp_path / "v1", prefix="/v1")
    add_file_routes(app, tmp_path / "v2", prefix="/v2")
    client = TestClient(app)
    for url in ("/v1/users", "/v2/users", "/v2/a.b", "/v2/a/b"):
        assert client.get(url).json() is True, url


def test_failed_module_is_not_kept(tmp_path: Path):
    file = tmp_path / "boom.py"
    file.write_text("def get():\n    return 1\n\nraise RuntimeError('boom')\n")
    with pytest.raises(RuntimeError, match="boom"):
        add_file_routes(FastAPI(), tmp_path)
    loaded = [getattr(m, "__file__", None) for m in list(sys.modules.values())]
    assert str(file) not in loaded


def test_dot_files_are_ignored(tmp_path: Path):
    (tmp_path / "users.py").write_text("def get():\n    return 1\n")
    # macOS AppleDouble file: binary, not Python
    (tmp_path / "._users.py").write_bytes(b"\x00\x05\x16\x07\x00\x02\x00\x00")
    (tmp_path / ".ipynb_checkpoints").mkdir()
    (tmp_path / ".ipynb_checkpoints" / "users-checkpoint.py").write_text(
        "def get():\n    return 2\n"
    )
    app = FastAPI()
    add_file_routes(app, tmp_path)
    client = TestClient(app)
    assert client.get("/users").json() == 1
    assert client.get("/.ipynb_checkpoints/users-checkpoint").status_code == 404


def test_symlinked_folder_is_followed(tmp_path: Path):
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared" / "ping.py").write_text("def get():\n    return 'pong'\n")
    (tmp_path / "routes").mkdir()
    (tmp_path / "routes" / "index.py").write_text("def get():\n    return 1\n")
    (tmp_path / "routes" / "health").symlink_to(tmp_path / "shared")
    app = FastAPI()
    add_file_routes(app, tmp_path / "routes")
    assert TestClient(app).get("/health/ping").json() == "pong"


def test_mixed_segments_order(tmp_path: Path):
    files = {
        "{id}.py": "id",
        "{year}-report.py": "year-report",
        "report-latest.py": "latest",
        "report-{year}.py": "report",
        "report-{year}-summary.py": "summary",
    }
    for name, answer in files.items():
        (tmp_path / name).write_text(f"def get():\n    return {answer!r}\n")
    app = FastAPI()
    add_file_routes(app, tmp_path)
    client = TestClient(app)
    assert client.get("/42").json() == "id"
    assert client.get("/2024-report").json() == "year-report"
    assert client.get("/report-latest").json() == "latest"
    assert client.get("/report-2024").json() == "report"
    assert client.get("/report-2024-summary").json() == "summary"


def test_same_method_under_two_parameter_names(tmp_path: Path):
    (tmp_path / "{id}.py").write_text("def get(id: int):\n    return id\n")
    (tmp_path / "{slug}.py").write_text("def get(slug: str):\n    return slug\n")
    with pytest.raises(ValueError, match=r"GET /\{slug\} is already defined"):
        add_file_routes(FastAPI(), tmp_path)


def test_methods_split_under_two_parameter_names(tmp_path: Path):
    # Each method has a single file, so no request is ambiguous.
    (tmp_path / "{id}.py").write_text("def get(id: int):\n    return id\n")
    (tmp_path / "{slug}.py").write_text("def delete(slug: str):\n    return slug\n")
    app = FastAPI()
    add_file_routes(app, tmp_path)
    client = TestClient(app)
    assert client.get("/1").json() == 1
    assert client.delete("/1").json() == "1"


def write(root: Path, files: dict[str, str]) -> Path:
    for name, source in files.items():
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(source)
    return root


def make_client(root: Path) -> TestClient:
    app = FastAPI()
    add_file_routes(app, root)
    return TestClient(app)


def test_method_suffix(tmp_path: Path):
    write(
        tmp_path,
        {
            "users/index.get.py": "def get():\n    return 'list'\n",
            "users/index.post.py": "def post():\n    return 'created'\n",
            "users/{id}.py": "def get(id: int):\n    return id\n",
            "users/{id}.delete.py": "def delete(id: int):\n    return -id\n",
        },
    )
    client = make_client(tmp_path)
    assert client.get("/users").json() == "list"
    assert client.post("/users").json() == "created"
    assert client.get("/users/3").json() == 3
    assert client.delete("/users/3").json() == -3
    assert client.put("/users/3").status_code == 405


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ({"a.delete.py": "def get():\n    return 1\n"}, r"only define delete\(\)"),
        (
            {"a.delete.py": "def get(): ...\ndef delete(): ...\n"},
            r"only define delete\(\)",
        ),
        ({"a.py": "def get(): ...\n", "a.get.py": "def get(): ...\n"}, "already"),
        ({"a.DELETE.py": "def delete(): ...\n"}, "lowercase"),
    ],
)
def test_method_suffix_errors(tmp_path: Path, files: dict[str, str], message: str):
    write(tmp_path, files)
    with pytest.raises(ValueError, match=message):
        add_file_routes(FastAPI(), tmp_path)


def test_route_names(tmp_path: Path):
    write(
        tmp_path,
        {
            "index.py": "def get(): ...\n",
            "users/{id}.py": "def get(id: int): ...\ndef delete(id: int): ...\n",
        },
    )
    app = FastAPI()
    add_file_routes(app, tmp_path)
    assert app.url_path_for("index_get") == "/"
    assert app.url_path_for("users_id_delete", id=3) == "/users/3"
    paths = app.openapi()["paths"]
    assert paths["/users/{id}"]["delete"]["summary"] == "Users Id Delete"


@pytest.mark.parametrize("name", ["{bad-name}.py", "{...}.py", "{}.py", "{id.py"])
def test_invalid_parameter_names(tmp_path: Path, name: str):
    write(tmp_path, {name: "def get(): ...\n"})
    with pytest.raises(ValueError, match="parameter"):
        add_file_routes(FastAPI(), tmp_path)
