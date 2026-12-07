import os
import uuid
from functools import wraps
from urllib.parse import urlparse
from flask import flash, redirect, url_for, current_app, request
from flask_login import current_user
from werkzeug.utils import secure_filename
from PIL import Image, UnidentifiedImageError
from app.models import db, ReportStatusHistory, Notification, UserActivityLog


def is_safe_redirect_url(target: str) -> bool:
    """Validates that a redirect URL is strictly a relative path on this application."""
    if not target or not isinstance(target, str):
        return False
    stripped = target.strip()
    if not stripped.startswith('/') or stripped.startswith('//') or stripped.startswith('/\\'):
        return False
    parsed = urlparse(stripped)
    return not parsed.scheme and not parsed.netloc


def admin_required(f):
    """Restricts view to System Administrators only (accounts, roles, permissions, config)."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in as a System Administrator to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        if not current_user.is_admin:
            flash('Access denied. System Administrator privileges required.', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


def operations_required(f):
    """
    Restricts view to Barangay Administrators / Waste Management Officers and System Administrators
    (schedules, zones, announcements, report review/assignments, SMS, analytics).
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in as a Waste Management Officer or Administrator to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        if not current_user.is_operations_staff:
            flash('Access denied. Waste Management Officer or Administrator privileges required.', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


def officer_required(f):
    """Alias for operations_required supporting Barangay Administrator / Waste Management Officer."""
    return operations_required(f)


def personnel_required(f):
    """Restricts view to authorized garbage collection personnel only."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in as Collection Personnel to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        if not current_user.is_personnel:
            flash('Access denied. Collection personnel privileges required.', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


def resident_required(f):
    """Restricts view to registered residents with a verified Philippine mobile number (or guest session)."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            flash('Please log in as a Resident to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        if not current_user.is_resident:
            flash('Access denied. Resident account required.', 'danger')
            return redirect(url_for('main.index'))
        if not current_user.is_phone_verified and not getattr(current_user, 'is_guest', False):
            flash('Please verify your registered Philippine mobile number via SMS OTP to access Resident features.', 'warning')
            return redirect(url_for('auth.verify_otp'))
        return f(*args, **kwargs)
    return decorated_function


def allowed_file(filename):
    """Validates permitted file extensions."""
    if not filename or '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in current_app.config['ALLOWED_EXTENSIONS']


def save_uploaded_photo(file_storage, subfolder='reports'):
    """
    Safely validates (extension + real Pillow image verification) and saves an uploaded photo
    with a randomized unique filename. Returns the saved filename or None.
    """
    if not file_storage or not file_storage.filename:
        return None

    if not allowed_file(file_storage.filename):
        raise ValueError('Invalid image format. Allowed formats: PNG, JPG, JPEG, WEBP.')

    # Verify actual image binary content using Pillow before writing to disk
    stream = file_storage.stream
    try:
        stream.seek(0)
        with Image.open(stream) as img:
            img.verify()
        stream.seek(0)
    except (UnidentifiedImageError, OSError, ValueError):
        raise ValueError('Uploaded file is not a valid image. Please upload a valid PNG, JPG, or WEBP photo.')

    ext = file_storage.filename.rsplit('.', 1)[1].lower()
    base = secure_filename(file_storage.filename.rsplit('.', 1)[0])[:20] or 'photo'
    safe_name = f"{uuid.uuid4().hex[:12]}_{base}.{ext}"

    target_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], subfolder)
    os.makedirs(target_dir, exist_ok=True)

    file_path = os.path.join(target_dir, safe_name)
    file_storage.save(file_path)

    return safe_name


def record_status_change(report, new_status, updated_by_user_id, note=None):
    """Maintains strict audit history of every report status transition."""
    prev_status = report.current_status or 'Submitted'
    report.current_status = new_status

    history_entry = ReportStatusHistory(
        report_id=report.id,
        previous_status=prev_status,
        new_status=new_status,
        updated_by_user_id=updated_by_user_id,
        note=note
    )
    db.session.add(history_entry)
    return history_entry


def notify_user(recipient_id, title, message, report_id=None):
    """Creates an in-app notification record for a specific user."""
    notif = Notification(
        recipient_user_id=recipient_id,
        related_report_id=report_id,
        title=title,
        notification_message=message
    )
    db.session.add(notif)
    return notif


def log_user_activity(action: str, details: str = '', target_type: str = None, target_id: int = None, user=None):
    """Records a general user/system activity log entry for audit visibility."""
    actor = user if user is not None else (current_user if current_user and current_user.is_authenticated else None)
    ip_addr = None
    try:
        ip_addr = (request.headers.get('X-Forwarded-For') or request.remote_addr or '')[:64]
    except RuntimeError:
        ip_addr = None

    entry = UserActivityLog(
        user_id=actor.id if actor else None,
        actor_name=actor.full_name if actor else 'Anonymous',
        actor_role=actor.role if actor else 'anonymous',
        action=action,
        target_type=target_type,
        target_id=target_id,
        details=details,
        ip_address=ip_addr
    )
    db.session.add(entry)
    return entry
