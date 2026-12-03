from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import db, User, WasteReport, ReportStatusHistory, CollectionSchedule, SmsNotificationLog, Announcement
from app.forms import CreatePersonnelForm, MINGLANILLA_BARANGAYS
from app.utils.security import admin_required, record_status_change, notify_user
from app.utils.geo import POBLACION_LANDMARKS
from app.utils.sms import (
    normalize_ph_phone,
    is_sms_gateway_configured,
    places_match,
    sendAnnouncement,
    sendScheduleReminder,
    sendScheduleUpdate,
    sendReportNotification,
    verifySemaphoreConnection
)
from app.routes.main import _get_default_schedules

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    """
    Administrator Monitoring Dashboard:
    - Views all resident-submitted reports as markers on the GIS-based map
    - Monitors which waste concerns remain Outstanding ('Pending' / 'In Progress') and which have been Addressed ('Collected' / 'Cleaned')
    """
    total_reports = WasteReport.query.count()
    pending_count = WasteReport.query.filter_by(current_status='Pending').count()
    in_progress_count = WasteReport.query.filter_by(current_status='In Progress').count()
    outstanding_count = pending_count + in_progress_count
    collected_count = WasteReport.query.filter_by(current_status='Collected').count()
    cleaned_count = WasteReport.query.filter_by(current_status='Cleaned').count()
    addressed_count = collected_count + cleaned_count

    resolution_rate = round((addressed_count / total_reports) * 100, 1) if total_reports > 0 else 0.0

    recent_reports = WasteReport.query.order_by(
        WasteReport.submission_timestamp.desc()
    ).limit(6).all()

    # Outstanding concerns requiring collection/cleaning
    outstanding_reports = WasteReport.query.filter(
        WasteReport.current_status.in_(['Pending', 'In Progress'])
    ).order_by(
        WasteReport.submission_timestamp.desc()
    ).limit(8).all()

    # Recently addressed concerns (marked Cleaned or Collected by personnel)
    addressed_reports = WasteReport.query.filter(
        WasteReport.current_status.in_(['Collected', 'Cleaned'])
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
        pending_count=pending_count,
        in_progress_count=in_progress_count,
        completed_count=addressed_count,
        outstanding_count=outstanding_count,
        collected_count=collected_count,
        cleaned_count=cleaned_count,
        addressed_count=addressed_count,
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
@admin_required
def centralized_map():
    """Full-screen GIS-based map for administrators to view and filter Outstanding vs. Addressed reports."""
    status_filter = request.args.get('status', 'all')
    category_filter = request.args.get('category', 'all')

    query = WasteReport.query
    if status_filter == 'Outstanding':
        query = query.filter_by(current_status='Pending')
    elif status_filter == 'Addressed':
        query = query.filter(WasteReport.current_status.in_(['Collected', 'Cleaned']))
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
@admin_required
def reports():
    """Master monitoring table allowing administrators to track Outstanding and Addressed concerns."""
    status = request.args.get('status', '')
    category = request.args.get('category', '')
    personnel_id = request.args.get('personnel_id', '')
    search = request.args.get('search', '').strip()

    query = WasteReport.query

    if status == 'Outstanding':
        query = query.filter(WasteReport.current_status == 'Pending')
    elif status == 'Addressed':
        query = query.filter(WasteReport.current_status.in_(['Collected', 'Cleaned']))
    elif status:
        query = query.filter(WasteReport.current_status == status)

    if category:
        query = query.filter(WasteReport.waste_category == category)

    if search:
        query = query.filter(
            (WasteReport.tracking_code.ilike(f'%{search}%')) |
            (WasteReport.title.ilike(f'%{search}%')) |
            (WasteReport.location_description.ilike(f'%{search}%'))
        )

    if personnel_id:
        query = query.filter(WasteReport.resolved_by_user_id == int(personnel_id))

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
@admin_required
def report_detail(report_id):
    """
    Detailed monitoring view of a reported waste concern for System Administrators:
    - Displays pinpointed GIS location, resident's uploaded photo, time submitted, and current status
    - Shows whether the concern remains Outstanding or has been Addressed (Cleaned/Collected) by personnel
    """
    report = WasteReport.query.get_or_404(report_id)
    personnel_list = User.query.filter_by(role='personnel', account_status='active').all()
    return render_template('admin/report_detail.html', report=report, personnel_list=personnel_list)


@admin_bp.route('/report/<int:report_id>/update-status', methods=['POST'])
@login_required
@admin_required
def update_report_status(report_id):
    """Allows Administrator to update collection status or assign a garbage collector on a report."""
    report = WasteReport.query.get_or_404(report_id)
    new_status = request.form.get('status', report.current_status)
    assigned_id = request.form.get('personnel_id')
    note = request.form.get('note', '').strip()

    if assigned_id:
        report.resolved_by_user_id = int(assigned_id)
    elif new_status in ('Collected', 'Cleaned') and not report.resolved_by_user_id:
        report.resolved_by_user_id = current_user.id

    if new_status in ('Collected', 'Cleaned'):
        report.resolved_timestamp = datetime.utcnow()

    if note:
        report.collection_notes = note

    record_status_change(
        report=report,
        new_status=new_status,
        updated_by_user_id=current_user.id,
        note=note or f"Administrator ({current_user.full_name}) updated status to {new_status}."
    )

    notify_user(
        recipient_id=report.resident_id,
        title=f"Report Status Updated: {new_status} ({report.tracking_code})",
        message=f"Your waste report at {report.location_description} has been updated to {new_status}.",
        report_id=report.id
    )
    db.session.commit()
    sendReportNotification(report, new_status=new_status)
    flash(f'Report {report.tracking_code} status updated to {new_status}.', 'success')
    return redirect(url_for('admin.report_detail', report_id=report.id))


@admin_bp.route('/users', methods=['GET', 'POST'])
@login_required
@admin_required
def users():
    """User account management: view accounts, register new garbage collection personnel, toggle statuses."""
    form = CreatePersonnelForm()

    if form.validate_on_submit():
        normalized_phone = normalize_ph_phone(form.phone_number.data)
        area = form.assigned_area.data or 'Poblacion Ward 1'
        new_collector = User(
            full_name=form.full_name.data.strip(),
            email=form.email.data.strip().lower(),
            username=form.username.data.strip(),
            phone_number=normalized_phone,
            barangay=area,
            assigned_area=area,
            is_phone_verified=True,
            role='personnel',
            account_status='active'
        )
        new_collector.set_password(form.password.data)
        db.session.add(new_collector)
        db.session.commit()
        flash(f'Garbage Collector account for {new_collector.full_name} ({normalized_phone}) created!', 'success')
        return redirect(url_for('admin.users'))

    all_users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=all_users, form=form)


