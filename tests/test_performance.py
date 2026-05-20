"""Lightweight latency smoke tests (thresholds are conservative for CI + SQLite)."""

import time

import pytest

pytestmark = pytest.mark.performance


@pytest.mark.performance
def test_team_list_cached_smoke_throughput(client, auth_headers):
    """Repeated team list calls should stay fast with caching (no hard SLA on absolute ms)."""
    r0 = client.post(
        "/api/v1/teams",
        json={"name": "Perf Team"},
        headers=auth_headers,
    )
    assert r0.status_code == 201

    n = 12
    t0 = time.perf_counter()
    for _ in range(n):
        r = client.get("/api/v1/teams", headers=auth_headers)
        assert r.status_code == 200
    elapsed = time.perf_counter() - t0

    # SQLite + coverage can be slow; this catches gross regressions only.
    assert elapsed < 20.0, f"{n} sequential GET /teams took {elapsed:.2f}s"


@pytest.mark.performance
def test_task_list_under_budget(client, project_context):
    h = project_context["headers"]
    pid = project_context["project_id"]
    for i in range(3):
        c = client.post(
            "/api/v1/tasks",
            headers=h,
            json={"project_id": pid, "title": f"T{i}", "status": "todo"},
        )
        assert c.status_code == 201

    t0 = time.perf_counter()
    for _ in range(12):
        r = client.get(f"/api/v1/tasks?project_id={pid}", headers=h)
        assert r.status_code == 200
    elapsed = time.perf_counter() - t0
    assert elapsed < 20.0, f"12 task list requests took {elapsed:.2f}s"
