"""Passwordless administrator OTP using Resend HTTPS API (staging)."""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
import urllib.error
import urllib.request
from flask import abort, flash, redirect, render_template, request, session, url_for

TTL = 600

def install_email_otp(app):
    required = ('NEXORA_SECRET_KEY', 'NEXORA_ADMIN_EMAIL', 'RESEND_API_KEY')
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise RuntimeError('Missing OTP environment variables: ' + ', '.join(missing))
    allowed = os.environ['NEXORA_ADMIN_EMAIL'].strip().lower()
    key = os.environ['NEXORA_SECRET_KEY']
    if len(key) < 32:
        raise RuntimeError('NEXORA_SECRET_KEY too short')
    db_path = os.path.join(app.instance_path, 'nexora.db')
    with sqlite3.connect(db_path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS otp_challenges (identity TEXT PRIMARY KEY, code_hash TEXT, expires INTEGER, attempts INTEGER, last_sent INTEGER, window_start INTEGER, sends INTEGER)')

    def database():
        db = sqlite3.connect(db_path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def code_hash(code):
        return hmac.new(key.encode(), (allowed + ':' + code).encode(), hashlib.sha256).hexdigest()

    def send_code(code):
        sender = os.environ.get('RESEND_FROM_EMAIL', 'Nexora <onboarding@resend.dev>')
        payload = json.dumps({'from': sender, 'to': [allowed], 'subject': 'Nexora admin verification code', 'text': 'Your Nexora verification code is ' + code + '. It expires in 10 minutes. Do not share this code.'}).encode()
        req = urllib.request.Request('https://<scrubbed-url-domain>/emails', data=payload, method='POST', headers={'Authorization': 'Bearer ' + os.environ['RESEND_API_KEY'], 'Content-Type': 'application/json', 'User-Agent': 'Nexora-OTP/1.0'})
        with urllib.request.urlopen(req, timeout=12) as response:
            if response.status not in (200, 201):
                raise OSError('Email provider rejected request')

    @app.context_processor
    def token_context():
        def otp_csrf_token():
            if '_otp_csrf' not in session:
                session['_otp_csrf'] = secrets.token_urlsafe(32)
            return session['_otp_csrf']
        return {'otp_csrf_token': otp_csrf_token}

    def check_csrf():
        expected = session.get('_otp_csrf', '')
        submitted = request.form.get('csrf_token', '')
        if not expected or not submitted or not hmac.compare_digest(expected, submitted):
            abort(400)

    def login():
        if session.get('admin_id'):
            return redirect(url_for('dashboard'))
        if request.method == 'POST':
            check_csrf()
            email = request.form.get('email', '').strip().lower()
            if email != allowed:
                flash('If this email is authorized, a code will be sent.', 'success')
                return redirect(url_for('login'))
            now = int(time.time())
            with database() as db:
                admin = db.execute('SELECT id FROM admins WHERE lower(email)=?', (allowed,)).fetchone()
                if not admin:
                    flash('Authorized admin account is not provisioned.', 'error')
                    return redirect(url_for('login'))
                row = db.execute('SELECT * FROM otp_challenges WHERE identity=?', (allowed,)).fetchone()
                if row and now - row['window_start'] < 3600 and (row['sends'] >= 5 or now - row['last_sent'] < 60):
                    flash('Please wait before requesting another code.', 'error')
                    return redirect(url_for('login'))
                code = str(secrets.randbelow(1000000)).zfill(6)
                try:
                    send_code(code)
                except (OSError, urllib.error.URLError, ValueError):
                    app.logger.exception('OTP delivery failed')
                    flash('Could not send verification email. Check email provider configuration.', 'error')
                    return redirect(url_for('login'))
                start = row['window_start'] if row and now - row['window_start'] < 3600 else now
                sends = row['sends'] + 1 if row and start == row['window_start'] else 1
                db.execute('INSERT INTO otp_challenges(identity,code_hash,expires,attempts,last_sent,window_start,sends) VALUES(?,?,?,0,?,?,?) ON CONFLICT(identity) DO UPDATE SET code_hash=excluded.code_hash,expires=excluded.expires,attempts=0,last_sent=excluded.last_sent,window_start=excluded.window_start,sends=excluded.sends', (allowed,code_hash(code),now+TTL,now,start,sends))
                db.commit()
            session['otp_pending_email'] = allowed
            return redirect(url_for('otp_verify'))
        return render_template('email_otp_login.html')

    @app.route('/login/verify', methods=['GET', 'POST'])
    def otp_verify():
        if session.get('otp_pending_email') != allowed:
            return redirect(url_for('login'))
        if request.method == 'POST':
            check_csrf()
            code = request.form.get('code', '')
            now = int(time.time())
            with database() as db:
                row = db.execute('SELECT * FROM otp_challenges WHERE identity=?', (allowed,)).fetchone()
                if not row or now > row['expires'] or row['attempts'] >= 5:
                    flash('Code expired or too many attempts.', 'error')
                    return redirect(url_for('login'))
                db.execute('UPDATE otp_challenges SET attempts=attempts+1 WHERE identity=?', (allowed,))
                db.commit()
                if not (len(code) == 6 and code.isascii() and code.isdigit() and hmac.compare_digest(row['code_hash'], code_hash(code))):
                    flash('Incorrect code.', 'error')
                    return redirect(url_for('otp_verify'))
                admin = db.execute('SELECT id,name FROM admins WHERE lower(email)=?', (allowed,)).fetchone()
                if not admin:
                    abort(403)
                db.execute('DELETE FROM otp_challenges WHERE identity=?', (allowed,))
                db.commit()
            session.clear()
            session['admin_id'] = admin['id']
            session['admin_name'] = admin['name']
            return redirect(url_for('dashboard'))
        return render_template('email_otp_verify.html')

    app.view_functions['login'] = login
