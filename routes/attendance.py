import logging
from datetime import date, datetime
from flask import (Blueprint, render_template, request, jsonify,
                   session, flash, redirect, url_for, current_app)
from utils.db import query_db, execute_db
from utils.helpers import login_required, decode_base64_image
from face_recognition_module.face_recognizer import recognize_faces, load_all_encodings
from face_recognition_module.liveness_detector import LivenessDetector

attendance_bp = Blueprint('attendance', __name__, url_prefix='/attendance')
logger = logging.getLogger(__name__)

# Per-request liveness detector (stateful: shared via session key mapping)
_liveness_detectors: dict[int, LivenessDetector] = {}


@attendance_bp.route('/')
@login_required
def index():
    selected_date = request.args.get('date', date.today().isoformat())
    subject_id    = request.args.get('subject_id', '')

    try:
        filter_date = datetime.strptime(selected_date, '%Y-%m-%d').date()
    except ValueError:
        filter_date = date.today()

    sql = """
        SELECT a.*, s.name student_name, s.roll_number,
               d.name dept_name, sub.name subject_name
        FROM attendance a
        JOIN students  s   ON s.id   = a.student_id
        JOIN departments d ON d.id   = s.department_id
        LEFT JOIN subjects sub ON sub.id = a.subject_id
        WHERE a.date = %s
    """
    params = [filter_date]
    if subject_id:
        sql += " AND a.subject_id = %s"
        params.append(subject_id)
    sql += " ORDER BY a.time_in DESC"

    records  = query_db(sql, params)
    subjects = query_db("SELECT * FROM subjects ORDER BY name")

    # Summary counts for the day
    total_students = query_db(
        "SELECT COUNT(*) cnt FROM students WHERE is_active = TRUE", one=True
    )['cnt']
    present_count = sum(1 for r in records if r['status'] != 'absent')

    return render_template(
        'attendance/index.html',
        records=records,
        subjects=subjects,
        selected_date=filter_date.isoformat(),
        selected_subject=subject_id,
        total_students=total_students,
        present_count=present_count,
        absent_count=total_students - present_count,
    )


@attendance_bp.route('/mark')
@login_required
def mark():
    subjects = query_db("SELECT * FROM subjects ORDER BY name")
    session_info = query_db(
        """SELECT ats.*, sub.name subject_name FROM attendance_sessions ats
           LEFT JOIN subjects sub ON sub.id = ats.subject_id
           WHERE ats.admin_id = %s AND ats.is_active = TRUE
           ORDER BY ats.created_at DESC LIMIT 1""",
        (session['admin_id'],), one=True
    )
    return render_template('attendance/mark.html',
                           subjects=subjects, session_info=session_info)


@attendance_bp.route('/api/start-session', methods=['POST'])
@login_required
def start_session():
    data       = request.get_json()
    subject_id = data.get('subject_id') or None
    notes      = data.get('notes', '')

    # Close any existing session for this admin
    execute_db(
        "UPDATE attendance_sessions SET is_active=FALSE, end_time=CURTIME() WHERE admin_id=%s AND is_active=TRUE",
        (session['admin_id'],)
    )

    sess_id = execute_db(
        """INSERT INTO attendance_sessions (subject_id, admin_id, date, start_time, notes)
           VALUES (%s, %s, CURDATE(), CURTIME(), %s)""",
        (subject_id, session['admin_id'], notes)
    )

    # Reset liveness detector for this admin
    admin_id = session['admin_id']
    _liveness_detectors[admin_id] = LivenessDetector()

    return jsonify({'success': True, 'session_id': sess_id})


@attendance_bp.route('/api/stop-session', methods=['POST'])
@login_required
def stop_session():
    execute_db(
        "UPDATE attendance_sessions SET is_active=FALSE, end_time=CURTIME() WHERE admin_id=%s AND is_active=TRUE",
        (session['admin_id'],)
    )
    admin_id = session['admin_id']
    _liveness_detectors.pop(admin_id, None)
    return jsonify({'success': True})


