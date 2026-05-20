"""RBAC helpers for customer support."""

from functools import wraps
from typing import Callable, Optional, Tuple, TypeVar

from flask_jwt_extended import get_jwt_identity, jwt_required

from app.errors import ApiError
from app.extensions import db
from app.models.support_ticket import SupportTicket
from app.models.user import User
from app.support.constants import STAFF_ROLES, USER_ROLES

F = TypeVar("F", bound=Callable[..., Tuple])


def current_user_id() -> int:
    return int(get_jwt_identity())


def load_user(user_id: Optional[int] = None) -> User:
    uid = user_id if user_id is not None else current_user_id()
    user = db.session.get(User, uid)
    if not user:
        raise ApiError(401, "User not found or inactive")
    return user


def require_roles(*roles: str) -> Callable[[F], F]:
    allowed = set(roles)

    def decorator(fn: F) -> F:
        @wraps(fn)
        @jwt_required()
        def wrapped(*args, **kwargs):
            user = load_user()
            if user.role not in allowed:
                raise ApiError(403, "Insufficient permissions for this operation")
            return fn(*args, **kwargs)

        return wrapped  # type: ignore[return-value]

    return decorator


def require_staff(fn: F) -> F:
    return require_roles("agent", "admin")(fn)


def require_admin(fn: F) -> F:
    return require_roles("admin")(fn)


def get_ticket_or_404(ticket_id: int) -> SupportTicket:
    ticket = db.session.get(SupportTicket, ticket_id)
    if not ticket:
        raise ApiError(404, "Ticket not found")
    return ticket


def assert_ticket_visible(ticket: SupportTicket, user: User) -> None:
    if user.role in STAFF_ROLES:
        return
    if ticket.customer_id != user.id:
        raise ApiError(403, "You may only access your own tickets")


def assert_staff_can_mutate_ticket(ticket: SupportTicket, user: User) -> None:
    """Agents may change tickets that are unassigned or assigned to them; admins may change any."""
    if user.role == "admin":
        return
    if user.role != "agent":
        raise ApiError(403, "Staff access required")
    if ticket.assignee_id is None or ticket.assignee_id == user.id:
        return
    raise ApiError(403, "Ticket is assigned to another agent")


def validate_role(role: str) -> None:
    if role not in USER_ROLES:
        raise ApiError(
            400,
            "Invalid role",
            errors={"role": [f"Must be one of: {', '.join(USER_ROLES)}"]},
        )
