"""Staging-only WSGI entrypoint for email OTP over HTTPS.
Never use this auto-provisioning procedure for production.
"""
import os
import secrets
import sqlite3
import socket
import logging
from werkzeug.security import check_password_hash, generate_password_hash

key = os.environ.get('NEXORA_SECRET_KEY', '')
if len(key) < 32 or key == 'change-this-before-production':
    raise RuntimeError('Configure a strong NEXORA_SECRET_KEY before startup')

from public_root import app
app.config.update(SECRET_KEY=key, SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SECURE=True, SESSION_COOKIE_SAMESITE='Lax')

# Staging diagnostics: log only DNS success/failure, never credentials or IP addresses.
for host in ('api.resend.com', 'example.com'):
    try:
        socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        logging.warning('NEXORA_DNS_CHECK %s: OK', host)
    except socket.gaierror as exc:
        logging.warning('NEXORA_DNS_CHECK %s: FAILED (%s)', host, exc)

# Explicit staging-only setup: migrate the single seeded placeholder admin to
# the real, allowlisted mailbox and replace its known password with a random one.
# Fail closed if the DB contains unexpected administrators.
if os.environ.get('NEXORA_STAGING_AUTO_PROVISION') == '1':
    email = os.environ.get('NEXORA_ADMIN_EMAIL', '').strip().lower()
    if not email or '@' not in email or email.endswith('.local'):
        raise RuntimeError('A real NEXORA_ADMIN_EMAIL is required')
    with sqlite3.connect(os.path.join(app.instance_path, 'nexora.db')) as db:
        admins = db.execute('SELECT id,email,password_hash FROM admins').fetchall()
        if len(admins) != 1:
            raise RuntimeError('Staging provisioning expects exactly one admin; review DB manually')
        admin_id, old_email, old_hash = admins[0]
        if old_email.lower() == 'admin@nexora.local' and check_password_hash(old_hash, 'ChangeMe123!'):
            db.execute('UPDATE admins SET email=?, password_hash=? WHERE id=?',
                       (email, generate_password_hash(secrets.token_urlsafe(48)), admin_id))
            db.commit()
        elif old_email.lower() != email:
            raise RuntimeError('Unexpected admin account; refusing automatic provisioning')

from resend_otp import install_email_otp
install_email_otp(app)
