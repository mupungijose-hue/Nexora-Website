"""Staging WSGI entrypoint with existing password-based admin authentication.
No email OTP, Resend network diagnostics, or automatic password changes.
"""
import os

key = os.environ.get('NEXORA_SECRET_KEY', '')
if len(key) < 32:
    raise RuntimeError('Configure a strong NEXORA_SECRET_KEY before startup')

from public_root import app
app.config.update(SECRET_KEY=key, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE='Lax')

# The original /login route verifies the stored administrator password hash.
# Do not auto-provision or reset existing credentials on startup.
