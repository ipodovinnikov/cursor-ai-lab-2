"""HTTP error handlers and ApiError paths."""

import uuid

from flask_jwt_extended.exceptions import JWTExtendedException
from marshmallow import ValidationError
from werkzeug.exceptions import HTTPException

from app.errors import ApiError, not_found
from app.extensions import db
from app.models.user import User
from tests.conftest import auth_header, login, register


def test_api_error_handler(app, client):
    token = uuid.uuid4().hex[:8]

    @app.get(f"/__raise_api_{token}")
    def _raise():
        raise ApiError(418, "teapot", errors={"x": ["y"]})

    r = client.get(f"/__raise_api_{token}")
    assert r.status_code == 418
    body = r.get_json()
    assert body["message"] == "teapot"
    assert body["errors"]["x"] == ["y"]


def test_projects_missing_team_id(client):
    register(client, "e@test.dev")
    tok = login(client, "e@test.dev")
    r = client.get("/api/v1/projects", headers=auth_header(tok))
    assert r.status_code == 400


def test_tasks_missing_project_id(client):
    register(client, "e2@test.dev")
    tok = login(client, "e2@test.dev")
    r = client.get("/api/v1/tasks", headers=auth_header(tok))
    assert r.status_code == 400


def test_validation_error_handler(app, client):
    """Marshmallow ``ValidationError`` must be registered before any client request."""
    token = uuid.uuid4().hex[:8]

    @app.post(f"/__val_{token}")
    def _bad():
        raise ValidationError({"name": ["required"]})

    register(client, "val@test.dev")
    tok = login(client, "val@test.dev")
    r = client.post(f"/__val_{token}", headers=auth_header(tok))
    assert r.status_code == 400
    body = r.get_json()
    assert body["message"] == "Validation failed"
    assert "name" in body["errors"]


def test_integrity_error_handler(app, client):
    token = uuid.uuid4().hex[:8]

    @app.post(f"/__int_{token}")
    def _dup():
        db.session.add_all(
            [
                User(
                    email="dupint@test.dev",
                    password_hash="h",
                    role="customer",
                ),
                User(
                    email="dupint@test.dev",
                    password_hash="h2",
                    role="customer",
                ),
            ]
        )
        db.session.commit()

    r = client.post(f"/__int_{token}")
    assert r.status_code == 409
    assert r.get_json()["message"] == "Database constraint violation"


def test_jwt_error_handler(app, client):
    token = uuid.uuid4().hex[:8]

    @app.get(f"/__jwt_{token}")
    def _jwt():
        raise JWTExtendedException("bad token")

    r = client.get(f"/__jwt_{token}")
    assert r.status_code == 401


def test_http_exception_none_code(app):
    """``HTTPException`` with ``code is None`` returns 500 JSON (werkzeug defaults to 200)."""
    handler = app.error_handler_spec[None][None][HTTPException]
    err = HTTPException()
    err.code = None
    with app.app_context():
        resp, code = handler(err)
    assert code == 500
    assert resp.get_json()["message"] == "Server error"


def test_http_exception_with_code(app, client):
    token = uuid.uuid4().hex[:8]

    @app.get(f"/__http404_{token}")
    def _nf():
        exc = HTTPException()
        exc.code = 404
        exc.description = "missing"
        raise exc

    r = client.get(f"/__http404_{token}")
    assert r.status_code == 404
    assert r.get_json()["message"] == "missing"


def test_unexpected_exception_handler(app, client):
    token = uuid.uuid4().hex[:8]

    @app.get(f"/__boom_{token}")
    def _boom():
        raise RuntimeError("unexpected")

    r = client.get(f"/__boom_{token}")
    assert r.status_code == 500
    assert r.get_json()["message"] == "Internal server error"


def test_not_found_helper(app):
    with app.app_context():
        resp, code = not_found("gone")
    assert code == 404
    assert resp.get_json()["message"] == "gone"
