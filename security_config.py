import os
import secrets
from flask import abort, request, session


def configure_security(app):
    secret = os.environ.get('NEXORA_SECRET_KEY', '')
    if len(secret) < 32 or secret == 'change-this-before-production':
        raise RuntimeError('NEXORA_SECRET_KEY must be a unique random secret of at least 32 characters')
    app.config.update(SECRET_KEY=secret, SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.environ.get('NEXORA_ENV', 'production') != 'development',
                      PERMANENT_SESSION_LIFETIME=1800)

    @app.before_request
    def csrf_protect():
        if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
            expected = session.get('_csrf_token', '')
            supplied = request.form.get('csrf_token', '') or request.headers.get('X-CSRF-Token', '')
            if not expected or not supplied or not secrets.compare_digest(expected, supplied):
                abort(400, description='Invalid CSRF token')

    @app.context_processor
    def csrf_context():
        def csrf_token():
            if '_csrf_token' not in session:
                session['_csrf_token'] = secrets.token_urlsafe(32)
            return session['_csrf_token']
        return {'csrf_token': csrf_token}

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        return response
