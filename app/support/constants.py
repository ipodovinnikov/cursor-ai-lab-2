"""Support ticket domain constants."""

TICKET_STATUSES = (
    "new",
    "open",
    "pending_customer",
    "pending_agent",
    "resolved",
    "closed",
)
TICKET_PRIORITIES = ("low", "normal", "high", "urgent")
TICKET_CATEGORIES = ("billing", "technical", "account", "general")

USER_ROLES = ("customer", "agent", "admin")

STAFF_ROLES = ("agent", "admin")

EVENT_CREATED = "created"
EVENT_STATUS = "status_changed"
EVENT_PRIORITY = "priority_changed"
EVENT_CATEGORY = "category_changed"
EVENT_ASSIGNED = "assigned"
EVENT_MESSAGE = "message_added"
EVENT_INTERNAL = "internal_note_added"
EVENT_SUBJECT = "subject_changed"
