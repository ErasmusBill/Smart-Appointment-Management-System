from flask import Blueprint, request, jsonify,make_response
from api.models.services import Service,ServiceStatus
from api.schemas.service_schema import ServiceSchema
from api.utils.database import db
from http import HTTPStatus
from flask_jwt_extended import jwt_required
from api.utils.get_current_user import _get_current_user
from sqlalchemy.exc import SQLAlchemyError
import logging
from marshmallow import ValidationError

logger = logging.getLogger(__name__)

SERVICE_STATUS = ("pending", "approved", "declined")

service_routes = Blueprint("service_routes", __name__)
service_schema = ServiceSchema()
services_schema = ServiceSchema(many=True)

@service_routes.route("/add-services", methods=["POST"])
@jwt_required()
def add_service():
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.NOT_FOUND
        
        if not user.is_provider:
            return jsonify({"error": "You are not authorized to perform this action"}), HTTPStatus.UNAUTHORIZED
        
        if not user.provider_profile:
            return jsonify({"error": "Provider profile not found"}), HTTPStatus.BAD_REQUEST
        
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), HTTPStatus.BAD_REQUEST
        
        try:
            # Validate request data (without provider_id)
            service_data = service_schema.load(data)
        except ValidationError as err:
            return jsonify({"error": err.messages}), HTTPStatus.BAD_REQUEST
        
        # Force provider_id from logged-in provider AFTER validation
        service_data["provider_id"] = user.provider_profile.id
        
        new_service = Service(**service_data)
        db.session.add(new_service)
        db.session.commit()
        
        result = service_schema.dump(new_service)
        return jsonify({
            "message": "New service added successfully",
            "service": result
        }), HTTPStatus.CREATED
    
    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Database error when adding service")
        return jsonify({"error": "Database error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR
    
    except Exception:
        logger.exception("Unexpected error when adding service")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


@service_routes.route("/approve-service/<int:service_id>",methods = ["PATCH"])
@jwt_required()
def approval(service_id):
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error":"User not found"}),HTTPStatus.NOT_FOUND
        
        if not getattr(user,"is_admin",False):
            return jsonify({"error":"You are not authorized to perform this action"}),HTTPStatus.UNAUTHORIZED
        
        service = Service.query.get_or_404(service_id)  
        service.status = SERVICE_STATUS[1]
        db.session.commit()
        
        return make_response(jsonify({"message":"You have successfully approved the service"}),HTTPStatus.OK)
    except SQLAlchemyError as db_err:
        db.session.rollback()
        logger.exception("Database error when approving service")
        return jsonify({"error": "Database error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR
    
    except Exception as e:
        logger.exception("Unexpected error when approving service")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR
    
@service_routes.route("/list-services", methods=["GET"])
@jwt_required()
def get_all_listings():
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not Found"}), HTTPStatus.NOT_FOUND
        
        if not getattr(user, "is_admin", False):
            return jsonify({"error": "You are not authorized to perform this action"}), HTTPStatus.UNAUTHORIZED
        
        page = request.args.get("page", 1, type=int)
        per_page = request.args.get("per_page", 10, type=int)
        
        query = Service.query.order_by(Service.id.asc())
        pagination = query.paginate(page=page, per_page=per_page, error_out=False)
        
        results = services_schema.dump(pagination.items)
        
        return jsonify({
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev,
            "results": results
        }), HTTPStatus.OK

    except Exception:
        logger.exception("Unexpected error occurred when fetching services")
        return jsonify({"error": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR
    
    

@service_routes.route("/services/<int:service_id>", methods=["PATCH"])
@jwt_required()
def update_service(service_id):
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"status": "error", "message": "User not found"}), HTTPStatus.NOT_FOUND

        # Authorization: providers can update their own services, admins can update any
        service = None
        if getattr(user, "is_provider", False):
            service = Service.query.filter_by(id=service_id, provider_id=user.id).first()
        if getattr(user, "is_admin", False) and not service:
            service = Service.query.get(service_id)

        if not service:
            return jsonify({"status": "error", "message": "Service not found"}), HTTPStatus.NOT_FOUND

        data = request.get_json()
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), HTTPStatus.BAD_REQUEST

        # Prevent providers from updating the 'status' field
        if getattr(user, "is_provider", False) and "status" in data:
            data.pop("status")

        # If admin tries to change status, validate it
        if getattr(user, "is_admin", False) and "status" in data:
            try:
                data["status"] = ServiceStatus(data["status"])
            except ValueError:
                return jsonify({
                    "status": "error",
                    "message": f"Invalid status. Allowed: {[s.value for s in ServiceStatus]}"
                }), HTTPStatus.BAD_REQUEST

        # Validate incoming fields (partial update allowed)
        updated_service = service_schema.load(data, instance=service, partial=True)
        db.session.commit()

        return jsonify({
            "status": "success",
            "message": "Service updated successfully",
            "data": service_schema.dump(updated_service)
        }), HTTPStatus.OK

    except ValidationError as err:
        return jsonify({"status": "error", "message": err.messages}), HTTPStatus.BAD_REQUEST

    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Database error occurred while updating service")
        return jsonify({"status": "error", "message": "Database error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR

    except Exception:
        logger.exception("Unexpected error occurred while updating service")
        return jsonify({"status": "error", "message": "An unexpected error occurred"}), HTTPStatus.INTERNAL_SERVER_ERROR


    

@service_routes.route("/services/<int:service_id>", methods=["DELETE"])
@jwt_required()
def delete_service(service_id):
    try:
        user = _get_current_user()
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.NOT_FOUND
        
        
        if not (getattr(user, "is_admin", False) or getattr(user, "is_provider", False)):
            return jsonify({"error": "You are not authorized to perform this action"}), HTTPStatus.UNAUTHORIZED

        service = Service.query.get_or_404(service_id)

     
        if getattr(user, "is_provider", False) and service.provider_id != user.id:
            return jsonify({"error": "You can only delete your own services"}), HTTPStatus.FORBIDDEN

        db.session.delete(service)
        db.session.commit()

        return jsonify({"message": "Service deleted successfully"}), HTTPStatus.OK

    except SQLAlchemyError:
        db.session.rollback()
        logger.exception("Unexpected error occurred  in the Database while deleting service")
        return jsonify({"error": "An unexpected error occurred in the Database"}), HTTPStatus.INTERNAL_SERVER_ERROR
