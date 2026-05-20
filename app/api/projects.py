"""Projects within teams."""

from datetime import datetime

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from app.cache_utils import (
    get_or_set_json,
    invalidate_project_list_cache,
    invalidate_task_list_caches,
    projects_list_cache_key,
)
from app.errors import ApiError
from app.extensions import db
from app.models.project import Project
from app.tasks.workers import recompute_team_project_count_task
from app.schemas.project_schema import (
    project_create_schema,
    project_schema,
    projects_schema,
    project_update_schema,
)
from app.utils.access import (
    can_manage_project,
    current_user_id,
    require_project_access,
    require_team_member,
)

bp = Blueprint("projects", __name__, url_prefix="/projects")


@bp.get("/")
@jwt_required()
def list_projects():
    """
    List projects for a team
    ---
    tags:
      - Projects
    security:
      - Bearer: []
    parameters:
      - name: team_id
        in: query
        type: integer
        required: true
    """
    team_id = request.args.get("team_id", type=int)
    if not team_id:
        raise ApiError(400, "Query parameter team_id is required")
    require_team_member(team_id, current_user_id())

    def _load():
        return projects_schema.dump(
            Project.query.filter_by(team_id=team_id).order_by(Project.name).all()
        )

    rows = get_or_set_json(projects_list_cache_key(team_id), _load)
    return jsonify(projects=rows), 200


@bp.post("/")
@jwt_required()
def create_project():
    """
    Create a project
    ---
    tags:
      - Projects
    security:
      - Bearer: []
    """
    uid = current_user_id()
    payload = request.get_json() or {}
    data = project_create_schema.load(payload)
    require_team_member(data["team_id"], uid)
    project = Project(
        team_id=data["team_id"],
        name=data["name"],
        description=data.get("description"),
        created_by_id=uid,
    )
    db.session.add(project)
    db.session.commit()
    invalidate_project_list_cache(data["team_id"])
    recompute_team_project_count_task.delay(data["team_id"])
    return jsonify(project=project_schema.dump(project)), 201


@bp.get("/<int:project_id>")
@jwt_required()
def get_project(project_id: int):
    """
    Get project by id
    ---
    tags:
      - Projects
    security:
      - Bearer: []
    """
    project = db.session.get(Project, project_id)
    if not project:
        raise ApiError(404, "Project not found")
    require_project_access(project, current_user_id())
    return jsonify(project=project_schema.dump(project)), 200


@bp.patch("/<int:project_id>")
@jwt_required()
def update_project(project_id: int):
    """
    Update project
    ---
    tags:
      - Projects
    security:
      - Bearer: []
    """
    project = db.session.get(Project, project_id)
    if not project:
        raise ApiError(404, "Project not found")
    uid = current_user_id()
    if not can_manage_project(project, uid):
        raise ApiError(403, "Forbidden")
    payload = request.get_json() or {}
    data = project_update_schema.load(payload, partial=True)
    if not data:
        raise ApiError(400, "No fields to update")
    for key, val in data.items():
        setattr(project, key, val)
    project.updated_at = datetime.utcnow()
    db.session.commit()
    invalidate_project_list_cache(project.team_id)
    recompute_team_project_count_task.delay(project.team_id)
    return jsonify(project=project_schema.dump(project)), 200


@bp.delete("/<int:project_id>")
@jwt_required()
def delete_project(project_id: int):
    """
    Delete project
    ---
    tags:
      - Projects
    security:
      - Bearer: []
    """
    project = db.session.get(Project, project_id)
    if not project:
        raise ApiError(404, "Project not found")
    uid = current_user_id()
    if not can_manage_project(project, uid):
        raise ApiError(403, "Forbidden")
    team_id = project.team_id
    pid = project.id
    db.session.delete(project)
    db.session.commit()
    invalidate_task_list_caches(pid)
    invalidate_project_list_cache(team_id)
    recompute_team_project_count_task.delay(team_id)
    return jsonify(message="Project deleted"), 200
