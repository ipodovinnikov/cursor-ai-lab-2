"""Task CRUD tests (aligned with /api/v1/tasks + project scope)."""


def test_create_task(client, project_context):
    h = project_context["headers"]
    pid = project_context["project_id"]
    response = client.post(
        "/api/v1/tasks",
        headers=h,
        json={
            "project_id": pid,
            "title": "Test Task",
            "description": "Test description",
            "priority": "high",
            "status": "todo",
        },
    )
    assert response.status_code == 201
    assert response.get_json()["task"]["title"] == "Test Task"
    assert response.get_json()["task"]["priority"] == "high"


def test_get_tasks(client, project_context):
    h = project_context["headers"]
    pid = project_context["project_id"]
    client.post(
        "/api/v1/tasks",
        headers=h,
        json={
            "project_id": pid,
            "title": "Task 1",
            "description": "Desc 1",
            "status": "todo",
        },
    )
    client.post(
        "/api/v1/tasks",
        headers=h,
        json={
            "project_id": pid,
            "title": "Task 2",
            "description": "Desc 2",
            "status": "todo",
        },
    )
    response = client.get(f"/api/v1/tasks?project_id={pid}", headers=h)
    assert response.status_code == 200
    tasks = response.get_json()["tasks"]
    assert len(tasks) == 2


def test_unauthorized_task_access(client):
    response = client.get("/api/v1/tasks")
    assert response.status_code == 401
