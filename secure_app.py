"""Hardened WSGI entrypoint. Production must use secure_app:app."""
from security import configure_security
from app import app
from admin_security import install_admin_security
from site_hardening import install_site_hardening

configure_security(app)
install_admin_security(app)
install_site_hardening(app)
