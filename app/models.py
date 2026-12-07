from datetime import datetime, date, timedelta, timezone
import secrets
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def utcnow():
    """Naive UTC timestamp compatible with SQLite/MySQL without Python 3.14 deprecation warnings."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

OUTSTANDING_REPORT_STATUSES = (
    'Submitted', 'Pending', 'Pending Review', 'Approved', 'Assigned', 'In Progress'
)
ADDRESSED_REPORT_STATUSES = ('Collected', 'Cleaned', 'Completed')
REJECTED_REPORT_STATUSES = ('Rejected',)


class User(UserMixin, db.Model):
    """
    User model supporting the 4 primary stakeholder roles:
    1. 'admin'     - System Administrator (accounts, roles, permissions, system configuration, activity logs)
    2. 'officer'   - Barangay Administrator / Waste Management Officer (schedules, zones, announcements,
                     report review/verification/approval/rejection, personnel assignments, operational reports)
    3. 'resident'  - Resident / Household (view schedules/info, submit reports, track own reports)
    4. 'personnel' - Waste Collector / Collection Personnel (view assigned tasks, update status,
                     mark bins as cleaned/collected, update collection activities)
    """
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='resident')  # admin, officer, personnel, resident
    phone_number = db.Column(db.String(20), unique=True, nullable=True, index=True)
    barangay = db.Column(db.String(80), nullable=False, default='Poblacion Ward 1', index=True)
    household_address = db.Column(db.String(200), nullable=True)
    is_phone_verified = db.Column(db.Boolean, nullable=False, default=False)
    otp_code = db.Column(db.String(10), nullable=True)
    otp_hash = db.Column(db.String(256), nullable=True)
    otp_expires_at = db.Column(db.DateTime, nullable=True)
    otp_last_sent_at = db.Column(db.DateTime, nullable=True)
    otp_failed_attempts = db.Column(db.Integer, nullable=False, default=0)
    assigned_area = db.Column(db.String(120), nullable=True)
    is_guest = db.Column(db.Boolean, nullable=False, default=False)
    account_status = db.Column(db.String(20), nullable=False, default='active')  # active, suspended
    created_at = db.Column(db.DateTime, default=utcnow)

    # Relationships
    reports = db.relationship(
        'WasteReport',
        back_populates='resident',
        cascade='all, delete-orphan',
        foreign_keys='WasteReport.resident_id'
    )
    assigned_reports = db.relationship(
        'WasteReport',
        back_populates='assigned_to',
        foreign_keys='WasteReport.assigned_to_user_id'
    )
    reviewed_reports = db.relationship(
        'WasteReport',
        back_populates='reviewed_by',
        foreign_keys='WasteReport.reviewed_by_user_id'
    )
    resolved_reports = db.relationship(
        'WasteReport',
        back_populates='resolved_by',
        foreign_keys='WasteReport.resolved_by_user_id'
    )
    status_updates = db.relationship(
        'ReportStatusHistory',
        back_populates='updated_by',
        foreign_keys='ReportStatusHistory.updated_by_user_id'
    )
    notifications = db.relationship(
        'Notification',
        back_populates='recipient',
        cascade='all, delete-orphan',
        foreign_keys='Notification.recipient_user_id'
    )
    activity_logs = db.relationship(
        'UserActivityLog',
        back_populates='user',
        foreign_keys='UserActivityLog.user_id'
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def set_otp(self, code: str, expiry_minutes: int = 5):
        """
        Store a newly generated 6-digit OTP securely as a cryptographic hash,
        invalidate any previous OTP, reset failed attempts, and set expiration.
        """
        now = utcnow()
        self.otp_code = None  # Never persist plaintext OTP in database
        self.otp_hash = generate_password_hash(str(code))
        self.otp_expires_at = now + timedelta(minutes=expiry_minutes)
        self.otp_last_sent_at = now
        self.otp_failed_attempts = 0

    def check_otp(self, candidate_code: str) -> bool:
        """Constant-time check against the stored OTP hash (or legacy otp_code if present)."""
        if not candidate_code:
            return False
        if self.otp_hash:
            return check_password_hash(self.otp_hash, str(candidate_code))
        if self.otp_code:
            return secrets.compare_digest(str(self.otp_code), str(candidate_code))
        return False

    def clear_otp(self):
        """Invalidate OTP state after verification or max failed attempts."""
        self.otp_code = None
        self.otp_hash = None
        self.otp_expires_at = None
        self.otp_failed_attempts = 0

    def seconds_until_otp_resend(self, cooldown_seconds: int = 60) -> int:
        """Return remaining cooldown seconds before a new OTP can be requested."""
        if not self.otp_last_sent_at:
            return 0
        elapsed = (utcnow() - self.otp_last_sent_at).total_seconds()
        remaining = int(cooldown_seconds - elapsed)
        return max(0, remaining)

    @property
    def is_admin(self):
        return self.role == 'admin'

    @property
    def is_officer(self):
        return self.role == 'officer'

    @property
    def is_operations_staff(self):
        """True for Barangay Administrator / Waste Management Officer and System Administrator."""
        return self.role in ('admin', 'officer')

    @property
    def is_personnel(self):
        return self.role == 'personnel'

    @property
    def is_resident(self):
        return self.role == 'resident'

    @property
    def role_display_name(self):
        labels = {
            'admin': 'System Administrator',
            'officer': 'Waste Management Officer',
            'personnel': 'Garbage Collector',
            'resident': 'Resident'
        }
        return labels.get(self.role, self.role.capitalize())

    def get_role_badge(self):
        badges = {
            'admin': 'bg-danger',
            'officer': 'bg-primary',
            'personnel': 'bg-warning text-dark',
            'resident': 'bg-success'
        }
        return badges.get(self.role, 'bg-secondary')

    def __repr__(self):
        return f"<User {self.username} ({self.role})>"


class WasteReport(db.Model):
    """
    Waste Report model supporting the full workflow:
    Pending / Pending Review -> Approved -> Assigned -> In Progress -> Collected / Cleaned / Completed (or Rejected)
    """
    __tablename__ = 'waste_reports'

    id = db.Column(db.Integer, primary_key=True)
    tracking_code = db.Column(db.String(30), unique=True, nullable=False, index=True)
    resident_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    waste_category = db.Column(db.String(50), nullable=False)
    zone_name = db.Column(db.String(120), nullable=True, index=True)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    location_description = db.Column(db.String(255), nullable=False)
    photo_reference = db.Column(db.String(255), nullable=True)

    # Full lifecycle status
    current_status = db.Column(db.String(30), nullable=False, default='Pending Review', index=True)

    # Officer review & assignment details (distinct from resolution!)
    reviewed_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)
    assigned_to_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    assigned_at = db.Column(db.DateTime, nullable=True)

    # Personnel resolution details when marked as Cleaned or Collected
    resolved_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    resolved_timestamp = db.Column(db.DateTime, nullable=True)
    collection_notes = db.Column(db.Text, nullable=True)
    collection_proof_photo = db.Column(db.String(255), nullable=True)

    submission_timestamp = db.Column(db.DateTime, default=utcnow, index=True)
    last_updated_timestamp = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)

    # Relationships
    resident = db.relationship('User', back_populates='reports', foreign_keys=[resident_id])
    reviewed_by = db.relationship('User', back_populates='reviewed_reports', foreign_keys=[reviewed_by_user_id])
    assigned_to = db.relationship('User', back_populates='assigned_reports', foreign_keys=[assigned_to_user_id])
    resolved_by = db.relationship('User', back_populates='resolved_reports', foreign_keys=[resolved_by_user_id])
    status_history = db.relationship(
        'ReportStatusHistory',
        back_populates='report',
        cascade='all, delete-orphan',
        order_by='ReportStatusHistory.timestamp.asc()'
    )
    notifications = db.relationship('Notification', back_populates='report', cascade='all, delete-orphan')

    @classmethod
    def generate_tracking_code(cls):
        """Generates a collision-checked unique report tracking code: LL-2026-XXXXXX."""
        year = utcnow().year
        for _ in range(10):
            suffix = secrets.token_hex(3).upper()
            code = f"LL-{year}-{suffix}"
            if not cls.query.filter_by(tracking_code=code).first():
                return code
        return f"LL-{year}-{secrets.token_hex(4).upper()}"

    @property
    def is_outstanding(self):
        """Returns True if the waste concern remains outstanding (not yet addressed or rejected)."""
        return self.current_status in OUTSTANDING_REPORT_STATUSES

    @property
    def is_in_progress(self):
        return self.current_status == 'In Progress'

    @property
    def is_addressed(self):
        """Returns True if collection personnel have marked the bin as Cleaned, Collected, or Completed."""
        return self.current_status in ADDRESSED_REPORT_STATUSES

    @property
    def is_rejected(self):
        return self.current_status in REJECTED_REPORT_STATUSES

    @property
    def monitoring_state_label(self):
        """Returns 'Addressed', 'Rejected', or 'Outstanding' for monitoring."""
        if self.is_addressed:
            return 'Addressed'
        if self.is_rejected:
            return 'Rejected'
        return 'Outstanding'

    @property
    def ui_status_label(self):
        if self.current_status in ('Submitted', 'Pending', 'Pending Review'):
            return 'Pending Review'
        if self.current_status in ('Approved', 'Assigned', 'In Progress', 'Rejected'):
            return self.current_status
        return 'Completed'

    def get_status_badge(self):
        badges = {
            'Submitted': 'badge-status-pending',
            'Pending': 'badge-status-pending',
            'Pending Review': 'badge-status-pending',
            'Approved': 'badge-status-approved',
            'Assigned': 'badge-status-assigned',
            'In Progress': 'badge-status-inprogress',
            'Collected': 'badge-status-completed',
            'Cleaned': 'badge-status-collected',
            'Completed': 'badge-status-completed',
            'Rejected': 'badge-status-rejected'
        }
        return badges.get(self.current_status, 'badge-status-pending')

    def get_status_color(self):
        colors = {
            'Submitted': '#ef4444',
            'Pending': '#ef4444',
            'Pending Review': '#ef4444',
            'Approved': '#0284c7',
            'Assigned': '#6366f1',
            'In Progress': '#f59e0b',
            'Collected': '#16a34a',
            'Cleaned': '#16a34a',
            'Completed': '#16a34a',
            'Rejected': '#64748b'
        }
        return colors.get(self.current_status, '#ef4444')

    def to_geojson_feature(self, public_view=False):
        """Converts report to GeoJSON feature for shared GIS map markers."""
        props = {
            'id': self.id,
            'tracking_code': self.tracking_code,
            'title': self.title,
            'description': self.description,
            'category': self.waste_category,
            'zone_name': self.zone_name or 'Barangay Poblacion Ward 1',
            'status': self.current_status,
            'monitoring_state': self.monitoring_state_label,
            'status_color': self.get_status_color(),
            'location_description': self.location_description,
            'submitted_at': self.submission_timestamp.strftime('%b %d, %Y %I:%M %p') if self.submission_timestamp else '',
            'photo_url': f"/static/uploads/reports/{self.photo_reference}" if self.photo_reference else None,
            'proof_photo_url': f"/static/uploads/proofs/{self.collection_proof_photo}" if self.collection_proof_photo else None,
            'resolved_at': self.resolved_timestamp.strftime('%b %d, %Y %I:%M %p') if self.resolved_timestamp else None,
            'collection_notes': self.collection_notes
        }
        if not public_view:
            props['resident_name'] = self.resident.full_name if self.resident else 'Resident'
            props['assigned_to_user_id'] = self.assigned_to_user_id
            props['assigned_to_name'] = self.assigned_to.full_name if self.assigned_to else None
            props['resolved_by_name'] = self.resolved_by.full_name if self.resolved_by else None
            props['rejection_reason'] = self.rejection_reason
        return {
            'type': 'Feature',
            'geometry': {
                'type': 'Point',
                'coordinates': [self.longitude, self.latitude]
            },
            'properties': props
        }

    def __repr__(self):
        return f"<WasteReport {self.tracking_code} - {self.current_status}>"


class ReportStatusHistory(db.Model):
    """Audit trail table recording all report status transitions, actors, notes, and timestamps."""
    __tablename__ = 'report_status_history'

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey('waste_reports.id'), nullable=False, index=True)
    previous_status = db.Column(db.String(30), nullable=False)
    new_status = db.Column(db.String(30), nullable=False)
    updated_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=utcnow)
    note = db.Column(db.Text, nullable=True)

    report = db.relationship('WasteReport', back_populates='status_history', foreign_keys=[report_id])
    updated_by = db.relationship('User', back_populates='status_updates', foreign_keys=[updated_by_user_id])

    def __repr__(self):
        return f"<StatusHistory Report:{self.report_id} {self.previous_status} -> {self.new_status}>"


class Notification(db.Model):
    """In-app user notifications for new waste reports, assignments, schedule changes, and status updates."""
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    recipient_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    related_report_id = db.Column(db.Integer, db.ForeignKey('waste_reports.id'), nullable=True)
    title = db.Column(db.String(120), nullable=False)
    notification_message = db.Column(db.Text, nullable=False)
    read_status = db.Column(db.Boolean, default=False)
    created_timestamp = db.Column(db.DateTime, default=utcnow)

    recipient = db.relationship('User', back_populates='notifications', foreign_keys=[recipient_user_id])
    report = db.relationship('WasteReport', back_populates='notifications', foreign_keys=[related_report_id])

    def __repr__(self):
        return f"<Notification User:{self.recipient_user_id} Title:{self.title}>"


class CollectionZone(db.Model):
    """Designated barangay zones, puroks, streets, or collection sectors in Barangay Poblacion Ward 1."""
    __tablename__ = 'collection_zones'

    id = db.Column(db.Integer, primary_key=True)
    barangay = db.Column(db.String(80), nullable=False, default='Poblacion Ward 1', index=True)
    zone_name = db.Column(db.String(120), nullable=False, unique=True)
    streets_or_landmarks = db.Column(db.String(255), nullable=True)
    assigned_collector_name = db.Column(db.String(120), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    def __repr__(self):
        return f"<CollectionZone {self.zone_name} ({self.barangay})>"


class CollectionSchedule(db.Model):
    """
    Waste Collection Schedule Management (P1):
    - Organizes collection schedules by barangay zone, street, or designated area
    - Classifies schedules by waste type (Biodegradable, Recyclable, Residual Waste, Special Waste)
    - Tracks schedule status (On Schedule, In Progress, Completed, Delayed, Missed)
    """
    __tablename__ = 'collection_schedules'

    id = db.Column(db.Integer, primary_key=True)
    barangay = db.Column(db.String(80), nullable=False, default='Poblacion Ward 1', index=True)
    area_name = db.Column(db.String(120), nullable=False)
    waste_type = db.Column(db.String(60), nullable=False)
    collection_day = db.Column(db.String(80), nullable=False)
    collection_time = db.Column(db.String(60), nullable=True, default='07:00 AM')
    is_weekly = db.Column(db.Boolean, nullable=False, default=True)
    recurrence_days = db.Column(db.String(120), nullable=True)
    assigned_personnel = db.Column(db.String(120), nullable=True, default='Danilo Santos')
    vehicle_unit = db.Column(db.String(60), nullable=True, default='Truck MGL-01')
    status = db.Column(db.String(40), nullable=False, default='On Schedule')
    created_at = db.Column(db.DateTime, default=utcnow)

    activities = db.relationship(
        'CollectionActivity',
        back_populates='schedule',
        order_by='CollectionActivity.created_at.desc()'
    )

    def __repr__(self):
        return f"<CollectionSchedule {self.barangay} ({self.area_name}) - {self.waste_type}>"


class CollectionActivity(db.Model):
    """
    Historical log of scheduled, ongoing (In Progress), missed, delayed, and completed
    waste collection activities (P1 & P6).
    """
    __tablename__ = 'collection_activities'

    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey('collection_schedules.id'), nullable=True, index=True)
    barangay = db.Column(db.String(80), nullable=False, default='Poblacion Ward 1', index=True)
    zone_name = db.Column(db.String(120), nullable=False, index=True)
    waste_type = db.Column(db.String(60), nullable=False)
    activity_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    status = db.Column(db.String(40), nullable=False, default='Scheduled', index=True)  # Scheduled, In Progress, Completed, Missed, Delayed
    collector_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    collector_name = db.Column(db.String(120), nullable=True)
    vehicle_unit = db.Column(db.String(60), nullable=True)
    estimated_quantity = db.Column(db.String(80), nullable=True)
    disposal_destination = db.Column(db.String(140), nullable=True, default='Minglanilla Materials Recovery Facility (MRF)')
    notes = db.Column(db.Text, nullable=True)
    recorded_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)

    schedule = db.relationship('CollectionSchedule', back_populates='activities', foreign_keys=[schedule_id])
    collector = db.relationship('User', foreign_keys=[collector_user_id])
    recorded_by = db.relationship('User', foreign_keys=[recorded_by_user_id])

    def __repr__(self):
        return f"<CollectionActivity {self.zone_name} {self.activity_date} ({self.status})>"


class SmsNotificationLog(db.Model):
    """Audit log of all SMS transactions (OTP, schedule reminders/updates, report updates, announcements)."""
    __tablename__ = 'sms_notification_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey('collection_schedules.id'), nullable=True, index=True)
    report_id = db.Column(db.Integer, db.ForeignKey('waste_reports.id'), nullable=True, index=True)
    target_barangay = db.Column(db.String(80), nullable=True, index=True)
    phone_number = db.Column(db.String(20), nullable=False)
    message_type = db.Column(db.String(30), nullable=False, default='schedule_reminder')
    message_body = db.Column(db.Text, nullable=False)
    delivery_status = db.Column(db.String(40), nullable=False, default='api_key_missing')
    semaphore_message_id = db.Column(db.String(64), nullable=True)
    provider_response = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow)

    user = db.relationship('User', foreign_keys=[user_id])
    schedule = db.relationship('CollectionSchedule', foreign_keys=[schedule_id])
    report = db.relationship('WasteReport', foreign_keys=[report_id])

    def __repr__(self):
        return f"<SmsNotificationLog User:{self.user_id} Type:{self.message_type} Status:{self.delivery_status}>"


class Announcement(db.Model):
    """Waste Segregation Information, Clean-Up Drives, and Community Announcements (P7)."""
    __tablename__ = 'announcements'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(60), nullable=False, default='Community Advisory')
    content = db.Column(db.Text, nullable=False)
    event_date = db.Column(db.String(80), nullable=True)
    location = db.Column(db.String(140), nullable=True, default='Barangay Poblacion Ward 1, Minglanilla')
    created_at = db.Column(db.DateTime, default=utcnow)

    def __repr__(self):
        return f"<Announcement {self.title}>"


class UserActivityLog(db.Model):
    """General system audit log of authentication, account/role changes, and operational actions (P5)."""
    __tablename__ = 'user_activity_logs'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True, index=True)
    actor_name = db.Column(db.String(120), nullable=False, default='System')
    actor_role = db.Column(db.String(30), nullable=False, default='guest')
    action = db.Column(db.String(60), nullable=False, index=True)
    target_type = db.Column(db.String(60), nullable=True)
    target_id = db.Column(db.Integer, nullable=True)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, index=True)

    user = db.relationship('User', back_populates='activity_logs', foreign_keys=[user_id])

    def __repr__(self):
        return f"<UserActivityLog {self.actor_name} {self.action}>"
