"""Staging tests; never run against production database."""
import io
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from flask import Flask
from site_hardening import install_site_hardening

@pytest.fixture
def app(tmp_path):
    app = Flask(__name__)
    app.secret_key = 'test-only-secret-not-for-production'
    app.config['DATABASE_PATH'] = str(tmp_path / 'test.db')
    app.add_url_rule('/', 'root', lambda: 'old')
    app.add_url_rule('/website/', 'public_website', lambda: 'homepage')
    app.add_url_rule('/contact', 'contact_submit', lambda: 'old', methods=['POST'])
    app.add_url_rule('/upload', 'entity_form', lambda: 'ok', methods=['POST'])
    import sqlite3
    with sqlite3.connect(app.config['DATABASE_PATH']) as db:
        db.execute('CREATE TABLE messages(id INTEGER PRIMARY KEY, name TEXT, email TEXT, subject TEXT, message TEXT, created_at TEXT)')
    install_site_hardening(app)
    app.testing = True
    return app

def test_root_redirects_to_public_site(app):
    response = app.test_client().get('/')
    assert response.status_code == 302 and response.location.endswith('/website/')

def test_contact_rejects_invalid_email(app):
    response = app.test_client().post('/contact', data=dict(name='Jane', email='bad-email', subject='Hello', message='Hi'))
    assert response.status_code == 302
    import sqlite3
    with sqlite3.connect(app.config['DATABASE_PATH']) as db:
        assert db.execute('SELECT COUNT(*) FROM messages').fetchone()[0] == 0

def test_contact_accepts_valid_message(app):
    response = app.test_client().post('/contact', data=dict(name='Jane', email='jane@example.org', subject='Hello', message='Hi'))
    assert response.status_code == 302
    import sqlite3
    with sqlite3.connect(app.config['DATABASE_PATH']) as db:
        assert db.execute('SELECT COUNT(*) FROM messages').fetchone()[0] == 1

def test_rejects_fake_image(app):
    response = app.test_client().post('/upload', data={'image_file': (io.BytesIO(b'not an image'), 'fake.png')}, content_type='multipart/form-data')
    assert response.status_code == 400
