from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
from marshmallow import fields
from api.utils.database import db
from api.models.availability import Availability



class AvailabilitySchema(SQLAlchemyAutoSchema):
    class Meta:
        model = Availability
        sqla_session = db.session
        load_instance = True
        
    id = fields.Integer(dump_only=True)
    provider_id = fields.Integer(required=True)
    day_of_week = fields.Integer(required=True)
    start_time = fields.Time(required=True)
    end_time = fields.Time(required=True)
