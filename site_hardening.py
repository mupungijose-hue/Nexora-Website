"""Public site and CMS input protections, installed by secure_app."""
import io
import re
import sqlite3
import time
from datetime import datetime, timezone
from flask import abort, flash, redirect, request, url_for
from PIL import Image, UnidentifiedImageError

EMAIL = re.compile(r'^[A-Za-z0-9.!#$%&\'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$')
IMAGE_FORMATS = {'PNG', 'JPEG', 'WEBP', 'GIF'}
IMAGE_FIELDS = {'image_file', 'logo_file'}
UPLOAD_ENDPOINTS = {'entity_form', 'service_gallery', 'brand_settings'}

def install_site_hardening(app):
    def homepage():
        return redirect(url_for('public_website'))
    app.view_functions['root'] = homepage

    def contact():
        values = {key: request.form.get(key, '').strip() for key in ('name', 'email', 'subject', 'message')}
        limits = {'name': 100, 'email': 254, 'subject': 160, 'message': 5000}
        if any(not values[k] or len(values[k]) > limits[k] for k in limits) or not EMAIL.fullmatch(values['email']) or '\n' in values['email'] or '\r' in values['email']:
            flash('Please enter a valid name, email, subject and message within the permitted lengths.', 'error')
            return redirect(url_for('public_website') + '#contact')
        # A per-IP submission limit protects the public contact endpoint without logging IP addresses.
        import hashlib
        identity = hashlib.sha256((request.remote_addr or 'unknown').encode()).hexdigest()
        now = int(time.time())
        db = sqlite3.connect(app.config['DATABASE_PATH'], timeout=10)
        try:
            db.execute('CREATE TABLE IF NOT EXISTS contact_limits (identity TEXT NOT NULL, created_at INTEGER NOT NULL)')
            db.execute('DELETE FROM contact_limits WHERE created_at < ?', (now - 3600,))
            if db.execute('SELECT COUNT(*) FROM contact_limits WHERE identity=?', (identity,)).fetchone()[0] >= 5:
                abort(429, description='Too many messages. Please try again later.')
            db.execute('INSERT INTO contact_limits(identity,created_at) VALUES (?,?)', (identity, now))
            db.execute('INSERT INTO messages(name,email,subject,message,created_at) VALUES (?,?,?,?,?)', (*[values[k] for k in ('name','email','subject','message')], datetime.now(timezone.utc).isoformat()))
            db.commit()
        finally:
            db.close()
        flash('Thank you. Your message has been received by Nexora.', 'success')
        return redirect(url_for('public_website') + '#contact')
    app.view_functions['contact_submit'] = contact

    @app.before_request
    def verify_uploads():
        if request.method != 'POST' or request.endpoint not in UPLOAD_ENDPOINTS:
            return
        for field in IMAGE_FIELDS:
            upload = request.files.get(field)
            if not upload or not upload.filename:
                continue
            if '.' not in upload.filename or upload.filename.rsplit('.', 1)[1].lower() not in {'png','jpg','jpeg','webp','gif'}:
                abort(400, description='Unsupported image extension')
            raw = upload.read(5 * 1024 * 1024 + 1)
            if len(raw) > 5 * 1024 * 1024:
                abort(413)
            try:
                with Image.open(io.BytesIO(raw)) as image:
                    image.verify()
                with Image.open(io.BytesIO(raw)) as image:
                    if image.format not in IMAGE_FORMATS or image.width * image.height > 20_000_000:
                        abort(400, description='Invalid image format or dimensions')
                    expected = {'jpg':'JPEG','jpeg':'JPEG','png':'PNG','webp':'WEBP','gif':'GIF'}[upload.filename.rsplit('.',1)[1].lower()]
                    if image.format != expected:
                        abort(400, description='Image content does not match its extension')
            except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
                abort(400, description='Invalid image content')
            upload.stream = io.BytesIO(raw)
