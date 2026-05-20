"""Customer support tickets: creation, assignment, status, messages, admin dashboard."""

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import jwt_required

from app.errors import ApiError
from app.extensions import db, limiter
from app.models.support_ticket import SupportTicket
from app.models.user import User
from app.schemas.support_schema import (
    admin_user_role_schema,
    serialize_events,
    serialize_messages,
    support_ticket_detail_schema,
    support_ticket_list_schema,
    ticket_assign_schema,
    ticket_create_schema,
    ticket_message_create_schema,
    ticket_message_schema,
    ticket_update_schema,
)
from app.schemas.user_schema import user_public_schema, user_schema
from app.support.access import (
    assert_ticket_visible,
    get_ticket_or_404,
    load_user,
    require_admin,
    validate_role,
)
from app.support.service import (
    add_message,
    admin_metrics,
    assign_ticket,
    create_ticket,
    customer_close_resolved,
    update_ticket_fields,
)

bp = Blueprint("support", __name__, url_prefix="/support")


def _ticket_create_limit() -> str:
    return current_app.config.get("SUPPORT_RATELIMIT_TICKETS", "20/minute")


def _message_create_limit() -> str:
    return current_app.config.get("SUPPORT_RATELIMIT_MESSAGES", "60/minute")


def _pagination():
    page = request.args.get("page", 1, type=int) or 1
    per_page = request.args.get("per_page", 20, type=int) or 20
    page = max(1, page)
    per_page = min(100, max(1, per_page))
    return page, per_page


def _dump_ticket_public(ticket: SupportTicket, viewer) -> dict:
    data = support_ticket_detail_schema.dump(ticket)
    data["customer"] = user_public_schema.dump(ticket.customer)
    data["assignee"] = (
        user_public_schema.dump(ticket.assignee) if ticket.assignee else None
    )
    data["messages"] = serialize_messages(ticket, viewer.role)
    return data


@bp.post("/tickets")
@jwt_required()
@limiter.limit(_ticket_create_limit)
def create_ticket_view():
    """
    Create a support ticket (customers; admins may set customer_id)
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    actor = load_user()
    payload = request.get_json() or {}
    data = ticket_create_schema.load(payload)
    customer_id = data.get("customer_id")
    if customer_id is not None:
        if actor.role != "admin":
            raise ApiError(403, "Only admins may create tickets on behalf of another customer")
        customer = db.session.get(User, customer_id)
        if not customer or customer.role != "customer":
            raise ApiError(400, "customer_id must reference a customer user")
    else:
        if actor.role != "customer":
            raise ApiError(403, "Only customers may create tickets without customer_id")
        customer = actor
    ticket = create_ticket(
        customer=customer,
        subject=data["subject"],
        description=data["description"],
        category=data["category"],
        priority=data["priority"],
    )
    db.session.commit()
    return jsonify(ticket=_dump_ticket_public(ticket, actor)), 201


@bp.get("/tickets")
@jwt_required()
def list_tickets():
    """
    List tickets (customers: own only; staff: filters)
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    user = load_user()
    page, per_page = _pagination()
    q = SupportTicket.query
    if user.role == "customer":
        q = q.filter(SupportTicket.customer_id == user.id)
    else:
        status = request.args.get("status")
        priority = request.args.get("priority")
        mine = request.args.get("mine", "").lower() in ("1", "true", "yes")
        unassigned = request.args.get("unassigned", "").lower() in ("1", "true", "yes")
        customer_id = request.args.get("customer_id", type=int)
        if status:
            q = q.filter(SupportTicket.status == status)
        if priority:
            q = q.filter(SupportTicket.priority == priority)
        if mine:
            q = q.filter(SupportTicket.assignee_id == user.id)
        if unassigned:
            q = q.filter(SupportTicket.assignee_id.is_(None))
        if customer_id:
            if user.role != "admin":
                raise ApiError(403, "Only admins may filter by customer_id")
            q = q.filter(SupportTicket.customer_id == customer_id)
    q = q.order_by(SupportTicket.created_at.desc())
    total = q.count()
    rows = q.offset((page - 1) * per_page).limit(per_page).all()
    return (
        jsonify(
            tickets=support_ticket_list_schema.dump(rows),
            total=total,
            page=page,
            per_page=per_page,
        ),
        200,
    )


