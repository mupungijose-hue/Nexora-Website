"""Public homepage routing and presentation stylesheet for Nexora."""
from flask import redirect, url_for, request
from app import app


def public_homepage():
    return redirect(url_for('public_website'), code=302)

app.view_functions['root'] = public_homepage

@app.after_request
def add_public_stylesheet(response):
    # Inject only into HTML pages, not static assets, admin pages or redirects.
    if request.path.startswith('/website') and response.status_code == 200 and response.mimetype == 'text/html':
        html = response.get_data(as_text=True)
        marker = '</head>'
        if marker in html and 'nexora-polish.css' not in html:
            tag = '<link rel="stylesheet" href="' + url_for('static', filename='assets/css/nexora-polish.css') + '">'
            response.set_data(html.replace(marker, tag + '\n' + marker, 1))
    return response
