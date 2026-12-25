"""
Database access layer supporting MySQL 8.0 (PyMySQL DictCursor) with a
seamless local SQLite fallback for instant zero-config demos.
Schema v2: Three-Role Management System (Student, Admin, Company Owner).
"""
import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
import pymysql
from pymysql.cursors import DictCursor
from config import Config

_ACTIVE_ENGINE = None


def _mysql_connect():
    return pymysql.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=3,
    )


def get_active_engine():
    """Detect whether to use MySQL or local SQLite demo database."""
    global _ACTIVE_ENGINE
    if _ACTIVE_ENGINE is not None:
        return _ACTIVE_ENGINE

    pref = (Config.DB_ENGINE or "auto").lower()
    if pref == "mysql":
        _ACTIVE_ENGINE = "mysql"
        return _ACTIVE_ENGINE
    if pref == "sqlite":
        _ensure_sqlite_db()
        _ACTIVE_ENGINE = "sqlite"
        return _ACTIVE_ENGINE

    try:
        conn = _mysql_connect()
        conn.close()
        _ACTIVE_ENGINE = "mysql"
    except Exception:
        _ensure_sqlite_db()
        _ACTIVE_ENGINE = "sqlite"
    return _ACTIVE_ENGINE


def _adapt_query_for_sqlite(query):
    """Translate minor MySQL syntax differences so all blueprints run identically on SQLite."""
    q = query
    q = q.replace("%%b %%Y", "%b %Y").replace("%%Y-%%m", "%Y-%m")
    q = re.sub(
        r"DATE_FORMAT\(\s*(\w+)\s*,\s*'%b %Y'\s*\)",
        r"strftime('%Y-%m', \1)",
        q,
        flags=re.IGNORECASE,
    )
    q = re.sub(
        r"DATE_FORMAT\(\s*(\w+)\s*,\s*'%Y-%m'\s*\)",
        r"strftime('%Y-%m', \1)",
        q,
        flags=re.IGNORECASE,
    )
    q = re.sub(r"\bINSERT\s+IGNORE\s+INTO\b", "INSERT OR IGNORE INTO", q, flags=re.IGNORECASE)
    q = re.sub(r"\bNOW\(\)", "CURRENT_TIMESTAMP", q, flags=re.IGNORECASE)
    q = re.sub(
        r"\bIF\(\s*is_active\s*=\s*1\s*,\s*0\s*,\s*1\s*\)",
        "CASE WHEN is_active = 1 THEN 0 ELSE 1 END",
        q,
        flags=re.IGNORECASE,
    )
    q = q.replace("%s", "?")
    return q


def _convert_dt_values(row):
    if not row:
        return row
    out = dict(row)
    for k, v in out.items():
        if isinstance(v, str) and (
            k.endswith("_at")
            or k.endswith("_login")
            or k.endswith("_expires")
            or k == "application_deadline"
        ):
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
                try:
                    dt = datetime.strptime(v.split(".")[0], fmt)
                    out[k] = dt.date() if k == "application_deadline" else dt
                    break
                except ValueError:
                    continue
    return out


class _SQLiteDictCursor:
    def __init__(self, raw_cursor):
        self._cur = raw_cursor
        self.lastrowid = None

    def execute(self, query, params=None):
        sql = _adapt_query_for_sqlite(query)
        res = self._cur.execute(sql, tuple(params or ()))
        self.lastrowid = self._cur.lastrowid
        return res.rowcount

    def executemany(self, query, seq_of_params):
        sql = _adapt_query_for_sqlite(query)
        res = self._cur.executemany(sql, [tuple(p) for p in seq_of_params])
        return res.rowcount

    def fetchone(self):
        row = self._cur.fetchone()
        return _convert_dt_values(dict(row)) if row is not None else None

    def fetchall(self):
        return [_convert_dt_values(dict(r)) for r in self._cur.fetchall()]

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self._cur.close()


