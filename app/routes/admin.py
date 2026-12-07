from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import (
    db, User, WasteReport, ReportStatusHistory, CollectionSchedule,
    CollectionActivity, SmsNotificationLog, Announcement, UserActivityLog,
    OUTSTANDING_REPORT_STATUSES, ADDRESSED_REPORT_STATUSES, REJECTED_REPORT_STATUSES
)
from app.forms import CreatePersonnelForm, MINGLANILLA_BARANGAYS
from app.utils.security import (
    admin_required, operations_required, record_status_change,
    notify_user, log_user_activity
)
from app.utils.geo import POBLACION_LANDMARKS
from app.utils.sms import (
    normalize_ph_phone,
    is_sms_gateway_configured,
    get_sms_provider,
    get_sms_sender_name,
    places_match,
    sendAnnouncement,
    sendScheduleReminder,
    sendScheduleUpdate,
    sendReportNotification,
    verifySemaphoreConnection
)
from app.routes.main import _get_default_schedules

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

VALID_OFFICER_STATUSES = {
    'Pending Review', 'Pending', 'Approved', 'Assigned',
    'In Progress', 'Collected', 'Cleaned', 'Completed', 'Rejected'
}


@admin_bp.route('/dashboard')
@login_required
@operations_required
def dashboard():
    """
    Operations & Monitoring Dashboard (Barangay Waste Management Officer & System Administrator):
    - Displays real totals for residents, reports (pending/in-progress/addressed/rejected), and collection activities
    - Views all resident-submitted reports as markers on the shared GIS map
    """
    total_reports = WasteReport.query.count()
    pending_review_count = WasteReport.query.filter(
        WasteReport.current_status.in_(['Submitted', 'Pending', 'Pending Review'])
    ).count()
    approved_assigned_count = WasteReport.query.filter(
        WasteReport.current_status.in_(['Approved', 'Assigned'])
    ).count()
    in_progress_count = WasteReport.query.filter_by(current_status='In Progress').count()
    outstanding_count = WasteReport.query.filter(
        WasteReport.current_status.in_(OUTSTANDING_REPORT_STATUSES)
    ).count()
    collected_count = WasteReport.query.filter_by(current_status='Collected').count()
    cleaned_count = WasteReport.query.filter_by(current_status='Cleaned').count()
    addressed_count = WasteReport.query.filter(
        WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES)
    ).count()
    rejected_count = WasteReport.query.filter(
        WasteReport.current_status.in_(REJECTED_REPORT_STATUSES)
    ).count()

    total_residents = User.query.filter_by(role='resident', is_guest=False).count()
    total_collectors = User.query.filter_by(role='personnel', account_status='active').count()
    total_activities = CollectionActivity.query.count()
    missed_activities = CollectionActivity.query.filter_by(status='Missed').count()

    non_rejected = max(0, total_reports - rejected_count)
    resolution_rate = round((addressed_count / non_rejected) * 100, 1) if non_rejected > 0 else 0.0

    recent_reports = WasteReport.query.order_by(
        WasteReport.submission_timestamp.desc()
    ).limit(6).all()

    outstanding_reports = WasteReport.query.filter(
        WasteReport.current_status.in_(OUTSTANDING_REPORT_STATUSES)
    ).order_by(WasteReport.submission_timestamp.desc()).limit(8).all()

    addressed_reports = WasteReport.query.filter(
        WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES)
    ).order_by(WasteReport.last_updated_timestamp.desc()).limit(8).all()

    personnel_users = User.query.filter_by(role='personnel', account_status='active').all()
    schedules = _get_default_schedules()

    sms_total_count = SmsNotificationLog.query.count()
    sms_sent_count = SmsNotificationLog.query.filter(
        SmsNotificationLog.delivery_status.in_(['sent', 'api_accepted'])
    ).count()
    sms_failed_count = SmsNotificationLog.query.filter(
        ~SmsNotificationLog.delivery_status.in_(['sent', 'api_accepted'])
    ).count()
    recent_sms_logs = SmsNotificationLog.query.order_by(
        SmsNotificationLog.created_at.desc()
    ).limit(6).all()

    verified_residents = User.query.filter_by(
        role='resident',
        account_status='active',
        is_phone_verified=True
    ).all()
    barangay_recipient_counts = {'All Barangays': len(verified_residents)}
    for b_code, _ in MINGLANILLA_BARANGAYS:
        barangay_recipient_counts[b_code] = sum(
            1 for r in verified_residents if places_match(r.barangay, b_code)
        )

    return render_template(
        'admin/dashboard.html',
        total_reports=total_reports,
        total_residents=total_residents,
        total_collectors=total_collectors,
        total_activities=total_activities,
        missed_activities=missed_activities,
        pending_count=pending_review_count,
        approved_assigned_count=approved_assigned_count,
        in_progress_count=in_progress_count,
        completed_count=addressed_count,
        outstanding_count=outstanding_count,
        collected_count=collected_count,
        cleaned_count=cleaned_count,
        addressed_count=addressed_count,
        rejected_count=rejected_count,
        resolution_rate=resolution_rate,
        recent_reports=recent_reports,
        outstanding_reports=outstanding_reports,
        addressed_reports=addressed_reports,
        personnel_users=personnel_users,
        schedules=schedules[:5],
        landmarks=POBLACION_LANDMARKS,
        sms_total_count=sms_total_count,
        sms_sent_count=sms_sent_count,
        sms_failed_count=sms_failed_count,
        recent_sms_logs=recent_sms_logs,
        gateway_configured=is_sms_gateway_configured(),
        barangay_choices=MINGLANILLA_BARANGAYS,
        barangay_recipient_counts=barangay_recipient_counts
    )


