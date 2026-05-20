"""Cache helpers."""

from app.cache_utils import (
    get_or_set_json,
    invalidate_project_list_cache,
    invalidate_task_list_caches,
    invalidate_teams_list_for_user,
    projects_list_cache_key,
    tasks_list_cache_key,
    teams_list_cache_key,
)
from app.extensions import cache


def test_cache_roundtrip(app):
    with app.app_context():
        key = "pytest:manual:key"
        cache.delete(key)
        v = get_or_set_json(key, lambda: {"a": 1})
        assert v == {"a": 1}
        assert cache.get(key) == {"a": 1}
        cache.delete(key)
        assert cache.get(key) is None


def test_teams_cache_key():
    assert "1" in teams_list_cache_key(1)


def test_invalidate_task_lists(app):
    with app.app_context():
        cache.set(tasks_list_cache_key(5, None), [], timeout=60)
        cache.set(tasks_list_cache_key(5, "todo"), [], timeout=60)
        invalidate_task_list_caches(5)
        assert cache.get(tasks_list_cache_key(5, None)) is None