def _sqlite_connect():
    conn = sqlite3.connect(Config.SQLITE_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_connection():
    if get_active_engine() == "mysql":
        return _mysql_connect()
    return _sqlite_connect()


@contextmanager
def db_cursor(commit=False):
    engine = get_active_engine()
    if engine == "mysql":
        conn = _mysql_connect()
        try:
            with conn.cursor() as cursor:
                yield cursor
            if commit:
                conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        conn = _sqlite_connect()
        try:
            with _SQLiteDictCursor(conn.cursor()) as cursor:
                yield cursor
            if commit:
                conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def fetch_one(query, params=None):
    with db_cursor(commit=False) as cur:
        cur.execute(query, params or ())
        return cur.fetchone()


def fetch_all(query, params=None):
    with db_cursor(commit=False) as cur:
        cur.execute(query, params or ())
        return list(cur.fetchall())


def execute(query, params=None, return_lastrowid=False):
    with db_cursor(commit=True) as cur:
        affected = cur.execute(query, params or ())
        if return_lastrowid:
            return cur.lastrowid
        return affected


def execute_many(query, seq_of_params):
    if not seq_of_params:
        return 0
    with db_cursor(commit=True) as cur:
        return cur.executemany(query, seq_of_params)


def check_db_health():
    try:
        row = fetch_one("SELECT 1 AS ok")
        return bool(row and row.get("ok") == 1)
    except Exception:
        return False


def _sqlite_has_v2_schema(db_path):
    """Ensure existing SQLite demo DB has all Three-Role v2 tables."""
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        cols = {r[1] for r in cur.execute("PRAGMA table_info(internships)").fetchall()} if "internships" in tables else set()
        conn.close()
        return {"companies", "company_documents", "admin_logs"}.issubset(tables) and "approval_status" in cols
    except Exception:
        return False


def _ensure_sqlite_db():
    db_path = Config.SQLITE_PATH
    if os.path.isfile(db_path) and os.path.getsize(db_path) > 0:
        if _sqlite_has_v2_schema(db_path):
            return
        # Upgrade cleanly from v1 demo DB
        try:
            os.remove(db_path)
        except OSError:
            pass

    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Super Admin',
            avatar TEXT,
            last_login TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            phone TEXT,
            status TEXT NOT NULL DEFAULT 'active',
            reset_token TEXT,
            reset_token_expires TEXT,
            last_login TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE student_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            college_name TEXT DEFAULT '',
            department TEXT DEFAULT '',
            degree TEXT DEFAULT '',
            graduation_year INTEGER,
            cgpa REAL,
            bio TEXT,
            interests TEXT,
            preferred_domains TEXT,
            preferred_location TEXT,
            profile_photo TEXT,
            resume_path TEXT,
            resume_original_name TEXT,
            linkedin_url TEXT,
            github_url TEXT,
            portfolio_url TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE companies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            contact_person TEXT NOT NULL,
            phone TEXT,
            website TEXT,
            address TEXT,
            description TEXT,
            company_logo TEXT,
            verification_status TEXT NOT NULL DEFAULT 'pending',
            account_status TEXT NOT NULL DEFAULT 'active',
            rejection_reason TEXT,
            verified_by INTEGER,
            verified_at TEXT,
            last_login TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (verified_by) REFERENCES admins(id) ON DELETE SET NULL
        );

        CREATE TABLE company_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER NOT NULL,
            doc_type TEXT NOT NULL DEFAULT 'Verification Document',
            file_path TEXT NOT NULL,
            original_name TEXT NOT NULL,
            uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
        );

        CREATE TABLE skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL DEFAULT 'Programming',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE student_skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            skill_id INTEGER NOT NULL,
            proficiency TEXT NOT NULL DEFAULT 'Intermediate',
            added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, skill_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
        );

        CREATE TABLE internships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id INTEGER,
            title TEXT NOT NULL,
            company_name TEXT NOT NULL,
            company_logo TEXT,
            banner_image TEXT,
            domain TEXT NOT NULL,
            location TEXT NOT NULL,
            work_mode TEXT NOT NULL DEFAULT 'Remote',
            duration TEXT NOT NULL,
            stipend_min INTEGER NOT NULL DEFAULT 0,
            stipend_max INTEGER NOT NULL DEFAULT 0,
            stipend_display TEXT NOT NULL,
            description TEXT NOT NULL,
            responsibilities TEXT,
            eligibility TEXT NOT NULL,
            min_cgpa REAL DEFAULT 0.0,
            application_deadline TEXT,
            openings INTEGER NOT NULL DEFAULT 5,
            is_active INTEGER NOT NULL DEFAULT 1,
            approval_status TEXT NOT NULL DEFAULT 'pending',
            admin_feedback TEXT,
            reviewed_by INTEGER,
            reviewed_at TEXT,
            created_by INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE SET NULL,
            FOREIGN KEY (created_by) REFERENCES admins(id) ON DELETE SET NULL,
            FOREIGN KEY (reviewed_by) REFERENCES admins(id) ON DELETE SET NULL
        );

        CREATE TABLE internship_skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            internship_id INTEGER NOT NULL,
            skill_id INTEGER NOT NULL,
            is_mandatory INTEGER NOT NULL DEFAULT 1,
            UNIQUE(internship_id, skill_id),
            FOREIGN KEY (internship_id) REFERENCES internships(id) ON DELETE CASCADE,
            FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
        );

        CREATE TABLE applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            internship_id INTEGER NOT NULL,
            match_percentage REAL NOT NULL DEFAULT 0.0,
            cover_letter TEXT,
            resume_path TEXT,
            status TEXT NOT NULL DEFAULT 'Applied',
            admin_notes TEXT,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            reviewed_at TEXT,
            shortlisted_at TEXT,
            decision_at TEXT,
            UNIQUE(user_id, internship_id),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (internship_id) REFERENCES internships(id) ON DELETE CASCADE
        );

        CREATE TABLE notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            admin_id INTEGER,
            company_id INTEGER,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            type TEXT NOT NULL DEFAULT 'info',
            link TEXT,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE CASCADE,
            FOREIGN KEY (company_id) REFERENCES companies(id) ON DELETE CASCADE
        );

        CREATE TABLE admin_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER,
            action TEXT NOT NULL,
            target_type TEXT NOT NULL DEFAULT 'system',
            target_id INTEGER,
            details TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE SET NULL
        );
        """
    )

    now = datetime.now()
    def ago(days):
        return (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    def ahead(days):
        return (now + timedelta(days=days)).strftime("%Y-%m-%d")

    admin_hash = "pbkdf2:sha256:600000$AdmSalt2026Matcher$9c2310058e16ace36309ead0730b5cd907a6c8b28080d77538aec7aafac4a564"
    stu_hash = "pbkdf2:sha256:600000$StuSalt2026Matcher$542eede858598565dcd92623149b484c16afba4531a0c7c41692c6123982df66"
    comp_hash = "pbkdf2:sha256:600000$PQn4xiOKOtjfYu5K$b96ea7c99e93acaaeffff9732c911b9330de59b22fe7174504cd2245af745cfa"

    cur.execute(
        "INSERT INTO admins (full_name, email, password_hash, role) VALUES (?, ?, ?, ?)",
        ("Dr. Priya Nair", "admin@matcher.edu", admin_hash, "Super Admin"),
    )

    students = [
        ("Vignesh S", "vignesh@student.edu", stu_hash, "student", "+91 98765 43210", "active", ago(120)),
        ("Ananya Krishnan", "ananya@student.edu", stu_hash, "student", "+91 98765 11122", "active", ago(95)),
        ("Rahul Verma", "rahul@student.edu", stu_hash, "student", "+91 99887 22334", "active", ago(70)),
        ("Meera Sundaram", "meera@student.edu", stu_hash, "student", "+91 97654 33445", "active", ago(45)),
        ("Karthik Raj", "karthik@student.edu", stu_hash, "student", "+91 96543 44556", "active", ago(22)),
        ("Divya Bharathi", "divya@student.edu", stu_hash, "student", "+91 95432 55667", "inactive", ago(6)),
    ]
    cur.executemany(
        "INSERT INTO users (full_name, email, password_hash, role, phone, status, created_at) VALUES (?,?,?,?,?,?,?)",
        students,
    )

    profiles = [
        (1, "VSB Engineering College, Karur", "Computer Science", "B.Sc Computer Science", 2027, 8.92,
         "Passionate B.Sc Computer Science student focused on full-stack web engineering, Python APIs, and intelligent recommendation systems.",
         "Web Development, AI & ML, Cloud Computing", "Software Development, Full Stack Development, Cloud Computing",
         "Remote", "https://linkedin.com/in/vignesh-s-cs", "https://github.com/vignesh-cs"),
        (2, "PSG College of Technology, Coimbatore", "Data Science", "B.Sc Data Science", 2026, 9.15,
         "Aspiring machine learning engineer with hands-on experience building predictive analytics dashboards in Python and SQL.",
         "Data Science, Artificial Intelligence, Deep Learning", "AI & ML, Data Science",
         "Bengaluru", "https://linkedin.com/in/ananya-krishnan", "https://github.com/ananya-ml"),
        (3, "VIT University, Vellore", "Computer Science", "B.Tech CSE", 2026, 8.40,
         "Cloud-native developer enthusiastic about containerization, AWS infrastructure, and DevOps pipelines.",
         "Cloud Computing, DevOps, Cybersecurity", "Cloud Computing, Cybersecurity",
         "Hyderabad", "https://linkedin.com/in/rahul-verma-dev", "https://github.com/rahul-cloud"),
        (4, "Stella Maris College, Chennai", "Computer Applications", "BCA", 2027, 8.75,
         "Creative UI/UX designer and frontend developer crafting accessible web interfaces.",
         "UI/UX Design, Frontend Development, Mobile Apps", "UI/UX Design, Full Stack Development",
         "Chennai", "https://linkedin.com/in/meera-sundaram", "https://github.com/meera-ui"),
        (5, "Madras Christian College, Chennai", "Information Technology", "B.Sc IT", 2027, 8.10,
         "Backend enthusiast exploring REST APIs, database optimization, and scalable Java & Python systems.",
         "Software Development, Backend Systems, Databases", "Software Development, Full Stack Development",
         "Remote", None, "https://github.com/karthik-raj"),
        (6, "Loyola College, Chennai", "Computer Science", "B.Sc Computer Science", 2028, 7.95,
         "Second-year CS undergraduate excited to learn mobile app development and web fundamentals.",
         "Mobile Development, Web Development", "Mobile Development", "Remote", None, None),
    ]
    cur.executemany(
        """INSERT INTO student_profiles
        (user_id, college_name, department, degree, graduation_year, cgpa, bio, interests, preferred_domains, preferred_location, linkedin_url, github_url)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        profiles,
    )

    companies = [
        ("Google", "recruiter@google-demo.edu", comp_hash, "Arjun Menon", "+91 80 6721 8000", "https://careers.google.com",
         "RMZ Infinity, Old Madras Rd, Bengaluru", "Global leader in cloud, search, AI systems, and scalable web engineering mentoring university talent.",
         "/static/images/companies/google.svg", "approved", "active", 1, ago(60), ago(65)),
        ("Microsoft", "talent@microsoft-demo.edu", comp_hash, "Kavya Subramanian", "+91 80 4111 4000", "https://careers.microsoft.com",
         "Prestige Ferns Galaxy, Bengaluru", "Empowering developers worldwide through Azure, React/TypeScript tools, and intelligent productivity apps.",
         "/static/images/companies/microsoft.svg", "approved", "active", 1, ago(55), ago(58)),
        ("Zoho", "careers@zoho-demo.edu", comp_hash, "Senthil Kumar", "+91 44 7181 7070", "https://careers.zohocorp.com",
         "Estancia IT Park, Guduvanchery, Chennai", "Proudly built-in-India SaaS powerhouse developing 55+ business apps across cloud, CRM, and analytics.",
         "/static/images/companies/zoho.svg", "approved", "active", 1, ago(40), ago(44)),
        ("Amazon", "university@amazon-demo.edu", comp_hash, "Rohan Kulkarni", "+91 40 6769 3000", "https://amazon.jobs",
         "Financial District, Gachibowli, Hyderabad", "Cloud infrastructure and distributed commerce innovator hiring ambitious student engineers.",
         "/static/images/companies/amazon.svg", "approved", "active", 1, ago(35), ago(38)),
        ("NovaTech AI Labs", "hr@novatech-demo.edu", comp_hash, "Deepika Rao", "+91 98401 22449", "https://novatech-ai.example.com",
         "Tidel Park, Taramani, Chennai", "Emerging applied AI startup building student resume intelligence and EdTech analytics tools. Awaiting admin verification.",
         "/static/images/favicon.svg", "pending", "active", None, None, ago(2)),
    ]
    cur.executemany(
        """INSERT INTO companies
        (company_name, email, password_hash, contact_person, phone, website, address, description, company_logo,
         verification_status, account_status, verified_by, verified_at, created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        companies,
    )

    skills = [
        ("Python", "Programming"), ("Java", "Programming"), ("C++", "Programming"),
        ("JavaScript", "Web"), ("TypeScript", "Web"), ("HTML", "Web"), ("CSS", "Web"),
        ("Bootstrap", "Web"), ("React", "Web"), ("Node.js", "Web"), ("Flask", "Web"),
        ("Django", "Web"), ("MySQL", "Database"), ("PostgreSQL", "Database"),
        ("MongoDB", "Database"), ("SQL", "Database"), ("Machine Learning", "AI/ML"),
        ("Deep Learning", "AI/ML"), ("TensorFlow", "AI/ML"), ("Pandas", "Data"),
        ("Power BI", "Data"), ("AWS", "Cloud"), ("Docker", "Cloud"), ("Kubernetes", "Cloud"),
        ("Git", "Tools"), ("REST API", "Web"), ("Figma", "Design"), ("UI/UX Design", "Design"),
        ("Flutter", "Mobile"), ("Cybersecurity", "Security"), ("Linux", "Security"),
    ]
    cur.executemany("INSERT INTO skills (name, category) VALUES (?, ?)", skills)
    skill_id = {name: idx for idx, (name, _) in enumerate(skills, start=1)}

    stu_skills = {
        1: ["Python", "HTML", "CSS", "JavaScript", "React", "MySQL", "Flask", "Bootstrap", "Git", "REST API"],
        2: ["Python", "Machine Learning", "Pandas", "SQL", "Deep Learning", "TensorFlow", "Power BI", "MySQL", "Git"],
        3: ["AWS", "Docker", "Linux", "Kubernetes", "Python", "Cybersecurity", "Git", "SQL"],
        4: ["Figma", "UI/UX Design", "HTML", "CSS", "JavaScript", "React", "Bootstrap", "Flutter"],
        5: ["Java", "Python", "MySQL", "PostgreSQL", "REST API", "Git", "Node.js", "MongoDB"],
        6: ["HTML", "CSS", "Flutter", "JavaScript"],
    }
    for uid, slist in stu_skills.items():
        for sn in slist:
            cur.execute(
                "INSERT INTO student_skills (user_id, skill_id, proficiency) VALUES (?, ?, ?)",
                (uid, skill_id[sn], "Intermediate"),
            )

    internships = [
        (1, "Google Summer Software Internship", "Google", "/static/images/companies/google.svg", "/static/images/companies/campus-1.jpg",
         "Software Development", "Remote", "Remote", "3 Months", 45000, 60000, "₹45,000 - ₹60,000 / mo",
         "Work directly with Google engineering mentors to design, build, and test scalable web services and intelligent developer tooling.",
         "Collaborate on Python & JavaScript services\nBuild clean REST APIs\nWrite automated tests\nPresent final project to engineering leads",
         "Pursuing B.Sc CS / B.Tech / BCA (2026–2028 graduates).", 7.5, ahead(45), 10, 1, "approved", "Verified company & complete details.", 1, ago(20), 1),
        (2, "Microsoft Full Stack Developer Intern", "Microsoft", "/static/images/companies/microsoft.svg", "/static/images/companies/campus-2.jpg",
         "Full Stack Development", "Bengaluru", "Hybrid", "6 Months", 40000, 50000, "₹40,000 - ₹50,000 / mo",
         "Craft responsive React & TypeScript interfaces paired with resilient Python/Node.js backend microservices.",
         "Develop interactive dashboard components in React\nOptimize SQL queries and API response times",
         "CS / IT students with at least 1 full-stack project.", 7.5, ahead(60), 8, 1, "approved", "Approved for publication.", 1, ago(18), 1),
        (4, "Amazon Cloud Computing Intern", "Amazon", "/static/images/companies/amazon.svg", "/static/images/companies/campus-3.jpg",
         "Cloud Computing", "Hyderabad", "Remote", "6 Months", 35000, 48000, "₹35,000 - ₹48,000 / mo",
         "Automate cloud infrastructure, build serverless monitoring tools, and learn distributed architecture.",
         "Deploy containerized Python apps using Docker\nConfigure cloud monitoring pipelines",
         "Undergraduate CS/IT students comfortable with Linux and Python.", 7.0, ahead(50), 12, 1, "approved", "Approved.", 1, ago(16), 1),
        (None, "Meta Frontend Engineering Intern", "Meta", "/static/images/companies/meta.svg", "/static/images/companies/campus-2.jpg",
         "Full Stack Development", "Remote", "Remote", "3 Months", 50000, 65000, "₹50,000 - ₹65,000 / mo",
         "Craft ultra-fast, accessible component libraries and real-time social web experiences.",
         "Implement responsive UI patterns using React & CSS\nImprove Core Web Vitals",
         "Strong command of HTML, CSS, JavaScript, and React.", 7.5, ahead(35), 6, 1, "approved", None, 1, ago(15), 1),
        (None, "IBM AI & Machine Learning Intern", "IBM", "/static/images/companies/ibm.svg", "/static/images/companies/campus-3.jpg",
         "AI & ML", "Bengaluru", "Hybrid", "4 Months", 28000, 38000, "₹28,000 - ₹38,000 / mo",
         "Design recommendation pipelines, evaluate NLP models, and deploy ML prototypes using Python and TensorFlow.",
         "Preprocess datasets with Pandas\nServe inference endpoints via Flask APIs",
         "B.Sc CS / Data Science / B.Tech students.", 7.8, ahead(55), 7, 1, "approved", None, 1, ago(14), 1),
        (None, "Adobe UI/UX & Product Design Intern", "Adobe", "/static/images/companies/adobe.svg", "/static/images/companies/campus-1.jpg",
         "UI/UX Design", "Noida", "Hybrid", "3 Months", 35000, 45000, "₹35,000 - ₹45,000 / mo",
         "Translate user research into crisp Figma prototypes and frontend micro-interactions.",
         "Create wireframes and design systems\nCollaborate with frontend developers",
         "Portfolio showcasing 2+ web/mobile UI case studies.", 7.0, ahead(40), 5, 1, "approved", None, 1, ago(12), 1),
        (3, "Zoho Python Backend Intern", "Zoho", "/static/images/companies/zoho.svg", "/static/images/companies/campus-1.jpg",
         "Software Development", "Chennai", "On-site", "6 Months", 20000, 30000, "₹20,000 - ₹30,000 / mo",
         "Build rock-solid SaaS modules and high-throughput database queries powering Zoho apps.",
         "Develop backend features in Python and Flask/Django\nDesign normalized MySQL schemas",
         "Open to B.Sc CS, BCA, and B.Tech students.", 7.0, ahead(30), 15, 1, "approved", "Approved.", 1, ago(12), 1),
        (NULL := None, "Infosys Data Analytics Intern", "Infosys", "/static/images/companies/infosys.svg", "/static/images/companies/campus-2.jpg",
         "Data Science", "Mysuru", "On-site", "3 Months", 18000, 25000, "₹18,000 - ₹25,000 / mo",
         "Transform raw telemetry into executive Power BI dashboards and automated SQL pipelines.",
         "Write SQL aggregations\nPublish Power BI reports",
         "B.Sc CS / Data Science / BCA undergraduates.", 6.5, ahead(70), 20, 1, "approved", None, 1, ago(11), 1),
        (NULL, "TCS Cybersecurity Analyst Intern", "TCS", "/static/images/companies/tcs.svg", "/static/images/companies/campus-3.jpg",
         "Cybersecurity", "Mumbai", "Hybrid", "4 Months", 22000, 30000, "₹22,000 - ₹30,000 / mo",
         "Support enterprise security audits, vulnerability scans, and Linux log monitoring.",
         "Assist in OWASP web vulnerability scans\nAutomate log checks in Python",
         "CS / IT students interested in security and Linux.", 7.0, ahead(42), 10, 1, "approved", None, 1, ago(10), 1),
        (NULL, "Flipkart Full Stack Web Intern", "Flipkart", "/static/images/companies/flipkart.svg", "/static/images/companies/campus-2.jpg",
         "Full Stack Development", "Bengaluru", "Hybrid", "6 Months", 35000, 50000, "₹35,000 - ₹50,000 / mo",
         "Build high-conversion catalog pages and merchant portals serving millions of shoppers.",
         "Build modular React views\nExpose scalable Node.js & REST APIs",
         "CS / IT undergraduates with strong JS and React skills.", 7.5, ahead(28), 6, 1, "approved", None, 1, ago(9), 1),
        (NULL, "Deloitte Business Intelligence Intern", "Deloitte", "/static/images/companies/deloitte.svg", "/static/images/companies/campus-1.jpg",
         "Data Science", "Hyderabad", "Remote", "3 Months", 25000, 32000, "₹25,000 - ₹32,000 / mo",
         "Automate client reporting workflows and build crisp executive visualizations.",
         "Model KPIs in SQL and Python\nBuild Power BI dashboards",
         "B.Sc CS / Data Science / Analytics students.", 7.2, ahead(65), 9, 1, "approved", None, 1, ago(8), 1),
        (NULL, "NVIDIA AI Systems & Deep Learning Intern", "NVIDIA", "/static/images/companies/nvidia.svg", "/static/images/companies/campus-3.jpg",
         "AI & ML", "Pune", "On-site", "6 Months", 55000, 75000, "₹55,000 - ₹75,000 / mo",
         "Optimize deep learning training pipelines and build interactive GPU AI demo apps.",
         "Benchmark TensorFlow models in Python\nProfile Linux workloads",
         "High-performing CS / AI students with Python, C++, ML.", 8.2, ahead(38), 4, 1, "approved", None, 1, ago(7), 1),
        # Pending approval post (hidden from students until Admin approves!)
        (1, "Google Cloud DevOps Intern (2027 Batch)", "Google", "/static/images/companies/google.svg", "/static/images/companies/campus-3.jpg",
         "Cloud Computing", "Bengaluru", "Hybrid", "4 Months", 42000, 55000, "₹42,000 - ₹55,000 / mo",
         "Work with Site Reliability Engineers on CI/CD pipelines, Kubernetes clusters, and cloud observability.",
         "Automate deployments with Docker & Kubernetes\nMonitor service SLOs",
         "Pre-final year CS/IT students graduating in 2027.", 7.5, ahead(60), 6, 1, "pending", None, None, None, None),
        # Correction requested post (hidden from students until fixed & approved!)
        (3, "Zoho Frontend Design Intern", "Zoho", "/static/images/companies/zoho.svg", "/static/images/companies/campus-1.jpg",
         "UI/UX Design", "Chennai", "On-site", "3 Months", 15000, 22000, "₹15,000 - ₹22,000 / mo",
         "Assist in designing responsive UI screens for Zoho Workplace tools.",
         "Create Figma mockups\nBuild reusable CSS components",
         "Students pursuing CS, IT, or Design degrees.", 6.5, ahead(40), 4, 1, "correction_requested",
         "Please specify exact weekly hours and include portfolio submission instructions in Eligibility Criteria.", 1, ago(1), None),
    ]
    cur.executemany(
        """INSERT INTO internships
        (company_id, title, company_name, company_logo, banner_image, domain, location, work_mode, duration,
         stipend_min, stipend_max, stipend_display, description, responsibilities, eligibility,
         min_cgpa, application_deadline, openings, is_active, approval_status, admin_feedback, reviewed_by, reviewed_at, created_by)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        internships,
    )

    int_skills = {
        1: ["Python", "HTML", "CSS", "JavaScript", "Git"],
        2: ["React", "JavaScript", "HTML", "CSS", "MySQL", "TypeScript"],
        3: ["Python", "AWS", "Docker", "Kubernetes", "Linux"],
        4: ["HTML", "CSS", "JavaScript", "React", "TypeScript"],
        5: ["Python", "Machine Learning", "TensorFlow", "Pandas", "Flask"],
        6: ["Figma", "UI/UX Design", "HTML", "CSS", "JavaScript"],
        7: ["Python", "Flask", "MySQL", "REST API", "Django"],
        8: ["Python", "SQL", "Pandas", "Power BI"],
        9: ["Cybersecurity", "Linux", "Python", "SQL"],
        10: ["JavaScript", "React", "Bootstrap", "REST API", "Node.js", "MongoDB"],
        11: ["Python", "MySQL", "SQL", "Power BI"],
        12: ["Python", "C++", "Machine Learning", "Deep Learning", "TensorFlow"],
        13: ["Docker", "Kubernetes", "Linux", "AWS", "Python"],
        14: ["Figma", "UI/UX Design", "HTML", "CSS"],
    }
    for iid, slist in int_skills.items():
        for sn in slist:
            cur.execute(
                "INSERT INTO internship_skills (internship_id, skill_id) VALUES (?, ?)",
                (iid, skill_id[sn]),
            )

    apps = [
        (1, 1, 100.0, "Excited to contribute my Python, JavaScript, and full-stack web experience to Google.", "Shortlisted", "Strong project portfolio and 100% skill match.", ago(10), ago(7), ago(3), None),
        (1, 2, 83.33, "Built multiple responsive React + MySQL web apps and eager to grow with Microsoft.", "Under Review", "Technical evaluation scheduled for next week.", ago(6), ago(2), None, None),
        (1, 7, 80.0, "Passionate about Python Flask backends and normalized MySQL database design.", "Applied", None, ago(2), None, None, None),
        (1, 3, 20.0, "Eager to learn AWS and containerization deeply.", "Rejected", "Missing core AWS, Docker, and Linux requirements.", ago(18), ago(14), None, ago(12)),
        (2, 5, 100.0, "Experienced with TensorFlow, Pandas, and Flask ML APIs.", "Selected", "Offer letter sent!", ago(22), ago(18), ago(14), ago(8)),
        (2, 8, 100.0, "Skilled in SQL, Pandas, and Power BI dashboards.", "Shortlisted", "Great analytics case study.", ago(9), ago(5), ago(2), None),
        (3, 3, 100.0, "Hands-on with AWS, Docker, Kubernetes, and Linux.", "Shortlisted", "Excellent cloud alignment.", ago(11), ago(8), ago(4), None),
        (4, 6, 100.0, "I design accessible interfaces in Figma and implement them in HTML/CSS/JS.", "Under Review", "Reviewing Figma portfolio.", ago(4), ago(1), None, None),
        (5, 7, 60.0, "Strong backend fundamentals with Python, MySQL, and REST APIs.", "Applied", None, ago(3), None, None, None),
    ]
    cur.executemany(
        """INSERT INTO applications
        (user_id, internship_id, match_percentage, cover_letter, status, admin_notes, applied_at, reviewed_at, shortlisted_at, decision_at)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        apps,
    )

    notifs = [
        (1, None, None, "You are Shortlisted! 🎉", "Your application for Google Summer Software Internship has been shortlisted.", "success", "/student/applications", 0, ago(3)),
        (1, None, None, "New 80%+ Skill Matches", "Meta Frontend Engineering Intern and Zoho Python Backend Intern match over 80% of your skills!", "recommendation", "/student/recommendations", 0, ago(2)),
        (None, 1, None, "Company Verification Pending", "NovaTech AI Labs registered and is waiting for admin verification.", "warning", "/admin/companies", 0, ago(2)),
        (None, 1, None, "Internship Approval Pending", "Google submitted 'Google Cloud DevOps Intern (2027 Batch)' for review.", "info", "/admin/approvals", 0, ago(1)),
        (None, None, 1, "Internship Pending Approval", "Your post 'Google Cloud DevOps Intern (2027 Batch)' is under admin review.", "info", "/company/internships", 0, ago(1)),
        (None, None, 3, "Correction Requested", "Admin requested minor edits on 'Zoho Frontend Design Intern'.", "warning", "/company/internships", 0, ago(1)),
        (None, None, 3, "New Student Application", "Vignesh S applied to Zoho Python Backend Intern (80% match).", "application", "/company/applications", 0, ago(2)),
    ]
    cur.executemany(
        "INSERT INTO notifications (user_id, admin_id, company_id, title, message, type, link, is_read, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
        notifs,
    )

    logs = [
        (1, "Approved Company", "company", 1, "Verified and approved Google recruiter account.", ago(60)),
        (1, "Approved Company", "company", 2, "Verified and approved Microsoft recruiter account.", ago(55)),
        (1, "Approved Internship", "internship", 1, "Published Google Summer Software Internship to student portal.", ago(20)),
        (1, "Requested Correction", "internship", 14, "Requested weekly hours and portfolio instructions on Zoho Frontend Design Intern.", ago(1)),
    ]
    cur.executemany(
        "INSERT INTO admin_logs (admin_id, action, target_type, target_id, details, created_at) VALUES (?,?,?,?,?,?)",
        logs,
    )

    conn.commit()
    conn.close()
