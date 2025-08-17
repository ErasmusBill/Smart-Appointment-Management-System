from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
from marshmallow import fields
from api.models.providers import Provider
from api.utils.database import db

class ProviderSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = Provider
        sqla_session = db.session
        load_instance = True
        
        
    
    id = fields.Integer(dump_only=True)
    user_id = fields.Integer(required=True)
    bio = fields.String()
    phone = fields.String(required=True)
    location = fields.String(required=True)
    specialty = fields.String(required=True)
    hourly_rate = fields.Integer(required=True)
    