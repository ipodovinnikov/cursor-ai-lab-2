"""Pytest fixtures and helpers."""

import uuid

import pytest

from app import create_app
from app.extensions import db


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("FLASK_ENV", "testing")
    monkeypatch.setenv("SUPPORT_ADMIN_EMAILS", "")
    monkeypatch.setenv("SUPPORT_AGENT_EMAILS", "")
    application = create_app("testing")
    yield application
    with application.app_context():
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture(autouse=True)
def _silence_socketio_emit(monkeypatch):
    monkeypatch.setattr(
        "app.services.notifications.socketio.emit",
        lambda *args, **kwargs: None,
    )


def register(client, email="user@test.dev", password="Securepass1", display_name="T"):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": display_name},
    )


def login(client, email, password="Securepass1"):
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.get_json()
    return r.get_json()["access_token"]


def auth_header(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers(client):
    """Register a fresh user and return Authorization headers (Bearer JWT)."""
    email = f"user_{uuid.uuid4().hex[:10]}@example.com"
    password = "password123"
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": "Test User"},
    )
    assert r.status_code == 201, r.get_json()
    r2 = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert r2.status_code == 200, r2.get_json()
    token = r2.get_json()["access_token"]
    return auth_header(token)


@pytest.fixture
def project_context(client, auth_headers):
    """Authenticated user with one team and one project (for task CRUD tests)."""
    r = client.post(
        "/api/v1/teams",
        json={"name": "Fixture Team"},
        headers=auth_headers,
    )
    assert r.status_code == 201, r.get_json()
    team_id = r.get_json()["team"]["id"]
    r2 = client.post(
        "/api/v1/projects",
        json={"team_id": team_id, "name": "Fixture Project"},
        headers=auth_headers,
    )
    assert r2.status_code == 201, r2.get_json()
    project_id = r2.get_json()["project"]["id"]
    return {
        "headers": auth_headers,
        "team_id": team_id,
        "project_id": project_id,
    }
