"""Customer support ticket API (customer-facing paths)."""

from tests.conftest import auth_header, login, register


def test_support_create_list_get(client):
    register(client, "scust@test.dev")
    tok = login(client, "scust@test.dev")
    h = auth_header(tok)
    r = client.post(
        "/api/v1/support/tickets",
        json={
            "subject": "Broken feature",
            "description": "Detailed description of the issue here ok",
            "category": "technical",
            "priority": "urgent",
        },
        headers=h,
    )
    assert r.status_code == 201
    tid = r.get_json()["ticket"]["id"]
    r2 = client.get("/api/v1/support/tickets", headers=h)
    assert r2.status_code == 200
    assert r2.get_json()["total"] >= 1
    r3 = client.get(f"/api/v1/support/tickets/{tid}", headers=h)
    assert r3.status_code == 200


def test_support_message_public(client):
    register(client, "smsg@test.dev")
    tok = login(client, "smsg@test.dev")
    h = auth_header(tok)
    r = client.post(
        "/api/v1/support/tickets",
        json={
            "subject": "Hello",
            "description": "Enough text in body for validation rules",
            "category": "general",
            "priority": "low",
        },
        headers=h,
    )
    tid = r.get_json()["ticket"]["id"]
    r2 = client.post(
        f"/api/v1/support/tickets/{tid}/messages",
        json={"body": "Customer reply"},
        headers=h,
    )
    assert r2.status_code == 201
