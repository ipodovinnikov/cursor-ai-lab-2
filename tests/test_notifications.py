"""Notifications API."""

from tests.conftest import auth_header, login, register


def test_notifications_list_and_mark_read(client):
    register(client, "n@test.dev")
    tok = login(client, "n@test.dev")
    h = auth_header(tok)
    client.post("/api/v1/teams", json={"name": "Nt"}, headers=h)
    r = client.get("/api/v1/notifications/", headers=h)
    assert r.status_code == 200
    r2 = client.post("/api/v1/notifications/read-all", headers=h)
    assert r2.status_code == 200
