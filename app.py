"""
INTERNSHIP OPPORTUNITY MATCHER
Three-Role Platform: Student | Admin | Internship Owner (Company)
Your Skills. Our Match. Find Your Perfect Internship!

Main Flask Application Entry Point
"""
from datetime import datetime
from flask import Flask, flash, redirect, render_template, session, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from config import Config
from backend.auth import get_current_admin, get_current_company, get_current_student
from backend.routes.admin_routes import admin_bp
from backend.routes.api_routes import api_bp
from backend.routes.auth_routes import auth_bp
from backend.routes.company_routes import company_bp
from backend.routes.student_routes import student_bp
from backend.utils import (
    APPROVAL_LABELS,
    STATUS_BADGE_MAP,
    get_admin_notifications,
    get_company_notifications,
    get_student_notifications,
)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register modular blueprints (Student, Admin, Company, Auth, API)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(company_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp)

    @app.template_filter("format_date")
    def format_date(value, fmt="%b %d, %Y"):
        if not value:
            return "—"
        if isinstance(value, str):
            return value
        return value.strftime(fmt)

    @app.template_filter("timeago")
    def timeago(value):
        if not value or isinstance(value, str):
            return ""
        now = datetime.now()
        if hasattr(value, "tzinfo") and value.tzinfo is not None:
            now = datetime.now(value.tzinfo)
        diff = now - value
        seconds = int(diff.total_seconds())
        if seconds < 60:
            return "Just now"
        minutes = seconds // 60
        if minutes < 60:
            return f"{minutes}m ago"
        hours = minutes // 60
        if hours < 24:
            return f"{hours}h ago"
        days = hours // 24
        if days < 30:
            return f"{days}d ago"
        return value.strftime("%b %d, %Y")

    @app.template_filter("initials")
    def initials(name):
        if not name:
            return "U"
        parts = [p[0].upper() for p in name.strip().split() if p]
        return "".join(parts[:2]) or "U"

    @app.template_filter("status_class")
    def status_class(status):
        return STATUS_BADGE_MAP.get(status, "status-applied")

    @app.template_filter("approval_label")
    def approval_label(status):
        return APPROVAL_LABELS.get(status, status.replace("_", " ").title() if status else "Unknown")

    @app.template_filter("match_badge_class")
    def match_badge_class(score):
        try:
            val = float(score)
        except (TypeError, ValueError):
            val = 0
        if val >= 80:
            return "match-excellent"
        if val >= 60:
            return "match-strong"
        if val >= 40:
            return "match-good"
        return "match-low"

    @app.context_processor
    def inject_globals():
        ctx = {
            "app_name": Config.APP_NAME,
            "app_tagline": Config.APP_TAGLINE,
            "current_year": datetime.now().year,
            "nav_notifications": [],
            "unread_count": 0,
            "nav_user": None,
            "nav_role": session.get("role"),
        }
        try:
            role = session.get("role")
            if role == "student" and session.get("user_id"):
                ctx["nav_user"] = get_current_student()
                items, unread = get_student_notifications(session["user_id"], limit=6)
                ctx["nav_notifications"] = items
                ctx["unread_count"] = unread
            elif role == "company" and session.get("company_id"):
                ctx["nav_user"] = get_current_company()
                items, unread = get_company_notifications(session["company_id"], limit=6)
                ctx["nav_notifications"] = items
                ctx["unread_count"] = unread
            elif role == "admin" and session.get("admin_id"):
                ctx["nav_user"] = get_current_admin()
                items, unread = get_admin_notifications(session["admin_id"], limit=6)
                ctx["nav_notifications"] = items
                ctx["unread_count"] = unread
        except Exception:
            pass
        return ctx

    @app.errorhandler(403)
    def forbidden(_):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_):
        return render_template("errors/404.html"), 404

    @app.errorhandler(RequestEntityTooLarge)
    def file_too_large(_):
        flash("Uploaded file is too large. Maximum allowed size is 5 MB.", "danger")
        return redirect(url_for("auth.index"))

    @app.errorhandler(500)
    def server_error(_):
        return render_template("errors/500.html"), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