@bp.get("/tickets/<int:ticket_id>")
@jwt_required()
def get_ticket(ticket_id: int):
    """
    Ticket detail with threaded messages (internal notes hidden from customers)
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    user = load_user()
    ticket = get_ticket_or_404(ticket_id)
    assert_ticket_visible(ticket, user)
    data = _dump_ticket_public(ticket, user)
    include_events = request.args.get("include_events", "").lower() in ("1", "true", "yes")
    if include_events:
        if user.role not in ("agent", "admin"):
            raise ApiError(403, "Only staff may include audit events")
        evs = sorted(ticket.events, key=lambda e: e.created_at, reverse=True)
        data["events"] = serialize_events(evs)
    return jsonify(ticket=data), 200


@bp.patch("/tickets/<int:ticket_id>")
@jwt_required()
def patch_ticket(ticket_id: int):
    """
    Update ticket fields (staff) or customer close from resolved
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    actor = load_user()
    ticket = get_ticket_or_404(ticket_id)
    assert_ticket_visible(ticket, actor)
    payload = request.get_json() or {}
    if actor.role == "customer":
        if set(payload.keys()) != {"status"}:
            raise ApiError(400, "Customers may only submit {'status': 'closed'} to close resolved tickets")
        if payload.get("status") != "closed":
            raise ApiError(400, "Customers may only set status to closed")
        customer_close_resolved(ticket, actor, "closed")
        db.session.commit()
        return jsonify(ticket=_dump_ticket_public(ticket, actor)), 200
    data = ticket_update_schema.load(payload, partial=True)
    if not data:
        raise ApiError(400, "No fields to update")
    update_ticket_fields(
        ticket=ticket,
        actor=actor,
        status=data.get("status"),
        priority=data.get("priority"),
        category=data.get("category"),
        subject=data.get("subject"),
    )
    db.session.commit()
    return jsonify(ticket=_dump_ticket_public(ticket, actor)), 200


@bp.post("/tickets/<int:ticket_id>/messages")
@jwt_required()
@limiter.limit(_message_create_limit)
def post_message(ticket_id: int):
    """
    Add a public reply or internal staff note
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    actor = load_user()
    ticket = get_ticket_or_404(ticket_id)
    payload = request.get_json() or {}
    data = ticket_message_create_schema.load(payload)
    msg = add_message(
        ticket=ticket,
        author=actor,
        body=data["body"],
        is_internal=bool(data.get("is_internal")),
    )
    db.session.commit()
    return jsonify(message=ticket_message_schema.dump(msg)), 201


@bp.post("/tickets/<int:ticket_id>/assign")
@jwt_required()
def post_assign(ticket_id: int):
    """
    Assign or unassign ticket (staff; rules enforced in service layer)
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    actor = load_user()
    if actor.role not in ("agent", "admin"):
        raise ApiError(403, "Staff access required")
    ticket = get_ticket_or_404(ticket_id)
    assert_ticket_visible(ticket, actor)
    payload = request.get_json() or {}
    data = ticket_assign_schema.load(payload)
    assign_id = data.get("agent_id")
    if actor.role == "agent" and "agent_id" not in payload:
        assign_id = actor.id
    assign_ticket(ticket=ticket, actor=actor, assignee_id=assign_id)
    db.session.commit()
    return jsonify(ticket=_dump_ticket_public(ticket, actor)), 200


@bp.get("/admin/metrics")
@require_admin
def admin_dashboard_metrics():
    """
    Admin dashboard metrics (counts, pipeline)
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    return jsonify(metrics=admin_metrics()), 200


@bp.get("/admin/users")
@require_admin
def admin_list_users():
    """
    List users for admin operations (paginated, optional role filter)
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    page, per_page = _pagination()
    role = request.args.get("role")
    q = User.query
    if role:
        validate_role(role)
        q = q.filter(User.role == role)
    q = q.order_by(User.id)
    total = q.count()
    rows = q.offset((page - 1) * per_page).limit(per_page).all()
    return jsonify(users=user_schema.dump(rows), total=total, page=page, per_page=per_page), 200


@bp.patch("/admin/users/<int:user_id>/role")
@require_admin
def admin_patch_user_role(user_id: int):
    """
    Change a user's support role (cannot remove last admin)
    ---
    tags:
      - Support
    security:
      - Bearer: []
    """
    payload = request.get_json() or {}
    data = admin_user_role_schema.load(payload)
    new_role = data["role"]
    validate_role(new_role)
    target = db.session.get(User, user_id)
    if not target:
        raise ApiError(404, "User not found")
    if target.role == "admin" and new_role != "admin":
        admins = User.query.filter_by(role="admin").count()
        if admins <= 1:
            raise ApiError(400, "Cannot demote the last admin user")
    target.role = new_role
    db.session.commit()
    return jsonify(user=user_schema.dump(target)), 200
