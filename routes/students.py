import json
import base64
import logging
from flask import (Blueprint, render_template, request, redirect,
                   url_for, flash, session, jsonify, current_app)
from utils.db import query_db, execute_db
from utils.helpers import login_required, save_uploaded_image
from face_recognition_module.face_encoder import (
    extract_encoding, serialize_encoding,
    process_registration_frames, encoding_quality_score
)
from utils.helpers import decode_base64_image

students_bp = Blueprint('students', __name__, url_prefix='/students')
logger = logging.getLogger(__name__)


@students_bp.route('/')
@login_required
def index():
    search = request.args.get('q', '').strip()
    dept   = request.args.get('dept', '')
    sem    = request.args.get('sem', '')
    page   = int(request.args.get('page', 1))

    sql = """
        SELECT s.*, d.name dept_name
        FROM students s
        JOIN departments d ON d.id = s.department_id
        WHERE s.is_active = TRUE
    """
    params = []
    if search:
        sql += " AND (s.name LIKE %s OR s.roll_number LIKE %s OR s.email LIKE %s)"
        like = f'%{search}%'
        params += [like, like, like]
    if dept:
        sql += " AND s.department_id = %s"
        params.append(dept)
    if sem:
        sql += " AND s.semester = %s"
        params.append(sem)
    sql += " ORDER BY s.name"

    students     = query_db(sql, params)
    departments  = query_db("SELECT * FROM departments ORDER BY name")
    total        = len(students)

    per_page = 12
    start = (page - 1) * per_page
    paginated = students[start:start + per_page]
    pages = max(1, (total + per_page - 1) // per_page)

    return render_template(
        'students/index.html',
        students=paginated,
        departments=departments,
        total=total,
        page=page,
        pages=pages,
        search=search,
        selected_dept=dept,
        selected_sem=sem,
    )


@students_bp.route('/add', methods=['GET', 'POST'])
@login_required
def add():
    departments = query_db("SELECT * FROM departments ORDER BY name")

    if request.method == 'POST':
        data = {
            'name':        request.form.get('name', '').strip(),
            'roll_number': request.form.get('roll_number', '').strip().upper(),
            'dept_id':     request.form.get('department_id'),
            'semester':    request.form.get('semester'),
            'email':       request.form.get('email', '').strip().lower(),
            'phone':       request.form.get('phone', '').strip(),
            'enroll_year': request.form.get('enrollment_year') or None,
        }

        if not all([data['name'], data['roll_number'], data['dept_id'],
                    data['semester'], data['email']]):
            flash('All required fields must be filled.', 'danger')
            return render_template('students/add.html', departments=departments, data=data)

        existing = query_db(
            "SELECT id FROM students WHERE roll_number = %s OR email = %s",
            (data['roll_number'], data['email']), one=True
        )
        if existing:
            flash('Roll number or email already exists.', 'danger')
            return render_template('students/add.html', departments=departments, data=data)

        photo_path = None
        if 'photo' in request.files:
            photo_path = save_uploaded_image(request.files['photo'], subfolder='students')

        student_id = execute_db(
            """INSERT INTO students
               (name, roll_number, department_id, semester, email, phone, photo_path, enrollment_year)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (data['name'], data['roll_number'], data['dept_id'], data['semester'],
             data['email'], data['phone'] or None, photo_path, data['enroll_year'])
        )

        flash(f'Student "{data["name"]}" added successfully.', 'success')
        return redirect(url_for('students.register_face', student_id=student_id))

    return render_template('students/add.html', departments=departments, data={})


@students_bp.route('/<int:student_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(student_id):
    student     = query_db("SELECT * FROM students WHERE id = %s", (student_id,), one=True)
    departments = query_db("SELECT * FROM departments ORDER BY name")

    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('students.index'))

    if request.method == 'POST':
        data = {
            'name':        request.form.get('name', '').strip(),
            'roll_number': request.form.get('roll_number', '').strip().upper(),
            'dept_id':     request.form.get('department_id'),
            'semester':    request.form.get('semester'),
            'email':       request.form.get('email', '').strip().lower(),
            'phone':       request.form.get('phone', '').strip(),
            'enroll_year': request.form.get('enrollment_year') or None,
        }

        duplicate = query_db(
            "SELECT id FROM students WHERE (roll_number = %s OR email = %s) AND id != %s",
            (data['roll_number'], data['email'], student_id), one=True
        )
        if duplicate:
            flash('Roll number or email already used by another student.', 'danger')
        else:
            photo_path = student['photo_path']
            if 'photo' in request.files and request.files['photo'].filename:
                photo_path = save_uploaded_image(request.files['photo'], subfolder='students')

            execute_db(
                """UPDATE students SET name=%s, roll_number=%s, department_id=%s,
                   semester=%s, email=%s, phone=%s, photo_path=%s, enrollment_year=%s
                   WHERE id=%s""",
                (data['name'], data['roll_number'], data['dept_id'], data['semester'],
                 data['email'], data['phone'] or None, photo_path,
                 data['enroll_year'], student_id)
            )
            flash('Student updated successfully.', 'success')
            return redirect(url_for('students.index'))

    return render_template('students/edit.html',
                           student=student, departments=departments)


@students_bp.route('/<int:student_id>/delete', methods=['POST'])
@login_required
def delete(student_id):
    student = query_db("SELECT name FROM students WHERE id = %s", (student_id,), one=True)
    if student:
        execute_db("UPDATE students SET is_active = FALSE WHERE id = %s", (student_id,))
        flash(f'Student "{student["name"]}" removed.', 'info')
    return redirect(url_for('students.index'))


@students_bp.route('/<int:student_id>/register-face')
@login_required
def register_face(student_id):
    student = query_db(
        "SELECT s.*, d.name dept_name FROM students s "
        "JOIN departments d ON d.id = s.department_id WHERE s.id = %s",
        (student_id,), one=True
    )
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('students.index'))

    existing = query_db(
        "SELECT sample_count, quality_score, registered_at FROM face_encodings WHERE student_id = %s",
        (student_id,), one=True
    )
    return render_template('students/register_face.html',
                           student=student, existing=existing)


@students_bp.route('/api/register-face/<int:student_id>', methods=['POST'])
@login_required
def api_register_face(student_id):
    """Receive base64 frames, extract and store face encoding."""
    data   = request.get_json()
    frames_b64 = data.get('frames', [])

    if len(frames_b64) < current_app.config.get('MIN_FACE_SAMPLES', 5):
        return jsonify({'success': False,
                        'error': f'Need at least {current_app.config["MIN_FACE_SAMPLES"]} frames.'})

    frames_bgr = []
    for b64 in frames_b64:
        img = decode_base64_image(b64)
        if img is not None:
            frames_bgr.append(img)

    min_samples = current_app.config.get('MIN_FACE_SAMPLES', 5)
    avg_enc, count, quality = process_registration_frames(frames_bgr, min_samples=min_samples)

    if avg_enc is None:
        return jsonify({'success': False,
                        'error': f'Could not detect face consistently. Got {count}/{min_samples} samples.'})

    blob = serialize_encoding(avg_enc)

    existing = query_db(
        "SELECT id FROM face_encodings WHERE student_id = %s", (student_id,), one=True
    )
    if existing:
        execute_db(
            """UPDATE face_encodings SET encoding_data=%s, sample_count=%s,
               quality_score=%s, updated_at=NOW() WHERE student_id=%s""",
            (blob, count, quality, student_id)
        )
    else:
        execute_db(
            """INSERT INTO face_encodings (student_id, encoding_data, sample_count, quality_score)
               VALUES (%s, %s, %s, %s)""",
            (student_id, blob, count, quality)
        )

    execute_db("UPDATE students SET face_registered = TRUE WHERE id = %s", (student_id,))

    return jsonify({
        'success':       True,
        'sample_count':  count,
        'quality_score': round(quality * 100, 1),
        'message':       f'Face registered with {count} samples (quality: {round(quality*100,1)}%)',
    })


@students_bp.route('/<int:student_id>/view')
@login_required
def view(student_id):
    student = query_db(
        """SELECT s.*, d.name dept_name FROM students s
           JOIN departments d ON d.id = s.department_id
           WHERE s.id = %s""",
        (student_id,), one=True
    )
    if not student:
        flash('Student not found.', 'danger')
        return redirect(url_for('students.index'))

    encoding_info = query_db(
        "SELECT sample_count, quality_score, registered_at FROM face_encodings WHERE student_id=%s",
        (student_id,), one=True
    )
    attendance_summary = query_db(
        """SELECT COUNT(*) total,
                  SUM(CASE WHEN status != 'absent' THEN 1 ELSE 0 END) present
           FROM attendance WHERE student_id = %s""",
        (student_id,), one=True
    )
    recent_attendance = query_db(
        """SELECT a.*, sub.name subject_name FROM attendance a
           LEFT JOIN subjects sub ON sub.id = a.subject_id
           WHERE a.student_id = %s ORDER BY a.date DESC, a.time_in DESC LIMIT 10""",
        (student_id,)
    )

    return render_template(
        'students/view.html',
        student=student,
        encoding_info=encoding_info,
        attendance_summary=attendance_summary,
        recent_attendance=recent_attendance,
    )
