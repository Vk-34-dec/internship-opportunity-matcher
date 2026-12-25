import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    """Application configuration loaded from environment variables with safe defaults."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-internship-matcher-2026-change-in-prod")
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Database Settings (mysql by default; automatically falls back to sqlite if USE_SQLITE_FALLBACK=1)
    DB_ENGINE = os.environ.get("DB_ENGINE", "auto").lower()  # 'mysql', 'sqlite', or 'auto'
    SQLITE_PATH = os.environ.get("SQLITE_PATH", os.path.join(BASE_DIR, "database", "local_demo.sqlite"))
    DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.environ.get("DB_PORT", 3306))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "internship_matcher")

    # Upload Settings
    UPLOAD_ROOT = os.path.join(BASE_DIR, "static", "uploads")
    AVATAR_UPLOAD_FOLDER = os.path.join(UPLOAD_ROOT, "avatars")
    RESUME_UPLOAD_FOLDER = os.path.join(UPLOAD_ROOT, "resumes")
    COMPANY_LOGO_UPLOAD_FOLDER = os.path.join(UPLOAD_ROOT, "company_logos")
    COMPANY_DOC_UPLOAD_FOLDER = os.path.join(UPLOAD_ROOT, "company_docs")
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
    ALLOWED_RESUME_EXTENSIONS = {"pdf", "doc", "docx"}
    ALLOWED_DOC_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "doc", "docx"}
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))  # 5 MB

    # Pagination / UI
    INTERNSHIPS_PER_PAGE = 9
    APP_NAME = "Internship Opportunity Matcher"
    APP_TAGLINE = "Your Skills. Our Match. Find Your Perfect Internship!"