@admin_bp.route('/map')
@login_required
@operations_required
def centralized_map():
    """Full-screen GIS-based map for Officers & Administrators to monitor Outstanding vs. Addressed reports."""
    status_filter = request.args.get('status', 'all')
    category_filter = request.args.get('category', 'all')

    query = WasteReport.query
    if status_filter == 'Outstanding':
        query = query.filter(WasteReport.current_status.in_(OUTSTANDING_REPORT_STATUSES))
    elif status_filter == 'Addressed':
        query = query.filter(WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES))
    elif status_filter == 'Rejected':
        query = query.filter(WasteReport.current_status.in_(REJECTED_REPORT_STATUSES))
    elif status_filter != 'all':
        query = query.filter_by(current_status=status_filter)

    if category_filter != 'all':
        query = query.filter_by(waste_category=category_filter)

    reports = query.order_by(WasteReport.submission_timestamp.desc()).all()
    categories = [
        'Full Garbage Bin', 'Overflowing Bin', 'Uncollected Garbage',
        'Bins Needing Cleaning', 'Scattered Waste', 'Other Waste Concern'
    ]

    return render_template(
        'admin/centralized_map.html',
        reports=reports,
        current_status=status_filter,
        current_category=category_filter,
        categories=categories,
        landmarks=POBLACION_LANDMARKS
    )


@admin_bp.route('/reports')
@login_required
@operations_required
def reports():
    """Master monitoring table allowing Officers & Administrators to review, filter, and assign concerns."""
    status = request.args.get('status', '')
    category = request.args.get('category', '')
    personnel_id = request.args.get('personnel_id', '').strip()
    search = request.args.get('search', '').strip()

    query = WasteReport.query

    if status == 'Outstanding':
        query = query.filter(WasteReport.current_status.in_(OUTSTANDING_REPORT_STATUSES))
    elif status == 'Addressed':
        query = query.filter(WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES))
    elif status == 'Rejected':
        query = query.filter(WasteReport.current_status.in_(REJECTED_REPORT_STATUSES))
    elif status:
        query = query.filter(WasteReport.current_status == status)

    if category:
        query = query.filter(WasteReport.waste_category == category)

    if search:
        query = query.filter(
            (WasteReport.tracking_code.ilike(f'%{search}%')) |
            (WasteReport.title.ilike(f'%{search}%')) |
            (WasteReport.location_description.ilike(f'%{search}%')) |
            (WasteReport.zone_name.ilike(f'%{search}%'))
        )

    if personnel_id:
        try:
            pid_int = int(personnel_id)
            query = query.filter(
                (WasteReport.assigned_to_user_id == pid_int) |
                (WasteReport.resolved_by_user_id == pid_int)
            )
        except ValueError:
            flash('Invalid personnel filter ignored.', 'warning')
            personnel_id = ''

    all_reports = query.order_by(WasteReport.submission_timestamp.desc()).all()
    personnel_list = User.query.filter_by(role='personnel').all()
    categories = [
        'Full Garbage Bin', 'Overflowing Bin', 'Uncollected Garbage',
        'Bins Needing Cleaning', 'Scattered Waste', 'Other Waste Concern'
    ]

    return render_template(
        'admin/reports.html',
        reports=all_reports,
        personnel_list=personnel_list,
        categories=categories,
        selected_status=status,
        selected_category=category,
        selected_personnel=personnel_id,
        search_query=search
    )