@attendance_bp.route('/api/recognize', methods=['POST'])
@login_required
def api_recognize():
    """Real-time face recognition endpoint."""
    data         = request.get_json()
    image_b64    = data.get('image')
    subject_id   = data.get('subject_id') or None
    check_liveness = data.get('liveness', True)

    if not image_b64:
        return jsonify({'success': False, 'error': 'No image provided.'})

    frame = decode_base64_image(image_b64)
    if frame is None:
        return jsonify({'success': False, 'error': 'Invalid image data.'})

    # Liveness check
    admin_id = session['admin_id']
    if check_liveness:
        detector = _liveness_detectors.get(admin_id)
        if not detector:
            detector = LivenessDetector()
            _liveness_detectors[admin_id] = detector
        liveness = detector.check_frame(frame)
        if not liveness['is_live']:
            return jsonify({
                'success':    False,
                'liveness':   liveness,
                'faces':      [],
                'error':      liveness['message'],
            })
    else:
        liveness = {'is_live': True, 'blink_count': 0, 'message': 'Liveness skipped'}

    # Load known encodings & recognise
    tolerance = current_app.config.get('FACE_RECOGNITION_TOLERANCE', 0.5)
    known     = load_all_encodings(query_db)
    matches   = recognize_faces(frame, known, tolerance=tolerance)

    faces_data = []
    marked_ids = []

    for match in matches:
        if match['student_id'] and match['confidence'] > 0:
            # Try to mark attendance
            marked, msg = _mark_attendance(
                match['student_id'], subject_id, match['confidence']
            )
            faces_data.append({
                'student_id':   match['student_id'],
                'name':         match['name'],
                'roll_number':  match['roll_number'],
                'confidence':   match['confidence'],
                'location':     list(match['location']),
                'marked':       marked,
                'message':      msg,
            })
            if marked:
                marked_ids.append(match['student_id'])
        else:
            faces_data.append({
                'student_id':  None,
                'name':        'Unknown',
                'roll_number': '',
                'confidence':  0.0,
                'location':    list(match['location']),
                'marked':      False,
                'message':     'Face not recognised',
            })

    return jsonify({
        'success':    True,
        'liveness':   liveness,
        'faces':      faces_data,
        'marked_ids': marked_ids,
    })


@attendance_bp.route('/api/mark-manual', methods=['POST'])
@login_required
def mark_manual():
    data       = request.get_json()
    student_id = data.get('student_id')
    subject_id = data.get('subject_id') or None
    att_date   = data.get('date', date.today().isoformat())
    status     = data.get('status', 'present')

    if not student_id:
        return jsonify({'success': False, 'error': 'student_id required'})

    try:
        att_date = datetime.strptime(att_date, '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'success': False, 'error': 'Invalid date format.'})

    existing = query_db(
        "SELECT id, status FROM attendance WHERE student_id=%s AND subject_id<=>%s AND date=%s",
        (student_id, subject_id, att_date), one=True
    )
    if existing:
        execute_db(
            "UPDATE attendance SET status=%s, marked_by='manual', admin_id=%s WHERE id=%s",
            (status, session['admin_id'], existing['id'])
        )
        return jsonify({'success': True, 'message': 'Attendance updated.'})

    execute_db(
        """INSERT INTO attendance (student_id, subject_id, date, time_in, status, marked_by, admin_id)
           VALUES (%s, %s, %s, CURTIME(), %s, 'manual', %s)""",
        (student_id, subject_id, att_date, status, session['admin_id'])
    )
    return jsonify({'success': True, 'message': 'Attendance marked manually.'})


@attendance_bp.route('/api/today-summary')
@login_required
def today_summary():
    today    = date.today()
    subject_id = request.args.get('subject_id') or None
    records = query_db(
        """SELECT s.id, s.name, s.roll_number, d.name dept_name,
                  a.status, a.time_in, a.confidence_score
           FROM students s
           JOIN departments d ON d.id = s.department_id
           LEFT JOIN attendance a ON a.student_id = s.id
               AND a.date = %s AND (a.subject_id <=> %s)
           WHERE s.is_active = TRUE
           ORDER BY s.name""",
        (today, subject_id)
    )
    return jsonify({'success': True, 'records': [dict(r) for r in records]})


def _mark_attendance(student_id, subject_id, confidence):
    """Try to insert an attendance record; return (marked:bool, message:str)."""
    today = date.today()
    existing = query_db(
        "SELECT id FROM attendance WHERE student_id=%s AND subject_id<=>%s AND date=%s",
        (student_id, subject_id, today), one=True
    )
    if existing:
        return False, 'Attendance already marked for today'

    status = 'present'
    now    = datetime.now()
    if now.hour >= 10 and now.minute > 15:
        status = 'late'

    try:
        execute_db(
            """INSERT INTO attendance
               (student_id, subject_id, date, time_in, status, confidence_score, marked_by)
               VALUES (%s, %s, %s, %s, %s, %s, 'face_recognition')""",
            (student_id, subject_id, today, now.strftime('%H:%M:%S'), status, confidence)
        )
        return True, f'Attendance marked ({status})'
    except Exception as e:
        logger.error(f"Failed to mark attendance for student {student_id}: {e}")
        return False, 'Database error'
