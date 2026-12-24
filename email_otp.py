"""Passwordless email OTP for a pre-provisioned, allowlisted administrator.
Requires persistent private SQLite storage, a working SMTP service and HTTPS.
"""
import hashlib
import hmac
import os
import secrets
import smtplib
import sqlite3
import time
from email.message import EmailMessage
from flask import abort, flash, redirect, render_template, request, session, url_for

TTL = 600
RESEND = 60
MAX_SEND = 5
MAX_VERIFY = 5


def install_email_otp(app):
    required = ('NEXORA_SECRET_KEY','NEXORA_ADMIN_EMAIL','NEXORA_SMTP_HOST','NEXORA_SMTP_USER','NEXORA_SMTP_PASSWORD','NEXORA_SMTP_FROM')
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError('Email OTP configuration missing: ' + ', '.join(missing))
    if len(os.environ['NEXORA_SECRET_KEY']) < 32:
        raise RuntimeError('NEXORA_SECRET_KEY must be at least 32 characters')
    allowed = os.environ['NEXORA_ADMIN_EMAIL'].strip().lower()
    db_path = os.environ.get('NEXORA_DATABASE_PATH', os.path.join(app.instance_path, 'nexora.db'))
    with sqlite3.connect(db_path) as db:
        db.execute('''CREATE TABLE IF NOT EXISTS email_otp_attempts (identity TEXT PRIMARY KEY, window_start INTEGER NOT NULL, sent INTEGER NOT NULL DEFAULT 0, last_sent INTEGER NOT NULL DEFAULT 0, code_hash TEXT, expires INTEGER NOT NULL DEFAULT 0, tries INTEGER NOT NULL DEFAULT 0)''')

    def database():
        conn = sqlite3.connect(db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def digest(code, email):
        return hmac.new(os.environ['NEXORA_SECRET_KEY'].encode(), (email + ':' + code).encode(), hashlib.sha256).hexdigest()

    def mail(code):
        message = EmailMessage()
        message['Subject'] = 'Nexora admin verification code'
        message['From'] = os.environ['NEXORA_SMTP_FROM']
        message['To'] = allowed
        message.set_content('Your Nexora admin verification code is ' + code + '. It expires in 10 minutes. If you did not request it, ignore this email.')
        port = int(os.environ.get('NEXORA_SMTP_PORT', '587'))
        if port == 465:
            client = smtplib.SMTP_SSL(os.environ['NEXORA_SMTP_HOST'], port, timeout=10)
        else:
            client = smtplib.SMTP(os.environ['NEXORA_SMTP_HOST'], port, timeout=10)
        with client:
            if port != 465:
                client.starttls()
            client.login(os.environ['NEXORA_SMTP_USER'], os.environ['NEXORA_SMTP_PASSWORD'])
            client.send_message(message)

    @app.context_processor
    def csrf_context():
        def csrf_token():
            if '_otp_csrf' not in session:
                session['_otp_csrf'] = secrets.token_urlsafe(32)
            return session['_otp_csrf']
        return {'otp_csrf_token': csrf_token}

    def valid_csrf():
        expected = session.get('_otp_csrf', '')
        provided = request.form.get('csrf_token', '')
        return bool(expected and provided and hmac.compare_digest(expected, provided))

    def login():
        if session.get('admin_id'):
            return redirect(url_for('dashboard'))
        if request.method == 'POST':
            if not valid_csrf():
                abort(400)
            email = request.form.get('email', '').strip().lower()
            if email != allowed:
                flash('If this email is authorized, a code will be sent.', 'success')
                return redirect(url_for('login'))
            now = int(time.time())
            with database() as db:
                admin = db.execute('SELECT id FROM admins WHERE lower(email)=?', (allowed,)).fetchone()
                if not admin:
                    flash('Admin account has not been provisioned. Contact the site owner.', 'error')
                    return redirect(url_for('login'))
                row = db.execute('SELECT * FROM email_otp_attempts WHERE identity=?', (allowed,)).fetchone()
                if row and now - row['window_start'] < 3600 and (row['sent'] >= MAX_SEND or now - row['last_sent'] < RESEND):
                    flash('Please wait before requesting another code.', 'error')
                    return redirect(url_for('login'))
                code = str(secrets.randbelow(1000000)).zfill(6)
                try:
                    mail(code)
                except (OSError, smtplib.SMTPException):
                    app.logger.exception('OTP email delivery failed')
                    flash('Verification email could not be sent. Try again later.', 'error')
                    return redirect(url_for('login'))
                start = row['window_start'] if row and now-row['window_start'] < 3600 else now
                sent = row['sent'] + 1 if row and start == row['window_start'] else 1
                db.execute('INSERT INTO email_otp_attempts(identity,window_start,sent,last_sent,code_hash,expires,tries) VALUES(?,?,?,?,?,?,0) ON CONFLICT(identity) DO UPDATE SET window_start=excluded.window_start,sent=excluded.sent,last_sent=excluded.last_sent,code_hash=excluded.code_hash,expires=excluded.expires,tries=0', (allowed,start,sent,now,digest(code,allowed),now+TTL))
                db.commit()
            session['otp_pending_email'] = allowed
            return redirect(url_for('otp_verify'))
        return render_template('email_otp_login.html')

    @app.route('/login/verify', methods=['GET','POST'])
    def otp_verify():
        email = session.get('otp_pending_email')
        if email != allowed:
            return redirect(url_for('login'))
        if request.method == 'POST':
            if not valid_csrf():
                abort(400)
            code = request.form.get('code','')
            now = int(time.time())
            with database() as db:
                row = db.execute('SELECT * FROM email_otp_attempts WHERE identity=?', (allowed,)).fetchone()
                if not row or now > row['expires'] or row['tries'] >= MAX_VERIFY:
                    flash('Code expired or too many attempts. Request a new code.', 'error')
                    return redirect(url_for('login'))
                db.execute('UPDATE email_otp_attempts SET tries=tries+1 WHERE identity=?',(allowed,))
                db.commit()
                if not (len(code)==6 and code.isascii() and code.isdigit() and hmac.compare_digest(row['code_hash'] or '',digest(code,allowed))):
                    flash('Invalid verification code.', 'error')
                    return redirect(url_for('otp_verify'))
                admin = db.execute('SELECT id,name FROM admins WHERE lower(email)=?', (allowed,)).fetchone()
                if not admin:
                    abort(403)
                db.execute('DELETE FROM email_otp_attempts WHERE identity=?', (allowed,))
                db.commit()
            session.clear()
            session['admin_id'] = admin['id']
            session['admin_name'] = admin['name']
            return redirect(url_for('dashboard'))
        return render_template('email_otp_verify.html')

    app.view_functions['login'] = login
