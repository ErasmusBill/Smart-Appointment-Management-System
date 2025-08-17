import sqlite3
import os
import logging
from flask import current_app

logger = logging.getLogger(__name__)

def setup_sqlite_for_scheduler(db_uri):
    """
    Optimize SQLite database for APScheduler usage.
    This function sets up the necessary SQLite pragmas for better performance with APScheduler.
    """
    if not db_uri or not db_uri.startswith('sqlite'):
        return
    
    try:
        # Extract the database path from URI
        if db_uri.startswith('sqlite:///'):
            db_path = db_uri.replace('sqlite:///', '')
        else:
            db_path = db_uri.replace('sqlite://', '')
        
        # Create directory if it doesn't exist
        db_dir = os.path.dirname(db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir)
        
        # Connect and set SQLite pragmas for better concurrency
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Enable WAL mode for better concurrency
        cursor.execute("PRAGMA journal_mode=WAL;")
        
        # Set synchronous mode for better performance
        cursor.execute("PRAGMA synchronous=NORMAL;")
        
        # Increase timeout for busy database
        cursor.execute("PRAGMA busy_timeout=30000;")  # 30 seconds
        
        # Enable foreign keys
        cursor.execute("PRAGMA foreign_keys=ON;")
        
        conn.commit()
        conn.close()
        
        logger.info(f"SQLite database optimized for APScheduler: {db_path}")
        
    except Exception as e:
        logger.error(f"Failed to optimize SQLite for APScheduler: {str(e)}")

def create_scheduler_tables_if_not_exist(app):
    """
    Manually create APScheduler tables if they don't exist.
    This ensures the scheduler tables are created before the scheduler starts.
    """
    try:
        with app.app_context():
            db_uri = app.config['SQLALCHEMY_DATABASE_URI']
            
            if not db_uri or not db_uri.startswith('sqlite'):
                return
            
            # Extract database path
            if db_uri.startswith('sqlite:///'):
                db_path = db_uri.replace('sqlite:///', '')
            else:
                db_path = db_uri.replace('sqlite://', '')
            
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Create APScheduler jobs table if it doesn't exist
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS apscheduler_jobs (
                    id VARCHAR(191) NOT NULL PRIMARY KEY,
                    next_run_time FLOAT,
                    job_state BLOB NOT NULL
                )
            """)
            
            # Create index for better performance
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS ix_apscheduler_jobs_next_run_time 
                ON apscheduler_jobs (next_run_time)
            """)
            
            conn.commit()
            conn.close()
            
            logger.info("APScheduler tables created/verified in SQLite database")
            
    except Exception as e:
        logger.error(f"Failed to create APScheduler tables: {str(e)}")

def get_sqlite_scheduler_status(db_uri):
    """
    Get SQLite-specific scheduler status information.
    """
    if not db_uri or not db_uri.startswith('sqlite'):
        return {}
    
    try:
        # Extract database path
        if db_uri.startswith('sqlite:///'):
            db_path = db_uri.replace('sqlite:///', '')
        else:
            db_path = db_uri.replace('sqlite://', '')
        
        if not os.path.exists(db_path):
            return {'error': 'Database file does not exist'}
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if APScheduler table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='apscheduler_jobs'
        """)
        table_exists = cursor.fetchone() is not None
        
        job_count = 0
        if table_exists:
            cursor.execute("SELECT COUNT(*) FROM apscheduler_jobs")
            job_count = cursor.fetchone()[0]
        
        # Get database size
        cursor.execute("SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()")
        db_size = cursor.fetchone()[0]
        
        # Check journal mode
        cursor.execute("PRAGMA journal_mode")
        journal_mode = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            'database_path': db_path,
            'database_size_bytes': db_size,
            'journal_mode': journal_mode,
            'apscheduler_table_exists': table_exists,
            'scheduled_jobs_count': job_count
        }
        
    except Exception as e:
        logger.error(f"Error getting SQLite scheduler status: {str(e)}")
        return {'error': str(e)}