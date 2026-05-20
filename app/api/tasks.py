"""Tasks and task comments."""

from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy import nullslast

from app.cache_utils import (
    get_or_set_json,
    invalidate_task_list_caches,
    tasks_list_cache_key,
)
from app.constants import NOTIFY_COMMENT_ADDED, NOTIFY_TASK_ASSIGNED, NOTIFY_TASK_UPDATED
from app.errors import ApiError
from app.extensions import db
from app.models.project import Project
from app.models.task import Task, TaskComment
from app.schemas.task_schema import (
    task_comment_create_schema,
    task_comment_schema,
    task_comments_schema,
    task_create_schema,
    task_schema,
    tasks_schema,
    task_update_schema,
)
from app.services.notifications import push_notification
from app.utils.access import (
    can_edit_task,
    can_manage_project,
    current_user_id,
    get_membership,
    require_project_access,
    require_task_access,
)

bp = Blueprint("tasks", __name__, url_prefix="/tasks")


def _validate_assignee(team_id: int, assignee_id) -> None:
    if assignee_id is None:
        return
    if not get_membership(team_id, assignee_id):
        raise ApiError(400, "Assignee must be a member of the project's team")


def _notify_assigned(task: Task, actor_id: int) -> None:
    if task.assignee_id and task.assignee_id != actor_id:
        push_notification(
            task.assignee_id,
            NOTIFY_TASK_ASSIGNED,
            "Task assigned",
            f"You were assigned to '{task.title}'.",
            payload={"task_id": task.id, "project_id": task.project_id},
        )


def _notify_task_updated(task: Task, actor_id: int) -> None:
    targets = {task.assignee_id, task.created_by_id}
    targets.discard(None)
    targets.discard(actor_id)
    for uid in targets:
        push_notification(
            uid,
            NOTIFY_TASK_UPDATED,
            "Task updated",
            f"Task '{task.title}' was updated.",
            payload={"task_id": task.id, "project_id": task.project_id},
        )


def _notify_new_comment(task: Task, comment: TaskComment, actor_id: int) -> None:
    targets = {task.assignee_id, task.created_by_id}
    targets.discard(None)
    targets.discard(actor_id)
    for uid in targets:
        push_notification(
            uid,
            NOTIFY_COMMENT_ADDED,
            "New comment on task",
            f"On '{task.title}': {comment.body[:200]}",
            payload={"task_id": task.id, "comment_id": comment.id},
        )


def _can_delete_comment(comment: TaskComment, user_id: int) -> bool:
    if comment.user_id == user_id:
        return True
    task = comment.task
    if can_manage_project(task.project, user_id):
        return True
    m = get_membership(task.project.team_id, user_id)
    return bool(m and m.role in ("owner", "admin"))


@bp.get("/")
@jwt_required()
def list_tasks():
    """
    List tasks for a project
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    parameters:
      - name: project_id
        in: query
        type: integer
        required: true
      - name: status
        in: query
        type: string
        required: false
    """
    project_id = request.args.get("project_id", type=int)
    if not project_id:
        raise ApiError(400, "Query parameter project_id is required")
    project = db.session.get(Project, project_id)
    if not project:
        raise ApiError(404, "Project not found")
    require_project_access(project, current_user_id())
    status = request.args.get("status")

    def _load():
        q = Task.query.filter_by(project_id=project_id)
        if status:
            q = q.filter_by(status=status)
        rows = q.order_by(nullslast(Task.due_date), Task.id).all()
        return tasks_schema.dump(rows)

    payload = get_or_set_json(tasks_list_cache_key(project_id, status), _load)
    return jsonify(tasks=payload), 200


@bp.post("/")
@jwt_required()
def create_task():
    """
    Create a task
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    """
    uid = current_user_id()
    payload = request.get_json() or {}
    data = task_create_schema.load(payload)
    project = db.session.get(Project, data["project_id"])
    if not project:
        raise ApiError(404, "Project not found")
    require_project_access(project, uid)
    _validate_assignee(project.team_id, data.get("assignee_id"))
    task = Task(
        project_id=data["project_id"],
        title=data["title"],
        description=data.get("description"),
        status=data.get("status", "todo"),
        priority=data.get("priority", "medium"),
        due_date=data.get("due_date"),
        assignee_id=data.get("assignee_id"),
        created_by_id=uid,
    )
    db.session.add(task)
    db.session.commit()
    invalidate_task_list_caches(data["project_id"])
    _notify_assigned(task, uid)
    return jsonify(task=task_schema.dump(task)), 201


