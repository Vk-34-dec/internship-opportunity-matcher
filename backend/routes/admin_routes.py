"""Admin Panel routes: Dashboard, Users CRUD, Company Verification, Internship Approval, Applications, Analytics & Logs."""
import os
from flask import Blueprint, abort, flash, redirect, render_template, request, send_from_directory, session, url_for
from config import Config
from backend.auth import admin_required, get_current_admin, hash_password, verify_password
from backend.db import execute, execute_many, fetch_all, fetch_one
from backend.utils import (
    APPLICATION_STATUSES,
    APPROVAL_LABELS,
    DOMAIN_CHOICES,
    create_notification,
    get_all_skills,
    get_internship_by_id,
    get_internships_with_skills,
    log_admin_action,
)
from backend.validators import is_valid_email, validate_password

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

DEFAULT_COMPANIES = [
    ("Google", "/static/images/companies/google.svg"),
    ("Microsoft", "/static/images/companies/microsoft.svg"),
    ("Amazon", "/static/images/companies/amazon.svg"),
    ("Meta", "/static/images/companies/meta.svg"),
    ("IBM", "/static/images/companies/ibm.svg"),
    ("Adobe", "/static/images/companies/adobe.svg"),
    ("Zoho", "/static/images/companies/zoho.svg"),
    ("Infosys", "/static/images/companies/infosys.svg"),
    ("TCS", "/static/images/companies/tcs.svg"),
    ("Flipkart", "/static/images/companies/flipkart.svg"),
    ("Deloitte", "/static/images/companies/deloitte.svg"),
    ("NVIDIA", "/static/images/companies/nvidia.svg"),
]

BANNER_CHOICES = [
    "/static/images/companies/campus-1.jpg",
    "/static/images/companies/campus-2.jpg",
    "/static/images/companies/campus-3.jpg",
]


