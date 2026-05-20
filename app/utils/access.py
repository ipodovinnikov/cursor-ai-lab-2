"""Authorization helpers for teams, projects, and tasks."""

from typing import Optional

from flask_jwt_extended import get_jwt_identity

from app.errors import ApiError
from app.extensions import db
from app.models.project import Project
from app.models.task import Task
from app.models.team import Team, TeamMember


def current_user_id() -> int:
    return int(get_jwt_identity())


def get_membership(team_id: int, user_id: int) -> Optional[TeamMember]:
    return TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()


def require_team_member(team_id: int, user_id: int) -> TeamMember:
    m = get_membership(team_id, user_id)
    if not m:
        raise ApiError(403, "You are not a member of this team")
    return m


def require_team_admin(team_id: int, user_id: int) -> TeamMember:
    m = require_team_member(team_id, user_id)
    if m.role not in ("owner", "admin"):
        raise ApiError(403, "Team admin privileges required")
    return m


def require_team_owner(team_id: int, user_id: int) -> TeamMember:
    m = require_team_member(team_id, user_id)
    if m.role != "owner":
        raise ApiError(403, "Team owner privileges required")
    return m


def get_project_or_404(project_id: int) -> Project:
    project = db.session.get(Project, project_id)
    if not project:
        raise ApiError(404, "Project not found")
    return project


def require_project_access(project: Project, user_id: int) -> TeamMember:
    return require_team_member(project.team_id, user_id)


def get_task_or_404(task_id: int) -> Task:
    task = db.session.get(Task, task_id)
    if not task:
        raise ApiError(404, "Task not found")
    return task


def require_task_access(task: Task, user_id: int) -> TeamMember:
    return require_project_access(task.project, user_id)


def can_manage_project(project: Project, user_id: int) -> bool:
    m = get_membership(project.team_id, user_id)
    if not m:
        return False
    if m.role in ("owner", "admin"):
        return True
    return project.created_by_id == user_id


def can_manage_team(team: Team, user_id: int) -> bool:
    m = get_membership(team.id, user_id)
    return bool(m and m.role in ("owner", "admin"))


def can_delete_team(team: Team, user_id: int) -> bool:
    m = get_membership(team.id, user_id)
    return bool(m and m.role == "owner")


def can_edit_task(task: Task, user_id: int) -> bool:
    m = get_membership(task.project.team_id, user_id)
    if not m:
        return False
    if m.role in ("owner", "admin"):
        return True
    return task.created_by_id == user_id or task.assignee_id == user_id
