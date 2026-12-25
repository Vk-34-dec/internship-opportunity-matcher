# Internship Opportunity Matcher — Three-Role Platform

> **Your Skills. Our Match. Find Your Perfect Internship!**

A complete, responsive, full-stack B.Sc Computer Science Mini Project featuring a **Three-Role Management System**: **Student**, **Admin**, and **Internship Owner (Company / Recruiter)**.

---

## Three-Role Architecture & Complete Workflow

1. **Company Registration** — Company registers at `/company/register` with details, logo, and verification proof (`pending` status).
2. **Admin Verification** — Admin inspects details/documents at `/admin/companies` and **Approves** or **Rejects** the company (recorded in `admin_logs`).
3. **Internship Posting** — Approved Company creates an internship at `/company/internships/new`. Every new post defaults to **`pending` (Pending Approval)**.
4. **Admin Internship Approval** — Admin reviews posts at `/admin/approvals` and chooses **Approve**, **Request Correction**, or **Reject**.
5. **Student Discovery & Smart Matching** — Students **only see `approved` and active internships**. The Python skill matching engine ranks internships by `(Matching Skills / Total Required Skills) × 100`.
6. **Application & Recruitment** — Student applies; Company Owner reviews applicants scoped strictly to their own posts, views resumes, updates statuses (`Applied`, `Under Review`, `Shortlisted`, `Selected`, `Rejected`), and notifies the student automatically.

---

## Role Modules

### 1. Student (`/student/*`)
- Register, login, forgot/reset password, profile & skills editor, photo & resume upload.
- Browse **approved** internships with search, domain, location, stipend, and sort filters.
- Dynamic **Recommended Internships** showing matching %, matched skills, and missing skills.
- Apply & track application status via interactive timeline modal + real-time notifications.

### 2. Internship Owner / Company (`/company/*`)
- Separate registration (`/company/register`) with logo & verification document uploads.
- Dashboard showing Total Posts, Pending Approval, Approved, Total Applications, and Shortlisted Students.
- Create/edit/delete **own** internship posts (defaulting to `pending` approval; edits resubmit for review).
- View **own** applicants sorted by match %, inspect profiles & resumes, shortlist/reject/select, and send notifications.
- Company profile editor, verification document uploads, and password change.

### 3. Admin (`/admin/*`)
- Dashboard with 6 KPI cards (`Students`, `Companies`, `Internships`, `Pending`, `Applications`, `Shortlisted`) + Chart.js analytics + recent audit logs.
- **Students Management**: search, edit, activate/deactivate/suspend, delete.
- **Company Verification**: review documents, approve/reject companies, suspend suspicious accounts.
- **Internship Approval Queue**: approve, reject, or request corrections with feedback.
- **All Internships CRUD**: create pre-approved listings, toggle active status, remove inappropriate posts.
- **Applications Monitoring**, **Analytics Hub** (7 Chart.js charts), and **Audit Logs** (`admin_logs`).

---

## Database Schema (12 Tables)

Defined in [`database/schema.sql`](database/schema.sql):

1. `admins`
2. `users`
3. `student_profiles`
4. `companies`
5. `company_documents`
6. `skills`
7. `student_skills`
8. `internships` (includes `company_id`, `approval_status`, `admin_feedback`, `reviewed_by`, `reviewed_at`)
9. `internship_skills`
10. `applications`
11. `notifications` (supports `user_id`, `admin_id`, and `company_id`)
12. `admin_logs`

---

## Demo Login Credentials

| Role | Email | Password | Status |
|------|-------|----------|--------|
| **Student** | `vignesh@student.edu` | `Student@123` | Active (10 skills, 100% match on Google) |
| **Company (Approved)** | `recruiter@google-demo.edu` | `Company@123` | Verified & Approved |
| **Company (Pending)** | `hr@novatech-demo.edu` | `Company@123` | Pending Admin Verification |
| **Admin** | `admin@matcher.edu` | `Admin@123` | Super Admin |

*(Additional approved company accounts: `talent@microsoft-demo.edu`, `careers@zoho-demo.edu`, `university@amazon-demo.edu` — all with `Company@123`.)*

---

## Local Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure .env (copy .env.example) for MySQL 8.0
copy .env.example .env

# 3. Initialize MySQL schema & seed data
python database/init_db.py

# 4. Run Flask server
python app.py
```

Open **http://127.0.0.1:5000** in your browser.
*(If MySQL credentials aren't configured in `.env`, the app automatically uses a zero-config local SQLite database at `database/local_demo.sqlite` seeded with all 12 tables and sample data.)*

---

## Security Highlights
- Separate session namespaces & decorators (`@student_required`, `@company_required`, `@approved_company_required`, `@admin_required`).
- Strict tenant isolation: companies get `403 Forbidden` if attempting to edit/delete/view another company's internships, applications, or resumes.
- Students cannot see `pending`, `correction_requested`, or `rejected` internships (`404` on direct URL access).
- PBKDF2-SHA256 password hashing, parameterized queries, magic-byte file upload validation, and UUID filenames.
