-- =============================================================================
-- INTERNSHIP OPPORTUNITY MATCHER — Three-Role MySQL Database Schema
-- Roles: Student | Admin | Internship Owner (Company / Recruiter)
-- Compatible with MySQL 8.0+ / MariaDB 10.4+
-- =============================================================================

CREATE DATABASE IF NOT EXISTS internship_matcher
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE internship_matcher;

SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS admin_logs;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS applications;
DROP TABLE IF EXISTS internship_skills;
DROP TABLE IF EXISTS student_skills;
DROP TABLE IF EXISTS company_documents;
DROP TABLE IF EXISTS student_profiles;
DROP TABLE IF EXISTS internships;
DROP TABLE IF EXISTS companies;
DROP TABLE IF EXISTS skills;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS admins;

SET FOREIGN_KEY_CHECKS = 1;

-- -----------------------------------------------------------------------------
-- 1. admins - Platform Administrators
-- -----------------------------------------------------------------------------
CREATE TABLE admins (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL DEFAULT 'Super Admin',
    avatar VARCHAR(255) DEFAULT NULL,
    last_login DATETIME DEFAULT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_admins_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 2. users - Student Accounts
-- -----------------------------------------------------------------------------
CREATE TABLE users (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'admin', 'company') NOT NULL DEFAULT 'student',
    phone VARCHAR(25) DEFAULT NULL,
    status ENUM('active', 'inactive', 'suspended') NOT NULL DEFAULT 'active',
    reset_token VARCHAR(128) DEFAULT NULL,
    reset_token_expires DATETIME DEFAULT NULL,
    last_login DATETIME DEFAULT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_users_email (email),
    INDEX idx_users_status (status),
    INDEX idx_users_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 3. student_profiles - Academic & Career Profile Details
-- -----------------------------------------------------------------------------
CREATE TABLE student_profiles (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL UNIQUE,
    college_name VARCHAR(200) DEFAULT '',
    department VARCHAR(120) DEFAULT '',
    degree VARCHAR(120) DEFAULT '',
    graduation_year YEAR DEFAULT NULL,
    cgpa DECIMAL(4,2) DEFAULT NULL,
    bio TEXT DEFAULT NULL,
    interests TEXT DEFAULT NULL,
    preferred_domains VARCHAR(255) DEFAULT NULL,
    preferred_location VARCHAR(120) DEFAULT NULL,
    profile_photo VARCHAR(255) DEFAULT NULL,
    resume_path VARCHAR(255) DEFAULT NULL,
    resume_original_name VARCHAR(255) DEFAULT NULL,
    linkedin_url VARCHAR(255) DEFAULT NULL,
    github_url VARCHAR(255) DEFAULT NULL,
    portfolio_url VARCHAR(255) DEFAULT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_profile_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 4. companies - Internship Owners / Recruiters
-- -----------------------------------------------------------------------------
CREATE TABLE companies (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    company_name VARCHAR(160) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    contact_person VARCHAR(120) NOT NULL,
    phone VARCHAR(25) DEFAULT NULL,
    website VARCHAR(255) DEFAULT NULL,
    address VARCHAR(255) DEFAULT NULL,
    description TEXT DEFAULT NULL,
    company_logo VARCHAR(255) DEFAULT NULL,
    verification_status ENUM('pending', 'approved', 'rejected') NOT NULL DEFAULT 'pending',
    account_status ENUM('active', 'inactive', 'suspended') NOT NULL DEFAULT 'active',
    rejection_reason TEXT DEFAULT NULL,
    verified_by INT UNSIGNED DEFAULT NULL,
    verified_at DATETIME DEFAULT NULL,
    last_login DATETIME DEFAULT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_companies_email (email),
    INDEX idx_companies_verification (verification_status),
    INDEX idx_companies_account (account_status),
    CONSTRAINT fk_companies_admin
        FOREIGN KEY (verified_by) REFERENCES admins(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 5. company_documents - Uploaded Verification Proofs (GST, Incorporation, ID)
-- -----------------------------------------------------------------------------
CREATE TABLE company_documents (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    company_id INT UNSIGNED NOT NULL,
    doc_type VARCHAR(80) NOT NULL DEFAULT 'Verification Document',
    file_path VARCHAR(255) NOT NULL,
    original_name VARCHAR(255) NOT NULL,
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_company_docs_company (company_id),
    CONSTRAINT fk_company_docs_company
        FOREIGN KEY (company_id) REFERENCES companies(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 6. skills - Master Catalog of Technical & Domain Skills
-- -----------------------------------------------------------------------------
CREATE TABLE skills (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE,
    category ENUM(
        'Programming', 'Web', 'Database', 'AI/ML', 'Cloud',
        'Mobile', 'Design', 'Security', 'Tools', 'Data'
    ) NOT NULL DEFAULT 'Programming',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_skills_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 7. student_skills - Many-to-Many Student <-> Skills Mapping
-- -----------------------------------------------------------------------------
CREATE TABLE student_skills (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    skill_id INT UNSIGNED NOT NULL,
    proficiency ENUM('Beginner', 'Intermediate', 'Advanced') NOT NULL DEFAULT 'Intermediate',
    added_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_student_skill (user_id, skill_id),
    CONSTRAINT fk_student_skills_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_student_skills_skill
        FOREIGN KEY (skill_id) REFERENCES skills(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 8. internships - Internship Opportunities with Admin Approval Workflow
-- -----------------------------------------------------------------------------
CREATE TABLE internships (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    company_id INT UNSIGNED DEFAULT NULL,
    title VARCHAR(180) NOT NULL,
    company_name VARCHAR(150) NOT NULL,
    company_logo VARCHAR(255) DEFAULT NULL,
    banner_image VARCHAR(255) DEFAULT NULL,
    domain VARCHAR(100) NOT NULL,
    location VARCHAR(120) NOT NULL,
    work_mode ENUM('Remote', 'Hybrid', 'On-site') NOT NULL DEFAULT 'Remote',
    duration VARCHAR(60) NOT NULL,
    stipend_min INT UNSIGNED NOT NULL DEFAULT 0,
    stipend_max INT UNSIGNED NOT NULL DEFAULT 0,
    stipend_display VARCHAR(80) NOT NULL,
    description TEXT NOT NULL,
    responsibilities TEXT DEFAULT NULL,
    eligibility TEXT NOT NULL,
    min_cgpa DECIMAL(4,2) DEFAULT 0.00,
    application_deadline DATE DEFAULT NULL,
    openings INT UNSIGNED NOT NULL DEFAULT 5,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    approval_status ENUM('pending', 'approved', 'rejected', 'correction_requested')
        NOT NULL DEFAULT 'pending',
    admin_feedback TEXT DEFAULT NULL,
    reviewed_by INT UNSIGNED DEFAULT NULL,
    reviewed_at DATETIME DEFAULT NULL,
    created_by INT UNSIGNED DEFAULT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_internships_company (company_id),
    INDEX idx_internships_approval (approval_status),
    INDEX idx_internships_domain (domain),
    INDEX idx_internships_location (location),
    INDEX idx_internships_mode (work_mode),
    INDEX idx_internships_stipend (stipend_max),
    INDEX idx_internships_active (is_active),
    CONSTRAINT fk_internships_company
        FOREIGN KEY (company_id) REFERENCES companies(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_internships_admin
        FOREIGN KEY (created_by) REFERENCES admins(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_internships_reviewer
        FOREIGN KEY (reviewed_by) REFERENCES admins(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 9. internship_skills - Many-to-Many Internship <-> Required Skills Mapping
-- -----------------------------------------------------------------------------
CREATE TABLE internship_skills (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    internship_id INT UNSIGNED NOT NULL,
    skill_id INT UNSIGNED NOT NULL,
    is_mandatory TINYINT(1) NOT NULL DEFAULT 1,
    UNIQUE KEY uq_internship_skill (internship_id, skill_id),
    CONSTRAINT fk_internship_skills_internship
        FOREIGN KEY (internship_id) REFERENCES internships(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_internship_skills_skill
        FOREIGN KEY (skill_id) REFERENCES skills(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 10. applications - Student Internship Applications & Lifecycle Tracking
-- -----------------------------------------------------------------------------
CREATE TABLE applications (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED NOT NULL,
    internship_id INT UNSIGNED NOT NULL,
    match_percentage DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    cover_letter TEXT DEFAULT NULL,
    resume_path VARCHAR(255) DEFAULT NULL,
    status ENUM('Applied', 'Under Review', 'Shortlisted', 'Rejected', 'Selected')
        NOT NULL DEFAULT 'Applied',
    admin_notes TEXT DEFAULT NULL,
    applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    reviewed_at DATETIME DEFAULT NULL,
    shortlisted_at DATETIME DEFAULT NULL,
    decision_at DATETIME DEFAULT NULL,
    UNIQUE KEY uq_user_internship (user_id, internship_id),
    INDEX idx_applications_status (status),
    INDEX idx_applications_applied_at (applied_at),
    CONSTRAINT fk_applications_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_applications_internship
        FOREIGN KEY (internship_id) REFERENCES internships(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 11. notifications - Real-time In-App Notifications (Student, Admin, Company)
-- -----------------------------------------------------------------------------
CREATE TABLE notifications (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id INT UNSIGNED DEFAULT NULL,
    admin_id INT UNSIGNED DEFAULT NULL,
    company_id INT UNSIGNED DEFAULT NULL,
    title VARCHAR(160) NOT NULL,
    message TEXT NOT NULL,
    type ENUM('info', 'success', 'warning', 'application', 'recommendation')
        NOT NULL DEFAULT 'info',
    link VARCHAR(255) DEFAULT NULL,
    is_read TINYINT(1) NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_notifications_user_read (user_id, is_read),
    INDEX idx_notifications_admin_read (admin_id, is_read),
    INDEX idx_notifications_company_read (company_id, is_read),
    CONSTRAINT fk_notifications_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_notifications_admin
        FOREIGN KEY (admin_id) REFERENCES admins(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_notifications_company
        FOREIGN KEY (company_id) REFERENCES companies(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 12. admin_logs - Audit Trail for Company Verifications & Internship Approvals
-- -----------------------------------------------------------------------------
CREATE TABLE admin_logs (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    admin_id INT UNSIGNED DEFAULT NULL,
    action VARCHAR(120) NOT NULL,
    target_type ENUM('student', 'company', 'internship', 'application', 'system') NOT NULL DEFAULT 'system',
    target_id INT UNSIGNED DEFAULT NULL,
    details TEXT DEFAULT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_admin_logs_target (target_type, target_id),
    INDEX idx_admin_logs_created (created_at),
    CONSTRAINT fk_admin_logs_admin
        FOREIGN KEY (admin_id) REFERENCES admins(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