@admin_bp.route('/user/<int:user_id>/toggle-status', methods=['POST'])
@login_required
@admin_required
def toggle_user_status(user_id):
    """Activates or suspends a user account."""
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

    db.session.commit()
    return redirect(url_for('admin.users'))


@admin_bp.route('/audit-log')
@login_required
@admin_required
def audit_log():
    """Status update log showing all report submissions and Cleaned/Collected status updates."""
    history_records = ReportStatusHistory.query.order_by(
        ReportStatusHistory.timestamp.desc()
    ).limit(100).all()
    return render_template('admin/audit_log.html', history_records=history_records)


@admin_bp.route('/sms', methods=['GET', 'POST'])
@login_required
@admin_required
def sms_management():
    """
    Admin SMS Management Console (Semaphore SMS Gateway):
    - Send SMS announcements to residents (filtered by specific place/barangay or all barangays)
      after confirming the recipient group.
    - Trigger place-based SMS notifications when collection schedules are reminded or updated.
    - View SMS sending history, API acceptance vs. delivery status, and failed SMS requests.
    """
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

            # Record announcement in Community Announcements table as well
            ann = Announcement(
                title=title,
                category='SMS Barangay Advisory',
                content=content,
                event_date='Immediate Advisory',
                location=f"Barangay {target_barangay}, Minglanilla"
            )
            db.session.add(ann)
            db.session.commit()

            res = sendAnnouncement(title=title, content=content, target_barangay=target_barangay)
            if res['sent_count'] > 0:
                flash(
                    f"Semaphore SMS Announcement dispatched to {res['sent_count']} verified resident(s) in {target_barangay}!",
                    'success'
                )
            elif res['matched_residents'] == 0:
                flash(
                    f"No verified residents are currently registered in {target_barangay}.",
                    'warning'
                )
            elif res['skipped_count'] > 0 and res['failed_count'] == 0:
                flash(
                    f"Duplicate prevention: This announcement was already sent to {res['skipped_count']} resident(s) in {target_barangay} within the last 15 minutes.",
                    'info'
                )
            else:
                flash(
                    f"Announcement logged for {res['matched_residents']} verified resident(s) in {target_barangay}, "
                    f"but live Semaphore delivery did not complete ({res['failed_count']} failed / API key not configured).",
                    'warning'
                )
            return redirect(url_for('admin.sms_management'))

        elif action == 'trigger_schedule_reminder':
            schedule_id = request.form.get('schedule_id', type=int)
            sched = CollectionSchedule.query.get_or_404(schedule_id)
            res = sendScheduleReminder(sched)
            if res['sent_count'] > 0:
                flash(
                    f"Dispatched {res['sent_count']} place-based Semaphore SMS reminder(s) for Barangay {sched.barangay}!",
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
            sched = CollectionSchedule.query.get_or_404(schedule_id)
            res = sendScheduleUpdate(sched)
            if res['sent_count'] > 0:
                flash(
                    f"Dispatched {res['sent_count']} Semaphore SMS schedule update notification(s) for Barangay {sched.barangay}!",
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
    connection_info = verifySemaphoreConnection() if check_live else {
        'connected': False,
        'configured': is_sms_gateway_configured(),
        'status': 'ready' if is_sms_gateway_configured() else 'api_key_missing',
        'provider': 'mocean',
        'sender_name': 'LINISLINK',
        'account_name': None,
        'credit_balance': None,
        'message': (
            'Mocean API Token (MOCEAN_API_TOKEN) is configured in .env. Click "Verify Live Connection" to query live account balance.'
            if is_sms_gateway_configured() else
            'Mocean API Token is not set yet. Add MOCEAN_API_TOKEN in .env to enable live SMS delivery.'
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
