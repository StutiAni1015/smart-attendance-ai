import io
import csv
import logging
from datetime import date, datetime, timedelta
from flask import (Blueprint, render_template, request, jsonify,
                   Response, send_file, flash, redirect, url_for)
from utils.db import query_db
from utils.helpers import login_required

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')
logger = logging.getLogger(__name__)


@reports_bp.route('/')
@login_required
def index():
    departments  = query_db("SELECT * FROM departments ORDER BY name")
    subjects     = query_db("SELECT * FROM subjects ORDER BY name")
    default_end  = date.today().isoformat()
    default_start = (date.today() - timedelta(days=29)).isoformat()
    return render_template('reports/index.html',
                           departments=departments, subjects=subjects,
                           default_start=default_start, default_end=default_end)


@reports_bp.route('/api/summary')
@login_required
def api_summary():
    start_date   = request.args.get('start_date', (date.today() - timedelta(days=29)).isoformat())
    end_date     = request.args.get('end_date',   date.today().isoformat())
    dept_id      = request.args.get('dept_id', '')
    subject_id   = request.args.get('subject_id', '')

    try:
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
        end   = datetime.strptime(end_date,   '%Y-%m-%d').date()
    except ValueError:
        return jsonify({'error': 'Invalid date range'}), 400

    sql = """
        SELECT s.id, s.name, s.roll_number, d.name dept_name,
               COUNT(a.id)                                      total_classes,
               SUM(CASE WHEN a.status != 'absent' THEN 1 ELSE 0 END) present_count,
               ROUND(SUM(CASE WHEN a.status != 'absent' THEN 1 ELSE 0 END)
                     / NULLIF(COUNT(a.id), 0) * 100, 1)        percentage
        FROM students s
        JOIN departments d ON d.id = s.department_id
        LEFT JOIN attendance a ON a.student_id = s.id
            AND a.date BETWEEN %s AND %s
    """
    params = [start, end]
    if subject_id:
        sql += " AND a.subject_id = %s"
        params.append(subject_id)
    if dept_id:
        sql += " AND s.department_id = %s"
        params.append(dept_id)

    sql += """
        WHERE s.is_active = TRUE
        GROUP BY s.id, s.name, s.roll_number, d.name
        ORDER BY percentage ASC, s.name
    """

    rows = query_db(sql, params)
    return jsonify({'rows': [dict(r) for r in rows]})


@reports_bp.route('/api/daily-trend')
@login_required
def api_daily_trend():
    days = int(request.args.get('days', 30))
    dept_id = request.args.get('dept_id', '')
    rows = []
    for i in range(days - 1, -1, -1):
        d = date.today() - timedelta(days=i)
        total = query_db(
            "SELECT COUNT(*) cnt FROM students WHERE is_active=TRUE"
            + (" AND department_id=%s" if dept_id else ""),
            ([dept_id] if dept_id else []), one=True
        )['cnt']
        present = query_db(
            "SELECT COUNT(DISTINCT student_id) cnt FROM attendance WHERE date=%s AND status != 'absent'"
            + (" AND student_id IN (SELECT id FROM students WHERE department_id=%s)" if dept_id else ""),
            ([d, dept_id] if dept_id else [d]), one=True
        )['cnt']
        rows.append({
            'date':    d.isoformat(),
            'label':   d.strftime('%b %d'),
            'total':   total,
            'present': present,
            'absent':  max(0, total - present),
            'pct':     round(present / total * 100, 1) if total else 0,
        })
    return jsonify({'trend': rows})


@reports_bp.route('/export/csv')
@login_required
def export_csv():
    start_date = request.args.get('start_date', (date.today() - timedelta(days=29)).isoformat())
    end_date   = request.args.get('end_date',   date.today().isoformat())
    subject_id = request.args.get('subject_id', '')

    sql = """
        SELECT a.date, a.time_in, a.status, a.confidence_score, a.marked_by,
               s.name student_name, s.roll_number,
               d.name department, s.semester,
               sub.name subject_name, sub.code subject_code
        FROM attendance a
        JOIN students s   ON s.id   = a.student_id
        JOIN departments d ON d.id  = s.department_id
        LEFT JOIN subjects sub ON sub.id = a.subject_id
        WHERE a.date BETWEEN %s AND %s
    """
    params = [start_date, end_date]
    if subject_id:
        sql += " AND a.subject_id = %s"
        params.append(subject_id)
    sql += " ORDER BY a.date DESC, a.time_in DESC"

    rows = query_db(sql, params)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Date', 'Time', 'Roll No', 'Student Name', 'Department',
                     'Semester', 'Subject', 'Subject Code', 'Status',
                     'Confidence %', 'Marked By'])
    for r in rows:
        conf = f"{r['confidence_score']:.1f}" if r['confidence_score'] else 'N/A'
        writer.writerow([
            r['date'], r['time_in'], r['roll_number'], r['student_name'],
            r['department'], r['semester'], r['subject_name'] or 'N/A',
            r['subject_code'] or 'N/A', r['status'].capitalize(), conf, r['marked_by']
        ])

    output.seek(0)
    filename = f"attendance_{start_date}_to_{end_date}.csv"
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename={filename}'}
    )


@reports_bp.route('/analytics')
@login_required
def analytics():
    departments = query_db("SELECT * FROM departments ORDER BY name")
    subjects    = query_db("SELECT * FROM subjects ORDER BY name")

    # Monthly stats for current year — month name added in Python to avoid MONTHNAME() compat issues
    current_year = date.today().year
    _MONTH_NAMES = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    monthly_raw = query_db(
        """
        SELECT CAST(strftime('%m', date) AS INTEGER) month_num,
               COUNT(DISTINCT student_id) unique_students,
               COUNT(*) total_records,
               SUM(CASE WHEN status != 'absent' THEN 1 ELSE 0 END) present_count
        FROM attendance
        WHERE CAST(strftime('%Y', date) AS INTEGER) = %s
        GROUP BY CAST(strftime('%m', date) AS INTEGER)
        ORDER BY month_num
        """,
        (current_year,)
    ) or []
    monthly = [dict(r, month_name=_MONTH_NAMES[r['month_num']-1]) for r in monthly_raw]

    dept_performance = query_db(
        """
        SELECT d.name dept_name,
               COUNT(DISTINCT s.id) total_students,
               COUNT(a.id) total_records,
               ROUND(CAST(SUM(CASE WHEN a.status != 'absent' THEN 1 ELSE 0 END) AS REAL)
                     / NULLIF(COUNT(a.id), 0) * 100, 1) avg_pct
        FROM departments d
        LEFT JOIN students s ON s.department_id = d.id AND s.is_active = 1
        LEFT JOIN attendance a ON a.student_id = s.id
            AND CAST(strftime('%Y', a.date) AS INTEGER) = %s
        GROUP BY d.id, d.name
        ORDER BY avg_pct DESC
        """,
        (current_year,)
    )

    return render_template(
        'analytics/index.html',
        departments=departments,
        subjects=subjects,
        monthly=monthly,
        dept_performance=dept_performance,
        year=current_year,
    )
