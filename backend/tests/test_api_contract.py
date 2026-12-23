"""Rules every endpoint must follow, including ones added later."""

import json

from app.core.config import REPO_ROOT
from app.main import create_app

PUBLIC = {
    ("get", "/api/v1/health"),
    ("post", "/api/v1/auth/register"),
    ("post", "/api/v1/auth/login"),
    ("post", "/api/v1/auth/refresh"),
    ("post", "/api/v1/auth/logout"),
}


def test_every_other_endpoint_requires_signing_in(client):
    endpoints = {
        (method, path)
        for path, methods in create_app().openapi()["paths"].items()
        for method in methods
    }
    assert endpoints >= PUBLIC
    protected = endpoints - PUBLIC
    assert protected
    for method, path in protected:
        assert client.request(method, path).status_code == 401, f"{method} {path} is not protected"


def test_frontend_types_are_built_from_the_current_api():
    saved = json.loads((REPO_ROOT / "frontend" / "openapi.json").read_text("utf-8"))
    assert saved == create_app().openapi(), "Run: uv run python scripts/export_openapi.py"
