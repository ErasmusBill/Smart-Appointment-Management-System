from  api.utils.database import db


class Availability(db.Model):
    __tablename__ = "availabilities"
    
    id = db.Column(db.Integer, primary_key=True)
    provider_id = db.Column(db.Integer, db.ForeignKey("providers.id"), nullable=False)  
    day_of_week = db.Column(db.Integer, nullable=False)
    start_time = db.Column(db.Time, nullable=False)  
    end_time = db.Column(db.Time, nullable=False)
    
    provider = db.relationship("Provider", backref="availabilities")

    def __init__(self, provider_id, day_of_week, start_time, end_time):
        self.provider_id = provider_id
        self.day_of_week = day_of_week
        self.start_time = start_time
        self.end_time = end_time
        
    def save(self):  
        db.session.add(self)
        db.session.commit()
        return self
        
    def __repr__(self):
        return f"<Availability {self.id} for provider {self.provider_id}>"