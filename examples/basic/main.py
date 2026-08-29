"""Run from this directory:

    cd examples/basic && uv run uvicorn main:app --reload

Then try:  /  /users  /users/1  /docs
"""

from pathlib import Path

from fastapi import FastAPI

from fastapi_file_routing import add_file_routes

app = FastAPI(title="fastapi-file-routing example")
add_file_routes(app, Path(__file__).parent / "routes")
