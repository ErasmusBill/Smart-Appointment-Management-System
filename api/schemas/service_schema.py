from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
from marshmallow import fields, validate
from api.models.services import Service
from api.utils.database import db

class ServiceSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = Service
        sqla_session = db.session
        load_instance = False
    
    id = fields.Integer(dump_only=True)
    provider_id = fields.Int(required=True)
    name = fields.String(required=True, validate=validate.Length(min=1))
    image = fields.String(required=False, allow_none=True)
    duration_mins = fields.Integer(required=True)
    price = fields.Decimal(as_string=True, required=True, places=2)
    status = fields.String(
        dump_only=True, 
        validate=validate.OneOf(["pending", "approved", "declined"])
    )
