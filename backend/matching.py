"""
Smart Skill Matching Algorithm for Internship Opportunity Matcher.

Core Formula (exact specification):
    Match Percentage = (Number of Matching Skills / Total Required Skills) * 100
"""


def _normalize(skill_name):
    return (skill_name or "").strip().lower()


def calculate_skill_match(student_skills, required_skills, student_interests="", internship_domain=""):
    """
    Compare a student's skills against an internship's required skills.

    Args:
        student_skills (Iterable[str]): Student's technical skill names.
        required_skills (Iterable[str]): Internship's required skill names.
        student_interests (str, optional): Comma-separated interests/preferred domains.
        internship_domain (str, optional): Domain of the internship (tie-breaker only).

    Returns:
        dict: Structured match breakdown including exact percentage, matched & missing skills.
    """
    # Deduplicate required skills while preserving display order
    seen_req = set()
    clean_required = []
    for skill in required_skills or []:
        label = (skill or "").strip()
        key = _normalize(label)
        if key and key not in seen_req:
            seen_req.add(key)
            clean_required.append(label)

    # Normalized lookup set for student's skills
    student_skill_map = {
        _normalize(skill): (skill or "").strip()
        for skill in (student_skills or [])
        if _normalize(skill)
    }

    matched_skills = []
    missing_skills = []

    for req_label in clean_required:
        if _normalize(req_label) in student_skill_map:
            matched_skills.append(req_label)
        else:
            missing_skills.append(req_label)

    total_required = len(clean_required)
    matched_count = len(matched_skills)

    if total_required == 0:
        match_percentage = 0.0
    else:
        match_percentage = round((matched_count / total_required) * 100, 1)

    # Display integer if whole number (e.g. 80 instead of 80.0)
    match_display = int(match_percentage) if match_percentage.is_integer() else match_percentage

    # Match tier & CSS color tokens
    if match_percentage >= 80:
        tier = "Excellent Match"
        badge_class = "match-excellent"
        accent_color = "#10b981"
    elif match_percentage >= 60:
        tier = "Strong Match"
        badge_class = "match-strong"
        accent_color = "#3b82f6"
    elif match_percentage >= 40:
        tier = "Good Match"
        badge_class = "match-good"
        accent_color = "#f59e0b"
    else:
        tier = "Skill Gap"
        badge_class = "match-low"
        accent_color = "#ef4444"

    # Secondary interest/domain alignment flag (used only as a tie-breaker when sorting)
    domain_key = _normalize(internship_domain)
    interests_key = _normalize(student_interests)
    domain_aligned = bool(domain_key and domain_key in interests_key)

    return {
        "match_percentage": match_percentage,
        "match_display": match_display,
        "matched_count": matched_count,
        "total_required": total_required,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "tier": tier,
        "badge_class": badge_class,
        "accent_color": accent_color,
        "domain_aligned": domain_aligned,
    }


def rank_internships_for_student(internships, student_skills, student_interests=""):
    """
    Attach dynamic match scores to every internship and sort best match first.
    Uses exact skill match percentage as primary key and domain alignment / stipend as tie-breakers.
    """
    enriched = []
    for item in internships:
        req_skills = item.get("required_skills", [])
        match_info = calculate_skill_match(
            student_skills=student_skills,
            required_skills=req_skills,
            student_interests=student_interests,
            internship_domain=item.get("domain", ""),
        )
        copy_item = dict(item)
        copy_item["match"] = match_info
        copy_item["match_percentage"] = match_info["match_percentage"]
        copy_item["match_display"] = match_info["match_display"]
        enriched.append(copy_item)

    enriched.sort(
        key=lambda x: (
            x["match"]["match_percentage"],
            1 if x["match"]["domain_aligned"] else 0,
            x["match"]["matched_count"],
            x.get("stipend_max") or 0,
        ),
        reverse=True,
    )
    return enriched
