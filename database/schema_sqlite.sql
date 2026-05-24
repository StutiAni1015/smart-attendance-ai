-- SQLite schema (development / demo mode)

CREATE TABLE IF NOT EXISTS departments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    code        TEXT NOT NULL UNIQUE,
    description TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    updated_at  TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS admins (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT DEFAULT 'admin',
    is_active     INTEGER DEFAULT 1,
    last_login    TEXT,
    avatar        TEXT,
    created_at    TEXT DEFAULT (datetime('now')),
    updated_at    TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS subjects (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    code          TEXT NOT NULL UNIQUE,
    department_id INTEGER NOT NULL,
    semester      INTEGER NOT NULL,
    credits       INTEGER DEFAULT 3,
    created_at    TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS students (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    roll_number      TEXT NOT NULL UNIQUE,
    department_id    INTEGER NOT NULL,
    semester         INTEGER NOT NULL,
    email            TEXT NOT NULL UNIQUE,
    phone            TEXT,
    photo_path       TEXT,
    is_active        INTEGER DEFAULT 1,
    face_registered  INTEGER DEFAULT 0,
    enrollment_year  INTEGER,
    created_at       TEXT DEFAULT (datetime('now')),
    updated_at       TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS face_encodings (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id       INTEGER NOT NULL UNIQUE,
    encoding_data    BLOB NOT NULL,
    encoding_version TEXT DEFAULT '1.0',
    sample_count     INTEGER DEFAULT 0,
    quality_score    REAL DEFAULT 0.0,
    registered_at    TEXT DEFAULT (datetime('now')),
    updated_at       TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attendance (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id       INTEGER NOT NULL,
    subject_id       INTEGER,
    date             TEXT NOT NULL,
    time_in          TEXT NOT NULL,
    status           TEXT DEFAULT 'present',
    confidence_score REAL DEFAULT 0.0,
    marked_by        TEXT DEFAULT 'face_recognition',
    admin_id         INTEGER,
    notes            TEXT,
    created_at       TEXT DEFAULT (datetime('now')),
    UNIQUE (student_id, subject_id, date),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    FOREIGN KEY (admin_id)   REFERENCES admins(id)   ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS attendance_sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id  INTEGER,
    admin_id    INTEGER NOT NULL,
    date        TEXT NOT NULL,
    start_time  TEXT NOT NULL,
    end_time    TEXT,
    is_active   INTEGER DEFAULT 1,
    notes       TEXT,
    created_at  TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL,
    FOREIGN KEY (admin_id)   REFERENCES admins(id)   ON DELETE CASCADE
);
