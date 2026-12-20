"""Production WSGI entrypoint: serve the public site at /, keep admin protected."""
from app import app

# The original /website/ view renders the public homepage. Reuse it for /.
# No authentication changes are made to /login or /dashboard.
def public_homepage():
    return app.view_functions['public_website']()

app.view_functions['root'] = public_homepage
