from flask_jwt_extended import get_jwt_identity
from typing import Optional
from api.models.users import User

def _get_current_user() -> Optional[User]:
    """Utility to retrieve the current User model from JWT identity.

    The JWT identity may be either a dict (e.g. {"id": 1, ...}) or a raw id.
    This helper centralizes that logic so routes remain DRY.
    Returns None when user is not found.
    """
    identity = get_jwt_identity()
    user_id = identity.get("id") if isinstance(identity, dict) else identity
    return User.query.get(user_id)

def get_current_user_email():
    identity = get_jwt_identity()
    email = identity.get("email") if isinstance(identity,dict) else identity
    return User.query.get(email)