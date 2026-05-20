"""Customer support tickets, threaded messages, and audit events."""

from datetime import datetime

from sqlalchemy import Index

from app.extensions import db


class SupportTicket(db.Model):
    __tablename__ = "support_tickets"
    __table_args__ = (
        Index("ix_support_tickets_customer_status", "customer_id", "status"),
        Index("ix_support_tickets_assignee_status", "assignee_id", "status"),
        Index("ix_support_tickets_status_priority", "status", "priority"),
    )

    id = db.Column(db.Integer, primary_key=True)
    ticket_number = db.Column(db.String(32), unique=True, nullable=True, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    assignee_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    subject = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), nullable=False, default="general", index=True)
    status = db.Column(db.String(40), nullable=False, default="new", index=True)
    priority = db.Column(db.String(20), nullable=False, default="normal", index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    first_response_at = db.Column(db.DateTime, nullable=True)
    resolved_at = db.Column(db.DateTime, nullable=True)
    closed_at = db.Column(db.DateTime, nullable=True)

    customer = db.relationship("User", foreign_keys=[customer_id])
    assignee = db.relationship("User", foreign_keys=[assignee_id])
    messages = db.relationship(
        "TicketMessage",
        back_populates="ticket",
        cascade="all, delete-orphan",
    )
    events = db.relationship(
        "TicketEvent",
        back_populates="ticket",
        cascade="all, delete-orphan",
    )


class TicketMessage(db.Model):
    __tablename__ = "ticket_messages"
    __table_args__ = (Index("ix_ticket_messages_ticket_created", "ticket_id", "created_at"),)

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("support_tickets.id"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    body = db.Column(db.Text, nullable=False)
    is_internal = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    ticket = db.relationship("SupportTicket", back_populates="messages")
    author = db.relationship("User", foreign_keys=[author_id])


class TicketEvent(db.Model):
    __tablename__ = "ticket_events"

    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("support_tickets.id"), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    event_type = db.Column(db.String(64), nullable=False, index=True)
    detail = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    ticket = db.relationship("SupportTicket", back_populates="events")
    actor = db.relationship("User", foreign_keys=[actor_id])
