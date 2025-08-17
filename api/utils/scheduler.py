# scheduler.py
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.triggers.date import DateTrigger
from datetime import datetime, timedelta
from flask import render_template_string, current_app
from api.utils.database import db
from api.models.appointments import Appointment, AppointmentStatus
from api.utils.email import send_email
import logging
import atexit

logger = logging.getLogger(__name__)


class AppointmentScheduler:
    def __init__(self, app=None):
        self.scheduler = None
        if app is not None:
            self.init_app(app)

    def init_app(self, app):
        """Initialize the scheduler with Flask app, optimized for SQLite."""
        try:
            # Import helpers to avoid circular imports (safe inside try)
            from api.utils.sqlite_scheduler_helper import setup_sqlite_for_scheduler, create_scheduler_tables_if_not_exist
        except ImportError:
            logger.warning("SQLite scheduler helper not found, using basic configuration")
            setup_sqlite_for_scheduler = lambda x: None
            create_scheduler_tables_if_not_exist = lambda x: None

        try:
            db_uri = app.config['SQLALCHEMY_DATABASE_URI']

            # Optimize SQLite settings if needed
            if db_uri and db_uri.startswith('sqlite'):
                setup_sqlite_for_scheduler(db_uri)
                with app.app_context():
                    create_scheduler_tables_if_not_exist(app)

            # Configure job store
            jobstores = {
                'default': SQLAlchemyJobStore(url=db_uri)
            }

            # Limit workers for SQLite safety
            max_workers = 5 if db_uri and db_uri.startswith('sqlite') else 10
            executors = {
                'default': ThreadPoolExecutor(max_workers)
            }

            # Job defaults to prevent issues with SQLite
            job_defaults = {
                'coalesce': True,          # Combine missed jobs
                'max_instances': 1,        # Avoid overlapping
                'misfire_grace_time': 30   # 30 seconds to still run if missed
            }

            # Get timezone from config
            timezone = app.config.get('SCHEDULER_TIMEZONE', 'America/New_York')

            # Create and configure the scheduler
            self.scheduler = BackgroundScheduler()
            self.scheduler.configure(
                jobstores=jobstores,
                executors=executors,
                job_defaults=job_defaults,
                timezone=timezone
            )

            # Start the scheduler
            self.scheduler.start()
            logger.info(f"Appointment scheduler started with timezone: {timezone}")

            # Ensure shutdown on exit
            atexit.register(lambda: self.scheduler.shutdown(wait=False))

        except Exception as e:
            logger.error(f"Failed to initialize appointment scheduler: {str(e)}", exc_info=True)
            raise

    def schedule_appointment_reminder(self, appointment_id):
        """Schedule a reminder for an appointment 24 hours before."""
        try:
            with current_app.app_context():
                appointment = Appointment.query.get(appointment_id)
                if not appointment:
                    logger.error(f"Appointment {appointment_id} not found")
                    return False

                # Calculate reminder time
                reminder_time = appointment.datetime - timedelta(hours=24)

                # Only schedule if reminder is in the future
                if reminder_time <= datetime.now(reminder_time.tzinfo):
                    logger.warning(f"Appointment {appointment_id} is too soon for a reminder")
                    return False

                job_id = f"reminder_appointment_{appointment_id}"

                # Remove existing job if present
                if self.scheduler.get_job(job_id):
                    self.scheduler.remove_job(job_id)

                # Schedule new reminder
                self.scheduler.add_job(
                    func=self._send_appointment_reminder,
                    trigger=DateTrigger(run_date=reminder_time),
                    args=[appointment_id],
                    id=job_id,
                    name=f"Reminder for appointment {appointment_id}",
                    replace_existing=True
                )

                logger.info(f"Scheduled reminder for appointment {appointment_id} at {reminder_time}")
                return True

        except Exception as e:
            logger.error(f"Error scheduling reminder for appointment {appointment_id}: {str(e)}", exc_info=True)
            return False

    def cancel_appointment_reminder(self, appointment_id):
        """Cancel a scheduled reminder for an appointment."""
        try:
            job_id = f"reminder_appointment_{appointment_id}"
            if self.scheduler.get_job(job_id):
                self.scheduler.remove_job(job_id)
                logger.info(f"Cancelled reminder for appointment {appointment_id}")
            return True
        except Exception as e:
            logger.warning(f"Could not cancel reminder for appointment {appointment_id}: {str(e)}")
            return False

    def reschedule_appointment_reminder(self, appointment_id):
        """Reschedule reminder when appointment time changes."""
        self.cancel_appointment_reminder(appointment_id)
        return self.schedule_appointment_reminder(appointment_id)

    def _send_appointment_reminder(self, appointment_id):
        """Internal method: send reminder emails to customer and provider."""
        try:
            with current_app.app_context():
                appointment = Appointment.query.get(appointment_id)
                if not appointment:
                    logger.error(f"Appointment {appointment_id} not found during reminder send")
                    return

                if appointment.status != AppointmentStatus.APPROVED:
                    logger.info(f"Skipping reminder for non-approved appointment {appointment_id} (status: {appointment.status})")
                    return

                # Send to both parties
                self._send_customer_reminder(appointment)
                self._send_provider_reminder(appointment)

                logger.info(f"Successfully sent reminder emails for appointment {appointment_id}")

        except Exception as e:
            logger.error(f"Error in _send_appointment_reminder for appointment {appointment_id}: {str(e)}", exc_info=True)

    def _send_customer_reminder(self, appointment):
        """Send reminder email to the customer."""
        try:
            customer = appointment.customer
            if not customer or not customer.email:
                logger.debug(f"No email available for customer of appointment {appointment.id}")
                return

            appointment_date = appointment.datetime.strftime("%B %d, %Y")
            appointment_time = appointment.datetime.strftime("%I:%M %p")
            provider_name = appointment.provider.name if appointment.provider else "Your Provider"
            service_name = appointment.service.name if appointment.service else "Your Service"

            html = render_template_string("""
                <!DOCTYPE html>
                <html>
                <head>
                    <title>Appointment Reminder</title>
                    <style>
                        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
                        .header { background-color: #FF9800; color: white; padding: 20px; text-align: center; }
                        .content { padding: 20px; }
                        .reminder-box { background-color: #fff3cd; border: 1px solid #ffeaa7; padding: 15px; border-radius: 5px; margin: 20px 0; }
                        .appointment-details { background-color: #f9f9f9; padding: 15px; border-radius: 5px; margin: 20px 0; }
                        .footer { background-color: #f4f4f4; padding: 10px; text-align: center; font-size: 12px; }
                        .important { color: #d63031; font-weight: bold; }
                    </style>
                </head>
                <body>
                    <div class="header">
                        <h1>🔔 Appointment Reminder</h1>
                    </div>
                    <div class="content">
                        <p>Dear {{ customer_name }},</p>
                        
                        <div class="reminder-box">
                            <p class="important">This is a friendly reminder that you have an appointment scheduled for tomorrow!</p>
                        </div>
                        
                        <div class="appointment-details">
                            <h3>📅 Appointment Details:</h3>
                            <p><strong>Date:</strong> {{ appointment_date }}</p>
                            <p><strong>Time:</strong> {{ appointment_time }}</p>
                            <p><strong>Provider:</strong> {{ provider_name }}</p>
                            <p><strong>Service:</strong> {{ service_name }}</p>
                            <p><strong>Appointment ID:</strong> #{{ appointment_id }}</p>
                        </div>
                        
                        <h3>📝 Important Reminders:</h3>
                        <ul>
                            <li>Please arrive <strong>15 minutes early</strong> for check-in</li>
                            <li>Bring a valid ID and any required documents</li>
                            <li>If you need to reschedule or cancel, please contact us at least 24 hours in advance</li>
                            <li>Contact us if you have any questions or concerns</li>
                        </ul>
                        
                        <p>We look forward to seeing you tomorrow!</p>
                    </div>
                    <div class="footer">
                        <p>This is an automated reminder. Please do not reply to this email.</p>
                    </div>
                </body>
                </html>
            """,
                customer_name=customer.name or customer.email.split('@')[0].title(),
                appointment_date=appointment_date,
                appointment_time=appointment_time,
                provider_name=provider_name,
                service_name=service_name,
                appointment_id=appointment.id
            )

            subject = f"Reminder: Your appointment tomorrow ({appointment_date})"
            send_email(customer.email, subject, html)

        except Exception as e:
            logger.error(f"Failed to send customer reminder for appointment {appointment.id}: {str(e)}", exc_info=True)

    def _send_provider_reminder(self, appointment):
        """Send reminder email to the provider."""
        try:
            provider = appointment.provider
            if not provider or not provider.email:
                logger.debug(f"No email available for provider of appointment {appointment.id}")
                return

            appointment_date = appointment.datetime.strftime("%B %d, %Y")
            appointment_time = appointment.datetime.strftime("%I:%M %p")
            customer_name = appointment.customer.name or "Customer"
            service_name = appointment.service.name or "Service"

            html = render_template_string("""
                <!DOCTYPE html>
                <html>
                <head>
                    <title>Appointment Reminder - Provider</title>
                    <style>
                        body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
                        .header { background-color: #2196F3; color: white; padding: 20px; text-align: center; }
                        .content { padding: 20px; }
                        .reminder-box { background-color: #e3f2fd; border: 1px solid #90caf9; padding: 15px; border-radius: 5px; margin: 20px 0; }
                        .appointment-details { background-color: #f9f9f9; padding: 15px; border-radius: 5px; margin: 20px 0; }
                        .footer { background-color: #f4f4f4; padding: 10px; text-align: center; font-size: 12px; }
                        .important { color: #1976d2; font-weight: bold; }
                    </style>
                </head>
                <body>
                    <div class="header">
                        <h1>📋 Provider Appointment Reminder</h1>
                    </div>
                    <div class="content">
                        <p>Dear {{ provider_name }},</p>
                        
                        <div class="reminder-box">
                            <p class="important">You have an appointment scheduled for tomorrow with {{ customer_name }}.</p>
                        </div>
                        
                        <div class="appointment-details">
                            <h3>📅 Appointment Details:</h3>
                            <p><strong>Date:</strong> {{ appointment_date }}</p>
                            <p><strong>Time:</strong> {{ appointment_time }}</p>
                            <p><strong>Customer:</strong> {{ customer_name }}</p>
                            <p><strong>Service:</strong> {{ service_name }}</p>
                            <p><strong>Appointment ID:</strong> #{{ appointment_id }}</p>
                        </div>
                        
                        <p>Please ensure you're prepared for this appointment. If you need to make any changes, please contact the customer as soon as possible.</p>
                    </div>
                    <div class="footer">
                        <p>This is an automated reminder. Please do not reply to this email.</p>
                    </div>
                </body>
                </html>
            """,
                provider_name=provider.name or provider.email.split('@')[0].title(),
                customer_name=customer_name,
                appointment_date=appointment_date,
                appointment_time=appointment_time,
                service_name=service_name,
                appointment_id=appointment.id
            )

            subject = f"Provider Reminder: Appointment tomorrow with {customer_name}"
            send_email(provider.email, subject, html)

        except Exception as e:
            logger.error(f"Failed to send provider reminder for appointment {appointment.id}: {str(e)}", exc_info=True)

    def get_scheduled_jobs(self):
        """Get all currently scheduled reminder jobs."""
        return self.scheduler.get_jobs() if self.scheduler else []

    def clear_all_reminders(self):
        """Clear all scheduled appointment reminder jobs (use with caution)."""
        if not self.scheduler:
            return
        jobs = self.scheduler.get_jobs()
        removed = 0
        for job in jobs:
            if job.id.startswith("reminder_appointment_"):
                self.scheduler.remove_job(job.id)
                removed += 1
        logger.info(f"Cleared {removed} appointment reminder jobs")


# Global scheduler instance
scheduler = AppointmentScheduler()