import os
import secrets
from datetime import timedelta
from flask import abort, request, session


def configure_security(app):
    key = os.environ.get('NEXORA_SECRET_KEY', '')
    if len(key) < 32 or key == 'change-this-before-production':
        raise RuntimeError('Set NEXORA_SECRET_KEY to a unique random secret of at least 32 characters')
    app.config.update(SECRET_KEY=key, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SECURE=os.environ.get('NEXORA_LOCAL_HTTP') != '1',
                      SESSION_COOKIE_SAMESITE='Lax', PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
                      MAX_CONTENT_LENGTH=5 * 1024 * 1024)

    @app.context_processor
    def csrf_context():
        def csrf_token():
            if '_csrf_token' not in session:
                session['_csrf_token'] = secrets.token_urlsafe(32)
            return session['_csrf_token']
        return {'csrf_token': csrf_token}

    @app.before_request
    def verify_csrf():
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            expected = session.get('_csrf_token')
            supplied = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
            if not expected or not supplied or not secrets.compare_digest(expected, supplied):
                abort(400, description='Invalid CSRF token')

    @app.after_request
    def security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Cache-Control'] = 'no-store' if request.path.startswith(('/login', '/dashboard', '/admins')) else response.headers.get('Cache-Control', 'private')
        return response