def _resolve_logo(company_name, custom_logo):
    if custom_logo:
        return custom_logo
    lower = (company_name or "").lower()
    for name, path in DEFAULT_COMPANIES:
        if name.lower() in lower:
            return path
    return "/static/images/favicon.svg"


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    admin = get_current_admin()

    totals = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM users) AS total_students,
            (SELECT COUNT(*) FROM users WHERE status = 'active') AS active_students,
            (SELECT COUNT(*) FROM companies) AS total_companies,
            (SELECT COUNT(*) FROM companies WHERE verification_status = 'pending') AS pending_companies,
            (SELECT COUNT(*) FROM internships) AS total_internships,
            (SELECT COUNT(*) FROM internships WHERE is_active = 1 AND approval_status = 'approved') AS active_internships,
            (SELECT COUNT(*) FROM internships WHERE approval_status = 'pending') AS pending_internships,
            (SELECT COUNT(*) FROM applications) AS total_applications,
            (SELECT COUNT(*) FROM applications WHERE status IN ('Shortlisted', 'Selected')) AS shortlisted_students
        """
    )
    totals["pending_approvals"] = int(totals["pending_companies"] or 0) + int(totals["pending_internships"] or 0)

    recent_applications = fetch_all(
        """
        SELECT a.id, a.status, a.match_percentage, a.applied_at,
               u.full_name AS student_name, u.email AS student_email,
               i.title AS internship_title, i.company_name, i.company_logo
        FROM applications a
        JOIN users u ON u.id = a.user_id
        JOIN internships i ON i.id = a.internship_id
        ORDER BY a.applied_at DESC
        LIMIT 6
        """
    )

    recent_logs = fetch_all(
        """
        SELECT l.action, l.target_type, l.details, l.created_at, a.full_name AS admin_name
        FROM admin_logs l
        LEFT JOIN admins a ON a.id = l.admin_id
        ORDER BY l.created_at DESC
        LIMIT 5
        """
    )

    status_rows = fetch_all("SELECT status, COUNT(*) AS cnt FROM applications GROUP BY status")
    status_counts = {s: 0 for s in APPLICATION_STATUSES}
    for row in status_rows:
        status_counts[row["status"]] = int(row["cnt"])

    domain_rows = fetch_all(
        "SELECT domain, COUNT(*) AS cnt FROM internships GROUP BY domain ORDER BY cnt DESC LIMIT 6"
    )

    popular_skills = fetch_all(
        """
        SELECT s.name, COUNT(ss.user_id) AS cnt
        FROM skills s
        JOIN student_skills ss ON ss.skill_id = s.id
        GROUP BY s.id, s.name
        ORDER BY cnt DESC, s.name ASC
        LIMIT 6
        """
    )

    return render_template(
        "admin/dashboard.html",
        admin=admin,
        totals=totals,
        recent_applications=recent_applications,
        recent_logs=recent_logs,
        status_chart={
            "labels": list(status_counts.keys()),
            "values": list(status_counts.values()),
        },
        domain_chart={
            "labels": [r["domain"] for r in domain_rows],
            "values": [int(r["cnt"]) for r in domain_rows],
        },
        popular_skills=popular_skills,
    )


# -----------------------------------------------------------------------------
# Users Management (Students + Company Owners Overview)
# -----------------------------------------------------------------------------
@admin_bp.route("/users")
@admin_required
def users():
    search = (request.args.get("q") or "").strip()
    status_filter = (request.args.get("status") or "").strip()

    clauses = []
    params = []
    if search:
        like = f"%{search}%"
        clauses.append("(u.full_name LIKE %s OR u.email LIKE %s OR p.college_name LIKE %s)")
        params.extend([like, like, like])
    if status_filter in ("active", "inactive", "suspended"):
        clauses.append("u.status = %s")
        params.append(status_filter)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    rows = fetch_all(
        f"""
        SELECT u.*, p.college_name, p.degree, p.department, p.graduation_year, p.cgpa,
               p.bio, p.interests, p.profile_photo, p.resume_path, p.resume_original_name,
               (SELECT COUNT(*) FROM student_skills ss WHERE ss.user_id = u.id) AS skill_count,
               (SELECT COUNT(*) FROM applications a WHERE a.user_id = u.id) AS app_count
        FROM users u
        LEFT JOIN student_profiles p ON p.user_id = u.id
        {where_sql}
        ORDER BY u.created_at DESC
        """,
        tuple(params),
    )

    if rows:
        ids = [r["id"] for r in rows]
        placeholders = ",".join(["%s"] * len(ids))
        skill_rows = fetch_all(
            f"""
            SELECT ss.user_id, s.name
            FROM student_skills ss
            JOIN skills s ON s.id = ss.skill_id
            WHERE ss.user_id IN ({placeholders})
            ORDER BY s.name
            """,
            tuple(ids),
        )
        skill_map = {}
        for sr in skill_rows:
            skill_map.setdefault(sr["user_id"], []).append(sr["name"])
        for r in rows:
            r["skills"] = skill_map.get(r["id"], [])

    company_count_row = fetch_one("SELECT COUNT(*) AS cnt FROM companies")
    return render_template(
        "admin/users.html",
        users=rows,
        search=search,
        status_filter=status_filter,
        company_count=int(company_count_row["cnt"]) if company_count_row else 0,
    )


@admin_bp.route("/users/<int:user_id>/edit", methods=["POST"])
@admin_required
def edit_user(user_id):
    user = fetch_one("SELECT id FROM users WHERE id = %s", (user_id,))
    if not user:
        flash("Student account not found.", "danger")
        return redirect(url_for("admin.users"))

    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    phone = (request.form.get("phone") or "").strip()
    status = request.form.get("status", "active")
    college_name = (request.form.get("college_name") or "").strip()
    degree = (request.form.get("degree") or "").strip()

    if len(full_name) < 2 or not is_valid_email(email):
        flash("Please provide a valid name and email.", "danger")
        return redirect(url_for("admin.users"))
    if status not in ("active", "inactive", "suspended"):
        status = "active"

    if fetch_one("SELECT id FROM users WHERE email = %s AND id != %s", (email, user_id)):
        flash("Another student already uses that email address.", "warning")
        return redirect(url_for("admin.users"))

    execute(
        "UPDATE users SET full_name = %s, email = %s, phone = %s, status = %s WHERE id = %s",
        (full_name, email, phone or None, status, user_id),
    )
    execute(
        "UPDATE student_profiles SET college_name = %s, degree = %s WHERE user_id = %s",
        (college_name, degree, user_id),
    )
    log_admin_action(session["admin_id"], "Updated Student", "student", user_id, f"Updated {full_name} (status={status}).")
    flash(f"Updated student account for {full_name}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/status", methods=["POST"])
@admin_required
def toggle_user_status(user_id):
    status = request.form.get("status", "active")
    if status not in ("active", "inactive", "suspended"):
        flash("Invalid status value.", "danger")
        return redirect(url_for("admin.users"))
    execute("UPDATE users SET status = %s WHERE id = %s", (status, user_id))
    log_admin_action(session["admin_id"], f"Set Student {status.title()}", "student", user_id, f"Changed account status to {status}.")
    flash(f"Account status updated to '{status}'.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id):
    user = fetch_one("SELECT full_name FROM users WHERE id = %s", (user_id,))
    if user:
        execute("DELETE FROM users WHERE id = %s", (user_id,))
        log_admin_action(session["admin_id"], "Deleted Student", "student", user_id, f"Deleted {user['full_name']}.")
        flash(f"Deleted student account: {user['full_name']}.", "info")
    else:
        flash("Student not found.", "warning")
    return redirect(url_for("admin.users"))


# -----------------------------------------------------------------------------
# Company Verification & Management
# -----------------------------------------------------------------------------
@admin_bp.route("/companies")
@admin_required
def companies():
    v_filter = (request.args.get("status") or "").strip()
    search = (request.args.get("q") or "").strip()

    clauses = []
    params = []
    if v_filter in ("pending", "approved", "rejected"):
        clauses.append("c.verification_status = %s")
        params.append(v_filter)
    if search:
        like = f"%{search}%"
        clauses.append("(c.company_name LIKE %s OR c.email LIKE %s OR c.contact_person LIKE %s)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    rows = fetch_all(
        f"""
        SELECT c.*,
               (SELECT COUNT(*) FROM internships i WHERE i.company_id = c.id) AS post_count,
               (SELECT COUNT(*) FROM company_documents d WHERE d.company_id = c.id) AS doc_count
        FROM companies c
        {where_sql}
        ORDER BY
            CASE c.verification_status WHEN 'pending' THEN 0 WHEN 'rejected' THEN 1 ELSE 2 END,
            c.created_at DESC
        """,
        tuple(params),
    )

    if rows:
        ids = [r["id"] for r in rows]
        placeholders = ",".join(["%s"] * len(ids))
        docs = fetch_all(
            f"SELECT id, company_id, doc_type, original_name, file_path, uploaded_at FROM company_documents WHERE company_id IN ({placeholders}) ORDER BY uploaded_at DESC",
            tuple(ids),
        )
        dmap = {}
        for d in docs:
            dmap.setdefault(d["company_id"], []).append(d)
        for r in rows:
            r["documents"] = dmap.get(r["id"], [])

    counts_raw = fetch_all("SELECT verification_status, COUNT(*) AS cnt FROM companies GROUP BY verification_status")
    counts = {"pending": 0, "approved": 0, "rejected": 0}
    for cr in counts_raw:
        counts[cr["verification_status"]] = int(cr["cnt"])

    return render_template(
        "admin/companies.html",
        companies=rows,
        counts=counts,
        status_filter=v_filter,
        search=search,
    )


@admin_bp.route("/companies/<int:company_id>/verify", methods=["POST"])
@admin_required
def verify_company(company_id):
    action = (request.form.get("decision") or "").strip().lower()
    reason = (request.form.get("reason") or "").strip()

    company = fetch_one("SELECT id, company_name FROM companies WHERE id = %s", (company_id,))
    if not company:
        flash("Company not found.", "danger")
        return redirect(url_for("admin.companies"))

    if action == "approve":
        execute(
            """UPDATE companies
            SET verification_status='approved', rejection_reason=NULL,
                verified_by=%s, verified_at=NOW()
            WHERE id=%s""",
            (session["admin_id"], company_id),
        )
        create_notification(
            title="Company Verified & Approved! 🎉",
            message="Congratulations! Your company account is now verified. You can start posting internships.",
            ntype="success",
            link=url_for("company.add_internship"),
            company_id=company_id,
        )
        log_admin_action(session["admin_id"], "Approved Company", "company", company_id, f"Verified and approved {company['company_name']}.")
        flash(f"Approved company: {company['company_name']}.", "success")
    elif action == "reject":
        execute(
            """UPDATE companies
            SET verification_status='rejected', rejection_reason=%s,
                verified_by=%s, verified_at=NOW()
            WHERE id=%s""",
            (reason or "Verification details could not be validated.", session["admin_id"], company_id),
        )
        create_notification(
            title="Company Verification Rejected",
            message=f"Reason: {reason or 'Please upload valid verification documents and contact support.'}",
            ntype="warning",
            link=url_for("company.profile"),
            company_id=company_id,
        )
        log_admin_action(session["admin_id"], "Rejected Company", "company", company_id, f"Rejected {company['company_name']}. Reason: {reason}")
        flash(f"Rejected company: {company['company_name']}.", "warning")
    else:
        flash("Invalid verification action.", "danger")

    return redirect(url_for("admin.companies"))


@admin_bp.route("/companies/<int:company_id>/status", methods=["POST"])
@admin_required
def toggle_company_status(company_id):
    new_status = (request.form.get("account_status") or "").strip().lower()
    if new_status not in ("active", "inactive", "suspended"):
        flash("Invalid account status.", "danger")
        return redirect(url_for("admin.companies"))
    company = fetch_one("SELECT company_name FROM companies WHERE id = %s", (company_id,))
    if not company:
        flash("Company not found.", "danger")
        return redirect(url_for("admin.companies"))
    execute("UPDATE companies SET account_status = %s WHERE id = %s", (new_status, company_id))
    log_admin_action(session["admin_id"], f"Set Company {new_status.title()}", "company", company_id, f"{company['company_name']} set to {new_status}.")
    flash(f"{company['company_name']} account status changed to '{new_status}'.", "success")
    return redirect(url_for("admin.companies"))


@admin_bp.route("/company-docs/<path:filename>")
@admin_required
def download_company_doc(filename):
    safe_name = os.path.basename(filename)
    full_path = os.path.join(Config.COMPANY_DOC_UPLOAD_FOLDER, safe_name)
    if not os.path.isfile(full_path):
        flash("Document file not found on the server.", "warning")
        return redirect(url_for("admin.companies"))
    return send_from_directory(Config.COMPANY_DOC_UPLOAD_FOLDER, safe_name, as_attachment=True)


# -----------------------------------------------------------------------------
# Internship Approval Queue
# -----------------------------------------------------------------------------
@admin_bp.route("/approvals")
@admin_required
def approvals():
    status_filter = (request.args.get("status") or "pending").strip()
    if status_filter not in ("all", "pending", "correction_requested", "approved", "rejected"):
        status_filter = "pending"

    items = get_internships_with_skills(
        active_only=False,
        approval_status="" if status_filter == "all" else status_filter,
    )

    counts_raw = fetch_all("SELECT approval_status, COUNT(*) AS cnt FROM internships GROUP BY approval_status")
    counts = {"pending": 0, "approved": 0, "rejected": 0, "correction_requested": 0}
    for cr in counts_raw:
        counts[cr["approval_status"]] = int(cr["cnt"])

    return render_template(
        "admin/approvals.html",
        internships=items,
        counts=counts,
        status_filter=status_filter,
        approval_labels=APPROVAL_LABELS,
    )


@admin_bp.route("/approvals/<int:internship_id>/review", methods=["POST"])
@admin_required
def review_internship(internship_id):
    decision = (request.form.get("decision") or "").strip().lower()
    feedback = (request.form.get("admin_feedback") or "").strip()

    if decision not in ("approved", "rejected", "correction_requested"):
        flash("Invalid review decision.", "danger")
        return redirect(url_for("admin.approvals"))

    item = fetch_one(
        "SELECT id, company_id, title, company_name FROM internships WHERE id = %s",
        (internship_id,),
    )
    if not item:
        flash("Internship not found.", "danger")
        return redirect(url_for("admin.approvals"))

    execute(
        """UPDATE internships
        SET approval_status=%s, admin_feedback=%s,
            reviewed_by=%s, reviewed_at=NOW()
        WHERE id=%s""",
        (decision, feedback or None, session["admin_id"], internship_id),
    )

    if item.get("company_id"):
        label = APPROVAL_LABELS.get(decision, decision)
        ntype = "success" if decision == "approved" else "warning"
        create_notification(
            title=f"Internship {label}",
            message=f"'{item['title']}' was marked {label}." + (f" Feedback: {feedback}" if feedback else ""),
            ntype=ntype,
            link=url_for("company.internships"),
            company_id=item["company_id"],
        )

    log_admin_action(
        session["admin_id"],
        f"Internship {APPROVAL_LABELS.get(decision, decision)}",
        "internship",
        internship_id,
        f"{item['title']} ({item['company_name']}). {feedback}".strip(),
    )

    flash(f"Internship '{item['title']}' marked as {APPROVAL_LABELS.get(decision, decision)}.", "success")
    return redirect(url_for("admin.approvals"))


# -----------------------------------------------------------------------------
# Internships Management (CRUD)
# -----------------------------------------------------------------------------
@admin_bp.route("/internships")
@admin_required
def internships():
    search = (request.args.get("q") or "").strip()
    domain = (request.args.get("domain") or "").strip()
    approval_status = (request.args.get("approval") or "").strip()

    items = get_internships_with_skills(
        active_only=False,
        approval_status=approval_status,
        search=search,
        domain=domain,
    )
    app_counts = fetch_all("SELECT internship_id, COUNT(*) AS cnt FROM applications GROUP BY internship_id")
    count_map = {r["internship_id"]: int(r["cnt"]) for r in app_counts}
    for item in items:
        item["app_count"] = count_map.get(item["id"], 0)

    return render_template(
        "admin/internships.html",
        internships=items,
        domains=DOMAIN_CHOICES,
        search=search,
        domain_filter=domain,
        approval_filter=approval_status,
        approval_labels=APPROVAL_LABELS,
    )


def _save_internship_form(internship_id=None):
    title = (request.form.get("title") or "").strip()
    company_name = (request.form.get("company_name") or "").strip()
    company_logo = (request.form.get("company_logo") or "").strip()
    banner_image = (request.form.get("banner_image") or BANNER_CHOICES[0]).strip()
    domain = (request.form.get("domain") or "").strip()
    location = (request.form.get("location") or "").strip()
    work_mode = request.form.get("work_mode", "Remote")
    duration = (request.form.get("duration") or "").strip()
    stipend_display = (request.form.get("stipend_display") or "").strip()
    stipend_min_raw = (request.form.get("stipend_min") or "0").strip()
    stipend_max_raw = (request.form.get("stipend_max") or "0").strip()
    description = (request.form.get("description") or "").strip()
    responsibilities = (request.form.get("responsibilities") or "").strip()
    eligibility = (request.form.get("eligibility") or "").strip()
    min_cgpa_raw = (request.form.get("min_cgpa") or "0").strip()
    deadline = (request.form.get("application_deadline") or "").strip() or None
    openings_raw = (request.form.get("openings") or "5").strip()
    is_active = 1 if request.form.get("is_active") == "1" else 0
    selected_skills = request.form.getlist("skills")

    if not all([title, company_name, domain, location, duration, description, eligibility]):
        return None, "Please fill in all required internship fields."

    if work_mode not in ("Remote", "Hybrid", "On-site"):
        work_mode = "Remote"

    try:
        stipend_min = max(0, int(stipend_min_raw))
        stipend_max = max(stipend_min, int(stipend_max_raw))
        openings = max(1, int(openings_raw))
        min_cgpa = max(0.0, min(10.0, float(min_cgpa_raw)))
    except ValueError:
        return None, "Stipend, openings, and CGPA must be valid numeric values."

    if not stipend_display:
        if stipend_max == 0:
            stipend_display = "Unpaid / Certificate"
        elif stipend_min == stipend_max:
            stipend_display = f"₹{stipend_max:,} / mo"
        else:
            stipend_display = f"₹{stipend_min:,} - ₹{stipend_max:,} / mo"

    logo_path = _resolve_logo(company_name, company_logo)

    if internship_id is None:
        # Admin-posted internships are pre-approved automatically
        target_id = execute(
            """
            INSERT INTO internships
                (title, company_name, company_logo, banner_image, domain, location, work_mode,
                 duration, stipend_min, stipend_max, stipend_display, description, responsibilities,
                 eligibility, min_cgpa, application_deadline, openings, is_active,
                 approval_status, reviewed_by, reviewed_at, created_by)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'approved',%s,NOW(),%s)
            """,
            (
                title, company_name, logo_path, banner_image, domain, location, work_mode,
                duration, stipend_min, stipend_max, stipend_display, description, responsibilities,
                eligibility, min_cgpa, deadline, openings, is_active,
                session.get("admin_id"), session.get("admin_id"),
            ),
            return_lastrowid=True,
        )
        log_admin_action(session["admin_id"], "Created Internship", "internship", target_id, f"Published {title} ({company_name}).")
    else:
        execute(
            """
            UPDATE internships
            SET title=%s, company_name=%s, company_logo=%s, banner_image=%s, domain=%s,
                location=%s, work_mode=%s, duration=%s, stipend_min=%s, stipend_max=%s,
                stipend_display=%s, description=%s, responsibilities=%s, eligibility=%s,
                min_cgpa=%s, application_deadline=%s, openings=%s, is_active=%s
            WHERE id=%s
            """,
            (
                title, company_name, logo_path, banner_image, domain, location, work_mode,
                duration, stipend_min, stipend_max, stipend_display, description, responsibilities,
                eligibility, min_cgpa, deadline, openings, is_active, internship_id,
            ),
        )
        target_id = internship_id
        log_admin_action(session["admin_id"], "Updated Internship", "internship", target_id, f"Edited {title}.")

    execute("DELETE FROM internship_skills WHERE internship_id = %s", (target_id,))
    pairs = []
    for sid in selected_skills:
        try:
            pairs.append((target_id, int(sid)))
        except ValueError:
            continue
    if pairs:
        execute_many(
            "INSERT IGNORE INTO internship_skills (internship_id, skill_id) VALUES (%s, %s)",
            pairs,
        )

    return target_id, None


@admin_bp.route("/internships/new", methods=["GET", "POST"])
@admin_required
def add_internship():
    if request.method == "POST":
        _, err = _save_internship_form()
        if err:
            flash(err, "danger")
        else:
            flash("Internship published & approved successfully!", "success")
            return redirect(url_for("admin.internships"))

    all_skills = get_all_skills()
    skills_by_category = {}
    for s in all_skills:
        skills_by_category.setdefault(s["category"], []).append(s)

    return render_template(
        "admin/internship_form.html",
        mode="create",
        internship=None,
        skills_by_category=skills_by_category,
        selected_skill_ids=set(),
        domains=DOMAIN_CHOICES,
        company_logos=DEFAULT_COMPANIES,
        banners=BANNER_CHOICES,
    )


@admin_bp.route("/internships/<int:internship_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_internship(internship_id):
    internship = get_internship_by_id(internship_id)
    if not internship:
        abort(404)

    if request.method == "POST":
        _, err = _save_internship_form(internship_id=internship_id)
        if err:
            flash(err, "danger")
        else:
            flash("Internship updated successfully!", "success")
            return redirect(url_for("admin.internships"))

    all_skills = get_all_skills()
    skills_by_category = {}
    for s in all_skills:
        skills_by_category.setdefault(s["category"], []).append(s)

    return render_template(
        "admin/internship_form.html",
        mode="edit",
        internship=internship,
        skills_by_category=skills_by_category,
        selected_skill_ids=set(internship["required_skill_ids"]),
        domains=DOMAIN_CHOICES,
        company_logos=DEFAULT_COMPANIES,
        banners=BANNER_CHOICES,
    )


@admin_bp.route("/internships/<int:internship_id>/delete", methods=["POST"])
@admin_required
def delete_internship(internship_id):
    row = fetch_one("SELECT title FROM internships WHERE id = %s", (internship_id,))
    if row:
        execute("DELETE FROM internships WHERE id = %s", (internship_id,))
        log_admin_action(session["admin_id"], "Removed Internship", "internship", internship_id, f"Removed {row['title']}.")
        flash(f"Deleted internship: {row['title']}.", "info")
    return redirect(url_for("admin.internships"))


@admin_bp.route("/internships/<int:internship_id>/toggle", methods=["POST"])
@admin_required
def toggle_internship(internship_id):
    execute("UPDATE internships SET is_active = IF(is_active = 1, 0, 1) WHERE id = %s", (internship_id,))
    flash("Internship visibility updated.", "success")
    return redirect(url_for("admin.internships"))


# -----------------------------------------------------------------------------
# Applications Monitoring
# -----------------------------------------------------------------------------
@admin_bp.route("/applications")
@admin_required
def applications():
    status_filter = (request.args.get("status") or "").strip()
    search = (request.args.get("q") or "").strip()

    clauses = []
    params = []
    if status_filter in APPLICATION_STATUSES:
        clauses.append("a.status = %s")
        params.append(status_filter)
    if search:
        like = f"%{search}%"
        clauses.append("(u.full_name LIKE %s OR u.email LIKE %s OR i.title LIKE %s OR i.company_name LIKE %s)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    rows = fetch_all(
        f"""
        SELECT a.*,
               u.full_name AS student_name, u.email AS student_email, u.phone AS student_phone,
               p.college_name, p.degree, p.graduation_year, p.cgpa, p.profile_photo,
               COALESCE(a.resume_path, p.resume_path) AS resolved_resume_path,
               p.resume_original_name,
               i.title AS internship_title, i.company_name, i.company_logo, i.domain
        FROM applications a
        JOIN users u ON u.id = a.user_id
        LEFT JOIN student_profiles p ON p.user_id = u.id
        JOIN internships i ON i.id = a.internship_id
        {where_sql}
        ORDER BY a.applied_at DESC
        """,
        tuple(params),
    )

    counts = fetch_all("SELECT status, COUNT(*) AS cnt FROM applications GROUP BY status")
    status_counts = {s: 0 for s in APPLICATION_STATUSES}
    for r in counts:
        status_counts[r["status"]] = int(r["cnt"])

    return render_template(
        "admin/applications.html",
        applications=rows,
        statuses=APPLICATION_STATUSES,
        status_counts=status_counts,
        status_filter=status_filter,
        search=search,
    )


@admin_bp.route("/applications/<int:app_id>/status", methods=["POST"])
@admin_required
def update_application_status(app_id):
    new_status = request.form.get("status", "").strip()
    admin_notes = (request.form.get("admin_notes") or "").strip()

    if new_status not in APPLICATION_STATUSES:
        flash("Invalid application status selected.", "danger")
        return redirect(url_for("admin.applications"))

    app_row = fetch_one(
        """
        SELECT a.id, a.user_id, a.status, i.title, i.company_name
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        WHERE a.id = %s
        """,
        (app_id,),
    )
    if not app_row:
        flash("Application not found.", "danger")
        return redirect(url_for("admin.applications"))

    if new_status == "Under Review":
        execute(
            "UPDATE applications SET status = %s, admin_notes = %s, reviewed_at = COALESCE(reviewed_at, NOW()) WHERE id = %s",
            (new_status, admin_notes or None, app_id),
        )
    elif new_status == "Shortlisted":
        execute(
            """UPDATE applications
            SET status = %s, admin_notes = %s,
                reviewed_at = COALESCE(reviewed_at, NOW()),
                shortlisted_at = COALESCE(shortlisted_at, NOW())
            WHERE id = %s""",
            (new_status, admin_notes or None, app_id),
        )
    elif new_status in ("Selected", "Rejected"):
        execute(
            """UPDATE applications
            SET status = %s, admin_notes = %s,
                reviewed_at = COALESCE(reviewed_at, NOW()),
                decision_at = NOW()
            WHERE id = %s""",
            (new_status, admin_notes or None, app_id),
        )
    else:
        execute(
            "UPDATE applications SET status = %s, admin_notes = %s WHERE id = %s",
            (new_status, admin_notes or None, app_id),
        )

    ntype = "success" if new_status in ("Shortlisted", "Selected") else ("warning" if new_status == "Rejected" else "application")
    create_notification(
        title=f"Application Update: {new_status}",
        message=f"Your application for {app_row['title']} at {app_row['company_name']} is now '{new_status}'.",
        ntype=ntype,
        link=url_for("student.applications"),
        user_id=app_row["user_id"],
    )
    log_admin_action(session["admin_id"], "Updated Application", "application", app_id, f"Set {app_row['title']} application to {new_status}.")

    flash(f"Application status updated to '{new_status}'.", "success")
    return redirect(url_for("admin.applications"))


@admin_bp.route("/resumes/<path:filename>")
@admin_required
def download_student_resume(filename):
    safe_name = os.path.basename(filename)
    full_path = os.path.join(Config.RESUME_UPLOAD_FOLDER, safe_name)
    if not os.path.isfile(full_path):
        flash("Resume file was not found on the server.", "warning")
        return redirect(url_for("admin.applications"))
    return send_from_directory(Config.RESUME_UPLOAD_FOLDER, safe_name, as_attachment=True)


# -----------------------------------------------------------------------------
# Analytics Hub & Audit Logs
# -----------------------------------------------------------------------------
@admin_bp.route("/analytics")
@admin_required
def analytics():
    totals = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM users) AS total_students,
            (SELECT COUNT(*) FROM companies) AS total_companies,
            (SELECT COUNT(*) FROM internships) AS total_internships,
            (SELECT COUNT(*) FROM applications) AS total_applications,
            (SELECT COUNT(*) FROM applications WHERE status IN ('Shortlisted', 'Selected')) AS shortlisted_total,
            (SELECT COALESCE(ROUND(AVG(match_percentage), 1), 0) FROM applications) AS avg_match
        """
    )

    reg_rows = fetch_all(
        """
        SELECT DATE_FORMAT(created_at, '%%b %%Y') AS label,
               DATE_FORMAT(created_at, '%%Y-%%m') AS sort_key,
               COUNT(*) AS cnt
        FROM users
        GROUP BY label, sort_key
        ORDER BY sort_key ASC
        LIMIT 8
        """
    )
    domain_rows = fetch_all(
        "SELECT domain AS label, COUNT(*) AS cnt FROM internships GROUP BY domain ORDER BY cnt DESC"
    )
    status_rows = fetch_all("SELECT status AS label, COUNT(*) AS cnt FROM applications GROUP BY status")
    status_map = {s: 0 for s in APPLICATION_STATUSES}
    for r in status_rows:
        status_map[r["label"]] = int(r["cnt"])

    comp_status_rows = fetch_all(
        "SELECT verification_status AS label, COUNT(*) AS cnt FROM companies GROUP BY verification_status"
    )
    comp_status_map = {"Approved": 0, "Pending": 0, "Rejected": 0}
    for r in comp_status_rows:
        comp_status_map[r["label"].title()] = int(r["cnt"])

    popular_student_skills = fetch_all(
        """
        SELECT s.name AS label, COUNT(ss.user_id) AS cnt
        FROM skills s
        JOIN student_skills ss ON ss.skill_id = s.id
        GROUP BY s.id, s.name
        ORDER BY cnt DESC, s.name ASC
        LIMIT 10
        """
    )
    demand_skills = fetch_all(
        """
        SELECT s.name AS label, COUNT(isk.internship_id) AS cnt
        FROM skills s
        JOIN internship_skills isk ON isk.skill_id = s.id
        GROUP BY s.id, s.name
        ORDER BY cnt DESC, s.name ASC
        LIMIT 10
        """
    )
    top_companies = fetch_all(
        """
        SELECT i.company_name AS label, COUNT(a.id) AS cnt
        FROM internships i
        LEFT JOIN applications a ON a.internship_id = i.id
        GROUP BY i.company_name
        ORDER BY cnt DESC
        LIMIT 6
        """
    )

    chart_data = {
        "registrations": {
            "labels": [r["label"] for r in reg_rows] or ["No Data"],
            "values": [int(r["cnt"]) for r in reg_rows] or [0],
        },
        "domains": {
            "labels": [r["label"] for r in domain_rows],
            "values": [int(r["cnt"]) for r in domain_rows],
        },
        "statuses": {
            "labels": list(status_map.keys()),
            "values": list(status_map.values()),
        },
        "company_verification": {
            "labels": list(comp_status_map.keys()),
            "values": list(comp_status_map.values()),
        },
        "popular_skills": {
            "labels": [r["label"] for r in popular_student_skills],
            "values": [int(r["cnt"]) for r in popular_student_skills],
        },
        "demand_skills": {
            "labels": [r["label"] for r in demand_skills],
            "values": [int(r["cnt"]) for r in demand_skills],
        },
        "companies": {
            "labels": [r["label"] for r in top_companies],
            "values": [int(r["cnt"]) for r in top_companies],
        },
    }

    return render_template("admin/analytics.html", totals=totals, chart_data=chart_data)


