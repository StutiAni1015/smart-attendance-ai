"""
Database initialiser + seeder
Run once: python init_db.py
"""
import pymysql
import os
import random
from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

load_dotenv()

DB_CONFIG = {
    'host':    os.getenv('DB_HOST',     'localhost'),
    'port':    int(os.getenv('DB_PORT', 3306)),
    'user':    os.getenv('DB_USER',     'root'),
    'password':os.getenv('DB_PASSWORD', ''),
    'charset': 'utf8mb4',
}


def run_schema(cursor, conn):
    """Execute schema.sql against the database."""
    schema_path = os.path.join(os.path.dirname(__file__), 'database', 'schema.sql')
    with open(schema_path, 'r') as f:
        sql = f.read()

    # Execute statement by statement
    for statement in sql.split(';'):
        stmt = statement.strip()
        if stmt:
            try:
                cursor.execute(stmt)
            except pymysql.Error as e:
                if 'Duplicate entry' not in str(e) and 'already exists' not in str(e).lower():
                    print(f"  WARN: {e}")
    conn.commit()
    print("  Schema applied.")


def seed_admin(cursor, conn):
    admin_pw = generate_password_hash('Admin@123')
    try:
        cursor.execute(
            """UPDATE admins SET password_hash=%s WHERE email='admin@attendance.edu'""",
            (admin_pw,)
        )
        if cursor.rowcount == 0:
            cursor.execute(
                """INSERT INTO admins (name,email,password_hash,role) VALUES
                   ('System Administrator','admin@attendance.edu',%s,'superadmin')""",
                (admin_pw,)
            )
        conn.commit()
        print("  Admin seeded: admin@attendance.edu / Admin@123")
    except Exception as e:
        print(f"  Admin seed error: {e}")


def seed_sample_students(cursor, conn):
    names = [
        ('Arjun Sharma', 'arjun.sharma@mca.edu', '9876543210'),
        ('Priya Nair', 'priya.nair@mca.edu', '9876543211'),
        ('Rahul Verma', 'rahul.verma@mca.edu', '9876543212'),
        ('Sneha Patel', 'sneha.patel@mca.edu', '9876543213'),
        ('Karan Mehta', 'karan.mehta@mca.edu', '9876543214'),
        ('Anjali Singh', 'anjali.singh@mca.edu', '9876543215'),
        ('Rohan Das', 'rohan.das@mca.edu', '9876543216'),
        ('Divya Reddy', 'divya.reddy@mca.edu', '9876543217'),
        ('Amit Kumar', 'amit.kumar@mca.edu', '9876543218'),
        ('Pooja Gupta', 'pooja.gupta@mca.edu', '9876543219'),
        ('Vikram Rao', 'vikram.rao@mca.edu', '9876543220'),
        ('Neha Joshi', 'neha.joshi@mca.edu', '9876543221'),
    ]

    cursor.execute("SELECT id FROM departments WHERE code='MCA' LIMIT 1")
    dept = cursor.fetchone()
    dept_id = dept['id'] if dept else 2

    inserted = 0
    for i, (name, email, phone) in enumerate(names):
        roll = f"MCA2024{i+1:03d}"
        sem  = random.choice([1, 2, 3])
        try:
            cursor.execute(
                """INSERT IGNORE INTO students
                   (name,roll_number,department_id,semester,email,phone,enrollment_year)
                   VALUES (%s,%s,%s,%s,%s,%s,2024)""",
                (name, roll, dept_id, sem, email, phone)
            )
            if cursor.rowcount:
                inserted += 1
        except Exception:
            pass

    conn.commit()
    print(f"  Seeded {inserted} sample students.")


def seed_sample_attendance(cursor, conn):
    cursor.execute("SELECT id FROM students WHERE is_active=TRUE LIMIT 12")
    students = cursor.fetchall()
    cursor.execute("SELECT id FROM subjects LIMIT 3")
    subjects = cursor.fetchall()

    if not students or not subjects:
        print("  No students/subjects for attendance seed.")
        return

    records_inserted = 0
    today = date.today()
    for days_back in range(30, 0, -1):
        att_date = today - timedelta(days=days_back)
        if att_date.weekday() in (5, 6):   # Skip weekends
            continue
        for subject in subjects:
            for student in students:
                if random.random() < 0.15:  # ~15% absent
                    continue
                status = 'late' if random.random() < 0.08 else 'present'
                hour   = random.randint(8, 9)
                minute = random.randint(0, 59) if status == 'late' else random.randint(0, 30)
                time_str = f"{hour:02d}:{minute:02d}:00"
                try:
                    cursor.execute(
                        """INSERT IGNORE INTO attendance
                           (student_id,subject_id,date,time_in,status,confidence_score,marked_by)
                           VALUES (%s,%s,%s,%s,%s,%s,'face_recognition')""",
                        (student['id'], subject['id'], att_date, time_str,
                         status, round(random.uniform(78, 98), 1))
                    )
                    if cursor.rowcount:
                        records_inserted += 1
                except Exception:
                    pass

    conn.commit()
    print(f"  Seeded {records_inserted} attendance records (last 30 days).")


def main():
    print("\n🚀 SmartAttend AI – Database Initialiser")
    print("=" * 45)

    print("\n[1] Connecting to MySQL…")
    try:
        conn = pymysql.connect(**DB_CONFIG, cursorclass=pymysql.cursors.DictCursor)
        cursor = conn.cursor()
        print("    Connected.")
    except Exception as e:
        print(f"    ERROR: {e}")
        print("    Check your .env DB_* settings and ensure MySQL is running.")
        return

    print("\n[2] Creating database & applying schema…")
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{os.getenv('DB_NAME','smart_attendance')}` "
                   f"CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    cursor.execute(f"USE `{os.getenv('DB_NAME','smart_attendance')}`")
    run_schema(cursor, conn)

    print("\n[3] Seeding admin account…")
    seed_admin(cursor, conn)

    print("\n[4] Seeding sample students…")
    seed_sample_students(cursor, conn)

    print("\n[5] Seeding sample attendance records…")
    seed_sample_attendance(cursor, conn)

    cursor.close()
    conn.close()

    print("\n✅  Database setup complete!")
    print("    Run: python app.py")
    print("    Login: admin@attendance.edu / Admin@123")
    print("=" * 45 + "\n")


if __name__ == '__main__':
    main()
