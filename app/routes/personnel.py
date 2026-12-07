from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import (
    db, WasteReport, User, utcnow,
    OUTSTANDING_REPORT_STATUSES, ADDRESSED_REPORT_STATUSES
)
from app.forms import PersonnelMarkReportForm
from app.utils.security import (
    personnel_required, save_uploaded_photo, record_status_change,
    notify_user, log_user_activity, is_safe_redirect_url
)
from app.utils.geo import POBLACION_LANDMARKS
from app.utils.sms import sendReportNotification
from app.routes.main import _get_default_schedules

personnel_bp = Blueprint('personnel', __name__, url_prefix='/personnel')

# Collectors only act on reports that have passed Officer review/approval/assignment
COLLECTOR_ACTIONABLE_STATUSES = ('Approved', 'Assigned', 'In Progress')
COLLECTOR_VISIBLE_STATUSES = ('Approved', 'Assigned', 'In Progress', 'Collected', 'Cleaned', 'Completed')


@personnel_bp.route('/dashboard')
@login_required
@personnel_required
def dashboard():
    """
    Garbage Collection Personnel Dashboard:
    - Displays Officer-approved/assigned tasks (unreviewed Pending Review & Rejected reports stay with Officers)
    - Highlights tasks explicitly assigned to this collector first
    - Allows personnel to mark approved/assigned bins as In Progress, Cleaned, or Collected
    """
    all_reports = WasteReport.query.filter(
        WasteReport.current_status.in_(COLLECTOR_VISIBLE_STATUSES)
    ).order_by(WasteReport.submission_timestamp.desc()).all()

    assigned_to_me = [r for r in all_reports if r.assigned_to_user_id == current_user.id and r.is_outstanding]
    total_reports = len(all_reports)
    assigned_count = len(assigned_to_me)
    pending_count = sum(1 for r in all_reports if r.current_status in ('Approved', 'Assigned'))
    in_progress_count = sum(1 for r in all_reports if r.current_status == 'In Progress')
    outstanding_count = sum(1 for r in all_reports if r.is_outstanding)
    collected_count = sum(1 for r in all_reports if r.current_status == 'Collected')
    cleaned_count = sum(1 for r in all_reports if r.current_status == 'Cleaned')
    addressed_count = sum(1 for r in all_reports if r.is_addressed)

    # Prioritize tasks assigned to this collector, followed by other approved unassigned ward reports
    other_outstanding = [
        r for r in all_reports
        if r.is_outstanding and r.assigned_to_user_id != current_user.id and r.assigned_to_user_id is None
    ]
    outstanding_reports = assigned_to_me + other_outstanding
    recently_addressed = [r for r in all_reports if r.is_addressed][:5]
    schedules = _get_default_schedules()

    return render_template(
        'personnel/dashboard.html',
        total_reports=total_reports,
        assigned_count=assigned_count,
        assigned_to_me=assigned_to_me,
        pending_count=pending_count,
        in_progress_count=in_progress_count,
        completed_count=addressed_count,
        outstanding_count=outstanding_count,
        collected_count=collected_count,
        cleaned_count=cleaned_count,
        addressed_count=addressed_count,
        outstanding_reports=outstanding_reports,
        recently_addressed=recently_addressed,
        schedules=schedules[:5],
        landmarks=POBLACION_LANDMARKS
    )


@personnel_bp.route('/map')
@login_required
@personnel_required
def route_map():
    """
    Full-screen Shared GIS Map for Garbage Collection Personnel.
    Displays Officer-approved/assigned bins as markers on the shared GIS map.
    """
    status_filter = request.args.get('status', 'all')
    query = WasteReport.query.filter(WasteReport.current_status.in_(COLLECTOR_VISIBLE_STATUSES))

    if status_filter == 'AssignedToMe':
        query = query.filter(
            WasteReport.assigned_to_user_id == current_user.id,
            WasteReport.current_status.in_(COLLECTOR_ACTIONABLE_STATUSES)
        )
    elif status_filter == 'Outstanding':
        query = query.filter(WasteReport.current_status.in_(COLLECTOR_ACTIONABLE_STATUSES))
    elif status_filter == 'Addressed':
        query = query.filter(WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES))
    elif status_filter in COLLECTOR_VISIBLE_STATUSES:
        query = query.filter_by(current_status=status_filter)

    reports = query.order_by(WasteReport.submission_timestamp.desc()).all()
    outstanding_reports = [r for r in reports if r.is_outstanding]

    return render_template(
        'personnel/route_map.html',
        reports=reports,
        outstanding_reports=outstanding_reports,
        current_status=status_filter,
        landmarks=POBLACION_LANDMARKS
    )