@admin_bp.route('/report/<int:report_id>')
@login_required
@operations_required
def report_detail(report_id):
    """Detailed review, assignment, and monitoring view for Officers & Administrators."""
    report = WasteReport.query.get_or_404(report_id)
    personnel_list = User.query.filter_by(role='personnel', account_status='active').all()
    return render_template('admin/report_detail.html', report=report, personnel_list=personnel_list)


@admin_bp.route('/report/<int:report_id>/update-status', methods=['POST'])
@login_required
@operations_required
def update_report_status(report_id):
    """
    Officer / Administrator review, verification, approval/rejection, and collector assignment.
    Properly separates `assigned_to_user_id` from `resolved_by_user_id` and notifies the assigned collector.
    """
    report = WasteReport.query.get_or_404(report_id)
    requested_status = request.form.get('status', report.current_status).strip()
    if requested_status not in VALID_OFFICER_STATUSES:
        flash('Invalid report status selected.', 'danger')
        return redirect(url_for('admin.report_detail', report_id=report.id))

    assigned_id_raw = (request.form.get('personnel_id') or '').strip()
    note = (request.form.get('note') or '').strip()
    rejection_reason = (request.form.get('rejection_reason') or '').strip()

    assigned_collector = None
    if assigned_id_raw:
        try:
            assigned_pid = int(assigned_id_raw)
        except ValueError:
            flash('Invalid collector selected.', 'danger')
            return redirect(url_for('admin.report_detail', report_id=report.id))
        assigned_collector = User.query.filter_by(id=assigned_pid, role='personnel', account_status='active').first()
        if not assigned_collector:
            flash('Selected collector account was not found or is inactive.', 'danger')
            return redirect(url_for('admin.report_detail', report_id=report.id))

    new_status = requested_status

    # Record reviewer metadata whenever an officer/admin reviews, approves, assigns, or rejects
    if new_status in ('Approved', 'Assigned', 'Rejected') or assigned_collector:
        report.reviewed_by_user_id = current_user.id
        report.reviewed_at = datetime.utcnow()

    # If rejecting, require or record rejection reason
    if new_status == 'Rejected':
        report.rejection_reason = rejection_reason or note or 'Report did not meet verification criteria.'
    else:
        if rejection_reason:
            report.rejection_reason = None

    # Handle collector assignment distinctly from resolution
    newly_assigned = False
    if assigned_collector:
        if report.assigned_to_user_id != assigned_collector.id:
            newly_assigned = True
        report.assigned_to_user_id = assigned_collector.id
        report.assigned_at = datetime.utcnow()
        # Automatically advance Pending Review / Pending / Approved to Assigned when a collector is chosen
        if new_status in ('Submitted', 'Pending', 'Pending Review', 'Approved'):
            new_status = 'Assigned'

    # Only set resolved_by / resolved_timestamp when actually addressed
    if new_status in ADDRESSED_REPORT_STATUSES:
        if not report.resolved_by_user_id:
            report.resolved_by_user_id = report.assigned_to_user_id or current_user.id
        report.resolved_timestamp = datetime.utcnow()

    if note:
        report.collection_notes = note

    history_note = note
    if not history_note:
        if new_status == 'Rejected':
            history_note = f"{current_user.role_display_name} ({current_user.full_name}) rejected report: {report.rejection_reason}"
        elif assigned_collector and new_status == 'Assigned':
            history_note = f"{current_user.role_display_name} ({current_user.full_name}) verified and assigned report to {assigned_collector.full_name}."
        else:
            history_note = f"{current_user.role_display_name} ({current_user.full_name}) updated status to {new_status}."

    record_status_change(
        report=report,
        new_status=new_status,
        updated_by_user_id=current_user.id,
        note=history_note
    )

    # Notify resident
    notify_user(
        recipient_id=report.resident_id,
        title=f"Report Status Updated: {new_status} ({report.tracking_code})",
        message=f"Your waste report at {report.location_description} is now '{new_status}'."
                + (f" Reason: {report.rejection_reason}" if new_status == 'Rejected' and report.rejection_reason else ""),
        report_id=report.id
    )

    # Notify assigned collector whenever newly assigned
    if newly_assigned and assigned_collector:
        notify_user(
            recipient_id=assigned_collector.id,
            title=f"New Collection Task Assigned: {report.tracking_code}",
            message=(
                f"{current_user.full_name} assigned you to {report.waste_category} at "
                f"{report.location_description}. Please collect and update status."
            ),
            report_id=report.id
        )

    log_user_activity(
        'report_assign' if newly_assigned else 'report_review',
        history_note,
        target_type='WasteReport',
        target_id=report.id
    )

    db.session.commit()
    sendReportNotification(report, new_status=new_status)
    flash(
        f'Report {report.tracking_code} updated to {new_status}'
        + (f' and assigned to {assigned_collector.full_name}.' if assigned_collector else '.'),
        'success'
    )
    return redirect(url_for('admin.report_detail', report_id=report.id))


