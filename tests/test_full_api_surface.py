"""Broad API coverage for task management, support, and admin paths."""

import uuid

from app.extensions import db
from app.models.user import User
from tests.conftest import auth_header, login, register


def _promote(app, email: str, role: str):
    with app.app_context():
        u = User.query.filter_by(email=email).first()
        assert u is not None
        u.role = role
        db.session.commit()


def _uid(app, email: str) -> int:
    with app.app_context():
        return User.query.filter_by(email=email).first().id


def test_teams_crud_and_members_flow(client, app):
    register(client, "tm1@test.dev")
    register(client, "tm2@test.dev")
    t1 = login(client, "tm1@test.dev")
    h1 = auth_header(t1)
    r = client.post("/api/v1/teams", json={"name": "TeamX", "description": "d"}, headers=h1)
    assert r.status_code == 201
    team_id = r.get_json()["team"]["id"]
    assert client.get("/api/v1/teams", headers=h1).status_code == 200
    assert client.get(f"/api/v1/teams/{team_id}", headers=h1).status_code == 200
    r2 = client.patch(
        f"/api/v1/teams/{team_id}",
        json={"name": "TeamY"},
        headers=h1,
    )
    assert r2.status_code == 200
    t2 = login(client, "tm2@test.dev")
    h2 = auth_header(t2)
    r3 = client.post(
        f"/api/v1/teams/{team_id}/members",
        json={"email": "tm2@test.dev", "role": "member"},
        headers=h1,
    )
    assert r3.status_code == 201
    assert client.get(f"/api/v1/teams/{team_id}/members", headers=h1).status_code == 200
    r4 = client.post(
        f"/api/v1/teams/{team_id}/members",
        json={"email": "tm2@test.dev", "role": "member"},
        headers=h1,
    )
    assert r4.status_code == 409
    uid2 = _uid(app, "tm2@test.dev")
    r5 = client.patch(
        f"/api/v1/teams/{team_id}/members/{uid2}",
        json={"role": "admin"},
        headers=h1,
    )
    assert r5.status_code == 200
    r6 = client.delete(f"/api/v1/teams/{team_id}/members/{uid2}", headers=h1)
    assert r6.status_code == 200


def test_member_leave_team(client, app):
    register(client, "lv1@test.dev")
    register(client, "lv2@test.dev")
    a = login(client, "lv1@test.dev")
    ha = auth_header(a)
    tid = client.post("/api/v1/teams", json={"name": "LVT"}, headers=ha).get_json()["team"]["id"]
    b = _uid(app, "lv2@test.dev")
    client.post(
        f"/api/v1/teams/{tid}/members",
        json={"email": "lv2@test.dev", "role": "member"},
        headers=ha,
    )
    tb = login(client, "lv2@test.dev")
    hb = auth_header(tb)
    assert client.delete(f"/api/v1/teams/{tid}/members/{b}", headers=hb).status_code == 200


def test_owner_cannot_leave_without_delete(client, app):
    register(client, "own@test.dev")
    tok = login(client, "own@test.dev")
    h = auth_header(tok)
    uid = _uid(app, "own@test.dev")
    tid = client.post("/api/v1/teams", json={"name": "O"}, headers=h).get_json()["team"]["id"]
    r = client.delete(f"/api/v1/teams/{tid}/members/{uid}", headers=h)
    assert r.status_code == 400


def test_projects_and_tasks_extended(client, app):
    register(client, "pe@test.dev")
    tok = login(client, "pe@test.dev")
    h = auth_header(tok)
    team_id = client.post("/api/v1/teams", json={"name": "PE"}, headers=h).get_json()["team"]["id"]
    pid = client.post(
        "/api/v1/projects",
        json={"team_id": team_id, "name": "P", "description": "x"},
        headers=h,
    ).get_json()["project"]["id"]
    assert client.get(f"/api/v1/projects/{pid}", headers=h).status_code == 200
    assert client.get(f"/api/v1/projects?team_id={team_id}", headers=h).status_code == 200
    tid = client.post(
        "/api/v1/tasks",
        json={"project_id": pid, "title": "T", "description": "d", "status": "todo"},
        headers=h,
    ).get_json()["task"]["id"]
    assert client.get(f"/api/v1/tasks/{tid}", headers=h).status_code == 200
    assert client.patch(f"/api/v1/tasks/{tid}", json={"priority": "high"}, headers=h).status_code == 200


