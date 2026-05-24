import logging
from flask import current_app, render_template_string
from flask_mail import Mail, Message

mail = Mail()
logger = logging.getLogger(__name__)

ATTENDANCE_REPORT_TEMPLATE = """
<html><body style="font-family:Arial,sans-serif;background:#f4f4f4;padding:20px;">
  <div style="max-width:600px;margin:0 auto;background:#fff;border-radius:12px;padding:32px;box-shadow:0 4px 20px rgba(0,0,0,0.1);">
    <div style="background:linear-gradient(135deg,#6366f1,#8b5cf6);padding:24px;border-radius:8px;margin-bottom:24px;text-align:center;">
      <h1 style="color:#fff;margin:0;font-size:24px;">Smart Attendance System</h1>
      <p style="color:rgba(255,255,255,0.8);margin:4px 0 0;">Attendance Report</p>
    </div>
    <h2 style="color:#1e293b;">Dear {{student_name}},</h2>
    <p style="color:#475569;">Your attendance report for <strong>{{subject}}</strong>:</p>
    <div style="background:#f8fafc;border-radius:8px;padding:16px;margin:20px 0;">
      <table style="width:100%;border-collapse:collapse;">
        <tr><td style="padding:8px;color:#64748b;">Total Classes</td><td style="padding:8px;font-weight:bold;color:#1e293b;">{{total}}</td></tr>
        <tr style="background:#fff;"><td style="padding:8px;color:#64748b;">Present</td><td style="padding:8px;font-weight:bold;color:#10b981;">{{present}}</td></tr>
        <tr><td style="padding:8px;color:#64748b;">Absent</td><td style="padding:8px;font-weight:bold;color:#ef4444;">{{absent}}</td></tr>
        <tr style="background:#fff;"><td style="padding:8px;color:#64748b;">Attendance %</td><td style="padding:8px;font-weight:bold;color:#6366f1;">{{percentage}}%</td></tr>
      </table>
    </div>
    {% if percentage < 75 %}
    <div style="background:#fef2f2;border:1px solid #fecaca;border-radius:8px;padding:16px;margin:16px 0;">
      <p style="color:#dc2626;margin:0;font-weight:bold;">⚠️ Warning: Your attendance is below 75%. Please attend classes regularly.</p>
    </div>
    {% endif %}
    <p style="color:#94a3b8;font-size:12px;margin-top:32px;">This is an automated message from Smart Attendance System.</p>
  </div>
</body></html>
"""


def send_attendance_report(student_email, student_name, subject, total, present, absent, percentage):
    try:
        body = render_template_string(
            ATTENDANCE_REPORT_TEMPLATE,
            student_name=student_name,
            subject=subject,
            total=total,
            present=present,
            absent=absent,
            percentage=percentage,
        )
        msg = Message(
            subject=f"Attendance Report – {subject}",
            recipients=[student_email],
            html=body,
        )
        mail.send(msg)
        logger.info(f"Attendance report sent to {student_email}")
        return True
    except Exception as e:
        logger.error(f"Failed to send email to {student_email}: {e}")
        return False


def send_bulk_absent_notifications(absent_students, date_str, subject_name):
    """Fire-and-forget bulk notification to absent students."""
    sent, failed = 0, 0
    for student in absent_students:
        try:
            msg = Message(
                subject=f"Absent Notification – {date_str}",
                recipients=[student['email']],
                html=f"""
                <p>Dear {student['name']},</p>
                <p>You were marked <strong>absent</strong> for <strong>{subject_name}</strong> on {date_str}.</p>
                <p>Please contact your faculty if this is incorrect.</p>
                """,
            )
            mail.send(msg)
            sent += 1
        except Exception:
            failed += 1
    return sent, failed
