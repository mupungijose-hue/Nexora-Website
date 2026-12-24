"""One-time private admin email provisioning. Run only in trusted deployment shell.
Requires NEXORA_ADMIN_EMAIL and NEXORA_DATABASE_PATH (or instance/nexora.db).
"""
import os
import sqlite3

email = os.environ.get('NEXORA_ADMIN_EMAIL', '').strip().lower()
if not email or '@' not in email or email.endswith('.local'):
    raise SystemExit('Set NEXORA_ADMIN_EMAIL to your real administrator mailbox')
path = os.environ.get('NEXORA_DATABASE_PATH', os.path.join(os.path.dirname(__file__), 'instance', 'nexora.db'))
with sqlite3.connect(path) as db:
    rows = db.execute('SELECT id,email FROM admins').fetchall()
    if len(rows) != 1:
        raise SystemExit('Expected exactly one admin account; no changes made. Review accounts manually.')
    admin_id, current_email = rows[0]
    if current_email.lower() not in ('admin@nexora.local', email):
        raise SystemExit('Existing admin email is different; no changes made.')
    db.execute('UPDATE admins SET email=? WHERE id=?', (email, admin_id))
    db.commit()
print('Admin email updated. Confirm mailbox ownership through OTP before granting access.')
