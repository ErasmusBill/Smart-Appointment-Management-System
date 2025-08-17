from flask import Flask
import os
from api.config.config import ProductionConfig,TestingConfig,DevelopmentConfig
from api.utils.database import db
import logging
from api.routes.users import user_routes
from api.routes.appointments import appointment_routes
from api.routes.services import service_routes
from api.routes.providers import provider_routes
from flask_jwt_extended import JWTManager
from api.utils.scheduler import scheduler
from flask_cors import CORS

logging.basicConfig(level=logging.INFO)



CORS_ALLOWED_ORIGINS = os.environ.get("CORS_ALLOWED_ORIGINS", "*").split(",")
CORS_ALLOWED_METHODS = os.environ.get("CORS_ALLOWED_METHODS", "GET,POST,PUT,DELETE,OPTIONS").split(",")
app = Flask(__name__)

jwt = JWTManager(app)


if os.environ.get("WORK_ENV") == "PRO":
    app_config = ProductionConfig
elif os.environ.get("WORK_ENV") == "TEST":
    app_config = TestingConfig
else:
    app_config = DevelopmentConfig
app.config.from_object(app_config)

db.init_app(app)
with app.app_context():
    db.create_all()
    
    
scheduler.init_app(app)
    
app.register_blueprint(user_routes,url_prefix="/api/users")
app.register_blueprint(provider_routes,url_prefix="/api/providers")
app.register_blueprint(service_routes,url_prefix="/api/services")
app.register_blueprint(appointment_routes,url_prefix="/api/appointments")


if __name__ == "__main__":
    app.run()