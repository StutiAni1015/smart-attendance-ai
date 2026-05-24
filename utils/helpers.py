import os
import uuid
import base64
import logging
from datetime import datetime, date, timedelta
from functools import wraps
from flask import session, redirect, url_for, flash, current_app
from PIL import Image
import numpy as np

logger = logging.getLogger(__name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'admin_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


def superadmin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'admin_id' not in session:
            flash('Please log in.', 'warning')
            return redirect(url_for('auth.login'))
        if session.get('admin_role') != 'superadmin':
            flash('Superadmin access required.', 'danger')
            return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config.get('ALLOWED_EXTENSIONS', {'png', 'jpg', 'jpeg'})


def save_uploaded_image(file, subfolder=''):
    """Save an uploaded file with a unique name; return the relative path."""
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        upload_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], subfolder)
        os.makedirs(upload_dir, exist_ok=True)
        path = os.path.join(upload_dir, unique_name)
        file.save(path)
        rel = os.path.relpath(path, os.path.join(current_app.root_path, 'static'))
        return rel.replace('\\', '/')
    return None


def decode_base64_image(b64_string):
    """Convert a base64-encoded data-URL to a numpy BGR array (OpenCV format)."""
    try:
        if ',' in b64_string:
            b64_string = b64_string.split(',', 1)[1]
        img_bytes = base64.b64decode(b64_string)
        img_array = np.frombuffer(img_bytes, dtype=np.uint8)
        import cv2
        img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
        return img
    except Exception as e:
        logger.error(f"Failed to decode base64 image: {e}")
        return None


def get_attendance_percentage(present, total):
    if total == 0:
        return 0.0
    return round((present / total) * 100, 1)


def get_date_range(period='week'):
    today = date.today()
    if period == 'week':
        start = today - timedelta(days=today.weekday())
        return start, today
    elif period == 'month':
        return today.replace(day=1), today
    elif period == 'semester':
        year = today.year
        if today.month >= 7:
            return date(year, 7, 1), today
        return date(year, 1, 1), today
    return today, today


def format_time(t):
    if isinstance(t, timedelta):
        total_seconds = int(t.total_seconds())
        hours, remainder = divmod(total_seconds, 3600)
        minutes, _ = divmod(remainder, 60)
        period = 'AM' if hours < 12 else 'PM'
        hours = hours % 12 or 12
        return f"{hours:02d}:{minutes:02d} {period}"
    if hasattr(t, 'strftime'):
        return t.strftime('%I:%M %p')
    return str(t)


def paginate(query_result, page, per_page=10):
    total = len(query_result)
    start = (page - 1) * per_page
    end = start + per_page
    return {
        'items': query_result[start:end],
        'total': total,
        'page': page,
        'per_page': per_page,
        'pages': max(1, (total + per_page - 1) // per_page),
        'has_prev': page > 1,
        'has_next': end < total,
    }


def generate_avatar_initials(name):
    """Return initials from a full name (max 2 chars)."""
    parts = name.strip().split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return name[:2].upper() if name else 'NA'