def test_notifications_mark_read(client, app):
    register(client, "nr@test.dev")
    tok = login(client, "nr@test.dev")
    h = auth_header(tok)
    from app.services.notifications import push_notification

    with app.app_context():
        uid = User.query.filter_by(email="nr@test.dev").first().id
        n = push_notification(uid, "t", "ti", "m", payload={"a": 1})
        nid = n.id
    r = client.patch(
        f"/api/v1/notifications/{nid}",
        json={"read": True},
        headers=h,
    )
    assert r.status_code == 200
    assert client.get("/api/v1/notifications/?unread_only=true", headers=h).status_code == 200


def test_support_customer_close_and_staff(client, app):
    register(client, "cust1@test.dev")
    register(client, "ag1@test.dev")
    _promote(app, "ag1@test.dev", "agent")
    tc = login(client, "cust1@test.dev")
    hc = auth_header(tc)
    ta = login(client, "ag1@test.dev")
    ha = auth_header(ta)
    tid = client.post(
        "/api/v1/support/tickets",
        json={
            "subject": "Subj here",
            "description": "Long enough description text for validation",
            "category": "billing",
            "priority": "normal",
        },
        headers=hc,
    ).get_json()["ticket"]["id"]
    client.post(f"/api/v1/support/tickets/{tid}/assign", json={}, headers=ha)
    client.patch(f"/api/v1/support/tickets/{tid}", json={"status": "resolved"}, headers=ha)
    r = client.patch(f"/api/v1/support/tickets/{tid}", json={"status": "closed"}, headers=hc)
    assert r.status_code == 200


def test_support_internal_note_and_customer_cannot_see(client, app):
    register(client, "ci1@test.dev")
    register(client, "ci2@test.dev")
    _promote(app, "ci2@test.dev", "agent")
    tc = login(client, "ci1@test.dev")
    hc = auth_header(tc)
    ta = login(client, "ci2@test.dev")
    ha = auth_header(ta)
    tid = client.post(
        "/api/v1/support/tickets",
        json={
            "subject": "Another subj",
            "description": "Another long description for the body field",
            "category": "account",
            "priority": "high",
        },
        headers=hc,
    ).get_json()["ticket"]["id"]
    client.post(f"/api/v1/support/tickets/{tid}/assign", json={}, headers=ha)
    client.post(
        f"/api/v1/support/tickets/{tid}/messages",
        json={"body": "secret", "is_internal": True},
        headers=ha,
    )
    body = client.get(f"/api/v1/support/tickets/{tid}", headers=hc).get_json()
    assert body["ticket"]["messages"] == []


def test_support_admin_endpoints(client, app):
    register(client, "adm1@test.dev")
    register(client, "adm2@test.dev")
    _promote(app, "adm1@test.dev", "admin")
    a1 = login(client, "adm1@test.dev")
    h1 = auth_header(a1)
    u2 = _uid(app, "adm2@test.dev")
    assert client.get("/api/v1/support/admin/metrics", headers=h1).status_code == 200
    assert client.get("/api/v1/support/admin/users", headers=h1).status_code == 200
    r = client.patch(
        f"/api/v1/support/admin/users/{u2}/role",
        json={"role": "agent"},
        headers=h1,
    )
    assert r.status_code == 200


def test_support_admin_on_behalf_create(client, app):
    register(client, "adm3@test.dev")
    register(client, "cust3@test.dev")
    _promote(app, "adm3@test.dev", "admin")
    uid = _uid(app, "cust3@test.dev")
    h = auth_header(login(client, "adm3@test.dev"))
    r = client.post(
        "/api/v1/support/tickets",
        json={
            "subject": "On behalf",
            "description": "Enough chars in description for marshmallow validation",
            "category": "technical",
            "customer_id": uid,
        },
        headers=h,
    )
    assert r.status_code == 201


def test_support_agent_cannot_create_without_customer_id(client, app):
    register(client, "agonly@test.dev")
    _promote(app, "agonly@test.dev", "agent")
    h = auth_header(login(client, "agonly@test.dev"))
    r = client.post(
        "/api/v1/support/tickets",
        json={
            "subject": "Nope",
            "description": "Description long enough for the validator here",
            "category": "general",
        },
        headers=h,
    )
    assert r.status_code == 403


def test_cache_utils_invalidate_project_and_team(app):
    from app.cache_utils import (
        invalidate_project_list_cache,
        invalidate_teams_list_for_team,
    )

    with app.app_context():
        invalidate_project_list_cache(99)
        invalidate_teams_list_for_team(99)


def test_support_service_create_and_sanitize(app):
    from app.models.user import User
    from app.support.service import create_ticket

    with app.app_context():
        u = User(email=f"{uuid.uuid4().hex}@t.dev", password_hash="x", role="customer")
        db.session.add(u)
        db.session.commit()
        t = create_ticket(
            customer=u,
            subject="abc",
            description="1234567890",
            category="general",
            priority="low",
        )
        db.session.commit()
        assert t.ticket_number
