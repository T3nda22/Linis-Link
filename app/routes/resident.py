from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import (
    db, WasteReport, Notification, User, CollectionZone,
    OUTSTANDING_REPORT_STATUSES, ADDRESSED_REPORT_STATUSES, REJECTED_REPORT_STATUSES
)
from app.forms import ReportSubmissionForm
from app.utils.security import (
    resident_required, save_uploaded_photo, record_status_change,
    notify_user, log_user_activity
)
from app.utils.geo import is_point_in_poblacion, get_nearest_landmark_label, POBLACION_LANDMARKS
from app.routes.main import _get_default_schedules

resident_bp = Blueprint('resident', __name__, url_prefix='/resident')


@resident_bp.route('/dashboard')
@login_required
@resident_required
def dashboard():
    """Resident dashboard showing submitted reports and full workflow status summary."""
    my_reports = WasteReport.query.filter_by(resident_id=current_user.id).order_by(
        WasteReport.submission_timestamp.desc()
    ).all()

    total_submitted = len(my_reports)
    pending_count = sum(1 for r in my_reports if r.current_status in ('Submitted', 'Pending', 'Pending Review', 'Approved', 'Assigned'))
    in_progress_count = sum(1 for r in my_reports if r.current_status == 'In Progress')
    outstanding_count = sum(1 for r in my_reports if r.is_outstanding)
    collected_count = sum(1 for r in my_reports if r.current_status == 'Collected')
    cleaned_count = sum(1 for r in my_reports if r.current_status == 'Cleaned')
    addressed_count = sum(1 for r in my_reports if r.is_addressed)
    rejected_count = sum(1 for r in my_reports if r.is_rejected)
    schedules = _get_default_schedules()

    notifications = Notification.query.filter_by(
        recipient_user_id=current_user.id
    ).order_by(Notification.created_timestamp.desc()).limit(5).all()

    return render_template(
        'resident/dashboard.html',
        reports=my_reports[:5],
        total_submitted=total_submitted,
        pending_count=pending_count,
        in_progress_count=in_progress_count,
        completed_count=addressed_count,
        outstanding_count=outstanding_count,
        collected_count=collected_count,
        cleaned_count=cleaned_count,
        addressed_count=addressed_count,
        rejected_count=rejected_count,
        schedules=schedules[:5],
        notifications=notifications
    )


