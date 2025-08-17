from api.utils.database import db

class Admin(db.Model):
    id = db.Column(db.Integer,primary_key=True)
    user_id = db.Column(db.Integer,db.ForeignKey("user.id"),nullable=False)
    service_id = db.Column(db.Integer,db.ForeignKey("service.id"),nullable=False)
    
    
    def __init__(self,user_id,service_id):
        self.user_id = user_id
        self.service_id = service_id
    
    def save(self):
        db.session.add(self)
        db.session.commit()
        return self
        
        
    def __repr__(self):
        return f"<Provider {self.id} - User {self.user_id}>"