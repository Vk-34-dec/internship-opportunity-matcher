"""Student portal routes: Dashboard, Profile, Internships, Recommendations, Applications, Settings."""
import os
from flask import Blueprint, abort, flash, redirect, render_template, request, send_from_directory, url_for
from config import Config
from backend.auth import get_current_student, hash_password, student_required, verify_password
from backend.db import execute, execute_many, fetch_all, fetch_one
from backend.matching import calculate_skill_match, rank_internships_for_student
from backend.utils import (
    DOMAIN_CHOICES,
    attach_student_match,
    calculate_profile_completion,
    create_notification,
    get_all_skills,
    get_filter_options,
    get_internship_by_id,
    get_internships_with_skills,
    get_student_application_map,
    get_student_skill_names,
)
from backend.validators import (
    is_valid_phone,
    is_valid_url,
    safe_remove_upload,
    save_uploaded_avatar,
    save_uploaded_resume,
    validate_password,
)

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/dashboard")
@student_required
def dashboard():
    student = get_current_student()
    user_id = student["id"]
    skill_rows = get_student_skill_names(user_id)
    skill_names = [s["name"] for s in skill_rows]
    interests = " ".join(filter(None, [student.get("interests") or "", student.get("preferred_domains") or ""]))

    all_internships = get_internships_with_skills(active_only=True, approved_only=True)
    app_map = get_student_application_map(user_id)

    ranked = rank_internships_for_student(all_internships, skill_names, interests)
    for item in ranked:
        item["application"] = app_map.get(item["id"])

    # Stats
    total_internships = len(all_internships)
    stats_row = fetch_one(
        """
        SELECT
            COUNT(*) AS applied_count,
            SUM(CASE WHEN status IN ('Shortlisted', 'Selected') THEN 1 ELSE 0 END) AS shortlisted_count,
            SUM(CASE WHEN status = 'Under Review' THEN 1 ELSE 0 END) AS review_count,
            SUM(CASE WHEN status = 'Selected' THEN 1 ELSE 0 END) AS selected_count
        FROM applications
        WHERE user_id = %s
        """,
        (user_id,),
    )
    applied_count = int(stats_row["applied_count"] or 0)
    shortlisted_count = int(stats_row["shortlisted_count"] or 0)
    recommended_count = sum(1 for item in ranked if item["match"]["match_percentage"] >= 50)

    top_recommendations = [item for item in ranked if not item["application"]][:4]
    if len(top_recommendations) < 3:
        top_recommendations = ranked[:4]

    recent_activities = fetch_all(
        """
        SELECT a.id, a.status, a.match_percentage, a.applied_at, a.updated_at,
               i.title, i.company_name, i.company_logo
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        WHERE a.user_id = %s
        ORDER BY a.updated_at DESC
        LIMIT 5
        """,
        (user_id,),
    )

    profile_completion = calculate_profile_completion(student, len(skill_rows))

    # Mini match distribution chart data
    match_chart = {
        "labels": [item["company_name"] for item in ranked[:6]],
        "values": [item["match"]["match_percentage"] for item in ranked[:6]],
    }

    return render_template(
        "student/dashboard.html",
        student=student,
        skills=skill_rows,
        total_internships=total_internships,
        applied_count=applied_count,
        shortlisted_count=shortlisted_count,
        recommended_count=recommended_count,
        top_recommendations=top_recommendations,
        recent_activities=recent_activities,
        profile_completion=profile_completion,
        match_chart=match_chart,
    )