@resident_bp.route('/report/new', methods=['GET', 'POST'])
@login_required
@resident_required
def new_report():
    """
    Allows residents to pinpoint on a GIS map the location of garbage bins that are full
    and in need of cleaning or collection, recording location, photo, description, time submitted, and status.
    Submits into 'Pending Review' for Barangay Officer / Administrator verification & collector assignment.
    """
    form = ReportSubmissionForm()
    zones = CollectionZone.query.filter_by(is_active=True).order_by(CollectionZone.zone_name.asc()).all()

    if form.validate_on_submit():
        lat = float(form.latitude.data)
        lng = float(form.longitude.data)

        if not is_point_in_poblacion(lat, lng):
            flash(
                'Submission failed: The pinpointed location is outside Barangay Poblacion Ward 1, Minglanilla. '
                'Please select a location inside the highlighted boundary on the map.',
                'danger'
            )
            return render_template('resident/new_report.html', form=form, landmarks=POBLACION_LANDMARKS, zones=zones)

        photo_filename = None
        if form.photo.data and getattr(form.photo.data, 'filename', ''):
            try:
                photo_filename = save_uploaded_photo(form.photo.data, subfolder='reports')
            except ValueError as e:
                flash(str(e), 'danger')
                return render_template('resident/new_report.html', form=form, landmarks=POBLACION_LANDMARKS, zones=zones)

        category_text = (form.waste_category.data or '').strip() or 'Full Garbage Bin'
        title_text = (form.title.data or '').strip() or category_text
        location_text = (form.location_description.data or '').strip() or get_nearest_landmark_label(lat, lng)
        zone_text = (form.zone_name.data or '').strip() or _infer_zone_from_location(location_text)
        description_text = (form.description.data or '').strip() or (
            f"Pinpointed {category_text.lower()} at {location_text} ({lat:.6f}, {lng:.6f})."
        )

        report = WasteReport(
            tracking_code=WasteReport.generate_tracking_code(),
            resident_id=current_user.id,
            title=title_text,
            description=description_text,
            waste_category=category_text,
            zone_name=zone_text,
            latitude=lat,
            longitude=lng,
            location_description=location_text,
            photo_reference=photo_filename,
            current_status='Pending Review'
        )
        db.session.add(report)
        db.session.flush()

        # Record initial submission in status history
        record_status_change(
            report=report,
            new_status='Pending Review',
            updated_by_user_id=current_user.id,
            note='Resident pinpointed full garbage bin on the GIS map and submitted report for officer review.'
        )

        # Notify Barangay Officers & System Administrators to review, verify, and assign a collector
        reviewers = User.query.filter(
            User.role.in_(['officer', 'admin']),
            User.account_status == 'active'
        ).all()
        for staff in reviewers:
            notify_user(
                recipient_id=staff.id,
                title='New Waste Report Pending Review',
                message=f'Report {report.tracking_code} ({report.waste_category}) was pinpointed at {report.location_description} and awaits review/assignment.',
                report_id=report.id
            )

        log_user_activity(
            'report_submitted',
            f'Submitted report {report.tracking_code} ({report.waste_category}) at {report.location_description}.',
            target_type='WasteReport',
            target_id=report.id
        )

        db.session.commit()

        flash(
            f'Waste report {report.tracking_code} submitted (Pending Review)! '
            'The Barangay Waste Management Officer has been notified to review and assign collection personnel.',
            'success'
        )
        return redirect(url_for('resident.track_report', report_id=report.id))

    return render_template('resident/new_report.html', form=form, landmarks=POBLACION_LANDMARKS, zones=zones)


def _infer_zone_from_location(location_text: str) -> str:
    lower = (location_text or '').lower()
    if 'market' in lower:
        return 'Zone 2 — Minglanilla Public Market Sector'
    if 'highway' in lower:
        return 'Zone 3 — National Highway Junction & Puroks'
    if 'coastal' in lower:
        return 'Zone 4 — Lower Coastal Purok'
    if 'caballero' in lower or 'barangay hall' in lower:
        return 'Zone 1 — Barangay Hall & Caballero St.'
    return 'Barangay Poblacion Ward 1'


@resident_bp.route('/reports')
@login_required
@resident_required
def my_reports():
    """List of all reports submitted by the logged-in resident with Outstanding, Addressed, and Rejected filters."""
    status_filter = request.args.get('status', 'all')
    query = WasteReport.query.filter_by(resident_id=current_user.id)

    if status_filter == 'outstanding':
        query = query.filter(WasteReport.current_status.in_(OUTSTANDING_REPORT_STATUSES))
    elif status_filter == 'addressed':
        query = query.filter(WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES))
    elif status_filter == 'rejected':
        query = query.filter(WasteReport.current_status.in_(REJECTED_REPORT_STATUSES))

    reports = query.order_by(WasteReport.submission_timestamp.desc()).all()
    return render_template('resident/my_reports.html', reports=reports, current_filter=status_filter)


@resident_bp.route('/report/<int:report_id>')
@login_required
@resident_required
def track_report(report_id):
    """Detailed view of a resident's own report showing location marker, photo, assignment, and status history."""
    report = WasteReport.query.filter_by(id=report_id, resident_id=current_user.id).first_or_404()
    return render_template('resident/track_report.html', report=report)


@resident_bp.route('/notifications')
@login_required
@resident_required
def notifications():
    """In-app notifications feed for resident status updates."""
    notifs = Notification.query.filter_by(recipient_user_id=current_user.id).order_by(
        Notification.created_timestamp.desc()
    ).all()

    for n in notifs:
        n.read_status = True
    db.session.commit()

    return render_template('resident/notifications.html', notifications=notifs)
