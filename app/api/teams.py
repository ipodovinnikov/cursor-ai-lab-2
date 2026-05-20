"""Team management and collaboration (members, roles)."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from app.cache_utils import (
    get_or_set_json,
    invalidate_project_list_cache,
    invalidate_task_list_caches,
    invalidate_teams_list_for_team,
    invalidate_teams_list_for_user,
    teams_list_cache_key,
)
from app.constants import NOTIFY_MEMBER_ADDED
from app.errors import ApiError
from app.extensions import db
from app.models.project import Project
from app.models.team import Team, TeamMember
from app.models.user import User
from app.schemas.team_schema import (
    add_member_schema,
    team_create_schema,
    team_member_schema,
    team_members_schema,
    team_schema,
    teams_schema,
    team_update_schema,
    update_member_role_schema,
)
from app.services.notifications import push_notification
from app.utils.access import (
    can_delete_team,
    current_user_id,
    require_team_admin,
    require_team_member,
    require_team_owner,
)

bp = Blueprint("teams", __name__, url_prefix="/teams")


@bp.get("/")
@jwt_required()
def list_teams():
    """
    List teams you belong to
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    responses:
      200:
        description: Teams
    """
    uid = current_user_id()

    def _load():
        rows = (
            Team.query.join(TeamMember)
            .filter(TeamMember.user_id == uid)
            .order_by(Team.name)
            .all()
        )
        return teams_schema.dump(rows)

    teams = get_or_set_json(teams_list_cache_key(uid), _load)
    return jsonify(teams=teams), 200


@bp.post("/")
@jwt_required()
def create_team():
    """
    Create a team (you become owner)
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    """
    payload = request.get_json() or {}
    data = team_create_schema.load(payload)
    uid = current_user_id()
    team = Team(
        name=data["name"],
        description=data.get("description"),
        created_by_id=uid,
    )
    db.session.add(team)
    db.session.flush()
    db.session.add(TeamMember(team_id=team.id, user_id=uid, role="owner"))
    db.session.commit()
    invalidate_teams_list_for_user(uid)
    return jsonify(team=team_schema.dump(team)), 201


@bp.get("/<int:team_id>")
@jwt_required()
def get_team(team_id: int):
    """
    Get team by id
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    """
    require_team_member(team_id, current_user_id())
    team = db.session.get(Team, team_id)
    if not team:
        raise ApiError(404, "Team not found")
    return jsonify(team=team_schema.dump(team)), 200


@bp.patch("/<int:team_id>")
@jwt_required()
def update_team(team_id: int):
    """
    Update team (owner or admin)
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    """
    team = db.session.get(Team, team_id)
    if not team:
        raise ApiError(404, "Team not found")
    uid = current_user_id()
    require_team_admin(team_id, uid)
    payload = request.get_json() or {}
    data = team_update_schema.load(payload, partial=True)
    if not data:
        raise ApiError(400, "No fields to update")
    for key, val in data.items():
        setattr(team, key, val)
    db.session.commit()
    invalidate_teams_list_for_team(team_id)
    return jsonify(team=team_schema.dump(team)), 200


@bp.delete("/<int:team_id>")
@jwt_required()
def delete_team(team_id: int):
    """
    Delete team (owner only)
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    """
    team = db.session.get(Team, team_id)
    if not team:
        raise ApiError(404, "Team not found")
    uid = current_user_id()
    if not can_delete_team(team, uid):
        raise ApiError(403, "Only the team owner can delete the team")
    for project in Project.query.filter_by(team_id=team.id).all():
        invalidate_task_list_caches(project.id)
    invalidate_project_list_cache(team.id)
    invalidate_teams_list_for_team(team.id)
    db.session.delete(team)
    db.session.commit()
    return jsonify(message="Team deleted"), 200


@bp.get("/<int:team_id>/members")
@jwt_required()
def list_members(team_id: int):
    """
    List team members
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    """
    require_team_member(team_id, current_user_id())
    members = TeamMember.query.filter_by(team_id=team_id).order_by(TeamMember.joined_at).all()
    return jsonify(members=team_members_schema.dump(members)), 200


@bp.post("/<int:team_id>/members")
@jwt_required()
def add_member(team_id: int):
    """
    Invite/add a user by email (owner or admin)
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    """
    team = db.session.get(Team, team_id)
    if not team:
        raise ApiError(404, "Team not found")
    require_team_admin(team_id, current_user_id())
    payload = request.get_json() or {}
    data = add_member_schema.load(payload)
    user = User.query.filter_by(email=data["email"]).first()
    if not user:
        raise ApiError(404, "User not found")
    if TeamMember.query.filter_by(team_id=team_id, user_id=user.id).first():
        raise ApiError(409, "User is already a member")
    member = TeamMember(team_id=team_id, user_id=user.id, role=data["role"])
    db.session.add(member)
    db.session.commit()
    invalidate_teams_list_for_team(team_id)
    invalidate_teams_list_for_user(user.id)
    push_notification(
        user.id,
        NOTIFY_MEMBER_ADDED,
        "Added to team",
        f"You were added to team '{team.name}'.",
        payload={"team_id": team_id},
    )
    return jsonify(member=team_member_schema.dump(member)), 201


@bp.patch("/<int:team_id>/members/<int:user_id>")
@jwt_required()
def update_member_role(team_id: int, user_id: int):
    """
    Update a member's role (owner only; cannot create another owner here)
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    """
    team = db.session.get(Team, team_id)
    if not team:
        raise ApiError(404, "Team not found")
    require_team_owner(team_id, current_user_id())
    target = TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()
    if not target:
        raise ApiError(404, "Member not found")
    if target.role == "owner":
        raise ApiError(400, "Cannot change the owner's role via this endpoint")
    payload = request.get_json() or {}
    data = update_member_role_schema.load(payload)
    if data["role"] == "owner":
        raise ApiError(400, "Cannot assign owner role")
    target.role = data["role"]
    db.session.commit()
    invalidate_teams_list_for_team(team_id)
    return jsonify(member=team_member_schema.dump(target)), 200


@bp.delete("/<int:team_id>/members/<int:user_id>")
@jwt_required()
def remove_member(team_id: int, user_id: int):
    """
    Remove a member or leave the team
    ---
    tags:
      - Teams
    security:
      - Bearer: []
    """
    team = db.session.get(Team, team_id)
    if not team:
        raise ApiError(404, "Team not found")
    uid = current_user_id()
    target = TeamMember.query.filter_by(team_id=team_id, user_id=user_id).first()
    if not target:
        raise ApiError(404, "Member not found")
    if uid == user_id:
        if target.role == "owner":
            raise ApiError(400, "Owner cannot leave; delete the team or transfer ownership")
        db.session.delete(target)
        db.session.commit()
        invalidate_teams_list_for_user(uid)
        invalidate_teams_list_for_team(team_id)
        return jsonify(message="Left team"), 200
    actor = require_team_admin(team_id, uid)
    if target.role == "owner":
        raise ApiError(400, "Cannot remove the team owner")
    if actor.role == "admin" and target.role == "admin":
        raise ApiError(403, "Admins cannot remove other admins")
    db.session.delete(target)
    db.session.commit()
    invalidate_teams_list_for_user(user_id)
    invalidate_teams_list_for_team(team_id)
    return jsonify(message="Member removed"), 200
