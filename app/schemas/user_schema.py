"""User serialization, validation, and auth request bodies."""

from marshmallow import Schema, fields, validate

from app.extensions import ma
from app.models.user import User


class UserSchema(ma.SQLAlchemyAutoSchema):
    """Serialize User models (never exposes password_hash)."""

    class Meta:
        model = User
        load_instance = True
        include_fk = True
        exclude = ("password_hash",)


class UserUpdateSchema(Schema):
    display_name = fields.String(validate=validate.Length(max=120), allow_none=True)


class UserPublicSchema(Schema):
    id = fields.Int()
    email = fields.Email()
    display_name = fields.String(allow_none=True)


class RegisterSchema(Schema):
    """Validate registration JSON before creating a User."""

    email = fields.Email(required=True, validate=validate.Length(max=255))
    password = fields.String(
        required=True,
        validate=[
            validate.Length(min=10, max=128),
            validate.Regexp(r".*[A-Za-z].*", error="must contain at least one letter"),
            validate.Regexp(r".*\d.*", error="must contain at least one digit"),
        ],
    )
    display_name = fields.String(validate=validate.Length(max=120), load_default=None)


user_schema = UserSchema()
users_schema = UserSchema(many=True)
register_schema = RegisterSchema()
user_update_schema = UserUpdateSchema()
user_public_schema = UserPublicSchema()
