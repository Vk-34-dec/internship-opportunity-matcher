"""Three-role authentication, password hashing, and strict role-based decorators."""
from functools import wraps
from flask import flash, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from backend.db import fetch_one


def hash_password(password):
    """Hash a plaintext password using PBKDF2-SHA256."""
    return generate_password_hash(password, method="pbkdf2:sha256:600000")


def verify_password(password_hash, password):
    """Verify a plaintext password against a stored Werkzeug hash."""
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def set_student_session(user, remember=False):
    session.clear()
    session["user_id"] = user["id"]
    session["role"] = "student"
    session["full_name"] = user["full_name"]
    session["email"] = user["email"]
    session.permanent = bool(remember)


def set_admin_session(admin, remember=False):
    session.clear()
    session["admin_id"] = admin["id"]
    session["role"] = "admin"
    session["full_name"] = admin["full_name"]
    session["email"] = admin["email"]
    session["admin_role"] = admin.get("role", "Super Admin")
    session.permanent = bool(remember)


def set_company_session(company, remember=False):
    session.clear()
    session["company_id"] = company["id"]
    session["role"] = "company"
    session["full_name"] = company["company_name"]
    session["email"] = company["email"]
    session["verification_status"] = company.get("verification_status", "pending")
    session.permanent = bool(remember)


def clear_auth_session():
    session.clear()


def get_current_student():
    user_id = session.get("user_id")
    if session.get("role") != "student" or not user_id:
        return None
    return fetch_one(
        """
        SELECT u.id, u.full_name, u.email, u.phone, u.status, u.last_login, u.created_at,
               p.college_name, p.department, p.degree, p.graduation_year, p.cgpa,
               p.bio, p.interests, p.preferred_domains, p.preferred_location,
               p.profile_photo, p.resume_path, p.resume_original_name,
               p.linkedin_url, p.github_url, p.portfolio_url
        FROM users u
        LEFT JOIN student_profiles p ON p.user_id = u.id
        WHERE u.id = %s
        """,
        (user_id,),
    )


def get_current_admin():
    admin_id = session.get("admin_id")
    if session.get("role") != "admin" or not admin_id:
        return None
    return fetch_one(
        "SELECT id, full_name, email, role, avatar, last_login, created_at FROM admins WHERE id = %s",
        (admin_id,),
    )


def get_current_company():
    company_id = session.get("company_id")
    if session.get("role") != "company" or not company_id:
        return None
    return fetch_one(
        """
        SELECT id, company_name, email, contact_person, phone, website, address, description,
               company_logo, verification_status, account_status, rejection_reason,
               verified_at, last_login, created_at
        FROM companies
        WHERE id = %s
        """,
        (company_id,),
    )


def _wants_json():
    return (
        request.path.startswith("/api/")
        or request.accept_mimetypes.best == "application/json"
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    )


def student_required(view):
    """Protect routes exclusively for active Student accounts."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "student" or not session.get("user_id"):
            if _wants_json():
                return jsonify({"ok": False, "error": "Student login required."}), 401
            flash("Please log in as a student to access that page.", "warning")
            return redirect(url_for("auth.login", tab="student", next=request.path))

        user = fetch_one("SELECT id, status FROM users WHERE id = %s", (session["user_id"],))
        if not user or user["status"] != "active":
            clear_auth_session()
            if _wants_json():
                return jsonify({"ok": False, "error": "Account is inactive or suspended."}), 403
            flash("Your student account is currently inactive or suspended.", "danger")
            return redirect(url_for("auth.login", tab="student"))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    """Protect routes exclusively for Platform Administrators."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin" or not session.get("admin_id"):
            if _wants_json():
                return jsonify({"ok": False, "error": "Admin authorization required."}), 403
            flash("Administrator login is required to access the Admin Panel.", "warning")
            return redirect(url_for("auth.login", tab="admin", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def company_required(view):
    """Protect routes exclusively for active Company / Internship Owner accounts."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "company" or not session.get("company_id"):
            if _wants_json():
                return jsonify({"ok": False, "error": "Company login required."}), 401
            flash("Please log in as a company owner to access the Recruiter Portal.", "warning")
            return redirect(url_for("auth.login", tab="company", next=request.path))

        company = fetch_one(
            "SELECT id, verification_status, account_status FROM companies WHERE id = %s",
            (session["company_id"],),
        )
        if not company or company["account_status"] != "active":
            clear_auth_session()
            if _wants_json():
                return jsonify({"ok": False, "error": "Company account is inactive or suspended."}), 403
            flash("Your company account is currently inactive or suspended. Please contact the administrator.", "danger")
            return redirect(url_for("auth.login", tab="company"))

        session["verification_status"] = company["verification_status"]
        return view(*args, **kwargs)

    return wrapped


def approved_company_required(view):
    """Restrict posting/management actions to Admin-approved companies only."""
    @wraps(view)
    @company_required
    def wrapped(*args, **kwargs):
        company = get_current_company()
        if not company or company["verification_status"] != "approved":
            flash("Your company account must be verified and approved by an Administrator before posting internships.", "warning")
            return redirect(url_for("company.dashboard"))
        return view(*args, **kwargs)

    return wrapped
