"""Create notifications and broadcast to connected clients."""

from app.extensions import db, socketio
from app.models.notification import Notification
from app.schemas.notification_schema import notification_schema


def user_room(user_id: int) -> str:
    return f"user_{user_id}"


def push_notification(
    user_id: int,
    type_: str,
    title: str,
    message: str,
    payload=None,
) -> Notification:
    """Persist notification and emit to the user's Socket.IO room (if connected)."""
    note = Notification(
        user_id=user_id,
        type=type_,
        title=title,
        message=message,
        payload=payload or {},
    )
    db.session.add(note)
    db.session.commit()
    socketio.emit(
        "notification",
        notification_schema.dump(note),
        room=user_room(user_id),
    )
    return note