@bp.get("/<int:task_id>")
@jwt_required()
def get_task(task_id: int):
    """
    Get task by id
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    """
    task = db.session.get(Task, task_id)
    if not task:
        raise ApiError(404, "Task not found")
    require_task_access(task, current_user_id())
    return jsonify(task=task_schema.dump(task)), 200


@bp.patch("/<int:task_id>")
@jwt_required()
def update_task(task_id: int):
    """
    Update a task
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    """
    task = db.session.get(Task, task_id)
    if not task:
        raise ApiError(404, "Task not found")
    uid = current_user_id()
    if not can_edit_task(task, uid):
        raise ApiError(403, "Forbidden")
    payload = request.get_json() or {}
    data = task_update_schema.load(payload, partial=True)
    if not data:
        raise ApiError(400, "No fields to update")
    prev_assignee = task.assignee_id
    team_id = task.project.team_id
    if "assignee_id" in data:
        _validate_assignee(team_id, data.get("assignee_id"))
    for key, val in data.items():
        setattr(task, key, val)
    task.updated_at = datetime.utcnow()
    db.session.commit()
    invalidate_task_list_caches(task.project_id)
    if "assignee_id" in data and task.assignee_id != prev_assignee:
        _notify_assigned(task, uid)
    _notify_task_updated(task, uid)
    return jsonify(task=task_schema.dump(task)), 200


@bp.delete("/<int:task_id>")
@jwt_required()
def delete_task(task_id: int):
    """
    Delete a task
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    """
    task = db.session.get(Task, task_id)
    if not task:
        raise ApiError(404, "Task not found")
    uid = current_user_id()
    if not can_edit_task(task, uid):
        raise ApiError(403, "Forbidden")
    pid = task.project_id
    db.session.delete(task)
    db.session.commit()
    invalidate_task_list_caches(pid)
    return jsonify(message="Task deleted"), 200


@bp.get("/<int:task_id>/comments")
@jwt_required()
def list_comments(task_id: int):
    """
    List comments on a task
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    """
    task = db.session.get(Task, task_id)
    if not task:
        raise ApiError(404, "Task not found")
    require_task_access(task, current_user_id())
    rows = (
        TaskComment.query.filter_by(task_id=task_id).order_by(TaskComment.created_at).all()
    )
    return jsonify(comments=task_comments_schema.dump(rows)), 200


@bp.post("/<int:task_id>/comments")
@jwt_required()
def add_comment(task_id: int):
    """
    Add a comment to a task
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    """
    task = db.session.get(Task, task_id)
    if not task:
        raise ApiError(404, "Task not found")
    uid = current_user_id()
    require_task_access(task, uid)
    payload = request.get_json() or {}
    data = task_comment_create_schema.load(payload)
    comment = TaskComment(task_id=task_id, user_id=uid, body=data["body"])
    db.session.add(comment)
    db.session.commit()
    _notify_new_comment(task, comment, uid)
    return jsonify(comment=task_comment_schema.dump(comment)), 201


@bp.delete("/<int:task_id>/comments/<int:comment_id>")
@jwt_required()
def delete_comment(task_id: int, comment_id: int):
    """
    Delete a comment
    ---
    tags:
      - Tasks
    security:
      - Bearer: []
    """
    task = db.session.get(Task, task_id)
    if not task:
        raise ApiError(404, "Task not found")
    require_task_access(task, current_user_id())
    comment = db.session.get(TaskComment, comment_id)
    if not comment or comment.task_id != task_id:
        raise ApiError(404, "Comment not found")
    uid = current_user_id()
    if not _can_delete_comment(comment, uid):
        raise ApiError(403, "Forbidden")
    db.session.delete(comment)
    db.session.commit()
    return jsonify(message="Comment deleted"), 200
