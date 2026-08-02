import os
import sqlite3
import uuid
from datetime import datetime
from functools import wraps

from flask import Flask, flash, g, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "instance", "nexora.db")
# The public website copy sits next to this admin folder in the outputs directory.
#PUBLIC_SITE_DIR = os.path.join(os.path.dirname(BASE_DIR), "Nexora-modernized")
PUBLIC_SITE_DIR = os.path.join(BASE_DIR, "website")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("NEXORA_SECRET_KEY", "change-this-before-production")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS admins (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          email TEXT NOT NULL UNIQUE,
          password_hash TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS services (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          title TEXT NOT NULL,
          description TEXT NOT NULL,
          icon TEXT DEFAULT 'bi-stars',
          is_active INTEGER NOT NULL DEFAULT 1,
          sort_order INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS projects (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          title TEXT NOT NULL,
          category TEXT NOT NULL,
          summary TEXT NOT NULL,
          project_url TEXT,
          image_url TEXT,
          status TEXT NOT NULL DEFAULT 'Published',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS posts (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          title TEXT NOT NULL,
          category TEXT NOT NULL,
          excerpt TEXT NOT NULL,
          content TEXT,
          image_url TEXT,
          status TEXT NOT NULL DEFAULT 'Draft',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS messages (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          email TEXT NOT NULL,
          subject TEXT NOT NULL,
          message TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'New',
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS team_members (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, role TEXT NOT NULL,
          bio TEXT NOT NULL, image_url TEXT, status TEXT NOT NULL DEFAULT 'Published', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS testimonials (
          id INTEGER PRIMARY KEY AUTOINCREMENT, client_name TEXT NOT NULL, role TEXT NOT NULL,
          quote TEXT NOT NULL, image_url TEXT, status TEXT NOT NULL DEFAULT 'Published', created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS service_gallery_images (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          service_key TEXT NOT NULL,
          image_url TEXT NOT NULL,
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS site_settings (
          setting_key TEXT PRIMARY KEY,
          setting_value TEXT
        );
        """
    )
    for table, column in (("projects", "image_url"), ("posts", "image_url"), ("testimonials", "image_url")):
        columns = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
        if column not in columns:
            db.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")
    # Preserve the two original team photos after moving to local image uploads.
    db.execute("UPDATE team_members SET image_url = ? WHERE id = 1 AND (image_url IS NULL OR image_url IN ('', 'None'))", ("/static/assets/img/team/team-2.png",))
    db.execute("UPDATE team_members SET image_url = ? WHERE id = 2 AND image_url LIKE 'https://share.google/%'", ("/static/assets/img/team/team-1.png",))
    if not db.execute("SELECT id FROM admins LIMIT 1").fetchone():
        db.execute(
            "INSERT INTO admins (name, email, password_hash) VALUES (?, ?, ?)",
            ("Nexora Admin", "admin@nexora.local", generate_password_hash("ChangeMe123!")),
        )
    if not db.execute("SELECT id FROM services LIMIT 1").fetchone():
        now = datetime.now().isoformat(timespec="minutes")
        db.executemany(
            "INSERT INTO services (title, description, icon, sort_order, created_at) VALUES (?, ?, ?, ?, ?)",
            [
                ("AI & Automation", "Automate repetitive work with intelligent workflows.", "bi-cpu", 1, now),
                ("Software Development", "Secure, scalable web and business applications.", "bi-code-slash", 2, now),
                ("Cybersecurity", "Practical protection for systems, users, and data.", "bi-shield-check", 3, now),
            ],
        )
    if not db.execute("SELECT id FROM projects LIMIT 1").fetchone():
        now = datetime.now().isoformat(timespec="minutes")
        db.executemany(
            "INSERT INTO projects (title, category, summary, status, created_at) VALUES (?, ?, ?, ?, ?)",
            [
                ("Automation Platform", "AI & Automation", "Workflow automation for a growing business.", "Published", now),
                ("Secure Client Portal", "Software", "A secure portal for customers and operations teams.", "Draft", now),
            ],
        )
    if not db.execute("SELECT id FROM team_members LIMIT 1").fetchone():
        now = datetime.now().isoformat(timespec="minutes")
        db.execute("INSERT INTO team_members (name, role, bio, status, created_at) VALUES (?, ?, ?, ?, ?)", ("Nexora Team", "Technology Specialists", "A dedicated team creating reliable digital solutions.", "Published", now))
    if not db.execute("SELECT id FROM testimonials LIMIT 1").fetchone():
        now = datetime.now().isoformat(timespec="minutes")
        db.execute("INSERT INTO testimonials (client_name, role, quote, status, created_at) VALUES (?, ?, ?, ?, ?)", ("Nexora Client", "Business Owner", "Nexora delivered practical technology solutions and excellent support.", "Published", now))
    db.commit()


SERVICE_PAGES = {
    "artificial": ("artificial.html", "AI & Automation"),
    "software": ("software.html", "Software Development"),
    "cybersecurity": ("cybersecurity.html", "Cybersecurity"),
    "consulting": ("consulting.html", "IT Consulting"),
    "ai-agents": ("ai_agents.html", "AI Agents"),
    "cloud-infra": ("cloud_infra.html", "Cloud & Infrastructure"),
}


def render_service_page(service_key):
    template, service_name = SERVICE_PAGES[service_key]
    images = get_db().execute("SELECT * FROM service_gallery_images WHERE service_key = ? ORDER BY id", (service_key,)).fetchall()
    logo = get_db().execute("SELECT setting_value FROM site_settings WHERE setting_key = 'service_logo'").fetchone()
    return render_template(template, service_key=service_key, service_name=service_name, service_images=images, site_logo=logo['setting_value'] if logo else None)


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "admin_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped_view


@app.route("/")
def root():
    return redirect(url_for("dashboard"))



@app.route("/website/")
@app.route("/website/<path:filename>")
def public_website(filename="index.html"):
    """Serve the public Nexora pages and their assets from the admin project."""
    if filename == "index.html":
        db = get_db()
        return render_template("public_index.html",
            services=db.execute("SELECT * FROM services WHERE is_active = 1 ORDER BY sort_order, id").fetchall(),
            projects=db.execute("SELECT * FROM projects WHERE status = 'Published' ORDER BY id DESC").fetchall(),
            posts=db.execute("SELECT * FROM posts WHERE status = 'Published' ORDER BY id DESC LIMIT 3").fetchall(),
            team_members=db.execute("SELECT * FROM team_members WHERE status = 'Published' ORDER BY id").fetchall(),
            testimonials=db.execute("SELECT * FROM testimonials WHERE status = 'Published' ORDER BY id DESC").fetchall())
    return send_from_directory(PUBLIC_SITE_DIR, filename)


@app.route("/website/blog")
def public_blog():
    posts = get_db().execute(
        "SELECT * FROM posts WHERE status = 'Published' ORDER BY id DESC"
    ).fetchall()
    return render_template("public_blog.html", posts=posts)


@app.route("/website/blog/<int:post_id>")
def public_blog_detail(post_id):
    post = get_db().execute(
        "SELECT * FROM posts WHERE id = ? AND status = 'Published'", (post_id,)
    ).fetchone()
    if not post:
        return "Not found", 404
    return render_template("public_blog_detail.html", post=post)


@app.post("/contact")
def contact_submit():
    name, email = request.form.get("name", "").strip(), request.form.get("email", "").strip()
    subject, message = request.form.get("subject", "").strip(), request.form.get("message", "").strip()
    if not all([name, email, subject, message]):
        flash("Please complete all contact fields.", "error")
        return redirect(url_for("public_website") + "#contact")
    get_db().execute("INSERT INTO messages (name, email, subject, message, created_at) VALUES (?, ?, ?, ?, ?)", (name, email, subject, message, datetime.now().isoformat(timespec="minutes")))
    get_db().commit()
    flash("Thank you. Your message has been received by Nexora.", "success")
    return redirect(url_for("public_website") + "#contact")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "admin_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        admin = get_db().execute("SELECT * FROM admins WHERE email = ?", (request.form["email"].strip().lower(),)).fetchone()
        if admin and check_password_hash(admin["password_hash"], request.form["password"]):
            session.clear()
            session["admin_id"] = admin["id"]
            session["admin_name"] = admin["name"]
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    counts = {
        "messages": db.execute("SELECT COUNT(*) FROM messages WHERE status = 'New'").fetchone()[0],
        "services": db.execute("SELECT COUNT(*) FROM services WHERE is_active = 1").fetchone()[0],
        "projects": db.execute("SELECT COUNT(*) FROM projects WHERE status = 'Published'").fetchone()[0],
        "drafts": db.execute("SELECT COUNT(*) FROM posts WHERE status = 'Draft'").fetchone()[0],
    }
    messages = db.execute("SELECT * FROM messages ORDER BY id DESC LIMIT 5").fetchall()
    return render_template("dashboard.html", counts=counts, messages=messages)


ENTITY_CONFIG = {
    "services": {
        "table": "services", "title": "Services", "fields": ["title", "description", "icon", "sort_order", "is_active"],
        "labels": {"title": "Service title", "description": "Short description", "icon": "Bootstrap icon class", "sort_order": "Display order", "is_active": "Visibility"},
    },
    "projects": {
        "table": "projects", "title": "Portfolio Projects", "fields": ["title", "category", "summary", "project_url", "image_url", "status"],
        "labels": {"title": "Project title", "category": "Category", "summary": "Summary", "project_url": "Project URL", "image_url": "Project image", "status": "Status"},
    },
    "posts": {
        "table": "posts", "title": "Blog Posts", "fields": ["title", "category", "excerpt", "content", "image_url", "status"],
        "labels": {"title": "Post title", "category": "Category", "excerpt": "Excerpt", "content": "Content", "image_url": "Featured image", "status": "Status"},
    },
    "team": {
        "table": "team_members", "title": "Team Members", "fields": ["name", "role", "bio", "image_url", "status"],
        "labels": {"name": "Full name", "role": "Role", "bio": "Biography", "image_url": "Team photo", "status": "Status"},
    },
    "testimonials": {
        "table": "testimonials", "title": "Testimonials", "fields": ["client_name", "role", "quote", "image_url", "status"],
        "labels": {"client_name": "Client name", "role": "Client role", "quote": "Testimonial", "image_url": "Client photo", "status": "Status"},
    },
}


@app.route("/<entity>")
@login_required
def entity_list(entity):
    config = ENTITY_CONFIG.get(entity)
    if not config:
        return "Not found", 404
    rows = get_db().execute(f"SELECT * FROM {config['table']} ORDER BY id DESC").fetchall()
    return render_template("entity_list.html", entity=entity, config=config, rows=rows)


@app.route("/<entity>/new", methods=["GET", "POST"])
@app.route("/<entity>/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def entity_form(entity, item_id=None):
    config = ENTITY_CONFIG.get(entity)
    if not config:
        return "Not found", 404
    db = get_db()
    item = db.execute(f"SELECT * FROM {config['table']} WHERE id = ?", (item_id,)).fetchone() if item_id else None
    if item_id and not item:
        return "Not found", 404
    if request.method == "POST":
        values = []
        for field in config["fields"]:
            if field == "image_url":
                uploaded_image = request.files.get("image_file")
                if uploaded_image and uploaded_image.filename:
                    filename = secure_filename(uploaded_image.filename)
                    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
                    if extension not in ALLOWED_IMAGE_EXTENSIONS:
                        flash("Please upload a PNG, JPG, JPEG, WEBP, or GIF image.", "error")
                        return render_template("entity_form.html", entity=entity, config=config, item=item)
                    folder = os.path.join(app.static_folder, "uploads", entity)
                    os.makedirs(folder, exist_ok=True)
                    saved_name = f"{uuid.uuid4().hex}.{extension}"
                    uploaded_image.save(os.path.join(folder, saved_name))
                    values.append(url_for("static", filename=f"uploads/{entity}/{saved_name}"))
                else:
                    values.append(item[field] if item else "")
            else:
                values.append(request.form.get(field, "").strip())
        if not values[0] or not values[1]:
            flash("Please complete the required fields.", "error")
        elif item:
            assignments = ", ".join(f"{field} = ?" for field in config["fields"])
            db.execute(f"UPDATE {config['table']} SET {assignments} WHERE id = ?", values + [item_id])
            db.commit()
            flash("Changes saved.", "success")
            return redirect(url_for("entity_list", entity=entity))
        else:
            columns = ", ".join(config["fields"] + ["created_at"])
            placeholders = ", ".join("?" for _ in config["fields"] + ["created_at"])
            db.execute(f"INSERT INTO {config['table']} ({columns}) VALUES ({placeholders})", values + [datetime.now().isoformat(timespec="minutes")])
            db.commit()
            flash("New item created.", "success")
            return redirect(url_for("entity_list", entity=entity))
    return render_template("entity_form.html", entity=entity, config=config, item=item)


@app.post("/<entity>/<int:item_id>/delete")
@login_required
def entity_delete(entity, item_id):
    config = ENTITY_CONFIG.get(entity)
    if not config:
        return "Not found", 404
    get_db().execute(f"DELETE FROM {config['table']} WHERE id = ?", (item_id,))
    get_db().commit()
    flash("Item deleted.", "success")
    return redirect(url_for("entity_list", entity=entity))


@app.route("/messages")
@login_required
def messages():
    rows = get_db().execute("SELECT * FROM messages ORDER BY id DESC").fetchall()
    return render_template("messages.html", rows=rows)


@app.route("/admins", methods=["GET", "POST"])
@login_required
def admins():
    db = get_db()
    if request.method == "POST":
        name, email, password = request.form.get("name", "").strip(), request.form.get("email", "").strip().lower(), request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter a name, email, and a password with at least 8 characters.", "error")
        else:
            try:
                db.execute("INSERT INTO admins (name, email, password_hash) VALUES (?, ?, ?)", (name, email, generate_password_hash(password)))
                db.commit(); flash("Admin user added.", "success")
                return redirect(url_for("admins"))
            except sqlite3.IntegrityError:
                flash("That email already has an admin account.", "error")
    return render_template("admins.html", rows=db.execute("SELECT id, name, email FROM admins ORDER BY id").fetchall())


@app.post("/messages/<int:item_id>/status")
@login_required
def message_status(item_id):
    status = request.form.get("status", "New")
    if status not in {"New", "In Progress", "Replied", "Closed"}:
        return "Invalid status", 400
    get_db().execute("UPDATE messages SET status = ? WHERE id = ?", (status, item_id))
    get_db().commit()
    flash("Message status updated.", "success")
    return redirect(url_for("messages"))

@app.route('/artificial')
def artificial():
    return render_service_page('artificial')

@app.route('/software')
def software():
    return render_service_page('software')


@app.route('/cybersecurity')
def cybersecurity():
    return render_service_page('cybersecurity')


@app.route('/consulting')
def consulting():
    return render_service_page('consulting')


@app.route('/ai-agents')
def ai_agents():
    return render_service_page('ai-agents')


@app.route('/cloud-infra')
def cloud_infra():
    return render_service_page('cloud-infra')


@app.route('/service-gallery', methods=['GET', 'POST'])
@login_required
def service_gallery():
    db = get_db()
    if request.method == 'POST':
        service_key, image = request.form.get('service_key', ''), request.files.get('image_file')
        if service_key not in SERVICE_PAGES:
            flash('Choose a valid service.', 'error')
        elif not image or not image.filename:
            flash('Choose an image to upload.', 'error')
        elif db.execute('SELECT COUNT(*) FROM service_gallery_images WHERE service_key = ?', (service_key,)).fetchone()[0] >= 6:
            flash('Each service can have a maximum of six gallery images.', 'error')
        else:
            filename = secure_filename(image.filename)
            extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
            if extension not in ALLOWED_IMAGE_EXTENSIONS:
                flash('Please upload a PNG, JPG, JPEG, WEBP, or GIF image.', 'error')
            else:
                folder = os.path.join(app.static_folder, 'uploads', 'service-gallery', service_key)
                os.makedirs(folder, exist_ok=True)
                saved_name = f'{uuid.uuid4().hex}.{extension}'
                image.save(os.path.join(folder, saved_name))
                db.execute('INSERT INTO service_gallery_images (service_key, image_url, created_at) VALUES (?, ?, ?)', (service_key, url_for('static', filename=f'uploads/service-gallery/{service_key}/{saved_name}'), datetime.now().isoformat(timespec='minutes')))
                db.commit()
                flash('Gallery image uploaded.', 'success')
                return redirect(url_for('service_gallery'))
    images = db.execute('SELECT * FROM service_gallery_images ORDER BY service_key, id').fetchall()
    return render_template('service_gallery.html', services=SERVICE_PAGES, images=images)


@app.post('/service-gallery/<int:image_id>/delete')
@login_required
def service_gallery_delete(image_id):
    db = get_db()
    db.execute('DELETE FROM service_gallery_images WHERE id = ?', (image_id,))
    db.commit()
    flash('Gallery image removed.', 'success')
    return redirect(url_for('service_gallery'))


@app.route('/brand-settings', methods=['GET', 'POST'])
@login_required
def brand_settings():
    db = get_db()
    if request.method == 'POST':
        image = request.files.get('logo_file')
        if not image or not image.filename:
            flash('Choose a logo image to upload.', 'error')
        else:
            filename = secure_filename(image.filename)
            extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
            if extension not in ALLOWED_IMAGE_EXTENSIONS:
                flash('Please upload a PNG, JPG, JPEG, WEBP, or GIF logo.', 'error')
            else:
                folder = os.path.join(app.static_folder, 'uploads', 'branding')
                os.makedirs(folder, exist_ok=True)
                saved_name = f'logo-{uuid.uuid4().hex}.{extension}'
                image.save(os.path.join(folder, saved_name))
                logo_url = url_for('static', filename=f'uploads/branding/{saved_name}')
                db.execute("INSERT INTO site_settings (setting_key, setting_value) VALUES ('service_logo', ?) ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value", (logo_url,))
                db.commit()
                flash('Service-page logo updated.', 'success')
                return redirect(url_for('brand_settings'))
    logo = db.execute("SELECT setting_value FROM site_settings WHERE setting_key = 'service_logo'").fetchone()
    return render_template('brand_settings.html', logo_url=logo['setting_value'] if logo else None)

@app.post("/seed-message")
@login_required
def seed_message():
    get_db().execute(
        "INSERT INTO messages (name, email, subject, message, created_at) VALUES (?, ?, ?, ?, ?)",
        ("Demo enquiry", "hello@example.com", "Website project", "I would like to discuss a new website.", datetime.now().isoformat(timespec="minutes")),
    )
    get_db().commit()
    flash("Demo enquiry added.", "success")
    return redirect(url_for("dashboard"))


with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(debug=True)
