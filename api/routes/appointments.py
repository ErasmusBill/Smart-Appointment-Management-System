from flask import Blueprint, request, jsonify, render_template_string
from api.utils.database import db
from api.models.appointments import Appointment
from api.schemas.appointment_schema import AppointmentSchema
from flask_jwt_extended import jwt_required
from http import HTTPStatus
from api.utils.get_current_user import _get_current_user
from marshmallow import ValidationError
from sqlalchemy.exc import SQLAlchemyError
import logging
from api.utils.email import send_email
from sqlalchemy import or_, and_
from datetime import datetime
from api.models.appointments import AppointmentStatus

logger = logging.getLogger(__name__)

appointment_routes = Blueprint("appointment_routes", __name__)

appointment_schema = AppointmentSchema()
appointments_schema = AppointmentSchema(many=True)


@appointment_routes.route("/", methods=["POST"])
@jwt_required()
def create_appointment():
    """Create a new appointment and send confirmation email."""
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.UNAUTHORIZED

        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), HTTPStatus.BAD_REQUEST


        try:
            appointment_data = appointment_schema.load(data)
        except ValidationError as err:
            return jsonify({"error": "Validation failed", "details": err.messages}), HTTPStatus.BAD_REQUEST

    
        appointment_datetime = appointment_data.get('datetime')
        provider_id = appointment_data.get('provider_id')
        
        if appointment_datetime and provider_id:
            existing_appointment = Appointment.query.filter(
                and_(
                    Appointment.provider_id == provider_id, # type: ignore
                    Appointment.datetime == appointment_datetime, # type: ignore
                    Appointment.status.in_([AppointmentStatus.PENDING, AppointmentStatus.APPROVED]) # type: ignore
                )
            ).first()
            
            if existing_appointment:
                return jsonify({"error": "Time slot not available"}), HTTPStatus.CONFLICT

    
        new_appointment = Appointment(**appointment_data)
        db.session.add(new_appointment)
        db.session.commit()

        
        try:
            _send_appointment_confirmation_email(user, new_appointment)
        except Exception as e:
            logger.warning(f"Failed to send confirmation email: {str(e)}")

        result = appointment_schema.dump(new_appointment)
        return jsonify({
            "message": "Appointment successfully created",
            "appointment": result
        }), HTTPStatus.CREATED

    except SQLAlchemyError as e:
        db.session.rollback()
        logger.exception("Database error when creating appointment")
        return jsonify({"error": "Database error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR

    except Exception as e:
        db.session.rollback()
        logger.exception("Unexpected error when creating appointment")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


@appointment_routes.route("/", methods=["GET"])
@jwt_required()
def list_user_appointments():
    """List all appointments for the current user (as customer or provider)."""
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.UNAUTHORIZED

        
        page = request.args.get("page", 1, type=int)
        per_page = min(request.args.get("per_page", 10, type=int), 100) 

        # Filter parameters
        status = request.args.get("status")  
        date_from = request.args.get("date_from")
        date_to = request.args.get("date_to")
        role = request.args.get("role")  

        
        query = Appointment.query.filter(
            or_(
                Appointment.customer_id == user.id, # type: ignore
                Appointment.provider_id == user.id # type: ignore
            )
        )

        
        if role == 'customer':
            query = query.filter(Appointment.customer_id == user.id) # type: ignore
        elif role == 'provider':
            query = query.filter(Appointment.provider_id == user.id) # type: ignore

        if status:

            try:
                status_enum = AppointmentStatus(status.lower())
                query = query.filter(Appointment.status == status_enum) # type: ignore
            except ValueError:
                valid_statuses = [s.value for s in AppointmentStatus]
                return jsonify({
                    "error": f"Invalid status. Valid options are: {', '.join(valid_statuses)}"
                }), HTTPStatus.BAD_REQUEST

        if date_from:
            try:
                date_from_obj = datetime.strptime(date_from, '%Y-%m-%d')
                query = query.filter(Appointment.datetime >= date_from_obj) # type: ignore
            except ValueError:
                return jsonify({"error": "Invalid date_from format. Use YYYY-MM-DD"}), HTTPStatus.BAD_REQUEST

        if date_to:
            try:
                date_to_obj = datetime.strptime(date_to, '%Y-%m-%d')
                query = query.filter(Appointment.datetime <= date_to_obj) # type: ignore
            except ValueError:
                return jsonify({"error": "Invalid date_to format. Use YYYY-MM-DD"}), HTTPStatus.BAD_REQUEST

        
        query = query.order_by(Appointment.datetime.desc()) # type: ignore

        
        pagination = query.paginate(page=page,per_page=per_page,error_out=False)

        results = appointments_schema.dump(pagination.items)

        return jsonify({
            "appointments": results,
            "pagination": {
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
                "pages": pagination.pages,
                "has_next": pagination.has_next,
                "has_prev": pagination.has_prev
            }
        }), HTTPStatus.OK

    except Exception as e:
        logger.exception("Unexpected error occurred when fetching appointments")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


@appointment_routes.route("/<int:appointment_id>", methods=["GET"])
@jwt_required()
def get_appointment(appointment_id):
    """Get a specific appointment by ID."""
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.UNAUTHORIZED

        appointment = Appointment.query.filter(
            and_(
                Appointment.id == appointment_id,
                or_(
                    Appointment.customer_id == user.id,# type: ignore
                    Appointment.provider_id == user.id # type: ignore
                )
            )
        ).first()

        if not appointment:
            return jsonify({"error": "Appointment not found"}), HTTPStatus.NOT_FOUND

        result = appointment_schema.dump(appointment)
        return jsonify({"appointment": result}), HTTPStatus.OK

    except Exception as e:
        logger.exception(f"Error fetching appointment {appointment_id}")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


@appointment_routes.route("/<int:appointment_id>", methods=["PUT"])
@jwt_required()
def update_appointment(appointment_id):
    """Update an existing appointment."""
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.UNAUTHORIZED

        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), HTTPStatus.BAD_REQUEST

        appointment = Appointment.query.filter(
            and_(
                Appointment.id == appointment_id,
                or_(
                    Appointment.customer_id == user.id, # type: ignore
                    Appointment.provider_id == user.id # type: ignore
                )
            )
        ).first()

        if not appointment:
            return jsonify({"error": "Appointment not found"}), HTTPStatus.NOT_FOUND


        try:
            update_data = appointment_schema.load(data, instance=appointment, partial=True)
        except ValidationError as err:
            return jsonify({"error": "Validation failed", "details": err.messages}), HTTPStatus.BAD_REQUEST

        for key, value in update_data.items():
            setattr(appointment, key, value)

        db.session.commit()

        result = appointment_schema.dump(appointment)
        return jsonify({
            "message": "Appointment updated successfully",
            "appointment": result
        }), HTTPStatus.OK

    except SQLAlchemyError as e:
        db.session.rollback()
        logger.exception("Database error when updating appointment")
        return jsonify({"error": "Database error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR

    except Exception as e:
        db.session.rollback()
        logger.exception(f"Unexpected error when updating appointment {appointment_id}")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


@appointment_routes.route("/<int:appointment_id>", methods=["DELETE"])
@jwt_required()
def cancel_appointment(appointment_id):
    """Cancel an appointment (soft delete by updating status)."""
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.UNAUTHORIZED

        appointment = Appointment.query.filter(
            and_(
                Appointment.id == appointment_id,
                or_(
                    Appointment.customer_id == user.id, # type: ignore
                    Appointment.provider_id == user.id # type: ignore
                )
            )
        ).first()

        if not appointment:
            return jsonify({"error": "Appointment not found"}), HTTPStatus.NOT_FOUND


        appointment.status = AppointmentStatus.CANCELLED
        db.session.commit()

        return jsonify({"message": "Appointment cancelled successfully"}), HTTPStatus.OK

    except SQLAlchemyError as e:
        db.session.rollback()
        logger.exception("Database error when cancelling appointment")
        return jsonify({"error": "Database error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR

    except Exception as e:
        db.session.rollback()
        logger.exception(f"Unexpected error when cancelling appointment {appointment_id}")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


@appointment_routes.route("/<int:appointment_id>/status", methods=["PATCH"])
@jwt_required()
def update_appointment_status(appointment_id):
    """Update appointment status (approve, decline, etc.)."""
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.UNAUTHORIZED

        data = request.get_json()
        if not data or 'status' not in data:
            return jsonify({"error": "Status is required"}), HTTPStatus.BAD_REQUEST

        try:
            new_status = AppointmentStatus(data['status'].lower())
        except ValueError:
            valid_statuses = [s.value for s in AppointmentStatus]
            return jsonify({
                "error": f"Invalid status. Valid options are: {', '.join(valid_statuses)}"
            }), HTTPStatus.BAD_REQUEST

        appointment = Appointment.query.filter(
            and_(
                Appointment.id == appointment_id,
                or_(
                    Appointment.customer_id == user.id, # type: ignore
                    Appointment.provider_id == user.id # type: ignore
                )
            )
        ).first()

        if not appointment:
            return jsonify({"error": "Appointment not found"}), HTTPStatus.NOT_FOUND

    
        if new_status in [AppointmentStatus.APPROVED, AppointmentStatus.DECLINED]:
            if appointment.provider_id != user.id:
                return jsonify({"error": "Only the provider can approve or decline appointments"}), HTTPStatus.FORBIDDEN

        if new_status == AppointmentStatus.CANCELLED:
            if appointment.customer_id != user.id and appointment.provider_id != user.id:
                return jsonify({"error": "You cannot cancel this appointment"}), HTTPStatus.FORBIDDEN

        old_status = appointment.status
        appointment.status = new_status
        db.session.commit()


        try:
            _send_status_change_email(appointment, old_status, new_status)
        except Exception as e:
            logger.warning(f"Failed to send status change notification: {str(e)}")

        result = appointment_schema.dump(appointment)
        return jsonify({
            "message": f"Appointment status updated to {new_status.value}",
            "appointment": result
        }), HTTPStatus.OK

    except SQLAlchemyError as e:
        db.session.rollback()
        logger.exception("Database error when updating appointment status")
        return jsonify({"error": "Database error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR

    except Exception as e:
        db.session.rollback()
        logger.exception(f"Unexpected error when updating appointment status {appointment_id}")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


@appointment_routes.route("/stats", methods=["GET"])
@jwt_required()
def get_appointment_stats():
    """Get appointment statistics for the current user."""
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.UNAUTHORIZED


        customer_stats = {}
        for status in AppointmentStatus:
            count = Appointment.query.filter(
                and_(
                    Appointment.customer_id == user.id, # type: ignore
                    Appointment.status == status # type: ignore
                )
            ).count()
            customer_stats[status.value] = count

    
        provider_stats = {}
        for status in AppointmentStatus:
            count = Appointment.query.filter(
                and_(
                    Appointment.provider_id == user.id, # type: ignore
                    Appointment.status == status # type: ignore
                )
            ).count()
            provider_stats[status.value] = count

        return jsonify({
            "customer_stats": customer_stats,
            "provider_stats": provider_stats
        }), HTTPStatus.OK

    except Exception as e:
        logger.exception("Error fetching appointment stats")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


def _send_status_change_email(appointment, old_status, new_status):
    """Send email notification when appointment status changes."""
    try:
        # Determine who to notify
        if new_status in [AppointmentStatus.APPROVED, AppointmentStatus.DECLINED]:
            # Notify customer when provider approves/declines
            recipient = appointment.customer
            action_by = appointment.provider.first_name if appointment.provider else "Provider"
        elif new_status == AppointmentStatus.CANCELLED:
            # Notify the other party when someone cancels
            if old_status == AppointmentStatus.PENDING:
                # If pending, notify provider
                recipient = appointment.provider
                action_by = appointment.customer.first_name if appointment.customer else "Customer"
            else:
                # If approved, notify customer
                recipient = appointment.customer
                action_by = appointment.provider.first_name if appointment.provider else "Provider"
        else:
            return  # No notification needed

        appointment_date = appointment.datetime.strftime("%B %d, %Y")
        appointment_time = appointment.datetime.strftime("%I:%M %p")
        
        status_messages = {
            AppointmentStatus.APPROVED: "has been approved",
            AppointmentStatus.DECLINED: "has been declined",
            AppointmentStatus.CANCELLED: "has been cancelled"
        }

        html = render_template_string(
            """
            <!DOCTYPE html>
            <html>
            <head>
                <title>Appointment Status Update</title>
                <style>
                    body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
                    .header { background-color: #2196F3; color: white; padding: 20px; text-align: center; }
                    .content { padding: 20px; }
                    .status-update { background-color: #f9f9f9; padding: 15px; border-radius: 5px; margin: 20px 0; }
                    .footer { background-color: #f4f4f4; padding: 10px; text-align: center; font-size: 12px; }
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>Appointment Status Update</h1>
                </div>
                <div class="content">
                    <p>Dear {{ recipient_name }},</p>
                    <p>Your appointment {{ status_message }} by {{ action_by }}.</p>
                    
                    <div class="status-update">
                        <h3>Appointment Details:</h3>
                        <p><strong>Date:</strong> {{ appointment_date }}</p>
                        <p><strong>Time:</strong> {{ appointment_time }}</p>
                        <p><strong>Status:</strong> {{ new_status }}</p>
                        <p><strong>Appointment ID:</strong> #{{ appointment_id }}</p>
                    </div>
                    
                    {% if new_status == 'approved' %}
                    <p>Please make sure to arrive 15 minutes early for your appointment.</p>
                    {% endif %}
                </div>
                <div class="footer">
                    <p>This is an automated message. Please do not reply to this email.</p>
                </div>
            </body>
            </html>
            """,
            recipient_name=recipient.name if hasattr(recipient, 'first_name') and recipient.first_name else recipient.email,
            status_message=status_messages.get(new_status, f"status has been updated to {new_status.value}"),
            action_by=action_by,
            appointment_date=appointment_date,
            appointment_time=appointment_time,
            new_status=new_status.value.title(),
            appointment_id=appointment.id
        )

        subject = f"Appointment {new_status.value.title()} - {appointment_date}"
        send_email(recipient.email, subject, html)

    except Exception as e:
        logger.error(f"Failed to send status change email: {str(e)}")
        raise


def _send_appointment_confirmation_email(user, appointment):
    """Send appointment confirmation email to user."""
    try:
        appointment_date = appointment.datetime.strftime("%B %d, %Y")
        appointment_time = appointment.datetime.strftime("%I:%M %p")
        doctor_name = appointment.provider.first_name if appointment.provider else "Your Provider"

        html = render_template_string(
            """
            <!DOCTYPE html>
            <html>
            <head>
                <title>Appointment Confirmation</title>
                <style>
                    body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
                    .header { background-color: #4CAF50; color: white; padding: 20px; text-align: center; }
                    .content { padding: 20px; }
                    .appointment-details { background-color: #f9f9f9; padding: 15px; border-radius: 5px; margin: 20px 0; }
                    .footer { background-color: #f4f4f4; padding: 10px; text-align: center; font-size: 12px; }
                </style>
            </head>
            <body>
                <div class="header">
                    <h1>Appointment Confirmed</h1>
                </div>
                <div class="content">
                    <p>Dear {{ user_name }},</p>
                    <p>Thank you for booking an appointment with us! Your appointment has been confirmed.</p>
                    
                    <div class="appointment-details">
                        <h3>Appointment Details:</h3>
                        <p><strong>Date:</strong> {{ appointment_date }}</p>
                        <p><strong>Time:</strong> {{ appointment_time }}</p>
                        <p><strong>Provider:</strong> {{ doctor_name }}</p>
                        <p><strong>Appointment ID:</strong> #{{ appointment_id }}</p>
                    </div>
                    
                    <p>Please arrive 15 minutes early for your appointment. If you need to reschedule or cancel, please contact us at least 24 hours in advance.</p>
                    <p>We look forward to seeing you!</p>
                </div>
                <div class="footer">
                    <p>This is an automated message. Please do not reply to this email.</p>
                </div>
            </body>
            </html>
            """,
            user_name=user.first_name or user.email,
            appointment_date=appointment_date,
            appointment_time=appointment_time,
            doctor_name=doctor_name,
            appointment_id=appointment.id
        )

        subject = f"Appointment Confirmation - {appointment_date}"
        send_email(user.email, subject, html)

    except Exception as e:
        logger.error(f"Failed to send appointment confirmation email: {str(e)}")
        raise