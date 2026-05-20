"""Background jobs: aggregates and maintenance."""

from __future__ import annotations

from app.celery_app import celery_app
from app.extensions import cache, db
from app.models.project import Project
from app.models.support_ticket import SupportTicket


@celery_app.task(name="tasks.recompute_team_project_count")
def recompute_team_project_count_task(team_id: int) -> dict:
    """Recompute and cache project counts for a team (useful for dashboards)."""
    count = Project.query.filter_by(team_id=team_id).count()
    key = f"metrics:team:{team_id}:project_count"
    cache.set(key, count, timeout=600)
    return {"team_id": team_id, "project_count": count, "cache_key": key}


@celery_app.task(name="tasks.aggregate_customer_open_tickets")
def aggregate_customer_open_tickets_task(user_id: int) -> dict:
    """Cache how many open pipeline tickets a customer has."""
    open_like = ("new", "open", "pending_customer", "pending_agent")
    n = (
        SupportTicket.query.filter_by(customer_id=user_id)
        .filter(SupportTicket.status.in_(open_like))
        .count()
    )
    key = f"support:user:{user_id}:open_ticket_count"
    cache.set(key, n, timeout=120)
    return {"user_id": user_id, "open_tickets": n, "cache_key": key}
