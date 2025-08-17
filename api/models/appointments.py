from api.utils.database import db
from enum import Enum

class AppointmentStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DECLINED = "declined"
    CANCELLED = "cancelled"



class Appointment(db.Model):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)
    datetime = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.Enum(AppointmentStatus), default=AppointmentStatus.PENDING, nullable=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    provider_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey("services.id"), nullable=True) 

    # Relationships
    customer = db.relationship("User", foreign_keys=[customer_id], backref="appointments_as_customer")
    provider = db.relationship("User", foreign_keys=[provider_id], backref="appointments_as_provider")
    service = db.relationship("Service", backref="appointments")

    def __init__(self, datetime, customer_id, provider_id, status="pending", service_id=None):
        self.datetime = datetime
        self.customer_id = customer_id
        self.provider_id = provider_id
        self.status = AppointmentStatus.PENDING
        self.service_id = service_id

    def save(self):
        db.session.add(self)
        db.session.commit()
        return self

    def __repr__(self):
        return f"<Appointment {self.id} | {self.datetime} | {self.status}>"