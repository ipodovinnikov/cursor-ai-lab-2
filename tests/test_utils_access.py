"""Task management authorization helpers."""

import uuid

import pytest

from app.errors import ApiError
from app.extensions import db
from app.models.project import Project
from app.models.task import Task
from app.models.team import Team, TeamMember
from app.models.user import User
from app.utils.access import (
    can_delete_team,
    can_edit_task,
    can_manage_project,
    can_manage_team,
    get_membership,
    get_project_or_404,
    get_task_or_404,
    require_project_access,
    require_task_access,
    require_team_admin,
    require_team_member,
    require_team_owner,
)


def _seed(app):
    with app.app_context():
        e = f"u{uuid.uuid4().hex[:10]}@test.dev"
        u = User(email=e, password_hash="h", role="customer")
        db.session.add(u)
        db.session.flush()
        t = Team(name="T", created_by_id=u.id)
        db.session.add(t)
        db.session.flush()
        db.session.add(TeamMember(team_id=t.id, user_id=u.id, role="owner"))
        p = Project(team_id=t.id, name="P", created_by_id=u.id)
        db.session.add(p)
        db.session.flush()
        task = Task(
            project_id=p.id,
            title="t",
            status="todo",
            priority="medium",
            created_by_id=u.id,
        )
        db.session.add(task)
        db.session.commit()
        return u.id, t.id, p.id, task.id


def _seed_with_member(app, member_role="member"):
    """Owner + second user on same team; project created by owner."""
    with app.app_context():
        e1 = f"a{uuid.uuid4().hex[:10]}@test.dev"
        e2 = f"b{uuid.uuid4().hex[:10]}@test.dev"
        owner = User(email=e1, password_hash="h", role="customer")
        member = User(email=e2, password_hash="h", role="customer")
        db.session.add_all([owner, member])
        db.session.flush()
        team = Team(name="Team", created_by_id=owner.id)
        db.session.add(team)
        db.session.flush()
        db.session.add(
            TeamMember(team_id=team.id, user_id=owner.id, role="owner"),
        )
        db.session.add(
            TeamMember(team_id=team.id, user_id=member.id, role=member_role),
        )
        proj = Project(team_id=team.id, name="Proj", created_by_id=owner.id)
        db.session.add(proj)
        db.session.flush()
        task = Task(
            project_id=proj.id,
            title="task",
            status="todo",
            priority="low",
            created_by_id=owner.id,
            assignee_id=member.id,
        )
        db.session.add(task)
        db.session.commit()
        return owner.id, member.id, team.id, proj.id, task.id


def test_get_membership_and_require(app):
    uid, team_id, _, _ = _seed(app)
    with app.app_context():
        assert get_membership(team_id, uid) is not None
        require_team_member(team_id, uid)


def test_can_edit_task_owner_flow(app):
    uid, team_id, pid, tid = _seed(app)
    with app.app_context():
        task = db.session.get(Task, tid)
        assert can_edit_task(task, uid) is True


def test_require_team_member_forbidden(app):
    uid, team_id, _, _ = _seed(app)
    with app.app_context():
        with pytest.raises(ApiError) as exc:
            require_team_member(team_id, uid + 99999)
        assert exc.value.status_code == 403


def test_require_team_admin_and_owner(app):
    owner_id, member_id, team_id, _, _ = _seed_with_member(app, "member")
    with app.app_context():
        require_team_admin(team_id, owner_id)
        require_team_owner(team_id, owner_id)
        with pytest.raises(ApiError) as exc:
            require_team_admin(team_id, member_id)
        assert exc.value.status_code == 403
        with pytest.raises(ApiError) as exc2:
            require_team_owner(team_id, member_id)
        assert exc2.value.status_code == 403


def test_get_project_task_or_404(app):
    _, _, _, pid, tid = _seed_with_member(app)
    with app.app_context():
        assert get_project_or_404(pid).id == pid
        with pytest.raises(ApiError) as exc:
            get_project_or_404(pid + 99999)
        assert exc.value.status_code == 404
        assert get_task_or_404(tid).id == tid
        with pytest.raises(ApiError) as exc2:
            get_task_or_404(tid + 99999)
        assert exc2.value.status_code == 404


def test_require_project_and_task_access(app):
    owner_id, member_id, team_id, pid, tid = _seed_with_member(app)
    with app.app_context():
        proj = get_project_or_404(pid)
        task = get_task_or_404(tid)
        m = require_project_access(proj, member_id)
        assert m.user_id == member_id
        m2 = require_task_access(task, owner_id)
        assert m2.user_id == owner_id


def test_can_manage_project_and_team_flags(app):
    owner_id, member_id, team_id, pid, tid = _seed_with_member(app, "member")
    with app.app_context():
        proj = get_project_or_404(pid)
        team = db.session.get(Team, team_id)
        task = get_task_or_404(tid)
        assert can_manage_project(proj, owner_id) is True
        assert can_manage_project(proj, member_id) is False
        assert can_manage_team(team, owner_id) is True
        assert can_manage_team(team, member_id) is False
        assert can_delete_team(team, owner_id) is True
        assert can_delete_team(team, member_id) is False
        assert can_edit_task(task, member_id) is True  # assignee


def test_member_can_manage_own_project(app):
    """Member who created the project can manage it without admin role."""
    with app.app_context():
        e1 = f"m1{uuid.uuid4().hex[:8]}@t.dev"
        e2 = f"m2{uuid.uuid4().hex[:8]}@t.dev"
        u1 = User(email=e1, password_hash="h", role="customer")
        u2 = User(email=e2, password_hash="h", role="customer")
        db.session.add_all([u1, u2])
        db.session.flush()
        team = Team(name="T2", created_by_id=u1.id)
        db.session.add(team)
        db.session.flush()
        db.session.add_all(
            [
                TeamMember(team_id=team.id, user_id=u1.id, role="owner"),
                TeamMember(team_id=team.id, user_id=u2.id, role="member"),
            ]
        )
        proj = Project(team_id=team.id, name="ByMember", created_by_id=u2.id)
        db.session.add(proj)
        db.session.commit()
        assert can_manage_project(proj, u2.id) is True


def test_team_admin_can_manage_project(app):
    owner_id, admin_id, team_id, pid, _ = _seed_with_member(app, "admin")
    with app.app_context():
        proj = get_project_or_404(pid)
        assert can_manage_project(proj, admin_id) is True
        assert can_manage_team(db.session.get(Team, team_id), admin_id) is True