@admin_bp.route('/users', methods=['GET', 'POST'])
@login_required
@admin_required
def users():
    """
    System Administrator ONLY — User & Role Management (P5):
    - View all accounts across all 4 roles
    - Register new staff accounts (Collector, Waste Management Officer, or System Admin)
    - Change user roles and activate/suspend accounts
    """
    form = CreatePersonnelForm()

    if form.validate_on_submit():
        normalized_phone = normalize_ph_phone(form.phone_number.data)
        area = form.assigned_area.data or 'Poblacion Ward 1'
        chosen_role = form.role.data if form.role.data in ('personnel', 'officer', 'admin') else 'personnel'
        new_staff = User(
            full_name=form.full_name.data.strip(),
            email=form.email.data.strip().lower(),
            username=form.username.data.strip(),
            phone_number=normalized_phone,
            barangay=area,
            assigned_area=area,
            is_phone_verified=True,
            role=chosen_role,
            account_status='active'
        )
        new_staff.set_password(form.password.data)
        db.session.add(new_staff)
        db.session.flush()
        log_user_activity(
            'user_create',
            f'Created {new_staff.role_display_name} account for {new_staff.full_name} (@{new_staff.username}).',
            target_type='User',
            target_id=new_staff.id
        )
        db.session.commit()
        flash(f'{new_staff.role_display_name} account for {new_staff.full_name} ({normalized_phone}) created!', 'success')
        return redirect(url_for('admin.users'))

    all_users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=all_users, form=form)


@admin_bp.route('/user/<int:user_id>/role', methods=['POST'])
@login_required
@admin_required
def update_user_role(user_id):
    """System Administrator ONLY: Updates a user's assigned role."""
    if user_id == current_user.id:
        flash('You cannot change your own System Administrator role.', 'warning')
        return redirect(url_for('admin.users'))

    target_user = User.query.get_or_404(user_id)
    new_role = (request.form.get('role') or '').strip().lower()
    if new_role not in ('resident', 'personnel', 'officer', 'admin'):
        flash('Invalid role specified.', 'danger')
        return redirect(url_for('admin.users'))

    old_role = target_user.role
    target_user.role = new_role
    log_user_activity(
        'user_role_change',
        f'Changed role of {target_user.username} from {old_role} to {new_role}.',
        target_type='User',
        target_id=target_user.id
    )
    db.session.commit()
    flash(f'Updated role for {target_user.full_name} to {target_user.role_display_name}.', 'success')
    return redirect(url_for('admin.users'))


