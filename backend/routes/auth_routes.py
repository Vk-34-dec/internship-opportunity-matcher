"""Three-role Authentication routes: Student, Admin, and Company / Internship Owner."""
import secrets
from datetime import datetime, timedelta
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from backend.auth import (
    clear_auth_session,
    hash_password,
    set_admin_session,
    set_company_session,
    set_student_session,
    verify_password,
)
from backend.db import execute, fetch_one
from backend.utils import create_notification
from backend.validators import (
    is_valid_email,
    is_valid_phone,
    is_valid_url,
    save_uploaded_company_document,
    save_uploaded_company_logo,
    validate_password,
)

auth_bp = Blueprint("auth", __name__)


def _redirect_if_authenticated():
    role = session.get("role")
    if role == "student" and session.get("user_id"):
        return redirect(url_for("student.dashboard"))
    if role == "admin" and session.get("admin_id"):
        return redirect(url_for("admin.dashboard"))
    if role == "company" and session.get("company_id"):
        return redirect(url_for("company.dashboard"))
    return None


@auth_bp.route("/")
def index():
    redirect_resp = _redirect_if_authenticated()
    if redirect_resp:
        return redirect_resp
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    redirect_resp = _redirect_if_authenticated()
    if redirect_resp and request.method == "GET":
        return redirect_resp

    active_tab = request.args.get("tab", "student").lower()
    if active_tab not in ("student", "company", "admin"):
        active_tab = "student"

    if request.method == "POST":
        login_role = request.form.get("login_role", "student").lower()
        active_tab = login_role if login_role in ("student", "company", "admin") else "student"
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = request.form.get("remember") == "on"
        next_url = request.args.get("next") or request.form.get("next") or ""

        if not is_valid_email(email) or not password:
            flash("Please enter a valid email address and password.", "danger")
            return render_template("auth/login.html", active_tab=active_tab, form_email=email)

        if active_tab == "admin":
            admin = fetch_one("SELECT * FROM admins WHERE email = %s", (email,))
            if not admin or not verify_password(admin["password_hash"], password):
                flash("Invalid administrator email or password.", "danger")
                return render_template("auth/login.html", active_tab="admin", form_email=email)

            execute("UPDATE admins SET last_login = NOW() WHERE id = %s", (admin["id"],))
            set_admin_session(admin, remember=remember)
            flash(f"Welcome back, {admin['full_name']}!", "success")
            if next_url.startswith("/admin"):
                return redirect(next_url)
            return redirect(url_for("admin.dashboard"))

        if active_tab == "company":
            company = fetch_one("SELECT * FROM companies WHERE email = %s", (email,))
            if not company or not verify_password(company["password_hash"], password):
                flash("Invalid company email or password.", "danger")
                return render_template("auth/login.html", active_tab="company", form_email=email)

            if company["account_status"] != "active":
                flash("Your company account is inactive or suspended. Please contact the administrator.", "danger")
                return render_template("auth/login.html", active_tab="company", form_email=email)

            execute("UPDATE companies SET last_login = NOW() WHERE id = %s", (company["id"],))
            set_company_session(company, remember=remember)
            if company["verification_status"] == "pending":
                flash("Signed in! Your company verification is pending admin approval.", "warning")
            elif company["verification_status"] == "rejected":
                flash("Your company verification was rejected. Please review the reason in your dashboard.", "danger")
            else:
                flash(f"Welcome back, {company['company_name']}!", "success")

            if next_url.startswith("/company"):
                return redirect(next_url)
            return redirect(url_for("company.dashboard"))

        # Student login
        user = fetch_one("SELECT * FROM users WHERE email = %s", (email,))
        if not user or not verify_password(user["password_hash"], password):
            flash("Invalid student email or password.", "danger")
            return render_template("auth/login.html", active_tab="student", form_email=email)

        if user["status"] != "active":
            flash("Your account is currently inactive or suspended. Please contact the administrator.", "danger")
            return render_template("auth/login.html", active_tab="student", form_email=email)

        execute("UPDATE users SET last_login = NOW() WHERE id = %s", (user["id"],))
        set_student_session(user, remember=remember)
        flash(f"Welcome back, {user['full_name']}! Ready to find your perfect internship?", "success")
        if next_url.startswith("/student"):
            return redirect(next_url)
        return redirect(url_for("student.dashboard"))

    return render_template("auth/login.html", active_tab=active_tab, form_email="")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    redirect_resp = _redirect_if_authenticated()
    if redirect_resp and request.method == "GET":
        return redirect_resp

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip()
        college_name = (request.form.get("college_name") or "").strip()
        degree = (request.form.get("degree") or "B.Sc Computer Science").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        form_data = {
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "college_name": college_name,
            "degree": degree,
        }

        if len(full_name) < 2:
            flash("Please enter your full name.", "danger")
            return render_template("auth/register.html", form=form_data)
        if not is_valid_email(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("auth/register.html", form=form_data)

        pw_ok, pw_msg = validate_password(password)
        if not pw_ok:
            flash(pw_msg, "danger")
            return render_template("auth/register.html", form=form_data)
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html", form=form_data)

        if fetch_one("SELECT id FROM users WHERE email = %s", (email,)):
            flash("An account with that email already exists. Please log in.", "warning")
            return redirect(url_for("auth.login", tab="student"))

        user_id = execute(
            "INSERT INTO users (full_name, email, password_hash, role, phone, status) VALUES (%s,%s,%s,'student',%s,'active')",
            (full_name, email, hash_password(password), phone or None),
            return_lastrowid=True,
        )
        execute(
            "INSERT INTO student_profiles (user_id, college_name, degree, department) VALUES (%s,%s,%s,'Computer Science')",
            (user_id, college_name, degree),
        )

        create_notification(
            title="Welcome to Internship Opportunity Matcher!",
            message="Complete your profile and add your technical skills to unlock smart internship recommendations.",
            ntype="info",
            link=url_for("student.profile"),
            user_id=user_id,
        )
        admin = fetch_one("SELECT id FROM admins ORDER BY id ASC LIMIT 1")
        if admin:
            create_notification(
                title="New Student Registered",
                message=f"{full_name} ({email}) just created a student account.",
                ntype="info",
                link=url_for("admin.users"),
                admin_id=admin["id"],
            )

        user = fetch_one("SELECT * FROM users WHERE id = %s", (user_id,))
        set_student_session(user)
        flash("Account created successfully! Add your technical skills to see your best matches.", "success")
        return redirect(url_for("student.profile"))

    return render_template("auth/register.html", form={})


@auth_bp.route("/company/register", methods=["GET", "POST"])
def company_register():
    redirect_resp = _redirect_if_authenticated()
    if redirect_resp and request.method == "GET":
        return redirect_resp

    if request.method == "POST":
        company_name = (request.form.get("company_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        contact_person = (request.form.get("contact_person") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        website = (request.form.get("website") or "").strip()
        address = (request.form.get("address") or "").strip()
        description = (request.form.get("description") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        doc_type = (request.form.get("doc_type") or "Business Registration / GST").strip()

        form = {
            "company_name": company_name,
            "email": email,
            "contact_person": contact_person,
            "phone": phone,
            "website": website,
            "address": address,
            "description": description,
        }

        if len(company_name) < 2 or len(contact_person) < 2:
            flash("Company name and contact person are required.", "danger")
            return render_template("auth/company_register.html", form=form)
        if not is_valid_email(email):
            flash("Please enter a valid company email address.", "danger")
            return render_template("auth/company_register.html", form=form)
        if not is_valid_phone(phone):
            flash("Please enter a valid phone number.", "danger")
            return render_template("auth/company_register.html", form=form)
        if not is_valid_url(website):
            flash("Website URL must start with http:// or https://", "danger")
            return render_template("auth/company_register.html", form=form)
        pw_ok, pw_msg = validate_password(password)
        if not pw_ok:
            flash(pw_msg, "danger")
            return render_template("auth/company_register.html", form=form)
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/company_register.html", form=form)

        if fetch_one("SELECT id FROM companies WHERE email = %s", (email,)):
            flash("A company with that email is already registered. Please log in.", "warning")
            return redirect(url_for("auth.login", tab="company"))

        company_id = execute(
            """
            INSERT INTO companies
                (company_name, email, password_hash, contact_person, phone, website,
                 address, description, company_logo, verification_status, account_status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending','active')
            """,
            (
                company_name, email, hash_password(password), contact_person,
                phone or None, website or None, address or None, description or None,
                "/static/images/favicon.svg",
            ),
            return_lastrowid=True,
        )

        # Optional logo upload
        logo_file = request.files.get("company_logo")
        if logo_file and logo_file.filename:
            logo_path, err = save_uploaded_company_logo(logo_file, company_id)
            if err:
                flash(f"Account created, but logo skipped: {err}", "warning")
            elif logo_path:
                execute("UPDATE companies SET company_logo = %s WHERE id = %s", (logo_path, company_id))

        # Optional verification document upload
        doc_file = request.files.get("verification_doc")
        if doc_file and doc_file.filename:
            stored, orig, err = save_uploaded_company_document(doc_file, company_id)
            if err:
                flash(f"Account created, but document skipped: {err}", "warning")
            elif stored:
                execute(
                    "INSERT INTO company_documents (company_id, doc_type, file_path, original_name) VALUES (%s,%s,%s,%s)",
                    (company_id, doc_type, stored, orig),
                )

        # Notifications
        create_notification(
            title="Registration Received — Pending Review",
            message="Thank you for registering! An administrator will verify your company details shortly.",
            ntype="info",
            link=url_for("company.dashboard"),
            company_id=company_id,
        )
        admin = fetch_one("SELECT id FROM admins ORDER BY id ASC LIMIT 1")
        if admin:
            create_notification(
                title="Company Verification Pending",
                message=f"{company_name} registered and is waiting for verification approval.",
                ntype="warning",
                link=url_for("admin.companies"),
                admin_id=admin["id"],
            )

        company = fetch_one("SELECT * FROM companies WHERE id = %s", (company_id,))
        set_company_session(company)
        flash("Company registered! Your account is pending Admin verification before you can post internships.", "success")
        return redirect(url_for("company.dashboard"))

    return render_template("auth/company_register.html", form={})


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    demo_reset_link = None
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        if not is_valid_email(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("auth/forgot_password.html", demo_reset_link=None)

        user = fetch_one("SELECT id, full_name, email FROM users WHERE email = %s", (email,))
        if user:
            token = secrets.token_urlsafe(24)
            expires = datetime.now() + timedelta(minutes=30)
            execute(
                "UPDATE users SET reset_token = %s, reset_token_expires = %s WHERE id = %s",
                (token, expires, user["id"]),
            )
            demo_reset_link = url_for("auth.reset_password", token=token, _external=False)
            flash("A password reset link has been generated. For local demo use, click the link below.", "success")
        else:
            flash("If that email exists in our system, a password reset link has been sent.", "info")

    return render_template("auth/forgot_password.html", demo_reset_link=demo_reset_link)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    user = fetch_one(
        "SELECT id, full_name, email, reset_token_expires FROM users WHERE reset_token = %s",
        (token,),
    )
    if not user or not user["reset_token_expires"] or user["reset_token_expires"] < datetime.now():
        flash("This password reset link is invalid or has expired. Please request a new one.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        ok, msg = validate_password(password)
        if not ok:
            flash(msg, "danger")
            return render_template("auth/reset_password.html", token=token, user_email=user["email"])
        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/reset_password.html", token=token, user_email=user["email"])

        execute(
            "UPDATE users SET password_hash = %s, reset_token = NULL, reset_token_expires = NULL WHERE id = %s",
            (hash_password(password), user["id"]),
        )
        flash("Your password has been updated! You can now log in.", "success")
        return redirect(url_for("auth.login", tab="student"))

    return render_template("auth/reset_password.html", token=token, user_email=user["email"])


@auth_bp.route("/logout")
def logout():
    clear_auth_session()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("auth.login"))
