"""Authentication endpoints."""

import uuid

from tests.conftest import auth_header, login, register


def test_user_registration(client):
    email = f"newuser_{uuid.uuid4().hex[:8]}@example.com"
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "securepass12",
            "display_name": "New User",
        },
    )
    assert response.status_code == 201
    assert "user" in response.get_json()


def test_login_success(client):
    email = f"user_{uuid.uuid4().hex[:8]}@test.com"
    password = "pass1234567"
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "display_name": "user",
        },
    )
    response = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert response.status_code == 200
    assert "access_token" in response.get_json()


def test_register_login_me_patch(client):
    r = register(client, "a@test.dev", "Securepass1", "Alice")
    assert r.status_code == 201
    tok = login(client, "a@test.dev")
    r2 = client.get("/api/v1/auth/me", headers=auth_header(tok))
    assert r2.status_code == 200
    assert r2.get_json()["user"]["email"] == "a@test.dev"
    r3 = client.patch(
        "/api/v1/auth/me",
        json={"display_name": "A2"},
        headers=auth_header(tok),
    )
    assert r3.status_code == 200
    assert r3.get_json()["user"]["display_name"] == "A2"


def test_register_duplicate_email(client):
    register(client, "dup@test.dev")
    r = register(client, "dup@test.dev")
    assert r.status_code == 400


def test_register_weak_password(client):
    r = client.post(
        "/api/v1/auth/register",
        json={"email": "w@test.dev", "password": "short", "display_name": "W"},
    )
    assert r.status_code == 400


def test_login_invalid(client):
    register(client, "inv@test.dev")
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "inv@test.dev", "password": "Wrongpass1"},
    )
    assert r.status_code == 401
