"""Marshmallow schemas for customer support."""

from marshmallow import Schema, fields, validate

from app.extensions import ma
from app.models.support_ticket import SupportTicket, TicketEvent, TicketMessage
from app.schemas.user_schema import UserPublicSchema
from app.support.constants import (
    TICKET_CATEGORIES,
    TICKET_PRIORITIES,
    TICKET_STATUSES,
    USER_ROLES,
)


class TicketCreateSchema(Schema):
    subject = fields.String(required=True, validate=validate.Length(min=3, max=200))
    description = fields.String(required=True, validate=validate.Length(min=10, max=20000))
    category = fields.String(
        required=True,
        validate=validate.OneOf(TICKET_CATEGORIES),
    )
    priority = fields.String(
        validate=validate.OneOf(TICKET_PRIORITIES),
        load_default="normal",
    )
    customer_id = fields.Int(load_default=None)


class TicketUpdateSchema(Schema):
    status = fields.String(validate=validate.OneOf(TICKET_STATUSES))
    priority = fields.String(validate=validate.OneOf(TICKET_PRIORITIES))
    category = fields.String(validate=validate.OneOf(TICKET_CATEGORIES))
    subject = fields.String(validate=validate.Length(min=3, max=200))


class TicketMessageCreateSchema(Schema):
    body = fields.String(required=True, validate=validate.Length(min=1, max=20000))
    is_internal = fields.Bool(load_default=False)


class TicketAssignSchema(Schema):
    agent_id = fields.Int(allow_none=True, load_default=None)


class AdminUserRoleSchema(Schema):
    role = fields.String(required=True, validate=validate.OneOf(USER_ROLES))


class SupportTicketListSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = SupportTicket
        exclude = ("description", "messages", "events")


class SupportTicketDetailSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = SupportTicket
        exclude = ("messages", "events",)


class TicketMessageSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = TicketMessage
        include_fk = True

    author = fields.Nested(UserPublicSchema(), dump_only=True)


class TicketEventSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = TicketEvent
        include_fk = True

    actor = fields.Nested(UserPublicSchema(), dump_only=True)


ticket_create_schema = TicketCreateSchema()
ticket_update_schema = TicketUpdateSchema()
ticket_message_create_schema = TicketMessageCreateSchema()
ticket_assign_schema = TicketAssignSchema()
admin_user_role_schema = AdminUserRoleSchema()
support_ticket_list_schema = SupportTicketListSchema()
support_ticket_detail_schema = SupportTicketDetailSchema()
ticket_message_schema = TicketMessageSchema()
ticket_event_schema = TicketEventSchema()


def serialize_messages(ticket: SupportTicket, viewer_role: str) -> list:
    staff = viewer_role in ("agent", "admin")
    rows = sorted(ticket.messages, key=lambda m: m.created_at)
    out = []
    for m in rows:
        if m.is_internal and not staff:
            continue
        out.append(ticket_message_schema.dump(m))
    return out


def serialize_events(events: list) -> list:
    return [ticket_event_schema.dump(e) for e in events]
