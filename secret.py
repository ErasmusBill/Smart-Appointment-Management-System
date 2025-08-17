import secrets


jwt_secret_key = secrets.token_hex(32)
print("SECRET_KEY",jwt_secret_key)


security_password_salt = secrets.token_hex(16)  
print("SECURITY_PASSWORD_SALT:", security_password_salt)