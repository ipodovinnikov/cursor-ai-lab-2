"""In-app notifications (REST + WebSocket delivery)."""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required

from app.errors import ApiError
from app.extensions import db
from app.models.notification import Notification
from app.schemas.notification_schema import (
    notification_schema,
    notifications_schema,
    notification_update_schema,
)
from app.utils.access import current_user_id

bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@bp.get("/")
@jwt_required()
def list_notifications():
    """
    List your notifications (newest first)
    ---
    tags:
      - Notifications
    security:
      - Bearer: []
    parameters:
      - name: unread_only
        in: query
        type: boolean
        required: false
    """
    uid = current_user_id()
    unread_only = request.args.get("unread_only", "false").lower() in ("1", "true", "yes")
    q = Notification.query.filter_by(user_id=uid)
    if unread_only:
        q = q.filter_by(read=False)
    rows = q.order_by(Notification.created_at.desc()).limit(200).all()
    return jsonify(notifications=notifications_schema.dump(rows)), 200


@bp.patch("/<int:notification_id>")
@jwt_required()
def update_notification(notification_id: int):
    """
    Mark a notification read/unread
    ---
    tags:
      - Notifications
    security:
      - Bearer: []
    """
    uid = current_user_id()
    note = db.session.get(Notification, notification_id)
    if not note or note.user_id != uid:
        raise ApiError(404, "Notification not found")
    payload = request.get_json() or {}
    data = notification_update_schema.load(payload)
    note.read = bool(data["read"])
    db.session.commit()
    return jsonify(notification=notification_schema.dump(note)), 200


@bp.post("/read-all")
@jwt_required()
def mark_all_read():
    """
    Mark all notifications as read
    ---
    tags:
      - Notifications
    security:
      - Bearer: []
    """
    uid = current_user_id()
    Notification.query.filter_by(user_id=uid, read=False).update(
        {Notification.read: True},
        synchronize_session=False,
    )
    db.session.commit()
    return jsonify(message="All notifications marked read"), 200
