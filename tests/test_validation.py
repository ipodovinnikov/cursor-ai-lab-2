"""Request validation against live API endpoints."""


def test_invalid_task_data(client, project_context):
    h = project_context["headers"]
    pid = project_context["project_id"]
    response = client.post(
        "/api/v1/tasks",
        headers=h,
        json={"project_id": pid, "title": ""},
    )
    assert response.status_code == 400
    body = response.get_json()
    assert "errors" in body or "message" in body
