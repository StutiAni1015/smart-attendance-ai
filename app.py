"""
Smart Attendance System
=======================
AI-powered real-time face recognition attendance platform.
"""
import os
import logging
from datetime import timedelta
from flask import Flask, redirect, url_for
from config import config
from utils.db import init_db_connection
from utils.email_utils import mail

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)


def create_app(env='default'):
    app = Flask(__name__)
    cfg = config[env]
    app.config.from_object(cfg)

    # Session lifetime
    app.permanent_session_lifetime = timedelta(hours=8)

    # Extensions
    mail.init_app(app)
    init_db_connection(app)

    # Ensure upload directories exist
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(os.path.join(app.config['UPLOAD_FOLDER'], 'students'), exist_ok=True)

    # Register blueprints
    from routes.auth       import auth_bp
    from routes.dashboard  import dashboard_bp
    from routes.students   import students_bp
    from routes.attendance import attendance_bp
    from routes.reports    import reports_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(reports_bp)

    @app.route('/')
    def root():
        return redirect(url_for('dashboard.index'))

    # Jinja2 filter: format dates from either str (SQLite) or date object
    @app.template_filter('fmtdate')
    def fmt_date(value, fmt='%d %b %Y'):
        if not value:
            return '—'
        from datetime import date as _date, datetime as _dt
        if isinstance(value, (_date, _dt)):
            return value.strftime(fmt)
        # SQLite returns ISO strings like "2026-05-25" or "2026-05-25 12:34:56"
        for pattern in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d'):
            try:
                return _dt.strptime(str(value)[:19], pattern).strftime(fmt)
            except ValueError:
                continue
        return str(value)

    # Inject common template variables
    @app.context_processor
    def inject_globals():
        from datetime import date, datetime
        return {
            'today':    date.today(),
            'now_hour': datetime.now().hour,
            'app_name': 'SmartAttend AI',
        }

    # Custom error pages
    @app.errorhandler(404)
    def not_found(e):
        return _render_error(404, 'Page Not Found',
                             "The page you're looking for doesn't exist.")

    @app.errorhandler(500)
    def server_error(e):
        return _render_error(500, 'Server Error',
                             "Something went wrong on our end.")

    @app.errorhandler(403)
    def forbidden(e):
        return _render_error(403, 'Access Denied',
                             "You don't have permission to access this resource.")

    return app


def _render_error(code, title, message):
    from flask import render_template
    try:
        return render_template('error.html', code=code, title=title, message=message), code
    except Exception:
        return f"<h1>{code} – {title}</h1><p>{message}</p>", code


if __name__ == '__main__':
    env = os.getenv('FLASK_ENV', 'development')
    app = create_app(env)
    app.run(host='0.0.0.0', port=5000, debug=app.config['DEBUG'])
