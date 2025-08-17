from flask import Blueprint, jsonify, make_response, request,url_for,render_template_string
from api.models.users import User,RoleEnum
from api.models.providers import Provider
from api.utils.database import db
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
import logging
from api.schemas.user_schema import UserSchema
from http import HTTPStatus
from marshmallow import ValidationError
from api.utils.tokens import generate_verification_token,confirm_verification_token
from api.utils.email import send_email

logger = logging.getLogger(__name__)
user_routes = Blueprint("user_routes", __name__)

user_schema = UserSchema()
users_schema = UserSchema(many=True)

@user_routes.route("/", methods=["POST"])
def create_user():
    try:
        data = request.get_json()
        if not data:
            return make_response(jsonify({"error": "No data provided"}), HTTPStatus.BAD_REQUEST)
        
        required_fields = ['first_name', 'last_name', 'email', 'password', 'role']
        
        for field in required_fields:
            if not data.get(field):
                return make_response(
                    jsonify({"error": f"{field} is required"}), 
                    HTTPStatus.BAD_REQUEST
                )

        try:
            RoleEnum(data['role']) 
        except ValueError:
            return make_response(
                jsonify({"error": "Invalid role. Must be 'customer', 'provider', or 'admin'"}),
                HTTPStatus.BAD_REQUEST
            )
        
        if User.find_by_email(data.get("email")):
            return make_response(jsonify({"error": "Email already exists"}), HTTPStatus.CONFLICT)
        
        data["password"] = User.generate_password_hash(data.get("password"))
        
        user_data = {
            key: data[key]
            for key in ['first_name', 'last_name', 'email', 'role', 'password']
            if key in data
        }
        
        new_user = user_schema.load(user_data)
        # data["password"] = User.generate_password_hash(data.get("password"))
        
        
        db.session.add(new_user)
        db.session.flush()
        
        if new_user.role == RoleEnum.PROVIDER:
            provider_data = {
                "user_id":new_user.id,
                "bio": data.get("bio"),
                "specialty":data.get("specialty"),
                "phone":data.get("phone"),
                "location":data.get("location"),
                "hourly_rate":data.get("hourly_rate")
            }
            provider_data = {k:v for k,v in provider_data.items() if v is not None}
            provider = Provider(**provider_data)
            db.session.add(provider)
            
        token = generate_verification_token(new_user.email)
        verification_email = url_for("user_routes.verify_email", token=token, _external=True)
        
        html = render_template_string(
            """
            <p>Welcome! Thanks for signing up. Please follow this link to activate your account:</p>
            <p><a href="{{ verification_email }}">{{ verification_email }}</a></p>
            <br>
            <p>Thanks!</p>
            """, 
            verification_email=verification_email
        )
        subject = "Please verify your email"
        send_email(new_user.email, subject, html)

            
        db.session.commit()
        
        result = user_schema.dump(new_user)
        
        return make_response(
            jsonify({"message": "User created successfully", "user": result}),
            HTTPStatus.CREATED
        )
    except ValidationError as e:
        logger.error(f"Validation error creating user: {e.messages}", exc_info=True)
        db.session.rollback()
        return jsonify({"error": e.messages}), HTTPStatus.BAD_REQUEST
    except Exception as e:
        logger.error(f"Error creating User: {e}", exc_info=True)
        db.session.rollback()
        return jsonify({"error": "Internal server error"}), HTTPStatus.INTERNAL_SERVER_ERROR
    
    
@user_routes.route("/confirm/<token>", methods=["GET"])
def verify_email(token):
    try:
        email = confirm_verification_token(token)
        if not email:
            return jsonify({"error": "Invalid or expired token"}), HTTPStatus.BAD_REQUEST

        user = User.find_by_email(email)
        if not user:
            return jsonify({"error": "User not found"}), HTTPStatus.NOT_FOUND

        if user.is_active:
            return jsonify({"message": "Email already verified"}), HTTPStatus.OK

        user.is_active = True
        db.session.commit()

        return jsonify({"message": "Email successfully verified,you can proceed to login now"}), HTTPStatus.OK

    except Exception as e:
        print(e)
        return jsonify({"error": "Internal server error"}), HTTPStatus.INTERNAL_SERVER_ERROR

    
