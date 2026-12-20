"""Hardened WSGI entrypoint. Production must use secure_app:app."""
from security import configure_security
from app import app

configure_security(app)
