from api.utils.database import db
from enum import Enum

class ServiceStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DECLINED = "declined"

class Service(db.Model):
    __tablename__ = "services"
    
    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey("providers.id"), nullable=False) 
    name = db.Column(db.String(120), nullable=False)
    image = db.Column(db.String(255), nullable=True)  
    status = db.Column(db.Enum(ServiceStatus), default=ServiceStatus.PENDING, nullable=False)
    duration_mins = db.Column(db.Integer, nullable=False)  
    price = db.Column(db.Numeric(10, 2), nullable=False)  
    
    def __init__(self, provider_id, name,duration_mins, price, status=ServiceStatus.PENDING,image=None):
        self.provider_id = provider_id
        self.name = name
        self.image = image
        self.duration_mins = duration_mins
        self.price = price
        self.status = status
        
    def save(self, commit=True):
        db.session.add(self)
        if commit:
            db.session.commit()
        return self
    
    def update(self, commit=True, **kwargs):
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        if commit:
            db.session.commit()
        return self

    def serialize(self):
        return {
            "id": self.id,
            "provider_id": self.provider_id,
            "name": self.name,
            "image": self.image,
            "status": self.status.value,
            "duration_mins": self.duration_mins,
            "price": float(self.price)
        }
    
    def __repr__(self):
        return f"<Service {self.name} ({self.duration_mins} mins)>"
