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