@admin_bp.route('/user/<int:user_id>/toggle-status', methods=['POST'])
@login_required
@admin_required
def toggle_user_status(user_id):
    """System Administrator ONLY: Activates or suspends a user account."""
    if user_id == current_user.id:
        flash('You cannot deactivate your own administrative account.', 'warning')
        return redirect(url_for('admin.users'))

    target_user = User.query.get_or_404(user_id)
    if target_user.account_status == 'active':
        target_user.account_status = 'suspended'
        flash(f'Account for {target_user.full_name} has been suspended.', 'warning')
    else:
        target_user.account_status = 'active'
        flash(f'Account for {target_user.full_name} has been activated.', 'success')

    log_user_activity(
        'user_status_toggle',
        f'Set account status of {target_user.username} to {target_user.account_status}.',
        target_type='User',
        target_id=target_user.id
    )
    db.session.commit()
    return redirect(url_for('admin.users'))


@admin_bp.route('/audit-log')
@login_required
@operations_required
def audit_log():
    """
    Operational Status Audit Log (accessible to Officer & System Admin)
    + General User Activity Log (visible to System Admin).
    """
    history_records = ReportStatusHistory.query.order_by(
        ReportStatusHistory.timestamp.desc()
    ).limit(100).all()

    activity_logs = []
    if current_user.is_admin:
        activity_logs = UserActivityLog.query.order_by(
            UserActivityLog.created_at.desc()
        ).limit(100).all()

    return render_template(
        'admin/audit_log.html',
        history_records=history_records,
        activity_logs=activity_logs
    )


