"""Celery background tasks (eager mode in tests)."""

from tests.conftest import auth_header, login, register


def test_recompute_team_project_count_task(app, client):
    register(client, "cel@test.dev")
    tok = login(client, "cel@test.dev")
    h = auth_header(tok)
    r = client.post("/api/v1/teams", json={"name": "CelTeam"}, headers=h)
    team_id = r.get_json()["team"]["id"]
    from app.tasks.workers import recompute_team_project_count_task

    with app.app_context():
        out = recompute_team_project_count_task.apply(args=(team_id,)).get()
    assert out["project_count"] == 0
    client.post("/api/v1/projects", json={"team_id": team_id, "name": "P"}, headers=h)
    with app.app_context():
        out2 = recompute_team_project_count_task.apply(args=(team_id,)).get()
    assert out2["project_count"] == 1


def test_aggregate_customer_open_tickets_task(app, client):
    register(client, "supcust@test.dev")
    tok = login(client, "supcust@test.dev")
    h = auth_header(tok)
    client.post(
        "/api/v1/support/tickets",
        json={
            "subject": "Need help",
            "description": "Something is wrong here please",
            "category": "technical",
            "priority": "normal",
        },
        headers=h,
    )
    from app.models.user import User
    from app.tasks.workers import aggregate_customer_open_tickets_task

    with app.app_context():
        uid = User.query.filter_by(email="supcust@test.dev").first().id
        out = aggregate_customer_open_tickets_task.apply(args=(uid,)).get()
    assert out["open_tickets"] >= 1
