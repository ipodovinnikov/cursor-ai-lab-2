"""Teams, projects, tasks, comments — including cache invalidation paths."""

from tests.conftest import auth_header, login, register


def _team_project_task(client):
    register(client, "o@test.dev")
    register(client, "m@test.dev")
    tok_o = login(client, "o@test.dev")
    h = auth_header(tok_o)
    r = client.post("/api/v1/teams", json={"name": "T1"}, headers=h)
    assert r.status_code == 201
    team_id = r.get_json()["team"]["id"]
    r2 = client.get("/api/v1/teams", headers=h)
    assert r2.status_code == 200
    r2b = client.get("/api/v1/teams", headers=h)
    assert r2b.status_code == 200
    r3 = client.post(
        "/api/v1/projects",
        json={"team_id": team_id, "name": "P1"},
        headers=h,
    )
    assert r3.status_code == 201
    pid = r3.get_json()["project"]["id"]
    r4 = client.get(f"/api/v1/projects?team_id={team_id}", headers=h)
    assert r4.status_code == 200
    r5 = client.post(
        "/api/v1/tasks",
        json={"project_id": pid, "title": "Do", "status": "todo"},
        headers=h,
    )
    assert r5.status_code == 201
    tid = r5.get_json()["task"]["id"]
    return tok_o, team_id, pid, tid, h


def test_team_project_task_flow(client):
    _team_project_task(client)


def test_list_tasks_filter_and_cache(client):
    _, _, pid, _, h = _team_project_task(client)
    r = client.get(f"/api/v1/tasks?project_id={pid}", headers=h)
    assert r.status_code == 200
    r2 = client.get(f"/api/v1/tasks?project_id={pid}&status=todo", headers=h)
    assert r2.status_code == 200
    assert len(r2.get_json()["tasks"]) >= 1


def test_task_patch_delete(client):
    tok, _, pid, tid, h = _team_project_task(client)
    r = client.patch(
        f"/api/v1/tasks/{tid}",
        json={"status": "in_progress"},
        headers=h,
    )
    assert r.status_code == 200
    r2 = client.get(f"/api/v1/tasks/{tid}", headers=h)
    assert r2.status_code == 200
    r3 = client.delete(f"/api/v1/tasks/{tid}", headers=h)
    assert r3.status_code == 200


def test_task_comment(client):
    _, _, _, tid, h = _team_project_task(client)
    r = client.post(
        f"/api/v1/tasks/{tid}/comments",
        json={"body": "note"},
        headers=h,
    )
    assert r.status_code == 201
    r2 = client.get(f"/api/v1/tasks/{tid}/comments", headers=h)
    assert r2.status_code == 200
    cid = r2.get_json()["comments"][0]["id"]
    r3 = client.delete(f"/api/v1/tasks/{tid}/comments/{cid}", headers=h)
    assert r3.status_code == 200


def test_project_patch_delete(client):
    tok, team_id, pid, _, h = _team_project_task(client)
    r = client.patch(
        f"/api/v1/projects/{pid}",
        json={"name": "P2"},
        headers=h,
    )
    assert r.status_code == 200
    r2 = client.delete(f"/api/v1/projects/{pid}", headers=h)
    assert r.status_code == 200


def test_team_members_and_delete(client):
    register(client, "o2@test.dev")
    register(client, "mem@test.dev")
    tok = login(client, "o2@test.dev")
    h = auth_header(tok)
    r = client.post("/api/v1/teams", json={"name": "Tdel"}, headers=h)
    team_id = r.get_json()["team"]["id"]
    tok_m = login(client, "mem@test.dev")
    hm = auth_header(tok_m)
    client.post(
        f"/api/v1/teams/{team_id}/members",
        json={"email": "mem@test.dev", "role": "member"},
        headers=h,
    )
    r2 = client.get(f"/api/v1/teams/{team_id}/members", headers=h)
    assert r2.status_code == 200
    r3 = client.delete(f"/api/v1/teams/{team_id}", headers=h)
    assert r3.status_code == 200
