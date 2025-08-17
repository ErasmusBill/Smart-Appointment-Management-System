from api.utils.database import db
from passlib.hash import pbkdf2_sha256 as sha256
from enum import Enum
from datetime import datetime
from sqlalchemy import event

class RoleEnum(Enum):
    CUSTOMER = "customer"
    PROVIDER = "provider"
    ADMIN = "admin"

class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(150), nullable=False)
    last_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum(RoleEnum), nullable=False, default=RoleEnum.CUSTOMER) 
    avatar = db.Column(db.String(255), nullable=True)  
    is_active = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, onupdate=db.func.now())

    @property
    def is_provider(self):
        return self.role == RoleEnum.PROVIDER

    @property
    def is_admin(self):
        return self.role == RoleEnum.ADMIN

    def set_password(self, password):
        """Hash and set password"""
        self.password = sha256.hash(password)

    @staticmethod
    def generate_password_hash(password):
        return sha256.hash(password)
    
    @staticmethod
    def verify_hash(password, hash):
        return sha256.verify(password, hash)

    def save(self):
        db.session.add(self)
        db.session.commit()
        return self

    @classmethod
    def find_by_email(cls, email):
        return cls.query.filter_by(email=email).first()

    def __repr__(self):
        return f"<User {self.id}: {self.email} ({self.role.value})>"
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.role.value})"
    
@event.listens_for(User, 'before_update')
def receive_before_update(mapper, connection, target):
    target.updated_at = datetime.utcnow()