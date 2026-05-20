"""Task and comment schemas."""

from marshmallow import Schema, fields, validate

from app.constants import TASK_PRIORITIES, TASK_STATUSES
from app.extensions import ma
from app.models.task import Task, TaskComment
from app.schemas.user_schema import UserPublicSchema


class TaskSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Task
        include_fk = True

    assignee = fields.Nested(UserPublicSchema(), allow_none=True, dump_only=True)
    created_by = fields.Nested(UserPublicSchema(), dump_only=True)


class TaskCreateSchema(Schema):
    project_id = fields.Int(required=True)
    title = fields.String(required=True, validate=validate.Length(min=1, max=300))
    description = fields.String(validate=validate.Length(max=20000), allow_none=True)
    status = fields.String(validate=validate.OneOf(TASK_STATUSES), load_default="todo")
    priority = fields.String(validate=validate.OneOf(TASK_PRIORITIES), load_default="medium")
    due_date = fields.DateTime(allow_none=True)
    assignee_id = fields.Int(allow_none=True)


class TaskUpdateSchema(Schema):
    title = fields.String(validate=validate.Length(min=1, max=300))
    description = fields.String(validate=validate.Length(max=20000), allow_none=True)
    status = fields.String(validate=validate.OneOf(TASK_STATUSES))
    priority = fields.String(validate=validate.OneOf(TASK_PRIORITIES))
    due_date = fields.DateTime(allow_none=True)
    assignee_id = fields.Int(allow_none=True)


class TaskCommentSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = TaskComment
        include_fk = True

    user = fields.Nested(UserPublicSchema(), dump_only=True)


class TaskCommentCreateSchema(Schema):
    body = fields.String(required=True, validate=validate.Length(min=1, max=10000))


task_schema = TaskSchema()
tasks_schema = TaskSchema(many=True)
task_create_schema = TaskCreateSchema()
task_update_schema = TaskUpdateSchema()
task_comment_schema = TaskCommentSchema()
task_comments_schema = TaskCommentSchema(many=True)
task_comment_create_schema = TaskCommentCreateSchema()
