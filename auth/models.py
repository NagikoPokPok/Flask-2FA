from extensions import db
from flask_login import UserMixin
import pyotp
from datetime import datetime, timezone

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False, index=True)
    email = db.Column(db.String(150), unique=True, nullable=False)  # VÙNG GMAIL/EMAIL OTP
    password_hash = db.Column(db.String(200), nullable=False)
    
    #  2FA TOTP (AUTHENTICATOR APP)
    otp_secret = db.Column(db.String(20), nullable=True)
    totp_enabled = db.Column(db.Boolean, default=False)
    

    # GMAIL/EMAIL OTP
    email_otp_enabled = db.Column(db.Boolean, default=False)
    
    create_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    update_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f'<User {self.username}>'

    # VÙNG 2FA TOTP METHODS
    def get_totp_uri(self):
        if self.otp_secret:
            return pyotp.totp.TOTP(self.otp_secret).provisioning_uri(
                name=self.username, 
                issuer_name="Flask 2FA App"
            )
        return None

    def verify_totp(self, token):
        if self.otp_secret:
            totp = pyotp.TOTP(self.otp_secret)
            return totp.verify(token, valid_window=1)
        return False
    
    # GMAIL/EMAIL OTP METHODS
    def has_email_otp(self):
        return self.email_otp_enabled
    
    def has_totp(self):
        return self.totp_enabled and self.otp_secret is not None
    
    def get_available_auth_methods(self):
        # Trả về các phương thức xác thực có sẵn
        methods = []
        if self.has_totp():
            methods.append('totp')
        if self.has_email_otp():
            methods.append('email')
        return methods
