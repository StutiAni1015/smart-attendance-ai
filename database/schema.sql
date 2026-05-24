-- Smart Attendance System - Database Schema
-- Version: 1.0.0

CREATE DATABASE IF NOT EXISTS smart_attendance CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smart_attendance;

-- ============================================================
-- Table: departments
-- ============================================================
CREATE TABLE IF NOT EXISTS departments (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL UNIQUE,
    code        VARCHAR(20) NOT NULL UNIQUE,
    description TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ============================================================
-- Table: admins
-- ============================================================
CREATE TABLE IF NOT EXISTS admins (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    email         VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(256) NOT NULL,
    role          ENUM('superadmin', 'admin') DEFAULT 'admin',
    is_active     BOOLEAN DEFAULT TRUE,
    last_login    TIMESTAMP NULL,
    avatar        VARCHAR(255) DEFAULT NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ============================================================
-- Table: subjects
-- ============================================================
CREATE TABLE IF NOT EXISTS subjects (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(150) NOT NULL,
    code          VARCHAR(30) NOT NULL UNIQUE,
    department_id INT NOT NULL,
    semester      TINYINT NOT NULL CHECK (semester BETWEEN 1 AND 8),
    credits       TINYINT DEFAULT 3,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- Table: students
-- ============================================================
CREATE TABLE IF NOT EXISTS students (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    name             VARCHAR(150) NOT NULL,
    roll_number      VARCHAR(30) NOT NULL UNIQUE,
    department_id    INT NOT NULL,
    semester         TINYINT NOT NULL CHECK (semester BETWEEN 1 AND 8),
    email            VARCHAR(150) NOT NULL UNIQUE,
    phone            VARCHAR(15),
    photo_path       VARCHAR(255),
    is_active        BOOLEAN DEFAULT TRUE,
    face_registered  BOOLEAN DEFAULT FALSE,
    enrollment_year  YEAR,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE RESTRICT
) ENGINE=InnoDB;

-- ============================================================
-- Table: face_encodings
-- ============================================================
CREATE TABLE IF NOT EXISTS face_encodings (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    student_id       INT NOT NULL UNIQUE,
    encoding_data    LONGBLOB NOT NULL,
    encoding_version VARCHAR(10) DEFAULT '1.0',
    sample_count     INT DEFAULT 0,
    quality_score    FLOAT DEFAULT 0.0,
    registered_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- Table: attendance
-- ============================================================
CREATE TABLE IF NOT EXISTS attendance (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    student_id       INT NOT NULL,
    subject_id       INT,
    date             DATE NOT NULL,
    time_in          TIME NOT NULL,
    status           ENUM('present', 'late', 'absent') DEFAULT 'present',
    confidence_score FLOAT DEFAULT 0.0,
    marked_by        ENUM('face_recognition', 'manual') DEFAULT 'face_recognition',
    admin_id         INT,
    notes            TEXT,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_daily_attendance (student_id, subject_id, date),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    FOREIGN KEY (admin_id)   REFERENCES admins(id)   ON DELETE SET NULL
) ENGINE=InnoDB;

-- ============================================================
-- Table: attendance_sessions
-- ============================================================
CREATE TABLE IF NOT EXISTS attendance_sessions (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    subject_id  INT,
    admin_id    INT NOT NULL,
    date        DATE NOT NULL,
    start_time  TIME NOT NULL,
    end_time    TIME,
    is_active   BOOLEAN DEFAULT TRUE,
    notes       TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    FOREIGN KEY (admin_id)   REFERENCES admins(id)   ON DELETE CASCADE
) ENGINE=InnoDB;

-- ============================================================
-- Indexes for performance
-- ============================================================
CREATE INDEX idx_attendance_date         ON attendance(date);
CREATE INDEX idx_attendance_student      ON attendance(student_id);
CREATE INDEX idx_attendance_subject      ON attendance(subject_id);
CREATE INDEX idx_students_department     ON students(department_id);
CREATE INDEX idx_students_roll           ON students(roll_number);
CREATE INDEX idx_students_active         ON students(is_active);

-- ============================================================
-- Seed: Default departments
-- ============================================================
INSERT INTO departments (name, code, description) VALUES
  ('Computer Science & Engineering', 'CSE',  'B.Tech/M.Tech/MCA Computer Science'),
  ('Master of Computer Applications', 'MCA', 'MCA Program'),
  ('Information Technology',          'IT',  'B.Tech Information Technology'),
  ('Electronics & Communication',     'ECE', 'B.Tech Electronics & Communication'),
  ('Mechanical Engineering',          'ME',  'B.Tech Mechanical Engineering')
ON DUPLICATE KEY UPDATE name = VALUES(name);

-- ============================================================
-- Seed: Default superadmin  (password: Admin@123)
-- ============================================================
INSERT INTO admins (name, email, password_hash, role) VALUES
  ('System Administrator', 'admin@attendance.edu',
   'pbkdf2:sha256:600000$xK8mN2pQ$e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
   'superadmin')
ON DUPLICATE KEY UPDATE name = VALUES(name);

-- ============================================================
-- Seed: Sample subjects
-- ============================================================
INSERT INTO subjects (name, code, department_id, semester, credits) VALUES
  ('Advanced Algorithms',           'MCA301', 2, 3, 4),
  ('Machine Learning',              'MCA302', 2, 3, 4),
  ('Cloud Computing',               'MCA303', 2, 3, 3),
  ('Mobile Application Development','MCA304', 2, 3, 3),
  ('Data Science & Analytics',      'MCA305', 2, 3, 4)
ON DUPLICATE KEY UPDATE name = VALUES(name);
