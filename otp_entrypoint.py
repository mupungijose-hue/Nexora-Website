"""Staging WSGI entrypoint for email OTP authentication."""
from public_root import app
from email_otp import install_email_otp
install_email_otp(app)