@admin_bp.route("/logs")
@admin_required
def logs():
    rows = fetch_all(
        """
        SELECT l.*, a.full_name AS admin_name
        FROM admin_logs l
        LEFT JOIN admins a ON a.id = l.admin_id
        ORDER BY l.created_at DESC
        LIMIT 100
        """
    )
    return render_template("admin/logs.html", logs=rows)


@admin_bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    admin = get_current_admin()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "profile":
            full_name = (request.form.get("full_name") or "").strip()
            if len(full_name) < 2:
                flash("Name must be at least 2 characters.", "danger")
            else:
                execute("UPDATE admins SET full_name = %s WHERE id = %s", (full_name, admin["id"]))
                session["full_name"] = full_name
                flash("Admin profile updated.", "success")
        elif action == "password":
            current_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""
            row = fetch_one("SELECT password_hash FROM admins WHERE id = %s", (admin["id"],))
            if not verify_password(row["password_hash"], current_pw):
                flash("Current password is incorrect.", "danger")
            else:
                ok, msg = validate_password(new_pw)
                if not ok:
                    flash(msg, "danger")
                elif new_pw != confirm_pw:
                    flash("New passwords do not match.", "danger")
                else:
                    execute(
                        "UPDATE admins SET password_hash = %s WHERE id = %s",
                        (hash_password(new_pw), admin["id"]),
                    )
                    flash("Admin password changed successfully!", "success")
        return redirect(url_for("admin.settings"))

    return render_template("admin/settings.html", admin=admin)
