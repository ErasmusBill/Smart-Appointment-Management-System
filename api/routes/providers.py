from flask import Blueprint, request, jsonify, make_response
from http import HTTPStatus
from typing import Optional
import logging
from api.utils.get_current_user import _get_current_user
from api.models.providers import Provider
from api.schemas.provider_schema import ProviderSchema
from api.utils.database import db
from flask_jwt_extended import jwt_required
from marshmallow import ValidationError

logger = logging.getLogger(__name__)

provider_routes = Blueprint("provider_routes", __name__, url_prefix="/providers")


provider_schema = ProviderSchema()
providers_schema = ProviderSchema(many=True)



def _error_response(message: str, status: HTTPStatus):
    return make_response(jsonify({"error": message}), status)


@provider_routes.route("/me", methods=["PUT", "PATCH"])  
@jwt_required()
def update_my_provider_profile():
    try:
        user = _get_current_user()
        if not user:
            return _error_response("User not found", HTTPStatus.NOT_FOUND)

        if not getattr(user, "is_provider", False):
            return _error_response("You don't have permission to perform this action", HTTPStatus.FORBIDDEN)

        provider = Provider.query.filter_by(user_id=user.id).first()
        if not provider:
            return _error_response("Provider profile not found. Please create one.", HTTPStatus.NOT_FOUND)

        data = request.get_json() or {}
        if not data:
            return _error_response("No data provided", HTTPStatus.BAD_REQUEST)

        # Protect sensitive fields
        if "password" in data or "role" in data:
            return _error_response("Cannot update password or role via this endpoint", HTTPStatus.FORBIDDEN)

    
        updated_provider = provider_schema.load(data, instance=provider, partial=True)

        db.session.add(updated_provider)
        db.session.commit()

        return make_response(
            jsonify({"message": "Profile updated successfully", "provider": provider_schema.dump(updated_provider)}),
            HTTPStatus.OK,
        )

    except ValidationError as exc:
        db.session.rollback()
        logger.exception("Validation error updating provider profile")
        return make_response(jsonify({"error": exc.messages}), HTTPStatus.UNPROCESSABLE_ENTITY)

    except Exception as exc:
        db.session.rollback()
        logger.exception("Server error updating provider profile")
        return _error_response("Internal server error", HTTPStatus.INTERNAL_SERVER_ERROR)


@provider_routes.route("/", methods=["GET"]) 
@jwt_required()
def list_all_providers():
    user = _get_current_user()
    if not user:
        return _error_response("User not found", HTTPStatus.NOT_FOUND)

    if not getattr(user, "is_admin", False):
        return _error_response("You don't have permission to perform this action", HTTPStatus.FORBIDDEN)

    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 10, type=int)

    qry = Provider.query.order_by(Provider.id.asc())
    pagination = qry.paginate(page=page, per_page=per_page, error_out=False)

    results = providers_schema.dump(pagination.items)

    return make_response(
        jsonify(
            {
                "providers": results,
                "page": page,
                "per_page": per_page,
                "total": pagination.total,
                "pages": pagination.pages,
            }
        ),
        HTTPStatus.OK,
    )


@provider_routes.route("detail/<int:provider_id>", methods=["GET"]) 
@jwt_required()
def provider_detail(provider_id: int):
    user = _get_current_user()
    if not user:
        return _error_response("User not found", HTTPStatus.NOT_FOUND)

    if not getattr(user, "is_admin", False):
        return _error_response("You don't have permission to perform this action", HTTPStatus.FORBIDDEN)

    provider = Provider.query.get_or_404(provider_id)
    return make_response(
        jsonify({"provider": provider_schema.dump(provider), "message": "Provider retrieved successfully"}),
        HTTPStatus.OK,
    )


@provider_routes.route("/<int:provider_id>", methods=["DELETE"])  
@jwt_required()
def delete_provider(provider_id: int):
    try:
        user = _get_current_user()
        if not user:
            return _error_response("User not found", HTTPStatus.NOT_FOUND)

        if not getattr(user, "is_admin", False):
            return _error_response("You don't have permission to perform this action", HTTPStatus.FORBIDDEN)

        provider = Provider.query.get_or_404(provider_id)
        db.session.delete(provider)
        db.session.commit()

        return make_response(jsonify({"message": "Provider deleted successfully"}), HTTPStatus.OK)

    except Exception as exc:
        db.session.rollback()
        logger.exception(f"Error deleting provider {provider_id}")
        return _error_response("Internal server error", HTTPStatus.INTERNAL_SERVER_ERROR)
