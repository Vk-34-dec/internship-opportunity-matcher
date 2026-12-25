"""Reusable query helpers, notification utilities, admin audit logs, and profile calculations."""
from backend.db import execute, fetch_all, fetch_one
from backend.matching import calculate_skill_match

APPLICATION_STATUSES = [
    "Applied",
    "Under Review",
    "Shortlisted",
    "Rejected",
    "Selected",
]

APPROVAL_STATUSES = [
    "pending",
    "approved",
    "rejected",
    "correction_requested",
]

APPROVAL_LABELS = {
    "pending": "Pending Approval",
    "approved": "Approved",
    "rejected": "Rejected",
    "correction_requested": "Correction Requested",
}

DOMAIN_CHOICES = [
    "Software Development",
    "Full Stack Development",
    "AI & ML",
    "Data Science",
    "Cloud Computing",
    "UI/UX Design",
    "Cybersecurity",
    "Mobile Development",
]

STATUS_BADGE_MAP = {
    "Applied": "status-applied",
    "Under Review": "status-review",
    "Shortlisted": "status-shortlisted",
    "Rejected": "status-rejected",
    "Selected": "status-selected",
    # Verification & approval badges
    "pending": "status-shortlisted",
    "approved": "status-selected",
    "rejected": "status-rejected",
    "correction_requested": "status-review",
}


def create_notification(title, message, ntype="info", link=None, user_id=None, admin_id=None, company_id=None):
    """Insert an in-app notification for a student, admin, or company owner."""
    execute(
        """
        INSERT INTO notifications (user_id, admin_id, company_id, title, message, type, link)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (user_id, admin_id, company_id, title, message, ntype, link),
    )


def log_admin_action(admin_id, action, target_type="system", target_id=None, details=None):
    """Record an administrator action inside admin_logs for audit traceability."""
    execute(
        """
        INSERT INTO admin_logs (admin_id, action, target_type, target_id, details)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (admin_id, action, target_type, target_id, details),
    )


def get_student_notifications(user_id, limit=6):
    items = fetch_all(
        """
        SELECT id, title, message, type, link, is_read, created_at
        FROM notifications
        WHERE user_id = %s
        ORDER BY created_at DESC
        LIMIT %s
        """,
        (user_id, limit),
    )
    unread_row = fetch_one(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = %s AND is_read = 0",
        (user_id,),
    )
    return items, int(unread_row["cnt"]) if unread_row else 0


def get_admin_notifications(admin_id, limit=6):
    items = fetch_all(
        """
        SELECT id, title, message, type, link, is_read, created_at
        FROM notifications
        WHERE admin_id = %s OR (admin_id IS NULL AND user_id IS NULL AND company_id IS NULL)
        ORDER BY created_at DESC
        LIMIT %s
        """,
        (admin_id, limit),
    )
    unread_row = fetch_one(
        """
        SELECT COUNT(*) AS cnt FROM notifications
        WHERE (admin_id = %s OR (admin_id IS NULL AND user_id IS NULL AND company_id IS NULL)) AND is_read = 0
        """,
        (admin_id,),
    )
    return items, int(unread_row["cnt"]) if unread_row else 0


def get_company_notifications(company_id, limit=6):
    items = fetch_all(
        """
        SELECT id, title, message, type, link, is_read, created_at
        FROM notifications
        WHERE company_id = %s
        ORDER BY created_at DESC
        LIMIT %s
        """,
        (company_id, limit),
    )
    unread_row = fetch_one(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE company_id = %s AND is_read = 0",
        (company_id,),
    )
    return items, int(unread_row["cnt"]) if unread_row else 0


def get_student_skill_names(user_id):
    return fetch_all(
        """
        SELECT s.id, s.name, s.category, ss.proficiency
        FROM student_skills ss
        JOIN skills s ON s.id = ss.skill_id
        WHERE ss.user_id = %s
        ORDER BY s.category, s.name
        """,
        (user_id,),
    )


def get_all_skills():
    return fetch_all("SELECT id, name, category FROM skills ORDER BY category, name")


