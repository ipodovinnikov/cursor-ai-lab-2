"""Notification schemas."""

from marshmallow import Schema, fields

from app.extensions import ma
from app.models.notification import Notification


class NotificationSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Notification
        include_fk = True


class NotificationUpdateSchema(Schema):
    read = fields.Bool(required=True)


notification_schema = NotificationSchema()
notifications_schema = NotificationSchema(many=True)
notification_update_schema = NotificationUpdateSchema()
