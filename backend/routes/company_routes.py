"""
Company / Internship Owner Blueprint.
Strictly scoped so every company can ONLY manage its own internships & applications.
New internships always default to approval_status='pending' until Admin approves them.
"""
import os
from flask import Blueprint, abort, flash, redirect, render_template, request, send_from_directory, session, url_for
from config import Config
from backend.auth import (
    approved_company_required,
    company_required,
    get_current_company,
    hash_password,
    verify_password,
)
from backend.db import execute, execute_many, fetch_all, fetch_one
from backend.utils import (
    APPLICATION_STATUSES,
    APPROVAL_LABELS,
    DOMAIN_CHOICES,
    create_notification,
    get_all_skills,
    get_internship_by_id,
    get_internships_with_skills,
)
from backend.validators import (
    is_valid_phone,
    is_valid_url,
    safe_remove_upload,
    save_uploaded_company_document,
    save_uploaded_company_logo,
    validate_password,
)

company_bp = Blueprint("company", __name__, url_prefix="/company")

BANNER_CHOICES = [
    "/static/images/companies/campus-1.jpg",
    "/static/images/companies/campus-2.jpg",
    "/static/images/companies/campus-3.jpg",
]


@company_bp.route("/dashboard")
@company_required
def dashboard():
    company = get_current_company()
    cid = company["id"]

    stats = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM internships WHERE company_id = %s) AS total_posts,
            (SELECT COUNT(*) FROM internships WHERE company_id = %s AND approval_status = 'pending') AS pending_posts,
            (SELECT COUNT(*) FROM internships WHERE company_id = %s AND approval_status = 'approved') AS approved_posts,
            (SELECT COUNT(*) FROM internships WHERE company_id = %s AND approval_status IN ('rejected', 'correction_requested')) AS attention_posts,
            (SELECT COUNT(*) FROM applications a JOIN internships i ON i.id = a.internship_id WHERE i.company_id = %s) AS total_applications,
            (SELECT COUNT(*) FROM applications a JOIN internships i ON i.id = a.internship_id WHERE i.company_id = %s AND a.status IN ('Shortlisted', 'Selected')) AS shortlisted_students
        """,
        (cid, cid, cid, cid, cid, cid),
    )

    my_posts = get_internships_with_skills(active_only=False, company_id=cid)[:5]
    recent_apps = fetch_all(
        """
        SELECT a.id, a.status, a.match_percentage, a.applied_at,
               u.full_name AS student_name, u.email AS student_email,
               p.degree, p.cgpa,
               i.title AS internship_title
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        JOIN users u ON u.id = a.user_id
        LEFT JOIN student_profiles p ON p.user_id = u.id
        WHERE i.company_id = %s
        ORDER BY a.applied_at DESC
        LIMIT 6
        """,
        (cid,),
    )

    documents = fetch_all(
        "SELECT id, doc_type, original_name, file_path, uploaded_at FROM company_documents WHERE company_id = %s ORDER BY uploaded_at DESC",
        (cid,),
    )

    return render_template(
        "company/dashboard.html",
        company=company,
        stats=stats,
        my_posts=my_posts,
        recent_apps=recent_apps,
        documents=documents,
        approval_labels=APPROVAL_LABELS,
    )


@company_bp.route("/internships")
@company_required
def internships():
    company = get_current_company()
    cid = company["id"]
    status_filter = (request.args.get("status") or "").strip()

    items = get_internships_with_skills(
        active_only=False,
        company_id=cid,
        approval_status=status_filter,
    )

    if items:
        ids = [r["id"] for r in items]
        placeholders = ",".join(["%s"] * len(ids))
        counts = fetch_all(
            f"SELECT internship_id, COUNT(*) AS cnt FROM applications WHERE internship_id IN ({placeholders}) GROUP BY internship_id",
            tuple(ids),
        )
        cmap = {r["internship_id"]: int(r["cnt"]) for r in counts}
        for item in items:
            item["app_count"] = cmap.get(item["id"], 0)

    return render_template(
        "company/internships.html",
        company=company,
        internships=items,
        status_filter=status_filter,
        approval_labels=APPROVAL_LABELS,
    )


def _save_company_internship(company, internship_id=None):
    title = (request.form.get("title") or "").strip()
    domain = (request.form.get("domain") or "").strip()
    location = (request.form.get("location") or "").strip()
    work_mode = request.form.get("work_mode", "Remote")
    duration = (request.form.get("duration") or "").strip()
    stipend_display = (request.form.get("stipend_display") or "").strip()
    stipend_min_raw = (request.form.get("stipend_min") or "0").strip()
    stipend_max_raw = (request.form.get("stipend_max") or "0").strip()
    banner_image = (request.form.get("banner_image") or BANNER_CHOICES[0]).strip()
    description = (request.form.get("description") or "").strip()
    responsibilities = (request.form.get("responsibilities") or "").strip()
    eligibility = (request.form.get("eligibility") or "").strip()
    min_cgpa_raw = (request.form.get("min_cgpa") or "0").strip()
    deadline = (request.form.get("application_deadline") or "").strip() or None
    openings_raw = (request.form.get("openings") or "5").strip()
    selected_skills = request.form.getlist("skills")

    if not all([title, domain, location, duration, description, eligibility]):
        return None, "Please fill in all required fields."
    if work_mode not in ("Remote", "Hybrid", "On-site"):
        work_mode = "Remote"

    try:
        stipend_min = max(0, int(stipend_min_raw))
        stipend_max = max(stipend_min, int(stipend_max_raw))
        openings = max(1, int(openings_raw))
        min_cgpa = max(0.0, min(10.0, float(min_cgpa_raw)))
    except ValueError:
        return None, "Stipend, openings, and CGPA must be valid numbers."

    if not stipend_display:
        if stipend_max == 0:
            stipend_display = "Unpaid / Certificate"
        elif stipend_min == stipend_max:
            stipend_display = f"₹{stipend_max:,} / mo"
        else:
            stipend_display = f"₹{stipend_min:,} - ₹{stipend_max:,} / mo"

    if internship_id is None:
        # IMPORTANT: Always default new company posts to 'pending' for Admin Approval!
        target_id = execute(
            """
            INSERT INTO internships
                (company_id, title, company_name, company_logo, banner_image, domain, location,
                 work_mode, duration, stipend_min, stipend_max, stipend_display, description,
                 responsibilities, eligibility, min_cgpa, application_deadline, openings,
                 is_active, approval_status)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,1,'pending')
            """,
            (
                company["id"], title, company["company_name"],
                company.get("company_logo") or "/static/images/favicon.svg",
                banner_image, domain, location, work_mode, duration,
                stipend_min, stipend_max, stipend_display, description,
                responsibilities, eligibility, min_cgpa, deadline, openings,
            ),
            return_lastrowid=True,
        )
        admin = fetch_one("SELECT id FROM admins ORDER BY id ASC LIMIT 1")
        if admin:
            create_notification(
                title="New Internship Awaiting Approval",
                message=f"{company['company_name']} submitted '{title}' for approval.",
                ntype="info",
                link=url_for("admin.approvals"),
                admin_id=admin["id"],
            )
    else:
        # Editing resets a rejected or correction_requested post back to 'pending' for re-review
        execute(
            """
            UPDATE internships
            SET title=%s, company_name=%s, company_logo=%s, banner_image=%s, domain=%s,
                location=%s, work_mode=%s, duration=%s, stipend_min=%s, stipend_max=%s,
                stipend_display=%s, description=%s, responsibilities=%s, eligibility=%s,
                min_cgpa=%s, application_deadline=%s, openings=%s,
                approval_status = 'pending', admin_feedback = NULL
            WHERE id=%s AND company_id=%s
            """,
            (
                title, company["company_name"],
                company.get("company_logo") or "/static/images/favicon.svg",
                banner_image, domain, location, work_mode, duration,
                stipend_min, stipend_max, stipend_display, description,
                responsibilities, eligibility, min_cgpa, deadline, openings,
                internship_id, company["id"],
            ),
        )
        target_id = internship_id
        admin = fetch_one("SELECT id FROM admins ORDER BY id ASC LIMIT 1")
        if admin:
            create_notification(
                title="Updated Internship Resubmitted",
                message=f"{company['company_name']} updated '{title}' and resubmitted it for approval.",
                ntype="info",
                link=url_for("admin.approvals"),
                admin_id=admin["id"],
            )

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


@company_bp.route("/internships/new", methods=["GET", "POST"])
@approved_company_required
def add_internship():
    company = get_current_company()
    if request.method == "POST":
        _, err = _save_company_internship(company)
        if err:
            flash(err, "danger")
        else:
            flash("Internship submitted with PENDING APPROVAL status! It will appear to students once an Admin approves it.", "success")
            return redirect(url_for("company.internships"))

    all_skills = get_all_skills()
    skills_by_category = {}
    for s in all_skills:
        skills_by_category.setdefault(s["category"], []).append(s)

    return render_template(
        "company/internship_form.html",
        company=company,
        mode="create",
        internship=None,
        skills_by_category=skills_by_category,
        selected_skill_ids=set(),
        domains=DOMAIN_CHOICES,
        banners=BANNER_CHOICES,
    )


@company_bp.route("/internships/<int:internship_id>/edit", methods=["GET", "POST"])
@approved_company_required
def edit_internship(internship_id):
    company = get_current_company()
    internship = get_internship_by_id(internship_id)
    # Strict ownership check — company cannot access another company's post!
    if not internship or internship.get("company_id") != company["id"]:
        abort(403)

    if request.method == "POST":
        _, err = _save_company_internship(company, internship_id=internship_id)
        if err:
            flash(err, "danger")
        else:
            flash("Internship updated and resubmitted for Admin approval.", "success")
            return redirect(url_for("company.internships"))

    all_skills = get_all_skills()
    skills_by_category = {}
    for s in all_skills:
        skills_by_category.setdefault(s["category"], []).append(s)

    return render_template(
        "company/internship_form.html",
        company=company,
        mode="edit",
        internship=internship,
        skills_by_category=skills_by_category,
        selected_skill_ids=set(internship["required_skill_ids"]),
        domains=DOMAIN_CHOICES,
        banners=BANNER_CHOICES,
    )


@company_bp.route("/internships/<int:internship_id>/delete", methods=["POST"])
@company_required
def delete_internship(internship_id):
    company = get_current_company()
    row = fetch_one(
        "SELECT id, title FROM internships WHERE id = %s AND company_id = %s",
        (internship_id, company["id"]),
    )
    if not row:
        abort(403)
    execute("DELETE FROM internships WHERE id = %s AND company_id = %s", (internship_id, company["id"]))
    flash(f"Deleted internship '{row['title']}'.", "info")
    return redirect(url_for("company.internships"))


@company_bp.route("/applications")
@company_required
def applications():
    company = get_current_company()
    cid = company["id"]
    status_filter = (request.args.get("status") or "").strip()
    search = (request.args.get("q") or "").strip()

    clauses = ["i.company_id = %s"]
    params = [cid]
    if status_filter in APPLICATION_STATUSES:
        clauses.append("a.status = %s")
        params.append(status_filter)
    if search:
        like = f"%{search}%"
        clauses.append("(u.full_name LIKE %s OR u.email LIKE %s OR i.title LIKE %s)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}"

    rows = fetch_all(
        f"""
        SELECT a.*,
               u.full_name AS student_name, u.email AS student_email, u.phone AS student_phone,
               p.college_name, p.degree, p.department, p.graduation_year, p.cgpa,
               p.bio, p.interests, p.profile_photo, p.linkedin_url, p.github_url,
               COALESCE(a.resume_path, p.resume_path) AS resolved_resume_path,
               p.resume_original_name,
               i.title AS internship_title, i.company_logo, i.domain
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        JOIN users u ON u.id = a.user_id
        LEFT JOIN student_profiles p ON p.user_id = u.id
        {where_sql}
        ORDER BY a.match_percentage DESC, a.applied_at DESC
        """,
        tuple(params),
    )

    if rows:
        uids = list({r["user_id"] for r in rows})
        placeholders = ",".join(["%s"] * len(uids))
        sr = fetch_all(
            f"""
            SELECT ss.user_id, s.name
            FROM student_skills ss
            JOIN skills s ON s.id = ss.skill_id
            WHERE ss.user_id IN ({placeholders})
            ORDER BY s.name
            """,
            tuple(uids),
        )
        smap = {}
        for row in sr:
            smap.setdefault(row["user_id"], []).append(row["name"])
        for r in rows:
            r["student_skills"] = smap.get(r["user_id"], [])

    counts = fetch_all(
        """
        SELECT a.status, COUNT(*) AS cnt
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        WHERE i.company_id = %s
        GROUP BY a.status
        """,
        (cid,),
    )
    status_counts = {s: 0 for s in APPLICATION_STATUSES}
    for c in counts:
        status_counts[c["status"]] = int(c["cnt"])

    return render_template(
        "company/applications.html",
        company=company,
        applications=rows,
        statuses=APPLICATION_STATUSES,
        status_counts=status_counts,
        status_filter=status_filter,
        search=search,
    )


@company_bp.route("/applications/<int:app_id>/status", methods=["POST"])
@company_required
def update_application_status(app_id):
    company = get_current_company()
    new_status = (request.form.get("status") or "").strip()
    notes = (request.form.get("admin_notes") or "").strip()

    if new_status not in APPLICATION_STATUSES:
        flash("Invalid application status.", "danger")
        return redirect(url_for("company.applications"))

    # Strict ownership check: application MUST belong to an internship owned by this company!
    app_row = fetch_one(
        """
        SELECT a.id, a.user_id, i.title, i.company_name
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        WHERE a.id = %s AND i.company_id = %s
        """,
        (app_id, company["id"]),
    )
    if not app_row:
        abort(403)

    if new_status == "Under Review":
        execute(
            "UPDATE applications SET status=%s, admin_notes=%s, reviewed_at=COALESCE(reviewed_at, NOW()) WHERE id=%s",
            (new_status, notes or None, app_id),
        )
    elif new_status == "Shortlisted":
        execute(
            """UPDATE applications
            SET status=%s, admin_notes=%s,
                reviewed_at=COALESCE(reviewed_at, NOW()),
                shortlisted_at=COALESCE(shortlisted_at, NOW())
            WHERE id=%s""",
            (new_status, notes or None, app_id),
        )
    elif new_status in ("Selected", "Rejected"):
        execute(
            """UPDATE applications
            SET status=%s, admin_notes=%s,
                reviewed_at=COALESCE(reviewed_at, NOW()),
                decision_at=NOW()
            WHERE id=%s""",
            (new_status, notes or None, app_id),
        )
    else:
        execute(
            "UPDATE applications SET status=%s, admin_notes=%s WHERE id=%s",
            (new_status, notes or None, app_id),
        )

    ntype = "success" if new_status in ("Shortlisted", "Selected") else ("warning" if new_status == "Rejected" else "application")
    create_notification(
        title=f"{company['company_name']}: Application {new_status}",
        message=f"Your application for {app_row['title']} has been updated to '{new_status}'."
        + (f" Note: {notes}" if notes else ""),
        ntype=ntype,
        link=url_for("student.applications"),
        user_id=app_row["user_id"],
    )

    flash(f"Applicant updated to '{new_status}' and notified!", "success")
    return redirect(url_for("company.applications"))


@company_bp.route("/resumes/<path:filename>")
@company_required
def download_applicant_resume(filename):
    """Allow a company owner to download a resume ONLY if the student applied to their internship."""
    company = get_current_company()
    safe_name = os.path.basename(filename)
    authorized = fetch_one(
        """
        SELECT a.id
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        LEFT JOIN student_profiles p ON p.user_id = a.user_id
        WHERE i.company_id = %s AND (a.resume_path = %s OR p.resume_path = %s)
        LIMIT 1
        """,
        (company["id"], safe_name, safe_name),
    )
    if not authorized:
        abort(403)
    full_path = os.path.join(Config.RESUME_UPLOAD_FOLDER, safe_name)
    if not os.path.isfile(full_path):
        flash("Resume file was not found on the server.", "warning")
        return redirect(url_for("company.applications"))
    return send_from_directory(Config.RESUME_UPLOAD_FOLDER, safe_name, as_attachment=True)


@company_bp.route("/profile", methods=["GET", "POST"])
@company_required
def profile():
    company = get_current_company()
    cid = company["id"]

    if request.method == "POST":
        action = request.form.get("action", "profile")
        if action == "document":
            doc_type = (request.form.get("doc_type") or "Registration Certificate").strip()
            doc_file = request.files.get("document")
            if not doc_file or not doc_file.filename:
                flash("Please choose a verification document file to upload.", "warning")
                return redirect(url_for("company.profile"))
            stored, orig, err = save_uploaded_company_document(doc_file, cid)
            if err:
                flash(err, "danger")
                return redirect(url_for("company.profile"))
            execute(
                "INSERT INTO company_documents (company_id, doc_type, file_path, original_name) VALUES (%s,%s,%s,%s)",
                (cid, doc_type, stored, orig),
            )
            flash("Verification document uploaded successfully!", "success")
            return redirect(url_for("company.profile"))

        if action == "password":
            current_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""
            row = fetch_one("SELECT password_hash FROM companies WHERE id = %s", (cid,))
            if not verify_password(row["password_hash"], current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("company.profile"))
            ok, msg = validate_password(new_pw)
            if not ok:
                flash(msg, "danger")
                return redirect(url_for("company.profile"))
            if new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("company.profile"))
            execute("UPDATE companies SET password_hash = %s WHERE id = %s", (hash_password(new_pw), cid))
            flash("Password updated successfully!", "success")
            return redirect(url_for("company.profile"))

        # Update company profile details
        company_name = (request.form.get("company_name") or "").strip()
        contact_person = (request.form.get("contact_person") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        website = (request.form.get("website") or "").strip()
        address = (request.form.get("address") or "").strip()
        description = (request.form.get("description") or "").strip()

        if len(company_name) < 2 or len(contact_person) < 2:
            flash("Company name and contact person are required.", "danger")
            return redirect(url_for("company.profile"))
        if not is_valid_phone(phone):
            flash("Please enter a valid phone number.", "danger")
            return redirect(url_for("company.profile"))
        if not is_valid_url(website):
            flash("Website URL must start with http:// or https://", "danger")
            return redirect(url_for("company.profile"))

        new_logo = company.get("company_logo")
        logo_file = request.files.get("company_logo")
        if logo_file and logo_file.filename:
            saved, err = save_uploaded_company_logo(logo_file, cid)
            if err:
                flash(err, "danger")
                return redirect(url_for("company.profile"))
            if new_logo and new_logo.startswith("/static/uploads/company_logos/"):
                safe_remove_upload(new_logo, Config.COMPANY_LOGO_UPLOAD_FOLDER)
            new_logo = saved

        execute(
            """UPDATE companies
            SET company_name=%s, contact_person=%s, phone=%s, website=%s,
                address=%s, description=%s, company_logo=%s
            WHERE id=%s""",
            (company_name, contact_person, phone or None, website or None, address or None, description or None, new_logo, cid),
        )
        session["full_name"] = company_name
        flash("Company profile updated successfully!", "success")
        return redirect(url_for("company.profile"))

    documents = fetch_all(
        "SELECT id, doc_type, original_name, file_path, uploaded_at FROM company_documents WHERE company_id = %s ORDER BY uploaded_at DESC",
        (cid,),
    )
    return render_template("company/profile.html", company=company, documents=documents)
