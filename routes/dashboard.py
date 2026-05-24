from flask import Blueprint, render_template, session, jsonify
from utils.db import query_db
from utils.helpers import login_required
from datetime import date, timedelta

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/')
@login_required
def index():
    today      = date.today()
    week_start = today - timedelta(days=today.weekday())

    stats = _get_dashboard_stats(today, week_start)
    recent_attendance = query_db(
        """
        SELECT a.*, s.name student_name, s.roll_number,
               d.name dept_name, sub.name subject_name
        FROM attendance a
        JOIN students  s   ON s.id   = a.student_id
        JOIN departments d ON d.id   = s.department_id
        LEFT JOIN subjects sub ON sub.id = a.subject_id
        WHERE a.date = %s
        ORDER BY a.created_at DESC
        LIMIT 10
        """,
        (today,)
    )
    weekly_trend = _get_weekly_trend()
    dept_stats   = _get_dept_stats(today)

    return render_template(
        'dashboard.html',
        stats=stats,
        recent_attendance=recent_attendance,
        weekly_trend=weekly_trend,
        dept_stats=dept_stats,
        today=today,
    )


@dashboard_bp.route('/api/stats')
@login_required
def api_stats():
    today = date.today()
    return jsonify(_get_dashboard_stats(today, today - timedelta(days=today.weekday())))


@dashboard_bp.route('/api/weekly-trend')
@login_required
def api_weekly_trend():
    return jsonify(_get_weekly_trend())


def _get_dashboard_stats(today, week_start):
    total_students = query_db(
        "SELECT COUNT(*) cnt FROM students WHERE is_active = TRUE", one=True
    )['cnt']

    registered_faces = query_db(
        "SELECT COUNT(*) cnt FROM students WHERE face_registered = TRUE AND is_active = TRUE",
        one=True
    )['cnt']

    today_present = query_db(
        "SELECT COUNT(DISTINCT student_id) cnt FROM attendance WHERE date = %s AND status != 'absent'",
        (today,), one=True
    )['cnt']

    total_departments = query_db(
        "SELECT COUNT(*) cnt FROM departments", one=True
    )['cnt']

    week_present = query_db(
        """SELECT COUNT(*) cnt FROM attendance
           WHERE date BETWEEN %s AND %s AND status != 'absent'""",
        (week_start, today), one=True
    )['cnt']

    today_pct = round((today_present / total_students * 100) if total_students else 0, 1)

    return {
        'total_students':    total_students,
        'registered_faces':  registered_faces,
        'today_present':     today_present,
        'today_absent':      total_students - today_present,
        'today_percentage':  today_pct,
        'total_departments': total_departments,
        'week_present':      week_present,
    }


def _get_weekly_trend():
    today  = date.today()
    labels, values = [], []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        row = query_db(
            "SELECT COUNT(DISTINCT student_id) cnt FROM attendance WHERE date = %s AND status != 'absent'",
            (d,), one=True
        )
        labels.append(d.strftime('%a'))
        values.append(row['cnt'] if row else 0)
    return {'labels': labels, 'values': values}


def _get_dept_stats(today):
    return query_db(
        """
        SELECT d.name, d.code,
               COUNT(DISTINCT s.id)                                       total_students,
               COUNT(DISTINCT CASE WHEN a.date = %s THEN a.student_id END) present_today
        FROM departments d
        LEFT JOIN students  s ON s.department_id = d.id AND s.is_active = TRUE
        LEFT JOIN attendance a ON a.student_id = s.id
        GROUP BY d.id, d.name, d.code
        ORDER BY d.name
        """,
        (today,)
    )