def get_internships_with_skills(
    active_only=True,
    approved_only=False,
    company_id=None,
    approval_status="",
    search="",
    domain="",
    location="",
    min_stipend=None,
    work_mode="",
):
    """Fetch internships with required skills in 2 queries (no N+1)."""
    clauses = []
    params = []

    if active_only:
        clauses.append("i.is_active = 1")
    if approved_only:
        clauses.append("i.approval_status = 'approved'")
    if approval_status and approval_status in APPROVAL_STATUSES:
        clauses.append("i.approval_status = %s")
        params.append(approval_status)
    if company_id is not None:
        clauses.append("i.company_id = %s")
        params.append(company_id)
    if search:
        like = f"%{search.strip()}%"
        clauses.append(
            "(i.title LIKE %s OR i.company_name LIKE %s OR i.domain LIKE %s OR i.description LIKE %s)"
        )
        params.extend([like, like, like, like])
    if domain:
        clauses.append("i.domain = %s")
        params.append(domain)
    if location:
        if location.lower() == "remote":
            clauses.append("(LOWER(i.location) = 'remote' OR i.work_mode = 'Remote')")
        else:
            clauses.append("i.location = %s")
            params.append(location)
    if work_mode:
        clauses.append("i.work_mode = %s")
        params.append(work_mode)
    if min_stipend is not None and min_stipend > 0:
        clauses.append("i.stipend_max >= %s")
        params.append(int(min_stipend))

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    internships = fetch_all(
        f"""
        SELECT i.*
        FROM internships i
        {where_sql}
        ORDER BY i.created_at DESC, i.id DESC
        """,
        tuple(params),
    )

    if not internships:
        return []

    ids = [row["id"] for row in internships]
    placeholders = ",".join(["%s"] * len(ids))
    skill_rows = fetch_all(
        f"""
        SELECT isk.internship_id, s.id AS skill_id, s.name, s.category
        FROM internship_skills isk
        JOIN skills s ON s.id = isk.skill_id
        WHERE isk.internship_id IN ({placeholders})
        ORDER BY s.name
        """,
        tuple(ids),
    )

    skills_by_internship = {}
    skill_ids_by_internship = {}
    for row in skill_rows:
        iid = row["internship_id"]
        skills_by_internship.setdefault(iid, []).append(row["name"])
        skill_ids_by_internship.setdefault(iid, []).append(row["skill_id"])

    for item in internships:
        item["required_skills"] = skills_by_internship.get(item["id"], [])
        item["required_skill_ids"] = skill_ids_by_internship.get(item["id"], [])

    return internships


def get_internship_by_id(internship_id):
    item = fetch_one("SELECT * FROM internships WHERE id = %s", (internship_id,))
    if not item:
        return None
    skill_rows = fetch_all(
        """
        SELECT s.id, s.name, s.category
        FROM internship_skills isk
        JOIN skills s ON s.id = isk.skill_id
        WHERE isk.internship_id = %s
        ORDER BY s.name
        """,
        (internship_id,),
    )
    item["required_skills"] = [r["name"] for r in skill_rows]
    item["required_skill_ids"] = [r["id"] for r in skill_rows]
    item["required_skill_objects"] = skill_rows
    return item


def get_student_application_map(user_id):
    rows = fetch_all(
        "SELECT id, internship_id, status, match_percentage, applied_at FROM applications WHERE user_id = %s",
        (user_id,),
    )
    return {r["internship_id"]: r for r in rows}


def attach_student_match(internships, student, skill_rows, application_map=None):
    skill_names = [s["name"] for s in skill_rows]
    interests = " ".join(
        filter(None, [student.get("interests") or "", student.get("preferred_domains") or ""])
    )
    results = []
    for item in internships:
        enriched = dict(item)
        match = calculate_skill_match(
            student_skills=skill_names,
            required_skills=item.get("required_skills", []),
            student_interests=interests,
            internship_domain=item.get("domain", ""),
        )
        enriched["match"] = match
        enriched["match_percentage"] = match["match_percentage"]
        enriched["match_display"] = match["match_display"]
        enriched["application"] = application_map.get(item["id"]) if application_map else None
        results.append(enriched)
    return results


def calculate_profile_completion(student, skill_count):
    checks = [
        bool(student.get("full_name")),
        bool(student.get("email")),
        bool(student.get("phone")),
        bool(student.get("college_name")),
        bool(student.get("department")),
        bool(student.get("degree")),
        bool(student.get("graduation_year")),
        bool(student.get("bio")),
        bool(student.get("interests")),
        bool(student.get("resume_path")),
        skill_count >= 3,
    ]
    return int(round((sum(checks) / len(checks)) * 100))


def get_filter_options():
    domains = fetch_all(
        "SELECT DISTINCT domain FROM internships WHERE is_active = 1 AND approval_status = 'approved' ORDER BY domain"
    )
    locations = fetch_all(
        "SELECT DISTINCT location FROM internships WHERE is_active = 1 AND approval_status = 'approved' ORDER BY location"
    )
    return (
        [r["domain"] for r in domains],
        [r["location"] for r in locations],
    )
