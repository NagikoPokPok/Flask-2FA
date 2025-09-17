from werkzeug.security import generate_password_hash, check_password_hash
from auth.models import User
import pyotp
import base64
import qrcode
from io import BytesIO
import secrets
import string
import time
from flask_mail import Message
from flask import current_app


def generate_secret():
    """Tạo secret key cho TOTP authenticator app"""
    return pyotp.random_base32()

def generate_qr_code(secret, username):
    """Tạo QR code cho TOTP setup"""
    totp = pyotp.TOTP(secret)
    uri = totp.provisioning_uri(name=username, issuer_name="Flask 2FA App")
    img = qrcode.make(uri)
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    return f"data:image/png;base64,{img_str}"

def generate_email_otp():
    """Tạo mã OTP 6 chữ số ngẫu nhiên cho email"""
    return ''.join(secrets.choice(string.digits) for _ in range(6))

def send_email_otp(email, otp_code, username):
    """Gửi mã OTP qua email - với fallback cho development"""
    try:
        from extensions import mail
        from flask import current_app
        
        # Nếu đang trong development mode và không có SMTP server thật
        mail_password = current_app.config.get('MAIL_PASSWORD', '')
        if (current_app.config.get('MAIL_SERVER') == 'localhost' or 
            current_app.config.get('MAIL_USERNAME') in [None, 'your-gmail@gmail.com', 'nagikopokpok@gmail.com'] or
            len(mail_password) < 16 or not mail_password.replace(' ', '').isalnum()):
            
            print("🚀 DEVELOPMENT MODE - FAKE EMAIL SENT:")
            print("="*50)
            print(f"📧 TO: {email}")
            print(f"👤 FOR: {username}")
            print(f"🔑 OTP CODE: {otp_code}")
            print(f"⏰ Time: {time.strftime('%Y-%m-%d %H:%M:%S')}")
            print("="*50)
            print("⚠️  GMAIL APP PASSWORD REQUIRED:")
            print(f"   Current password: '{mail_password}' (not valid App Password)")
            print("   1. Visit: https://myaccount.google.com/apppasswords")
            print("   2. Generate 16-character App Password")
            print("   3. Update MAIL_PASSWORD in .env file")
            print("="*50)
            print()
            return True
        
        # Gửi email thật qua Gmail
        msg = Message(
            subject="🔐 Your Flask 2FA Login Code",
            recipients=[email],
            html=f"""
            <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto;">
                <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 20px; text-align: center;">
                    <h1 style="color: white; margin: 0;">🔐 Flask 2FA App</h1>
                </div>
                <div style="padding: 30px; background: #f8f9fa;">
                    <h2 style="color: #333;">Hello {username}!</h2>
                    <p style="color: #666; font-size: 16px;">You requested to log in to your account. Here's your verification code:</p>
                    
                    <div style="background: white; border: 2px solid #4f46e5; border-radius: 10px; padding: 20px; text-align: center; margin: 20px 0;">
                        <h1 style="color: #4f46e5; font-size: 36px; margin: 0; letter-spacing: 8px;">{otp_code}</h1>
                    </div>
                    
                    <p style="color: #666;">This code will expire in <strong>5 minutes</strong>.</p>
                    <p style="color: #666;">If you didn't request this code, please ignore this email.</p>
                    
                    <hr style="border: none; border-top: 1px solid #ddd; margin: 30px 0;">
                    <p style="color: #999; font-size: 12px;">This is an automated message from Flask 2FA App. Please do not reply to this email.</p>
                </div>
            </div>
            """,
            body=f"""
Hello {username}!

Your Flask 2FA verification code is: {otp_code}

This code will expire in 5 minutes.

If you didn't request this code, please ignore this email.

Best regards,
Flask 2FA App Team
            """
        )
        
        mail.send(msg)
        print(f"✅ Email sent successfully to {email}")
        return True
    except Exception as e:
        print(f"❌ Email send error: {e}")
        print("🔧 HƯỚNG DẪN SỬA LỖI:")
        print("1. Kiểm tra MAIL_USERNAME và MAIL_PASSWORD trong config.py")
        print("2. MAIL_PASSWORD phải là App Password 16 ký tự từ Google, KHÔNG phải mật khẩu Gmail thường")
        print("3. Tạo App Password tại: https://myaccount.google.com/apppasswords")
        print("4. Bật 2-Step Verification cho Gmail trước khi tạo App Password")
        return False

def verify_email_otp(session_otp, session_time, user_input):
    """Xác minh mã OTP email với thời gian hết hạn"""
    if not session_otp or not session_time:
        return False
    
    # Kiểm tra thời gian hết hạn (5 phút = 300 giây)
    if time.time() - session_time > 300:
        return False
    
    return session_otp == user_input

def hash_password(password):
    """Hash password với bcrypt"""
    return generate_password_hash(password)

def check_password(hashed_password, password):
    """Kiểm tra password với hash"""
    return check_password_hash(hashed_password, password)
