"""Team and member schemas."""

from marshmallow import Schema, fields, validate

from app.constants import TEAM_ROLES
from app.extensions import ma
from app.models.team import Team, TeamMember
from app.schemas.user_schema import UserPublicSchema


class TeamSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Team
        include_fk = True


class TeamCreateSchema(Schema):
    name = fields.String(required=True, validate=validate.Length(min=1, max=200))
    description = fields.String(validate=validate.Length(max=5000), allow_none=True)


class TeamUpdateSchema(Schema):
    name = fields.String(validate=validate.Length(min=1, max=200))
    description = fields.String(validate=validate.Length(max=5000), allow_none=True)


class TeamMemberSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = TeamMember
        include_fk = True

    user = fields.Nested(UserPublicSchema(), dump_only=True)


class AddMemberSchema(Schema):
    email = fields.Email(required=True)
    role = fields.String(
        validate=validate.OneOf([r for r in TEAM_ROLES if r != "owner"]),
        load_default="member",
    )


class UpdateMemberRoleSchema(Schema):
    role = fields.String(required=True, validate=validate.OneOf(TEAM_ROLES))


team_schema = TeamSchema()
teams_schema = TeamSchema(many=True)
team_create_schema = TeamCreateSchema()
team_update_schema = TeamUpdateSchema()
team_member_schema = TeamMemberSchema()
team_members_schema = TeamMemberSchema(many=True)
add_member_schema = AddMemberSchema()
update_member_role_schema = UpdateMemberRoleSchema()
