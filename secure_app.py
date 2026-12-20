"""Hardened WSGI entrypoint. Production must use secure_app:app."""
import os
from security import configure_security

# Fail closed before importing legacy app.py, which initializes the database.
key = os.environ.get('NEXORA_SECRET_KEY', '')
if len(key) < 32 or key == 'change-this-before-production':
    raise RuntimeError('Configure a unique NEXORA_SECRET_KEY of at least 32 characters')
os.makedirs(os.path.join(os.path.dirname(__file__), 'instance'), mode=0o700, exist_ok=True)

from app import app
from admin_security import install_admin_security
from site_hardening import install_site_hardening
from werkzeug.security import check_password_hash

configure_security(app)
install_admin_security(app)
install_site_hardening(app)

# Disable legacy seeded credentials only if their hash matches the publicly known default.
with app.app_context():
    from app import get_db
    db = get_db()
    row = db.execute('SELECT id,password_hash FROM admins WHERE email=?', ('admin@nexora.local',)).fetchone()
    if row and check_password_hash(row['password_hash'], 'ChangeMe123!'):
        db.execute('DELETE FROM admins WHERE id=?', (row['id'],))
        db.commit()
