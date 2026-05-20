"""Business logic: sanitization, ticket lifecycle, audit events."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

import bleach
from sqlalchemy import func

from app.errors import ApiError
from app.extensions import db
from app.models.support_ticket import SupportTicket, TicketEvent, TicketMessage
from app.models.user import User
from app.support.access import assert_staff_can_mutate_ticket, assert_ticket_visible
from app.support.constants import (
    EVENT_ASSIGNED,
    EVENT_CATEGORY,
    EVENT_CREATED,
    EVENT_INTERNAL,
    EVENT_MESSAGE,
    EVENT_PRIORITY,
    EVENT_STATUS,
    EVENT_SUBJECT,
    TICKET_CATEGORIES,
    TICKET_PRIORITIES,
    TICKET_STATUSES,
)


def assert_staff(user: User) -> None:
    if user.role not in ("agent", "admin"):
        raise ApiError(403, "Staff access required")


def sanitize_text(text: str, *, max_length: int) -> str:
    if text is None:
        raise ApiError(400, "Body is required")
    cleaned = bleach.clean(text or "", tags=[], strip=True).strip()
    if not cleaned:
        raise ApiError(400, "Content cannot be empty after sanitization")
    if len(cleaned) > max_length:
        raise ApiError(400, f"Content exceeds maximum length of {max_length} characters")
    return cleaned


def _assign_ticket_number(ticket: SupportTicket) -> None:
    year = datetime.utcnow().year
    ticket.ticket_number = f"T-{year}-{ticket.id:06d}"


def log_event(
    ticket: SupportTicket,
    actor: User,
    event_type: str,
    detail: Optional[Dict[str, Any]] = None,
) -> None:
    db.session.add(
        TicketEvent(
            ticket_id=ticket.id,
            actor_id=actor.id,
            event_type=event_type,
            detail=detail or {},
        )
    )


def create_ticket(
    *,
    customer: User,
    subject: str,
    description: str,
    category: str,
    priority: str,
) -> SupportTicket:
    if category not in TICKET_CATEGORIES:
        raise ApiError(400, "Invalid category")
    if priority not in TICKET_PRIORITIES:
        raise ApiError(400, "Invalid priority")
    sub = sanitize_text(subject, max_length=200)
    desc = sanitize_text(description, max_length=20000)
    ticket = SupportTicket(
        ticket_number=None,
        customer_id=customer.id,
        subject=sub,
        description=desc,
        category=category,
        status="new",
        priority=priority,
    )
    db.session.add(ticket)
    db.session.flush()
    _assign_ticket_number(ticket)
    ticket.updated_at = datetime.utcnow()
    log_event(ticket, customer, EVENT_CREATED, {"ticket_number": ticket.ticket_number})
    return ticket


def _touch(ticket: SupportTicket) -> None:
    ticket.updated_at = datetime.utcnow()


def _apply_status_timestamps(ticket: SupportTicket, new_status: str) -> None:
    now = datetime.utcnow()
    if new_status == "resolved" and not ticket.resolved_at:
        ticket.resolved_at = now
    if new_status == "closed":
        if not ticket.closed_at:
            ticket.closed_at = now
    if new_status not in ("resolved", "closed"):
        ticket.resolved_at = None
        ticket.closed_at = None


def update_ticket_fields(
    *,
    ticket: SupportTicket,
    actor: User,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    subject: Optional[str] = None,
) -> None:
    assert_staff(actor)
    if actor.role == "agent":
        assert_staff_can_mutate_ticket(ticket, actor)
    if status is not None:
        if status not in TICKET_STATUSES:
            raise ApiError(400, "Invalid status")
        old = ticket.status
        if old != status:
            ticket.status = status
            _apply_status_timestamps(ticket, status)
            log_event(ticket, actor, EVENT_STATUS, {"from": old, "to": status})
    if priority is not None:
        if priority not in TICKET_PRIORITIES:
            raise ApiError(400, "Invalid priority")
        if ticket.priority != priority:
            log_event(
                ticket,
                actor,
                EVENT_PRIORITY,
                {"from": ticket.priority, "to": priority},
            )
            ticket.priority = priority
    if category is not None:
        if category not in TICKET_CATEGORIES:
            raise ApiError(400, "Invalid category")
        if ticket.category != category:
            log_event(
                ticket,
                actor,
                EVENT_CATEGORY,
                {"from": ticket.category, "to": category},
            )
            ticket.category = category
    if subject is not None:
        sub = sanitize_text(subject, max_length=200)
        if sub != ticket.subject:
            log_event(ticket, actor, EVENT_SUBJECT, {"from": ticket.subject, "to": sub})
            ticket.subject = sub
    _touch(ticket)


def customer_close_resolved(ticket: SupportTicket, customer: User, new_status: str) -> None:
    if customer.role != "customer":
        raise ApiError(403, "Only customers use this transition")
    if ticket.customer_id != customer.id:
        raise ApiError(403, "Forbidden")
    if new_status != "closed":
        raise ApiError(400, "Customers may only set status to closed")
    if ticket.status != "resolved":
        raise ApiError(400, "Ticket must be resolved before it can be closed by the customer")
    ticket.status = "closed"
    ticket.closed_at = datetime.utcnow()
    _touch(ticket)
    log_event(ticket, customer, EVENT_STATUS, {"from": "resolved", "to": "closed"})


def assign_ticket(
    *,
    ticket: SupportTicket,
    actor: User,
    assignee_id: Optional[int],
) -> None:
    assert_staff(actor)
    old = ticket.assignee_id
    if assignee_id == old:
        return
    if assignee_id is not None:
        assignee = db.session.get(User, assignee_id)
        if not assignee or assignee.role not in ("agent", "admin"):
            raise ApiError(400, "Assignee must be an agent or admin user")
    if assignee_id is None:
        if actor.role != "admin":
            raise ApiError(403, "Only an admin may unassign a ticket")
    elif old not in (None, actor.id) and actor.role != "admin":
        raise ApiError(403, "Only an admin may reassign a ticket owned by another agent")
    ticket.assignee_id = assignee_id
    _touch(ticket)
    log_event(ticket, actor, EVENT_ASSIGNED, {"from": old, "to": assignee_id})
    if ticket.status == "new" and assignee_id is not None:
        prev = ticket.status
        ticket.status = "open"
        log_event(ticket, actor, EVENT_STATUS, {"from": prev, "to": "open"})


def add_message(
    *,
    ticket: SupportTicket,
    author: User,
    body: str,
    is_internal: bool,
) -> TicketMessage:
    assert_ticket_visible(ticket, author)
    if is_internal:
        if author.role not in ("agent", "admin"):
            raise ApiError(403, "Internal notes are only available to staff")
        assert_staff_can_mutate_ticket(ticket, author)
        body_clean = sanitize_text(body, max_length=20000)
        msg = TicketMessage(
            ticket_id=ticket.id,
            author_id=author.id,
            body=body_clean,
            is_internal=True,
        )
        db.session.add(msg)
        _touch(ticket)
        db.session.flush()
        log_event(ticket, author, EVENT_INTERNAL, {"message_id": msg.id})
    else:
        if author.role in ("agent", "admin"):
            assert_staff_can_mutate_ticket(ticket, author)
        elif author.role == "customer":
            if ticket.customer_id != author.id:
                raise ApiError(403, "Forbidden")
            if ticket.status == "closed":
                raise ApiError(400, "Cannot add messages to a closed ticket")
        body_clean = sanitize_text(body, max_length=20000)
        msg = TicketMessage(
            ticket_id=ticket.id,
            author_id=author.id,
            body=body_clean,
            is_internal=False,
        )
        db.session.add(msg)
        _touch(ticket)
        if author.role in ("agent", "admin") and ticket.first_response_at is None:
            ticket.first_response_at = datetime.utcnow()
        db.session.flush()
        log_event(ticket, author, EVENT_MESSAGE, {"message_id": msg.id})
    return msg


def admin_metrics() -> Dict[str, Any]:
    by_status = (
        db.session.query(SupportTicket.status, func.count(SupportTicket.id))
        .group_by(SupportTicket.status)
        .all()
    )
    by_priority = (
        db.session.query(SupportTicket.priority, func.count(SupportTicket.id))
        .group_by(SupportTicket.priority)
        .all()
    )
    open_like = ("new", "open", "pending_customer", "pending_agent")
    open_count = SupportTicket.query.filter(SupportTicket.status.in_(open_like)).count()
    unassigned = SupportTicket.query.filter(
        SupportTicket.assignee_id.is_(None),
        SupportTicket.status.in_(open_like),
    ).count()
    return {
        "tickets_by_status": {row[0]: row[1] for row in by_status},
        "tickets_by_priority": {row[0]: row[1] for row in by_priority},
        "open_pipeline_count": open_count,
        "unassigned_open_count": unassigned,
    }


def commit() -> None:
    db.session.commit()
