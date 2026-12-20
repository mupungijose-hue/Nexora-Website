"""Staging WSGI entrypoint for email OTP authentication."""
import os
key = os.environ.get('NEXORA_SECRET_KEY', '')
if len(key) < 32 or key == 'change-this-before-production':
    raise RuntimeError('Configure a strong NEXORA_SECRET_KEY before startup')
from public_root import app
app.config.update(SECRET_KEY=key, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE='Lax')
from email_otp import install_email_otp
install_email_otp(app)