@user_routes.route("/login", methods=["POST"])
def login():
    try:
        data = request.get_json()
        if not data:
            return make_response(jsonify({"error": "No data provided"}), HTTPStatus.BAD_REQUEST)
            
        email = data.get("email")
        password = data.get("password")
        
        if not email or not password:
            return make_response(jsonify({"error": "All fields are required"}), HTTPStatus.BAD_REQUEST)
        
        current_user = User.find_by_email(email)
        if not current_user:
            return make_response(jsonify({"error": "User not Found"}), HTTPStatus.UNAUTHORIZED)
        
        if not current_user.is_active:
            return make_response(jsonify({"error": "Account not verified"}), HTTPStatus.UNAUTHORIZED)
        
        if not User.verify_hash(password, current_user.password):
            return make_response(jsonify({"error": "Invalid credentials"}), HTTPStatus.UNAUTHORIZED)
        
        # Convert RoleEnum to string value for JSON serialization
        access_token = create_access_token(
            identity=str(current_user.id),
            additional_claims={"role": current_user.role.value}  
        )
        
        return make_response(
            jsonify({
                "message": "Logged In Successfully",
                "access_token": access_token,
                "user_id": str(current_user.id),
                "user_role": current_user.role.value  
            }),
            HTTPStatus.OK
        )
    
    except Exception as e:
        logger.error(f"Login error: {str(e)}", exc_info=True)
        return jsonify({"error": "Internal server error"}), HTTPStatus.INTERNAL_SERVER_ERROR
    
@user_routes.route("/change-password", methods=["POST"])
@jwt_required()
def change_password():
    try:
        data = request.get_json()
        if not data:
            return make_response(
                jsonify({"error": "No data provided"}),
                HTTPStatus.BAD_REQUEST
            )

        required_fields = ["current_password", "new_password"]
        for field in required_fields:
            if not data.get(field):
                return make_response(
                    jsonify({"error": f"{field} is required"}),
                    HTTPStatus.BAD_REQUEST
                )

        user_id = get_jwt_identity()
        current_user = User.query.get(user_id)

        if not current_user:
            return make_response(
                jsonify({"error": "User not found"}),
                HTTPStatus.NOT_FOUND
            )

        if not User.verify_hash(data.get("current_password"), current_user.password):
            return make_response(
                jsonify({"error": "Current password is incorrect"}),
                HTTPStatus.UNAUTHORIZED
            )

        current_user.password = User.generate_password_hash(data["new_password"])
        db.session.commit()

        return make_response(
            jsonify({"message": "Password updated successfully"}),
            HTTPStatus.OK
        )

    except Exception as e:
        logger.error(f"Password change error: {str(e)}", exc_info=True)
        db.session.rollback()
        return make_response(
            jsonify({"error": "Internal server error"}),
            HTTPStatus.INTERNAL_SERVER_ERROR
        )

@user_routes.route("/update-profile", methods=["POST"])
@jwt_required()
def update_profile():
    user_id = None  
    try:
        
        if not request.is_json:
            return jsonify({
                "error": "Unsupported Media Type",
                "message": "Content-Type must be application/json"
            }), HTTPStatus.UNSUPPORTED_MEDIA_TYPE
            
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), HTTPStatus.BAD_REQUEST
        
        user_id = get_jwt_identity() 
        current_user = User.query.get(user_id)
        
        if not current_user:
            return jsonify({"error": "User not found"}), HTTPStatus.NOT_FOUND
        
        # Prevent updating sensitive fields via this endpoint
        if "password" in data or "role" in data:
            return jsonify({"error": "Cannot update password or role via this endpoint"}), HTTPStatus.FORBIDDEN
        
        # Load and validate data, updating only allowed fields
        updated_data = user_schema.load(data, instance=current_user, partial=True)
        db.session.commit()
        
        return jsonify({
            "message": "Profile updated successfully",
            "user": user_schema.dump(updated_data)
        }), HTTPStatus.OK
        
    except ValidationError as e:
        db.session.rollback()
        logger.error(f"Validation error updating user {user_id}: {e.messages}", exc_info=True)
        return jsonify({"error": e.messages}), HTTPStatus.UNPROCESSABLE_ENTITY
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error updating User {user_id if user_id else 'unknown'}: {e}", exc_info=True)
        return jsonify({"error": "Internal server error"}), HTTPStatus.INTERNAL_SERVER_ERROR