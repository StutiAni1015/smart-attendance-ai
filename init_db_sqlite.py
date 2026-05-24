"""
SQLite database initialiser — runs in demo mode (no MySQL required).
Run once: USE_SQLITE=true python init_db_sqlite.py
"""
import sqlite3, os, random
from datetime import date, timedelta, datetime
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join(os.path.dirname(__file__), 'smart_attendance.db')
SCHEMA  = os.path.join(os.path.dirname(__file__), 'database', 'schema_sqlite.sql')


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def apply_schema(conn):
    with open(SCHEMA) as f:
        conn.executescript(f.read())
    conn.commit()
    print("  Schema applied.")


def seed_departments(conn):
    depts = [
        ('Computer Science & Engineering', 'CSE',  'B.Tech/M.Tech/MCA'),
        ('Master of Computer Applications', 'MCA', 'MCA Program'),
        ('Information Technology',           'IT',  'B.Tech IT'),
        ('Electronics & Communication',      'ECE', 'B.Tech ECE'),
        ('Mechanical Engineering',           'ME',  'B.Tech Mechanical'),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO departments (name,code,description) VALUES (?,?,?)", depts
    )
    conn.commit()
    print(f"  Seeded {len(depts)} departments.")


def seed_admin(conn):
    pw = generate_password_hash('Admin@123')
    conn.execute(
        """INSERT OR REPLACE INTO admins (name,email,password_hash,role)
           VALUES (?,?,?,?)""",
        ('System Administrator', 'admin@attendance.edu', pw, 'superadmin')
    )
    conn.commit()
    print("  Admin: admin@attendance.edu / Admin@123")


def seed_subjects(conn):
    dept_id = conn.execute("SELECT id FROM departments WHERE code='MCA'").fetchone()['id']
    subjects = [
        ('Advanced Algorithms',            'MCA301', dept_id, 3, 4),
        ('Machine Learning',               'MCA302', dept_id, 3, 4),
        ('Cloud Computing',                'MCA303', dept_id, 3, 3),
        ('Mobile Application Development', 'MCA304', dept_id, 3, 3),
        ('Data Science & Analytics',       'MCA305', dept_id, 3, 4),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO subjects (name,code,department_id,semester,credits) VALUES (?,?,?,?,?)",
        subjects
    )
    conn.commit()
    print(f"  Seeded {len(subjects)} subjects.")


def seed_students(conn):
    dept_id = conn.execute("SELECT id FROM departments WHERE code='MCA'").fetchone()['id']
    students = [
        ('Arjun Sharma',  'MCA2024001', '9876543210', 'arjun.sharma@mca.edu'),
        ('Priya Nair',    'MCA2024002', '9876543211', 'priya.nair@mca.edu'),
        ('Rahul Verma',   'MCA2024003', '9876543212', 'rahul.verma@mca.edu'),
        ('Sneha Patel',   'MCA2024004', '9876543213', 'sneha.patel@mca.edu'),
        ('Karan Mehta',   'MCA2024005', '9876543214', 'karan.mehta@mca.edu'),
        ('Anjali Singh',  'MCA2024006', '9876543215', 'anjali.singh@mca.edu'),
        ('Rohan Das',     'MCA2024007', '9876543216', 'rohan.das@mca.edu'),
        ('Divya Reddy',   'MCA2024008', '9876543217', 'divya.reddy@mca.edu'),
        ('Amit Kumar',    'MCA2024009', '9876543218', 'amit.kumar@mca.edu'),
        ('Pooja Gupta',   'MCA2024010', '9876543219', 'pooja.gupta@mca.edu'),
        ('Vikram Rao',    'MCA2024011', '9876543220', 'vikram.rao@mca.edu'),
        ('Neha Joshi',    'MCA2024012', '9876543221', 'neha.joshi@mca.edu'),
    ]
    inserted = 0
    for name, roll, phone, email in students:
        sem = random.choice([1, 2, 3])
        cur = conn.execute(
            """INSERT OR IGNORE INTO students
               (name,roll_number,department_id,semester,email,phone,enrollment_year)
               VALUES (?,?,?,?,?,?,2024)""",
            (name, roll, dept_id, sem, email, phone)
        )
        inserted += cur.rowcount
    conn.commit()
    print(f"  Seeded {inserted} students.")


def seed_attendance(conn):
    students = conn.execute("SELECT id FROM students WHERE is_active=1").fetchall()
    subjects = conn.execute("SELECT id FROM subjects").fetchall()
    today    = date.today()
    inserted = 0
    for days_back in range(30, 0, -1):
        att_date = today - timedelta(days=days_back)
        if att_date.weekday() in (5, 6):
            continue
        for subj in subjects:
            for stu in students:
                if random.random() < 0.15:
                    continue
                status = 'late' if random.random() < 0.08 else 'present'
                h = random.randint(8, 9)
                m = random.randint(0, 59) if status == 'late' else random.randint(0, 30)
                try:
                    conn.execute(
                        """INSERT OR IGNORE INTO attendance
                           (student_id,subject_id,date,time_in,status,confidence_score,marked_by)
                           VALUES (?,?,?,?,?,?,'face_recognition')""",
                        (stu['id'], subj['id'], att_date.isoformat(),
                         f"{h:02d}:{m:02d}:00", status,
                         round(random.uniform(78, 98), 1))
                    )
                    inserted += 1
                except Exception:
                    pass
    conn.commit()
    print(f"  Seeded {inserted} attendance records (30 days).")


def main():
    print("\n🚀 SmartAttend AI – SQLite Init")
    print("=" * 40)
    conn = connect()
    print("[1] Applying schema…");  apply_schema(conn)
    print("[2] Departments…");      seed_departments(conn)
    print("[3] Admin account…");    seed_admin(conn)
    print("[4] Subjects…");         seed_subjects(conn)
    print("[5] Students…");         seed_students(conn)
    print("[6] Attendance data…");  seed_attendance(conn)
    conn.close()
    print("\n✅  Done! DB:", DB_PATH)
    print("   Run: USE_SQLITE=true python app.py")
    print("=" * 40 + "\n")


if __name__ == '__main__':
    main()