@admin_bp.route('/sms', methods=['GET', 'POST'])
@login_required
@operations_required
def sms_management():
    """SMS Management Console for Barangay Officers & System Administrators."""
    provider_label = get_sms_provider().upper()

    if request.method == 'POST':
        action = request.form.get('action', 'send_announcement')

        if action == 'send_announcement':
            title = request.form.get('title', '').strip()
            content = request.form.get('content', '').strip()
            target_barangay = request.form.get('target_barangay', 'Poblacion Ward 1').strip() or 'Poblacion Ward 1'
            confirmed = request.form.get('confirm_recipient_group') == '1'

            if not title or not content:
                flash('Please provide both an announcement title and SMS message content.', 'danger')
                return redirect(url_for('admin.sms_management'))

            if not confirmed:
                flash('Please confirm the target recipient group before sending a bulk SMS announcement.', 'warning')
                return redirect(url_for('admin.sms_management'))

            ann = Announcement(
                title=title,
                category='SMS Barangay Advisory',
                content=content,
                event_date='Immediate Advisory',
                location=f"Barangay {target_barangay}, Minglanilla"
            )
            db.session.add(ann)
            log_user_activity(
                'sms_announcement_sent',
                f'Broadcast SMS announcement "{title}" to {target_barangay}.',
                target_type='Announcement'
            )
            db.session.commit()

            res = sendAnnouncement(title=title, content=content, target_barangay=target_barangay)
            if res['sent_count'] > 0:
                flash(
                    f"{provider_label} SMS Announcement dispatched to {res['sent_count']} verified resident(s) in {target_barangay}!",
                    'success'
                )
            elif res['matched_residents'] == 0:
                flash(f"No verified residents are currently registered in {target_barangay}.", 'warning')
            elif res['skipped_count'] > 0 and res['failed_count'] == 0:
                flash(
                    f"Duplicate prevention: This announcement was already sent to {res['skipped_count']} resident(s) in {target_barangay} within the last 15 minutes.",
                    'info'
                )
            else:
                flash(
                    f"Announcement logged for {res['matched_residents']} verified resident(s) in {target_barangay}, "
                    f"but live {provider_label} delivery did not complete ({res['failed_count']} failed / API key not configured).",
                    'warning'
                )
            return redirect(url_for('admin.sms_management'))

        elif action == 'trigger_schedule_reminder':
            schedule_id = request.form.get('schedule_id', type=int)
            if not schedule_id:
                flash('Please select a valid collection schedule.', 'danger')
                return redirect(url_for('admin.sms_management'))
            sched = CollectionSchedule.query.get_or_404(schedule_id)
            res = sendScheduleReminder(sched)
            if res['sent_count'] > 0:
                flash(
                    f"Dispatched {res['sent_count']} place-based {provider_label} SMS reminder(s) for Barangay {sched.barangay}!",
                    'success'
                )
            elif res['skipped_count'] > 0 and res['failed_count'] == 0:
                flash(
                    f"All {res['skipped_count']} verified recipient(s) in Barangay {sched.barangay} already received the reminder for this schedule.",
                    'info'
                )
            else:
                flash(
                    f"Schedule reminder processed for Barangay {sched.barangay}: {res['matched_residents']} verified resident(s) matched "
                    f"({res['failed_count']} could not be delivered via live gateway).",
                    'warning'
                )
            return redirect(url_for('admin.sms_management'))

        elif action == 'trigger_schedule_update':
            schedule_id = request.form.get('schedule_id', type=int)
            if not schedule_id:
                flash('Please select a valid collection schedule.', 'danger')
                return redirect(url_for('admin.sms_management'))
            sched = CollectionSchedule.query.get_or_404(schedule_id)
            res = sendScheduleUpdate(sched)
            if res['sent_count'] > 0:
                flash(
                    f"Dispatched {res['sent_count']} {provider_label} SMS schedule update notification(s) for Barangay {sched.barangay}!",
                    'success'
                )
            else:
                flash(
                    f"Schedule update notification processed for Barangay {sched.barangay} ({res['matched_residents']} verified resident(s) matched).",
                    'warning'
                )
            return redirect(url_for('admin.sms_management'))

    status_filter = request.args.get('status', 'all')
    type_filter = request.args.get('type', 'all')
    place_filter = request.args.get('place', 'all')

    query = SmsNotificationLog.query
    if status_filter == 'accepted':
        query = query.filter(SmsNotificationLog.delivery_status.in_(['sent', 'api_accepted']))
    elif status_filter == 'failed':
        query = query.filter(~SmsNotificationLog.delivery_status.in_(['sent', 'api_accepted']))

    if type_filter != 'all':
        query = query.filter_by(message_type=type_filter)

    if place_filter != 'all':
        query = query.filter_by(target_barangay=place_filter)

    sms_logs = query.order_by(SmsNotificationLog.created_at.desc()).limit(100).all()
    failed_logs = SmsNotificationLog.query.filter(
        ~SmsNotificationLog.delivery_status.in_(['sent', 'api_accepted'])
    ).order_by(SmsNotificationLog.created_at.desc()).limit(25).all()

    total_sms = SmsNotificationLog.query.count()
    accepted_sms = SmsNotificationLog.query.filter(
        SmsNotificationLog.delivery_status.in_(['sent', 'api_accepted'])
    ).count()
    confirmed_sent_sms = SmsNotificationLog.query.filter_by(delivery_status='sent').count()
    failed_sms = total_sms - accepted_sms

    verified_residents = User.query.filter_by(
        role='resident',
        account_status='active',
        is_phone_verified=True
    ).all()
    barangay_recipient_counts = {'All Barangays': len(verified_residents)}
    for b_code, _ in MINGLANILLA_BARANGAYS:
        barangay_recipient_counts[b_code] = sum(
            1 for r in verified_residents if places_match(r.barangay, b_code)
        )

    schedules = _get_default_schedules()
    check_live = request.args.get('verify_connection') == '1'
    active_provider = get_sms_provider()
    active_sender = get_sms_sender_name()
    connection_info = verifySemaphoreConnection() if check_live else {
        'connected': False,
        'configured': is_sms_gateway_configured(),
        'status': 'ready' if is_sms_gateway_configured() else 'api_key_missing',
        'provider': active_provider,
        'sender_name': active_sender,
        'account_name': None,
        'credit_balance': None,
        'message': (
            f'{provider_label} SMS credentials are configured in .env. Click "Verify Live Connection" to query account balance.'
            if is_sms_gateway_configured() else
            f'{provider_label} SMS credentials are not set yet. Configure your gateway token in .env to enable live SMS delivery.'
        )
    }

    return render_template(
        'admin/sms_management.html',
        sms_logs=sms_logs,
        failed_logs=failed_logs,
        total_sms=total_sms,
        accepted_sms=accepted_sms,
        confirmed_sent_sms=confirmed_sent_sms,
        failed_sms=failed_sms,
        barangay_choices=MINGLANILLA_BARANGAYS,
        barangay_recipient_counts=barangay_recipient_counts,
        schedules=schedules,
        connection_info=connection_info,
        gateway_configured=is_sms_gateway_configured(),
        selected_status=status_filter,
        selected_type=type_filter,
        selected_place=place_filter
    )
