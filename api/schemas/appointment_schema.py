from marshmallow_sqlalchemy import SQLAlchemyAutoSchema
from marshmallow import fields,validate,pre_load
from api.models.appointments import Appointment
from api.utils.database import db

class AppointmentSchema(SQLAlchemyAutoSchema):
    class Meta:
        model = Appointment
        sqla_session = db.session
        load_instance = False
        include_relationships = False

    id = fields.Integer(dump_only=True)
    datetime = fields.DateTime(required=True)
    status = fields.String(required=False, validate=validate.OneOf(["pending", "approved", "declined", "cancelled"]))
    customer_id = fields.Integer(required=True)
    provider_id = fields.Integer(required=True)
    service_id = fields.Integer(required=True)

    @pre_load
    def normalize_status(self, data, **kwargs):
        if "status" in data and isinstance(data["status"], str):
            data["status"] = data["status"].upper()
        return data