@personnel_bp.route('/tasks')
@personnel_bp.route('/reports')
@login_required
@personnel_required
def tasks():
    """List of Officer-approved/assigned waste reports with Assigned-to-Me, Outstanding, In Progress, and Addressed filters."""
    status_filter = request.args.get('status', 'Outstanding')
    query = WasteReport.query.filter(WasteReport.current_status.in_(COLLECTOR_VISIBLE_STATUSES))

    if status_filter == 'AssignedToMe':
        query = query.filter(
            WasteReport.assigned_to_user_id == current_user.id,
            WasteReport.current_status.in_(COLLECTOR_ACTIONABLE_STATUSES)
        )
    elif status_filter == 'Outstanding':
        query = query.filter(WasteReport.current_status.in_(COLLECTOR_ACTIONABLE_STATUSES))
    elif status_filter == 'Addressed':
        query = query.filter(WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES))
    elif status_filter in COLLECTOR_VISIBLE_STATUSES:
        query = query.filter_by(current_status=status_filter)

    reports = query.order_by(WasteReport.submission_timestamp.desc()).all()
    my_assigned_count = WasteReport.query.filter(
        WasteReport.assigned_to_user_id == current_user.id,
        WasteReport.current_status.in_(COLLECTOR_ACTIONABLE_STATUSES)
    ).count()
    return render_template(
        'personnel/tasks.html',
        reports=reports,
        current_filter=status_filter,
        my_assigned_count=my_assigned_count
    )


def _check_collector_can_update(report):
    """
    Enforces the Officer-review workflow gate and collector assignment ownership:
    1. Report cannot be Rejected or still awaiting Officer review (Pending Review/Pending/Submitted).
    2. If assigned to a specific collector, only that collector can update it.
    """
    if report.is_rejected:
        return False, 'Rejected reports cannot be marked as collected or cleaned.'
    if report.current_status not in COLLECTOR_VISIBLE_STATUSES:
        return False, (
            f'Report {report.tracking_code} is still "{report.current_status}" and must be '
            'reviewed and approved/assigned by a Waste Management Officer first.'
        )
    if report.assigned_to_user_id and report.assigned_to_user_id != current_user.id:
        assignee_name = report.assigned_to.full_name if report.assigned_to else 'another collector'
        return False, f'Report {report.tracking_code} is assigned to {assignee_name}.'
    return True, None


