from api.utils.database import db
from api.models.services import Service

class Provider(db.Model):
    __tablename__ = "providers"
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    bio = db.Column(db.Text, nullable=True)  
    hourly_rate = db.Column(db.Numeric(10, 2), nullable=False) 
    phone = db.Column(db.String(20))
    location = db.Column(db.String(100))
    specialty = db.Column(db.String(100))
    
    user = db.relationship("User",backref=db.backref("provider_profile", uselist=False),uselist=False)
    services = db.relationship(Service, backref="provider", lazy="dynamic")

    def __init__(self, user_id=None, hourly_rate=None, specialty=None, phone=None, location=None, bio=None):
        self.user_id = user_id
        self.hourly_rate = hourly_rate
        self.specialty = specialty
        self.bio = bio
        self.phone = phone
        self.location = location

        
    def save(self):
        db.session.add(self)
        db.session.commit()
        return self
    
    def __repr__(self):
        return f"<Provider {self.id} - User {self.user_id}>"
