# api/schemas/user_schema.py
from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
from marshmallow import fields,EXCLUDE
from api.models.users import User, RoleEnum  
from api.utils.database import db


class UserSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = User
        sqla_session = db.session
        load_instance = True
        include_relationships = False
        unknown = EXCLUDE 


    id = fields.Integer(dump_only=True)
    email = fields.Email(required=True)
    first_name = fields.String(required=True)
    last_name = fields.String(required=True)
    password = fields.String(required=True, load_only=True)
    avatar = fields.String(allow_none=True)
    is_active = fields.Boolean(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    updated_at = fields.DateTime(dump_only=True)

    role = fields.Function(
        serialize=lambda user_obj: user_obj.role.value if user_obj.role else None,
        deserialize=lambda value: RoleEnum(value),
        required=True
    )