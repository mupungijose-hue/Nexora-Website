"""Production entrypoint: direct visitors to the working public site."""
from flask import redirect, url_for
from app import app

# The public template uses relative assets/... URLs. Rendering it directly at /
# resolves them to /assets/... instead of /website/assets/..., leaving the
# loading overlay visible. Redirecting to /website/ preserves correct paths.
def public_homepage():
    return redirect(url_for('public_website'), code=302)

app.view_functions['root'] = public_homepage
