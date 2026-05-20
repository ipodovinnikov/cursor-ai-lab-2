"""Marshmallow schemas."""

from app.schemas.notification_schema import (
    NotificationSchema,
    notification_schema,
    notifications_schema,
)
from app.schemas.project_schema import ProjectSchema, project_schema, projects_schema
from app.schemas.task_schema import TaskSchema, task_schema, tasks_schema
from app.schemas.team_schema import TeamSchema, team_schema, teams_schema
from app.schemas.user_schema import (
    RegisterSchema,
    UserSchema,
    register_schema,
    user_schema,
    users_schema,
)

__all__ = [
    "NotificationSchema",
    "ProjectSchema",
    "RegisterSchema",
    "TaskSchema",
    "TeamSchema",
    "UserSchema",
    "notification_schema",
    "notifications_schema",
    "project_schema",
    "projects_schema",
    "register_schema",
    "task_schema",
    "tasks_schema",
    "team_schema",
    "teams_schema",
    "user_schema",
    "users_schema",
]
