import os
from dotenv import load_dotenv

load_dotenv()


class Config(object):
    """Base configuration class."""
    DEBUG = False
    TESTING = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")
    SECRET_KEY = os.getenv("SECRET_KEY")
    SECURITY_PASSWORD_SALT = os.getenv("SECURITY_PASSWORD_SALT")
    DEFAULT_SENDER = os.getenv("DEFAULT_SENDER")
    
    # Timezone configuration
    TIMEZONE = os.getenv("TIMEZONE", "America/New_York")
    
    # APScheduler Configuration
    SCHEDULER_TIMEZONE = os.getenv("SCHEDULER_TIMEZONE", "America/New_York")
    SCHEDULER_API_ENABLED = True
    
    @property
    def SCHEDULER_JOBSTORES(self):
        """Dynamic job store configuration optimized for SQLite."""
        db_uri = self.SQLALCHEMY_DATABASE_URI # type: ignore
        
        # SQLite-specific optimizations
        if db_uri and db_uri.startswith('sqlite'):
            return {
                'default': {
                    'type': 'sqlalchemy',
                    'url': db_uri,
                    'tablename': 'apscheduler_jobs',
                    'metadata': None,
                    'pickle_protocol': None
                }
            }
        else:
            # For other databases (PostgreSQL, MySQL, etc.)
            return {
                'default': {
                    'type': 'sqlalchemy',
                    'url': db_uri
                }
            }
    
    # Reduced workers for SQLite to prevent database locks
    SCHEDULER_EXECUTORS = {
        'default': {'type': 'threadpool', 'max_workers': 5}
    }
    
    SCHEDULER_JOB_DEFAULTS = {
        'coalesce': True,  # Important for SQLite to prevent job buildup
        'max_instances': 1,  # Prevent concurrent job execution with SQLite
        'misfire_grace_time': 30  # seconds
    }

    
class ProductionConfig(Config):
    """Production configuration."""
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", 'sqlite:///prod.db')
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")
    SECRET_KEY = os.getenv("SECRET_KEY")
    SECURITY_PASSWORD_SALT = os.getenv("SECURITY_PASSWORD_SALT")
    DEFAULT_SENDER = os.getenv("DEFAULT_SENDER")
    
    # Production SQLite settings (consider upgrading to PostgreSQL for production)
    SCHEDULER_EXECUTORS = {
        'default': {'type': 'threadpool', 'max_workers': 10}  # Still conservative for SQLite
    }
    
    SCHEDULER_JOB_DEFAULTS = {
        'coalesce': True,  # Essential for SQLite to prevent database locks
        'max_instances': 1,  # Prevent concurrent execution
        'misfire_grace_time': 60
    }


class DevelopmentConfig(Config):
    """Development configuration."""
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv("DEV_DATABASE_URL", 'sqlite:///dev.db')
    SQLALCHEMY_ECHO = True  
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")
    SECRET_KEY = os.getenv("SECRET_KEY")
    SECURITY_PASSWORD_SALT = os.getenv("SECURITY_PASSWORD_SALT")
    DEFAULT_SENDER = os.getenv("DEFAULT_SENDER")
    
    # Development SQLite settings
    SCHEDULER_EXECUTORS = {
        'default': {'type': 'threadpool', 'max_workers': 3}  # Minimal for SQLite dev
    }
    
    SCHEDULER_JOB_DEFAULTS = {
        'coalesce': True,  # Prevent job buildup during development
        'max_instances': 1,
        'misfire_grace_time': 15
    }
    
    
class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv("TEST_DATABASE_URL", 'sqlite:///test.db')
    SQLALCHEMY_ECHO = False
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")
    SECRET_KEY = os.getenv("SECRET_KEY")
    SECURITY_PASSWORD_SALT = os.getenv("SECURITY_PASSWORD_SALT")
    DEFAULT_SENDER = os.getenv("DEFAULT_SENDER")
    
    # Testing SQLite settings - minimal resources
    SCHEDULER_EXECUTORS = {
        'default': {'type': 'threadpool', 'max_workers': 2}  # Minimal for testing
    }
    
    SCHEDULER_JOB_DEFAULTS = {
        'coalesce': True,
        'max_instances': 1,
        'misfire_grace_time': 5
    }


# Configuration mapping
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}