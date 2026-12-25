"""REST JSON API endpoints for dynamic interactions, notifications, and live matching."""
from flask import Blueprint, jsonify, request, session
from backend.auth import admin_required, get_current_student, student_required
from backend.db import check_db_health, execute, fetch_one
from backend.matching import calculate_skill_match
from backend.utils import get_internships_with_skills, get_student_skill_names

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/health")
def health():
    from backend.db import get_active_engine
    db_ok = check_db_health()
    return jsonify({
        "ok": db_ok,
        "database": "connected" if db_ok else "unreachable",
        "engine": get_active_engine() if db_ok else "none",
    }), (200 if db_ok else 503)


@api_bp.route("/notifications/mark-read", methods=["POST"])
def mark_notifications_read():
    role = session.get("role")
    if role == "student" and session.get("user_id"):
        execute("UPDATE notifications SET is_read = 1 WHERE user_id = %s", (session["user_id"],))
        return jsonify({"ok": True})
    if role == "company" and session.get("company_id"):
        execute("UPDATE notifications SET is_read = 1 WHERE company_id = %s", (session["company_id"],))
        return jsonify({"ok": True})
    if role == "admin" and session.get("admin_id"):
        execute(
            "UPDATE notifications SET is_read = 1 WHERE admin_id = %s OR (admin_id IS NULL AND user_id IS NULL AND company_id IS NULL)",
            (session["admin_id"],),
        )
        return jsonify({"ok": True})
    return jsonify({"ok": False, "error": "Unauthorized"}), 401


@api_bp.route("/match/preview", methods=["POST"])
@student_required
def match_preview():
    """Dynamically compute skill match percentage for a supplied set of skills."""
    data = request.get_json(silent=True) or {}
    student_skills = data.get("student_skills") or []
    required_skills = data.get("required_skills") or []
    result = calculate_skill_match(student_skills, required_skills)
    return jsonify({"ok": True, "result": result})


@api_bp.route("/student/internships")
@student_required
def live_internships():
    """Return filtered internships with live match percentage for AJAX UI updates."""
    student = get_current_student()
    skill_rows = get_student_skill_names(student["id"])
    skill_names = [s["name"] for s in skill_rows]
    interests = " ".join(filter(None, [student.get("interests") or "", student.get("preferred_domains") or ""]))

    q = (request.args.get("q") or "").strip()
    domain = (request.args.get("domain") or "").strip()
    location = (request.args.get("location") or "").strip()
    mode = (request.args.get("mode") or "").strip()
    min_stipend = request.args.get("min_stipend", type=int)

    items = get_internships_with_skills(
        active_only=True,
        approved_only=True,
        search=q,
        domain=domain,
        location=location,
        min_stipend=min_stipend,
        work_mode=mode,
    )

    payload = []
    for item in items:
        m = calculate_skill_match(skill_names, item["required_skills"], interests, item["domain"])
        payload.append({
            "id": item["id"],
            "title": item["title"],
            "company_name": item["company_name"],
            "domain": item["domain"],
            "location": item["location"],
            "work_mode": item["work_mode"],
            "duration": item["duration"],
            "stipend_display": item["stipend_display"],
            "required_skills": item["required_skills"],
            "match_percentage": m["match_percentage"],
            "matched_skills": m["matched_skills"],
            "missing_skills": m["missing_skills"],
        })

    return jsonify({"ok": True, "count": len(payload), "items": payload})


@api_bp.route("/student/applications/<int:app_id>/timeline")
@student_required
def application_timeline(app_id):
    """Return structured status tracking timeline for a student's application."""
    row = fetch_one(
        """
        SELECT a.*, i.title, i.company_name, i.company_logo, i.location, i.duration, i.stipend_display
        FROM applications a
        JOIN internships i ON i.id = a.internship_id
        WHERE a.id = %s AND a.user_id = %s
        """,
        (app_id, session["user_id"]),
    )
    if not row:
        return jsonify({"ok": False, "error": "Application not found."}), 404

    def fmt(dt):
        return dt.strftime("%b %d, %Y %I:%M %p") if dt else None

    status = row["status"]
    steps = [
        {
            "key": "Applied",
            "label": "Application Submitted",
            "completed": True,
            "date": fmt(row["applied_at"]),
            "desc": "Your profile and skill match score were sent to the recruiter.",
        },
        {
            "key": "Under Review",
            "label": "Under Review",
            "completed": status in ("Under Review", "Shortlisted", "Selected", "Rejected"),
            "date": fmt(row["reviewed_at"]),
            "desc": "The hiring team is evaluating your resume and technical skills.",
        },
        {
            "key": "Shortlisted",
            "label": "Shortlisted",
            "completed": status in ("Shortlisted", "Selected"),
            "date": fmt(row["shortlisted_at"]),
            "desc": "Congratulations! You made it to the shortlist round.",
        },
        {
            "key": "Decision",
            "label": "Rejected" if status == "Rejected" else "Selected",
            "completed": status in ("Selected", "Rejected"),
            "rejected": status == "Rejected",
            "date": fmt(row["decision_at"]),
            "desc": (
                "Unfortunately, the team moved forward with other candidates."
                if status == "Rejected"
                else "Offer extended! Welcome aboard."
            ),
        },
    ]

    return jsonify({
        "ok": True,
        "application": {
            "id": row["id"],
            "title": row["title"],
            "company_name": row["company_name"],
            "company_logo": row["company_logo"],
            "status": status,
            "match_percentage": float(row["match_percentage"]),
            "cover_letter": row["cover_letter"] or "",
            "admin_notes": row["admin_notes"] or "",
            "applied_at": fmt(row["applied_at"]),
            "steps": steps,
        },
    })
