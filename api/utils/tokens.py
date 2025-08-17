from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from flask import current_app

def generate_verification_token(email: str) -> str:
    """Generate a secure token for email verification."""
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
    return serializer.dumps(email, salt=current_app.config["SECURITY_PASSWORD_SALT"])

def confirm_verification_token(token: str, expiration: int = 3600) -> str | None:
    """Verify a token and return the email if valid, else None."""
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
    try:
        email = serializer.loads(
            token,
            salt=current_app.config["SECURITY_PASSWORD_SALT"],
            max_age=expiration
        )
        return email
    except SignatureExpired:
        return None
    except BadSignature:
        return None
