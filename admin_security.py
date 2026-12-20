"""Admin authentication enhancements for the existing Flask application."""
import base64
import hashlib
import hmac
import os
import secrets
import sqlite3
import struct
import time
from datetime import datetime, timezone
from functools import wraps
from flask import abort, flash, g, redirect, render_template_string, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

LOGIN_WINDOW = 900
LOGIN_LIMIT = 5

def _db(app):
    db = sqlite3.connect(app.config['DATABASE_PATH'], timeout=10)
    db.row_factory = sqlite3.Row
    return db

def _audit(db, admin_id, event, details=''):
    db.execute('INSERT INTO admin_audit (admin_id,event,details,created_at) VALUES (?,?,?,?)', (admin_id,event,details[:250],datetime.now(timezone.utc).isoformat()))

def _totp(secret, step=None):
    counter = int(time.time() // 30) if step is None else step
    key = base64.b32decode(secret, casefold=True)
    digest = hmac.new(key, struct.pack('>Q', counter), hashlib.sha1).digest()
    offset = digest[-1] & 15
    number = struct.unpack('>I', digest[offset:offset+4])[0] & 0x7fffffff
    return str(number % 1000000).zfill(6)

def _valid_totp(secret, code):
    if not code or len(code) != 6 or not code.isascii() or not code.isdigit():
        return False
    now = int(time.time() // 30)
    return any(hmac.compare_digest(_totp(secret, now + delta), code) for delta in (-1,0,1))

def install_admin_security(app):
    app.config['DATABASE_PATH'] = os.path.join(os.path.dirname(__file__), 'instance', 'nexora.db')
    with _db(app) as db:
        columns = {r['name'] for r in db.execute('PRAGMA table_info(admins)')}
        for name, sql in [('role', "TEXT NOT NULL DEFAULT 'editor'"), ('totp_secret', 'TEXT'), ('totp_pending', 'TEXT')]:
            if name not in columns:
                db.execute(f'ALTER TABLE admins ADD COLUMN {name} {sql}')
        db.executescript('''CREATE TABLE IF NOT EXISTS admin_audit (id INTEGER PRIMARY KEY, admin_id INTEGER, event TEXT NOT NULL, details TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_attempts (id INTEGER PRIMARY KEY, identity_hash TEXT NOT NULL, created_at INTEGER NOT NULL);''')
        # Existing admins are not silently promoted to superadmin. Assign one explicitly using a trusted DB migration.

    def active_admin():
        aid = session.get('admin_id')
        if not aid or not session.get('mfa_verified'):
            return None
        with _db(app) as db:
            return db.execute('SELECT id,name,email,role FROM admins WHERE id=?', (aid,)).fetchone()

    @app.before_request
    def enforce_admin_mfa():
        if request.endpoint in ('static','login','logout','admin_mfa','admin_mfa_setup','admin_mfa_confirm','admin_bootstrap') or request.path.startswith('/website/') or request.endpoint in ('public_website','public_blog','public_blog_detail','contact_submit','artificial','software','cybersecurity','consulting','ai_agents','cloud_infra'):
            return
        if 'admin_id' in session and not session.get('mfa_verified'):
            return redirect(url_for('admin_mfa'))
        if 'admin_id' in session and not active_admin():
            session.clear()
            return redirect(url_for('login'))
        if request.endpoint == 'admins' and request.method == 'POST':
            user = active_admin()
            if not user or user['role'] != 'superadmin':
                abort(403)

    @app.route('/admin/mfa', methods=['GET','POST'])
    def admin_mfa():
        aid = session.get('admin_id')
        if not aid:
            return redirect(url_for('login'))
        with _db(app) as db:
            user = db.execute('SELECT * FROM admins WHERE id=?',(aid,)).fetchone()
            if not user:
                session.clear(); return redirect(url_for('login'))
            if not user['totp_secret']:
                return redirect(url_for('admin_mfa_setup'))
            if request.method == 'POST':
                if _valid_totp(user['totp_secret'],request.form.get('code','')):
                    session['mfa_verified'] = True
                    _audit(db,aid,'login_success'); db.commit()
                    return redirect(url_for('dashboard'))
                _audit(db,aid,'mfa_failure'); db.commit()
        return render_template_string('''<h1>Admin verification</h1><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Authenticator code <input name="code" inputmode="numeric" autocomplete="one-time-code" required></label><button>Verify</button></form>''')

    @app.route('/admin/mfa/setup', methods=['GET','POST'])
    def admin_mfa_setup():
        aid = session.get('admin_id')
        if not aid:
            return redirect(url_for('login'))
        with _db(app) as db:
            user = db.execute('SELECT * FROM admins WHERE id=?',(aid,)).fetchone()
            if not user: abort(403)
            if user['totp_secret']: return redirect(url_for('admin_mfa'))
            secret = user['totp_pending']
            if not secret:
                secret = base64.b32encode(secrets.token_bytes(20)).decode().rstrip('=')
                db.execute('UPDATE admins SET totp_pending=? WHERE id=?',(secret,aid)); db.commit()
            if request.method == 'POST':
                if _valid_totp(secret,request.form.get('code','')):
                    db.execute('UPDATE admins SET totp_secret=?,totp_pending=NULL WHERE id=?',(secret,aid))
                    _audit(db,aid,'mfa_enabled'); db.commit()
                    session['mfa_verified']=True
                    return redirect(url_for('dashboard'))
                flash('Invalid authenticator code','error')
            return render_template_string('''<h1>Set up authenticator</h1><p>Enter this secret in your authenticator app: <code>{{ secret }}</code></p><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Six-digit code <input name="code" required inputmode="numeric"></label><button>Enable MFA</button></form>''',secret=secret)

    @app.route('/admin/password', methods=['GET','POST'])
    def admin_password():
        user = active_admin()
        if not user: return redirect(url_for('login'))
        if request.method == 'POST':
            with _db(app) as db:
                record = db.execute('SELECT password_hash FROM admins WHERE id=?',(user['id'],)).fetchone()
                new = request.form.get('new_password','')
                if not check_password_hash(record['password_hash'],request.form.get('current_password','')) or len(new)<12 or new != request.form.get('confirm_password',''):
                    flash('Check current password, confirmation and minimum 12 characters','error')
                else:
                    db.execute('UPDATE admins SET password_hash=? WHERE id=?',(generate_password_hash(new),user['id']))
                    _audit(db,user['id'],'password_changed'); db.commit()
                    session.clear()
                    return redirect(url_for('login'))
        return render_template_string('''<h1>Change password</h1><form method="post"><input type="hidden" name="csrf_token" value="{{ csrf_token() }}"><label>Current password <input type="password" name="current_password" required></label><label>New password <input type="password" name="new_password" minlength="12" required></label><label>Confirm <input type="password" name="confirm_password" required></label><button>Change password</button></form>''')

    @app.before_request
    def login_rate_limit():
        if request.endpoint != 'login' or request.method != 'POST': return
        identity = (request.form.get('email','').strip().lower() + '|' + request.remote_addr.__str__()).encode()
        digest = hashlib.sha256(identity).hexdigest()
        now = int(time.time())
        with _db(app) as db:
            db.execute('DELETE FROM login_attempts WHERE created_at < ?', (now-LOGIN_WINDOW,))
            count = db.execute('SELECT COUNT(*) FROM login_attempts WHERE identity_hash=?',(digest,)).fetchone()[0]
            if count >= LOGIN_LIMIT:
                abort(429,description='Too many login attempts. Try again later.')
            db.execute('INSERT INTO login_attempts(identity_hash,created_at) VALUES (?,?)',(digest,now))
            db.commit()

    @app.after_request
    def audit_mutations(response):
        if request.method in ('POST','PUT','PATCH','DELETE') and session.get('admin_id') and request.endpoint not in ('login','admin_mfa','admin_mfa_setup','admin_password'):
            try:
                with _db(app) as db:
                    _audit(db,session['admin_id'],'admin_request',f'{request.endpoint} status={response.status_code}')
                    db.commit()
            except sqlite3.Error:
                app.logger.exception('Failed to write admin audit')
        return response
