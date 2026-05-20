"""Redis-backed list caching helpers for task management reads."""

from __future__ import annotations

from typing import Any, Callable, List, Optional, TypeVar

from flask import current_app

from app.constants import TASK_STATUSES
from app.extensions import cache, db
from app.models.team import TeamMember

T = TypeVar("T")


def teams_list_cache_key(user_id: int) -> str:
    return f"v1:teams:list:{user_id}"


def projects_list_cache_key(team_id: int) -> str:
    return f"v1:projects:list:{team_id}"


def tasks_list_cache_key(project_id: int, status: Optional[str]) -> str:
    s = status or "*"
    return f"v1:tasks:list:{project_id}:status:{s}"


def cache_timeout() -> int:
    try:
        return int(current_app.config.get("CACHE_DEFAULT_TIMEOUT", 300))
    except RuntimeError:
        return 300


def get_or_set_json(key: str, factory: Callable[[], T], timeout: Optional[int] = None) -> T:
    """Get JSON-serializable value from cache or build and store."""
    ttl = timeout if timeout is not None else cache_timeout()
    data = cache.get(key)
    if data is not None:
        return data  # type: ignore[return-value]
    built = factory()
    cache.set(key, built, timeout=ttl)
    return built


def invalidate_teams_list_for_user(user_id: int) -> None:
    cache.delete(teams_list_cache_key(user_id))


def invalidate_teams_list_for_team(team_id: int) -> None:
    user_ids = (
        db.session.query(TeamMember.user_id).filter(TeamMember.team_id == team_id).all()
    )
    for (uid,) in user_ids:
        invalidate_teams_list_for_user(uid)


def invalidate_project_list_cache(team_id: int) -> None:
    cache.delete(projects_list_cache_key(team_id))


def invalidate_task_list_caches(project_id: int) -> None:
    keys: List[str] = [tasks_list_cache_key(project_id, None)]
    for st in TASK_STATUSES:
        keys.append(tasks_list_cache_key(project_id, st))
    for k in keys:
        cache.delete(k)
