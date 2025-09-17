from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import login_user, logout_user, login_required, current_user
from auth.forms import LoginForm, RegisterForm, VerifyForm, EmailOTPForm, AuthMethodChoiceForm
from auth.models import User
from auth.services import (hash_password, check_password, generate_secret, generate_qr_code,
                          generate_email_otp, send_email_otp, verify_email_otp)
from extensions import db
import time

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and check_password(user.password_hash, form.password.data):
            session['user_id'] = user.id
            
            # Kiểm tra các phương thức xác thực có sẵn
            available_methods = user.get_available_auth_methods()
            
            if len(available_methods) == 0:
                # Không có 2FA nào được bật, đăng nhập trực tiếp
                login_user(user)
                session.pop('user_id', None)
                return redirect(url_for('dashboard.index'))
            elif len(available_methods) == 1:
                # Chỉ có 1 phương thức, chuyển thẳng đến đó
                if 'email' in available_methods:
                    return redirect(url_for('auth.send_email_otp_route'))
                elif 'totp' in available_methods:
                    return redirect(url_for('auth.verify'))
            else:
                # Có nhiều phương thức, cho user chọn
                return redirect(url_for('auth.choose_auth_method'))
        else:
            flash('Invalid username or password')
    return render_template('login.html', form=form)

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))
    form = RegisterForm()
    if form.validate_on_submit():
        # Kiểm tra username đã tồn tại
        user = User.query.filter_by(username=form.username.data).first()
        if user:
            flash('Username already exists')
            return redirect(url_for('auth.register'))
        
        # Kiểm tra email đã tồn tại
        user = User.query.filter_by(email=form.email.data).first()
        if user:
            flash('Email already exists')
            return redirect(url_for('auth.register'))
        
        # Tạo secret cho TOTP nếu được bật
        secret = generate_secret() if form.totp_enabled.data else None
        
        new_user = User(
            username=form.username.data, 
            email=form.email.data,
            password_hash=hash_password(form.password.data), 
            otp_secret=secret,
            totp_enabled=form.totp_enabled.data,
            email_otp_enabled=form.email_otp_enabled.data
        )
        db.session.add(new_user)
        db.session.commit()
        
        # Nếu TOTP được bật, hiển thị QR code
        if form.totp_enabled.data and secret:
            qr_code = generate_qr_code(secret, form.username.data)
            session['user_id'] = new_user.id
            return render_template('register.html', qr_code=qr_code, secret=secret, form=form)
        else:
            flash('Registration successful! Please login.')
            return redirect(url_for('auth.login'))
    
    return render_template('register.html', form=form)

# API Choice selection
@auth_bp.route('/choose_auth_method', methods=['GET', 'POST'])
def choose_auth_method():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))
    
    user = User.query.get(user_id)
    if not user:
        return redirect(url_for('auth.login'))
    
    form = AuthMethodChoiceForm()
    available_methods = user.get_available_auth_methods()
    
    # Cập nhật choices dựa trên phương thức có sẵn
    choices = []
    if 'email' in available_methods:
        choices.append(('email', f'📧 Email OTP - Send code to {user.email}'))
    if 'totp' in available_methods:
        choices.append(('totp', '📱 Authenticator App - Use your authenticator'))
    
    form.auth_method.choices = choices
    
    if form.validate_on_submit():
        if form.auth_method.data == 'email':
            return redirect(url_for('auth.send_email_otp_route'))
        elif form.auth_method.data == 'totp':
            return redirect(url_for('auth.verify'))
    
    return render_template('choose_auth_method.html', form=form, user=user)

# ===============================
# VÙNG GMAIL/EMAIL OTP
# ===============================
@auth_bp.route('/send_email_otp')
def send_email_otp_route():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))
    
    user = User.query.get(user_id)
    if not user or not user.has_email_otp():
        flash('Email OTP not enabled for this account')
        return redirect(url_for('auth.login'))
    
    # Tạo và gửi OTP
    otp_code = generate_email_otp()
    session['email_otp'] = otp_code
    session['email_otp_time'] = time.time()
    
    if send_email_otp(user.email, otp_code, user.username):
        flash(f'OTP code sent to {user.email}')
        return redirect(url_for('auth.verify_email_otp_page'))
    else:
        flash('Failed to send email. Please try again.')
        return redirect(url_for('auth.choose_auth_method'))

@auth_bp.route('/verify_email_otp', methods=['GET', 'POST'])
def verify_email_otp_page():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))
    
    user = User.query.get(user_id)
    if not user:
        return redirect(url_for('auth.login'))
    
    form = EmailOTPForm()
    if form.validate_on_submit():
        otp_code = session.get('email_otp')
        otp_time = session.get('email_otp_time')
        
        if verify_email_otp(otp_code, otp_time, form.otp_code.data):
            login_user(user)
            # Clear session data
            session.pop('email_otp', None)
            session.pop('email_otp_time', None)
            session.pop('user_id', None)
            return redirect(url_for('dashboard.index'))
        else:
            flash('Invalid or expired OTP code')
    
    return render_template('verify_email_otp.html', form=form, user=user)

# ===============================
# VÙNG 2FA TOTP (AUTHENTICATOR APP)
# ===============================
@auth_bp.route('/verify', methods=['GET', 'POST'])
def verify():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('auth.login'))
    user = User.query.get(user_id)
    if not user:
        return redirect(url_for('auth.login'))
    form = VerifyForm()
    if form.validate_on_submit():
        if user.verify_totp(form.token.data):
            login_user(user)
            session.pop('user_id', None)
            return redirect(url_for('dashboard.index'))
        else:
            flash('Invalid token')
    return render_template('verify.html', form=form)

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    # Clear any remaining session data
    session.pop('user_id', None)
    session.pop('email_otp', None)
    session.pop('email_otp_time', None)
    return redirect(url_for('auth.login'))
