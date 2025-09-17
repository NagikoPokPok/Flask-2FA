from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, validators, BooleanField, RadioField

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[validators.DataRequired()])
    password = PasswordField('Password', validators=[validators.DataRequired()])
    submit = SubmitField('Login')

class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[validators.DataRequired(), validators.Length(min=4, max=150)])
    email = StringField('Email', validators=[validators.DataRequired(), validators.Email()])  # VÙNG GMAIL/EMAIL OTP
    password = PasswordField('Password', validators=[validators.DataRequired(), validators.Length(min=6)])
    confirm_password = PasswordField('Confirm Password', validators=[validators.DataRequired(), validators.EqualTo('password')])
    
    # 2FA TOTP (AUTHENTICATOR APP)
    totp_enabled = BooleanField('Enable Authenticator App (TOTP)')
    
    # GMAIL/EMAIL OTP
    email_otp_enabled = BooleanField('Enable Email OTP')
    
    submit = SubmitField('Register')

# 2FA TOTP FORMS
class VerifyForm(FlaskForm):
    token = StringField('2FA Token', validators=[validators.DataRequired(), validators.Length(min=6, max=6)])
    submit = SubmitField('Verify')

# GMAIL/EMAIL OTP FORMS
class EmailOTPForm(FlaskForm):
    otp_code = StringField('Email OTP Code', validators=[validators.DataRequired(), validators.Length(min=6, max=6)])
    submit = SubmitField('Verify Email Code')

class AuthMethodChoiceForm(FlaskForm):
    auth_method = RadioField(
        'Choose Authentication Method',
        choices=[
            ('email', 'Email OTP - Get code via Gmail'),
            ('totp', 'Authenticator App - Use Google Authenticator')
        ],
        validators=[validators.DataRequired()]
    )
    submit = SubmitField('Continue')
