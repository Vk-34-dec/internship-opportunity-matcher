"""Input & secure file upload validation helpers."""
import os
import re
import uuid
from werkzeug.utils import secure_filename
from config import Config

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")
URL_REGEX = re.compile(r"^https?://[^\s/$.?#].[^\s]*$", re.IGNORECASE)


def is_valid_email(email):
    return bool(email and EMAIL_REGEX.match(email.strip()))


def is_valid_phone(phone):
    if not phone or not phone.strip():
        return True  # optional
    return bool(PHONE_REGEX.match(phone.strip()))


def is_valid_url(url):
    if not url or not url.strip():
        return True  # optional
    return bool(URL_REGEX.match(url.strip()))


def validate_password(password):
    """Return (is_valid, message)."""
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if len(password) > 128:
        return False, "Password is too long."
    return True, ""


def _allowed_extension(filename, allowed_set):
    if not filename or "." not in filename:
        return False, ""
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_set, ext


def save_uploaded_avatar(file_storage, user_id):
    """
    Validate and securely store an uploaded profile photo.
    Returns (relative_web_path, error_message).
    """
    if not file_storage or not file_storage.filename:
        return None, None

    ok, ext = _allowed_extension(file_storage.filename, Config.ALLOWED_IMAGE_EXTENSIONS)
    if not ok:
        allowed = ", ".join(sorted(Config.ALLOWED_IMAGE_EXTENSIONS)).upper()
        return None, f"Invalid photo format. Allowed formats: {allowed}."

    # Validate basic image header magic bytes
    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)
    valid_magic = (
        head.startswith(b"\x89PNG\r\n\x1a\n")
        or head.startswith(b"\xff\xd8\xff")
        or head.startswith(b"GIF8")
        or (head[:4] == b"RIFF" and b"WEBP" in head[:16])
    )
    if not valid_magic:
        return None, "Uploaded file does not appear to be a valid image."

    os.makedirs(Config.AVATAR_UPLOAD_FOLDER, exist_ok=True)
    unique_name = f"avatar_{user_id}_{uuid.uuid4().hex[:10]}.{ext}"
    dest = os.path.join(Config.AVATAR_UPLOAD_FOLDER, unique_name)
    file_storage.save(dest)
    return f"/static/uploads/avatars/{unique_name}", None


def save_uploaded_resume(file_storage, user_id):
    """
    Validate and securely store an uploaded resume file (PDF/DOC/DOCX).
    Returns (stored_filename, original_safe_name, error_message).
    """
    if not file_storage or not file_storage.filename:
        return None, None, None

    original_safe = secure_filename(file_storage.filename)
    ok, ext = _allowed_extension(original_safe, Config.ALLOWED_RESUME_EXTENSIONS)
    if not ok:
        allowed = ", ".join(sorted(Config.ALLOWED_RESUME_EXTENSIONS)).upper()
        return None, None, f"Invalid resume format. Allowed formats: {allowed}."

    # Lightweight header check for PDF/DOC/DOCX
    head = file_storage.stream.read(8)
    file_storage.stream.seek(0)
    if ext == "pdf" and not head.startswith(b"%PDF"):
        return None, None, "Uploaded PDF file appears invalid or corrupted."
    if ext == "docx" and not head.startswith(b"PK\x03\x04"):
        return None, None, "Uploaded DOCX file appears invalid or corrupted."

    os.makedirs(Config.RESUME_UPLOAD_FOLDER, exist_ok=True)
    unique_name = f"resume_{user_id}_{uuid.uuid4().hex[:10]}.{ext}"
    dest = os.path.join(Config.RESUME_UPLOAD_FOLDER, unique_name)
    file_storage.save(dest)
    return unique_name, original_safe, None


def save_uploaded_company_logo(file_storage, company_id):
    """Validate and securely store a company logo image."""
    if not file_storage or not file_storage.filename:
        return None, None
    ok, ext = _allowed_extension(file_storage.filename, Config.ALLOWED_IMAGE_EXTENSIONS)
    if not ok:
        allowed = ", ".join(sorted(Config.ALLOWED_IMAGE_EXTENSIONS)).upper()
        return None, f"Invalid logo format. Allowed: {allowed}."

    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)
    valid_magic = (
        head.startswith(b"\x89PNG\r\n\x1a\n")
        or head.startswith(b"\xff\xd8\xff")
        or head.startswith(b"GIF8")
        or (head[:4] == b"RIFF" and b"WEBP" in head[:16])
    )
    if not valid_magic:
        return None, "Uploaded logo does not appear to be a valid image."

    os.makedirs(Config.COMPANY_LOGO_UPLOAD_FOLDER, exist_ok=True)
    unique_name = f"logo_{company_id}_{uuid.uuid4().hex[:10]}.{ext}"
    dest = os.path.join(Config.COMPANY_LOGO_UPLOAD_FOLDER, unique_name)
    file_storage.save(dest)
    return f"/static/uploads/company_logos/{unique_name}", None


def save_uploaded_company_document(file_storage, company_id):
    """Validate and securely store a company verification document (PDF/DOC/DOCX/PNG/JPG)."""
    if not file_storage or not file_storage.filename:
        return None, None, None
    original_safe = secure_filename(file_storage.filename)
    ok, ext = _allowed_extension(original_safe, Config.ALLOWED_DOC_EXTENSIONS)
    if not ok:
        allowed = ", ".join(sorted(Config.ALLOWED_DOC_EXTENSIONS)).upper()
        return None, None, f"Invalid document format. Allowed: {allowed}."

    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)
    if ext == "pdf" and not head.startswith(b"%PDF"):
        return None, None, "Uploaded PDF document appears invalid."
    if ext == "docx" and not head.startswith(b"PK\x03\x04"):
        return None, None, "Uploaded DOCX document appears invalid."
    if ext in ("png", "jpg", "jpeg") and not (
        head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff")
    ):
        return None, None, "Uploaded image document appears invalid."

    os.makedirs(Config.COMPANY_DOC_UPLOAD_FOLDER, exist_ok=True)
    unique_name = f"doc_{company_id}_{uuid.uuid4().hex[:10]}.{ext}"
    dest = os.path.join(Config.COMPANY_DOC_UPLOAD_FOLDER, unique_name)
    file_storage.save(dest)
    return unique_name, original_safe, None


def safe_remove_upload(relative_or_name, folder):
    """Remove an old uploaded file safely inside the designated folder."""
    if not relative_or_name:
        return
    basename = os.path.basename(relative_or_name)
    target = os.path.abspath(os.path.join(folder, basename))
    folder_abs = os.path.abspath(folder)
    if target.startswith(folder_abs + os.sep) and os.path.isfile(target):
        try:
            os.remove(target)
        except OSError:
            pass
