"""Public homepage routing and scoped visual improvements."""
from flask import redirect, url_for, request
from app import app

def public_homepage():
    return redirect(url_for('public_website'), code=302)

app.view_functions['root'] = public_homepage

@app.after_request
def add_public_stylesheets(response):
    if request.path.startswith('/website') and response.status_code == 200 and response.mimetype == 'text/html':
        html = response.get_data(as_text=True)
        marker = '</head>'
        if marker in html:
            links = ''
            for name in ('nexora-polish.css', 'nexora-final-refinements.css'):
                if name not in html:
                    links += '<link rel="stylesheet" href="' + url_for('static', filename='assets/css/' + name) + '">\n'
            if links:
                response.set_data(html.replace(marker, links + marker, 1))
    return response