@student_bp.route("/profile", methods=["GET", "POST"])
@student_required
def profile():
    student = get_current_student()
    user_id = student["id"]

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        college_name = (request.form.get("college_name") or "").strip()
        department = (request.form.get("department") or "").strip()
        degree = (request.form.get("degree") or "").strip()
        graduation_year_raw = (request.form.get("graduation_year") or "").strip()
        cgpa_raw = (request.form.get("cgpa") or "").strip()
        bio = (request.form.get("bio") or "").strip()
        interests = (request.form.get("interests") or "").strip()
        preferred_domains = (request.form.get("preferred_domains") or "").strip()
        preferred_location = (request.form.get("preferred_location") or "").strip()
        linkedin_url = (request.form.get("linkedin_url") or "").strip()
        github_url = (request.form.get("github_url") or "").strip()
        portfolio_url = (request.form.get("portfolio_url") or "").strip()
        selected_skill_ids = request.form.getlist("skills")

        if len(full_name) < 2:
            flash("Full name must be at least 2 characters.", "danger")
            return redirect(url_for("student.profile"))
        if not is_valid_phone(phone):
            flash("Please enter a valid phone number.", "danger")
            return redirect(url_for("student.profile"))
        for label, url_val in [
            ("LinkedIn URL", linkedin_url),
            ("GitHub URL", github_url),
            ("Portfolio URL", portfolio_url),
        ]:
            if not is_valid_url(url_val):
                flash(f"Please enter a valid {label} starting with http:// or https://", "danger")
                return redirect(url_for("student.profile"))

        grad_year = None
        if graduation_year_raw:
            try:
                grad_year = int(graduation_year_raw)
                if grad_year < 2000 or grad_year > 2035:
                    raise ValueError
            except ValueError:
                flash("Graduation year must be between 2000 and 2035.", "danger")
                return redirect(url_for("student.profile"))

        cgpa = None
        if cgpa_raw:
            try:
                cgpa = round(float(cgpa_raw), 2)
                if cgpa < 0 or cgpa > 10:
                    raise ValueError
            except ValueError:
                flash("CGPA must be a number between 0 and 10.", "danger")
                return redirect(url_for("student.profile"))

        # Optional avatar upload
        new_avatar = student.get("profile_photo")
        avatar_file = request.files.get("profile_photo")
        if avatar_file and avatar_file.filename:
            saved_path, err = save_uploaded_avatar(avatar_file, user_id)
            if err:
                flash(err, "danger")
                return redirect(url_for("student.profile"))
            if new_avatar:
                safe_remove_upload(new_avatar, Config.AVATAR_UPLOAD_FOLDER)
            new_avatar = saved_path

        # Optional resume upload
        new_resume_path = student.get("resume_path")
        new_resume_name = student.get("resume_original_name")
        resume_file = request.files.get("resume")
        if resume_file and resume_file.filename:
            stored_name, orig_name, err = save_uploaded_resume(resume_file, user_id)
            if err:
                flash(err, "danger")
                return redirect(url_for("student.profile"))
            if new_resume_path:
                safe_remove_upload(new_resume_path, Config.RESUME_UPLOAD_FOLDER)
            new_resume_path = stored_name
            new_resume_name = orig_name

        # Update users table
        execute(
            "UPDATE users SET full_name = %s, phone = %s WHERE id = %s",
            (full_name, phone or None, user_id),
        )

        # Upsert student_profiles
        existing_profile = fetch_one("SELECT id FROM student_profiles WHERE user_id = %s", (user_id,))
        if existing_profile:
            execute(
                """
                UPDATE student_profiles
                SET college_name = %s, department = %s, degree = %s,
                    graduation_year = %s, cgpa = %s, bio = %s, interests = %s,
                    preferred_domains = %s, preferred_location = %s,
                    profile_photo = %s, resume_path = %s, resume_original_name = %s,
                    linkedin_url = %s, github_url = %s, portfolio_url = %s
                WHERE user_id = %s
                """,
                (
                    college_name, department, degree, grad_year, cgpa, bio, interests,
                    preferred_domains, preferred_location, new_avatar, new_resume_path,
                    new_resume_name, linkedin_url or None, github_url or None,
                    portfolio_url or None, user_id,
                ),
            )
        else:
            execute(
                """
                INSERT INTO student_profiles
                    (user_id, college_name, department, degree, graduation_year, cgpa, bio,
                     interests, preferred_domains, preferred_location, profile_photo,
                     resume_path, resume_original_name, linkedin_url, github_url, portfolio_url)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    user_id, college_name, department, degree, grad_year, cgpa, bio,
                    interests, preferred_domains, preferred_location, new_avatar,
                    new_resume_path, new_resume_name, linkedin_url or None,
                    github_url or None, portfolio_url or None,
                ),
            )

        # Update student skills cleanly
        execute("DELETE FROM student_skills WHERE user_id = %s", (user_id,))
        valid_ids = []
        for sid in selected_skill_ids:
            try:
                valid_ids.append((user_id, int(sid), "Intermediate"))
            except ValueError:
                continue
        if valid_ids:
            execute_many(
                "INSERT IGNORE INTO student_skills (user_id, skill_id, proficiency) VALUES (%s, %s, %s)",
                valid_ids,
            )

        # Update session display name
        from flask import session
        session["full_name"] = full_name

        # Recalculate match percentages on existing applications? Keep snapshot or refresh smoothly
        flash("Profile updated successfully! Your recommendations have been refreshed.", "success")
        return redirect(url_for("student.profile"))

    skill_rows = get_student_skill_names(user_id)
    owned_skill_ids = {s["id"] for s in skill_rows}
    all_skills = get_all_skills()

    # Group skills by category for clean UI picker
    skills_by_category = {}
    for s in all_skills:
        skills_by_category.setdefault(s["category"], []).append(s)

    profile_completion = calculate_profile_completion(student, len(skill_rows))
    return render_template(
        "student/profile.html",
        student=student,
        student_skills=skill_rows,
        owned_skill_ids=owned_skill_ids,
        skills_by_category=skills_by_category,
        profile_completion=profile_completion,
        domain_choices=DOMAIN_CHOICES,
    )


@student_bp.route("/resume/download")
@student_required
def download_own_resume():
    student = get_current_student()
    resume_path = student.get("resume_path")
    if not resume_path:
        flash("You have not uploaded a resume yet.", "warning")
        return redirect(url_for("student.profile"))
    filename = os.path.basename(resume_path)
    download_name = student.get("resume_original_name") or filename
    return send_from_directory(
        Config.RESUME_UPLOAD_FOLDER,
        filename,
        as_attachment=True,
        download_name=download_name,
    )


@student_bp.route("/internships")
@student_required
def internships():
    student = get_current_student()
    skill_rows = get_student_skill_names(student["id"])
    app_map = get_student_application_map(student["id"])

    search = (request.args.get("q") or "").strip()
    domain = (request.args.get("domain") or "").strip()
    location = (request.args.get("location") or "").strip()
    work_mode = (request.args.get("mode") or "").strip()
    stipend_raw = (request.args.get("min_stipend") or "").strip()
    sort_by = (request.args.get("sort") or "latest").strip()

    min_stipend = None
    if stipend_raw:
        try:
            min_stipend = int(stipend_raw)
        except ValueError:
            min_stipend = None

    raw_internships = get_internships_with_skills(
        active_only=True,
        approved_only=True,
        search=search,
        domain=domain,
        location=location,
        min_stipend=min_stipend,
        work_mode=work_mode,
    )
    items = attach_student_match(raw_internships, student, skill_rows, app_map)

    if sort_by == "match":
        items.sort(key=lambda x: x["match"]["match_percentage"], reverse=True)
    elif sort_by == "stipend":
        items.sort(key=lambda x: x.get("stipend_max") or 0, reverse=True)

    domains, locations = get_filter_options()
    return render_template(
        "student/internships.html",
        internships=items,
        domains=domains,
        locations=locations,
        filters={
            "q": search,
            "domain": domain,
            "location": location,
            "mode": work_mode,
            "min_stipend": stipend_raw,
            "sort": sort_by,
        },
        student=student,
        student_skill_count=len(skill_rows),
    )


@student_bp.route("/internships/<int:internship_id>")
@student_required
def internship_detail(internship_id):
    student = get_current_student()
    internship = get_internship_by_id(internship_id)
    if not internship or not internship["is_active"] or internship.get("approval_status") != "approved":
        abort(404)

    skill_rows = get_student_skill_names(student["id"])
    skill_names = [s["name"] for s in skill_rows]
    interests = " ".join(filter(None, [student.get("interests") or "", student.get("preferred_domains") or ""]))
    match = calculate_skill_match(skill_names, internship["required_skills"], interests, internship["domain"])

    existing_app = fetch_one(
        "SELECT * FROM applications WHERE user_id = %s AND internship_id = %s",
        (student["id"], internship_id),
    )

    responsibilities = [
        line.strip()
        for line in (internship.get("responsibilities") or "").splitlines()
        if line.strip()
    ]

    # Similar internships in same domain
    similar_raw = get_internships_with_skills(active_only=True, approved_only=True, domain=internship["domain"])
    similar_raw = [x for x in similar_raw if x["id"] != internship_id][:3]
    app_map = get_student_application_map(student["id"])
    similar = attach_student_match(similar_raw, student, skill_rows, app_map)

    return render_template(
        "student/internship_detail.html",
        internship=internship,
        match=match,
        existing_app=existing_app,
        responsibilities=responsibilities,
        similar=similar,
        student=student,
    )


@student_bp.route("/internships/<int:internship_id>/apply", methods=["POST"])
@student_required
def apply_internship(internship_id):
    student = get_current_student()
    user_id = student["id"]
    internship = get_internship_by_id(internship_id)
    if not internship or not internship["is_active"] or internship.get("approval_status") != "approved":
        flash("This internship is no longer accepting applications.", "danger")
        return redirect(url_for("student.internships"))

    existing = fetch_one(
        "SELECT id FROM applications WHERE user_id = %s AND internship_id = %s",
        (user_id, internship_id),
    )
    if existing:
        flash("You have already applied to this internship.", "warning")
        return redirect(url_for("student.internship_detail", internship_id=internship_id))

    cover_letter = (request.form.get("cover_letter") or "").strip()
    skill_rows = get_student_skill_names(user_id)
    skill_names = [s["name"] for s in skill_rows]
    interests = " ".join(filter(None, [student.get("interests") or "", student.get("preferred_domains") or ""]))
    match = calculate_skill_match(skill_names, internship["required_skills"], interests, internship["domain"])

    execute(
        """
        INSERT INTO applications (user_id, internship_id, match_percentage, cover_letter, resume_path, status)
        VALUES (%s, %s, %s, %s, %s, 'Applied')
        """,
        (
            user_id,
            internship_id,
            match["match_percentage"],
            cover_letter or None,
            student.get("resume_path"),
        ),
    )

    # Notify student, owning company (if any), and admin
    create_notification(
        title=f"Application Submitted: {internship['company_name']}",
        message=f"You applied to {internship['title']} with a {match['match_display']}% skill match.",
        ntype="application",
        link=url_for("student.applications"),
        user_id=user_id,
    )
    if internship.get("company_id"):
        create_notification(
            title="New Student Application",
            message=f"{student['full_name']} applied to {internship['title']} ({match['match_display']}% skill match).",
            ntype="application",
            link=url_for("company.applications"),
            company_id=internship["company_id"],
        )
    admin = fetch_one("SELECT id FROM admins ORDER BY id ASC LIMIT 1")
    if admin:
        create_notification(
            title="New Internship Application",
            message=f"{student['full_name']} applied to {internship['title']} ({match['match_display']}% match).",
            ntype="application",
            link=url_for("admin.applications"),
            admin_id=admin["id"],
        )

    flash(f"Successfully applied to {internship['title']} at {internship['company_name']}!", "success")
    return redirect(url_for("student.applications"))


@student_bp.route("/recommendations")
@student_required
def recommendations():
    student = get_current_student()
    skill_rows = get_student_skill_names(student["id"])
    skill_names = [s["name"] for s in skill_rows]
    interests = " ".join(filter(None, [student.get("interests") or "", student.get("preferred_domains") or ""]))

    all_internships = get_internships_with_skills(active_only=True, approved_only=True)
    app_map = get_student_application_map(student["id"])
    ranked = rank_internships_for_student(all_internships, skill_names, interests)

    for item in ranked:
        item["application"] = app_map.get(item["id"])

    min_match = request.args.get("min_match", "0")
    try:
        min_match_val = float(min_match)
    except ValueError:
        min_match_val = 0.0

    filtered = [item for item in ranked if item["match"]["match_percentage"] >= min_match_val]
    avg_match = (
        round(sum(x["match"]["match_percentage"] for x in ranked) / len(ranked), 1)
        if ranked else 0
    )
    excellent_count = sum(1 for x in ranked if x["match"]["match_percentage"] >= 80)

    # Identify top missing skills to suggest learning
    missing_counter = {}
    for item in ranked[:6]:
        for skill in item["match"]["missing_skills"]:
            missing_counter[skill] = missing_counter.get(skill, 0) + 1
    suggested_skills = sorted(missing_counter.items(), key=lambda kv: kv[1], reverse=True)[:6]

    return render_template(
        "student/recommendations.html",
        recommendations=filtered,
        total_count=len(ranked),
        avg_match=avg_match,
        excellent_count=excellent_count,
        student_skills=skill_rows,
        suggested_skills=suggested_skills,
        min_match=min_match,
        student=student,
    )


@student_bp.route("/applications")
@student_required
def applications():
    student = get_current_student()
    status_filter = (request.args.get("status") or "").strip()

    params = [student["id"]]
    where_sql = "WHERE a.user_id = %s"
    if status_filter:
        where_sql += " AND a.status = %s"
        params.append(status_filter)

    rows = fetch_all(
        f"""
        SELECT a.*, i.title, i.company_name, i.company_logo, i.domain, i.location,
               i.work_mode, i.duration, i.stipend_display
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        {where_sql}
        ORDER BY a.applied_at DESC
        """,
        tuple(params),
    )

    counts_row = fetch_one(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'Applied' THEN 1 ELSE 0 END) AS applied,
            SUM(CASE WHEN status = 'Under Review' THEN 1 ELSE 0 END) AS under_review,
            SUM(CASE WHEN status = 'Shortlisted' THEN 1 ELSE 0 END) AS shortlisted,
            SUM(CASE WHEN status = 'Selected' THEN 1 ELSE 0 END) AS selected,
            SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
        FROM applications
        WHERE user_id = %s
        """,
        (student["id"],),
    )

    return render_template(
        "student/applications.html",
        applications=rows,
        counts=counts_row,
        status_filter=status_filter,
        student=student,
    )


@student_bp.route("/settings", methods=["GET", "POST"])
@student_required
def settings():
    student = get_current_student()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "password":
            current_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""

            row = fetch_one("SELECT password_hash FROM users WHERE id = %s", (student["id"],))
            if not verify_password(row["password_hash"], current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("student.settings"))
            ok, msg = validate_password(new_pw)
            if not ok:
                flash(msg, "danger")
                return redirect(url_for("student.settings"))
            if new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("student.settings"))

            execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (hash_password(new_pw), student["id"]),
            )
            flash("Password changed successfully!", "success")
        elif action == "preferences":
            preferred_domains = (request.form.get("preferred_domains") or "").strip()
            preferred_location = (request.form.get("preferred_location") or "").strip()
            execute(
                "UPDATE student_profiles SET preferred_domains = %s, preferred_location = %s WHERE user_id = %s",
                (preferred_domains, preferred_location, student["id"]),
            )
            flash("Career preferences updated!", "success")
        return redirect(url_for("student.settings"))

    return render_template("student/settings.html", student=student, domain_choices=DOMAIN_CHOICES)