@personnel_bp.route('/report/<int:report_id>', methods=['GET', 'POST'])
@personnel_bp.route('/task/<int:report_id>', methods=['GET', 'POST'])
@login_required
@personnel_required
def task_detail(report_id):
    """
    Detailed view of a reported garbage bin for Garbage Collection Personnel:
    - Shows exact GIS coordinates & marker, resident photo, assignment, and time submitted
    - Allows assigned personnel to mark approved/assigned bins as 'In Progress', 'Collected', or 'Cleaned'
    """
    report = db.get_or_404(WasteReport, report_id)
    form = PersonnelMarkReportForm()

    if form.validate_on_submit():
        allowed, err_msg = _check_collector_can_update(report)
        if not allowed:
            flash(err_msg, 'warning')
            return redirect(url_for('personnel.task_detail', report_id=report.id))

        new_status = form.resolution_status.data
        notes = form.collection_notes.data.strip() if form.collection_notes.data else None

        if form.proof_photo.data and getattr(form.proof_photo.data, 'filename', ''):
            try:
                proof_photo_name = save_uploaded_photo(form.proof_photo.data, subfolder='proofs')
                report.collection_proof_photo = proof_photo_name
            except ValueError as e:
                flash(str(e), 'danger')
                return render_template('personnel/task_detail.html', report=report, form=form)

        if not report.assigned_to_user_id:
            report.assigned_to_user_id = current_user.id
            report.assigned_at = utcnow()

        if new_status in ADDRESSED_REPORT_STATUSES:
            report.resolved_by_user_id = current_user.id
            report.resolved_timestamp = utcnow()

        if notes:
            report.collection_notes = notes

        action_note = notes or f"Reported garbage bin marked as {new_status} by {current_user.full_name}."
        if report.collection_proof_photo:
            action_note += " (Photo attached)"

        record_status_change(
            report=report,
            new_status=new_status,
            updated_by_user_id=current_user.id,
            note=action_note
        )

        notify_user(
            recipient_id=report.resident_id,
            title=f'Reported Bin Marked as {new_status}',
            message=(
                f'Garbage collection personnel ({current_user.full_name}) marked your report '
                f'{report.tracking_code} at {report.location_description} as {new_status}.'
            ),
            report_id=report.id
        )

        supervisors = User.query.filter(
            User.role.in_(['officer', 'admin']),
            User.account_status == 'active'
        ).all()
        for sup in supervisors:
            notify_user(
                recipient_id=sup.id,
                title=f'Report Updated ({new_status}): {report.tracking_code}',
                message=(
                    f'Personnel {current_user.full_name} marked report {report.tracking_code} '
                    f'at {report.location_description} as {new_status}.'
                ),
                report_id=report.id
            )

        log_user_activity(
            'report_status_update',
            f'Collector {current_user.full_name} updated {report.tracking_code} to {new_status}.',
            target_type='WasteReport',
            target_id=report.id
        )

        db.session.commit()
        sendReportNotification(report, new_status=new_status)
        flash(
            f'Report {report.tracking_code} has been marked as {new_status}! '
            'The GIS map, monitoring dashboard, and resident notification have been updated.',
            'success'
        )
        return redirect(url_for('personnel.task_detail', report_id=report.id))

    return render_template('personnel/task_detail.html', report=report, form=form)


@personnel_bp.route('/report/<int:report_id>/quick-mark', methods=['POST'])
@login_required
@personnel_required
def quick_mark_report(report_id):
    """
    Quick 1-click action allowing assigned Garbage Collection Personnel to mark an
    Officer-approved/assigned bin as 'In Progress', 'Collected', or 'Cleaned'.
    """
    report = db.get_or_404(WasteReport, report_id)
    allowed, err_msg = _check_collector_can_update(report)
    if not allowed:
        flash(err_msg, 'warning')
        return redirect(url_for('personnel.dashboard'))

    new_status = request.form.get('status', 'Collected')
    if new_status not in ('In Progress', 'Collected', 'Cleaned'):
        new_status = 'Collected'

    if not report.assigned_to_user_id:
        report.assigned_to_user_id = current_user.id
        report.assigned_at = utcnow()

    if new_status in ADDRESSED_REPORT_STATUSES:
        report.resolved_by_user_id = current_user.id
        report.resolved_timestamp = utcnow()

    if not report.collection_notes:
        report.collection_notes = f"Marked as {new_status} by {current_user.full_name}."

    record_status_change(
        report=report,
        new_status=new_status,
        updated_by_user_id=current_user.id,
        note=f"Reported garbage bin marked as {new_status} by garbage collection personnel ({current_user.full_name})."
    )

    notify_user(
        recipient_id=report.resident_id,
        title=f'Reported Bin Marked as {new_status}',
        message=(
            f'Garbage collection personnel ({current_user.full_name}) marked your report '
            f'{report.tracking_code} at {report.location_description} as {new_status}.'
        ),
        report_id=report.id
    )

    supervisors = User.query.filter(
        User.role.in_(['officer', 'admin']),
        User.account_status == 'active'
    ).all()
    for sup in supervisors:
        notify_user(
            recipient_id=sup.id,
            title=f'Report Updated ({new_status}): {report.tracking_code}',
            message=(
                f'Personnel {current_user.full_name} marked report {report.tracking_code} '
                f'at {report.location_description} as {new_status}.'
            ),
            report_id=report.id
        )

    log_user_activity(
        'report_status_update',
        f'Collector {current_user.full_name} quick-marked {report.tracking_code} as {new_status}.',
        target_type='WasteReport',
        target_id=report.id
    )

    db.session.commit()
    sendReportNotification(report, new_status=new_status)
    flash(f'Report {report.tracking_code} marked as {new_status}!', 'success')

    next_url = request.form.get('next')
    if is_safe_redirect_url(next_url):
        return redirect(next_url)
    return redirect(url_for('personnel.dashboard'))
