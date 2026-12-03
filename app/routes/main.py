from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user, login_required
from app.models import (
    db, User, WasteReport, CollectionSchedule,
    Announcement, ReportStatusHistory, SmsNotificationLog, Notification
)
from app.forms import UpdatePhoneForm, MINGLANILLA_BARANGAYS
from app.routes.auth import issue_and_send_otp, redirect_by_role
from app.utils.geo import POBLACION_LANDMARKS
from app.utils.sms import (
    normalize_ph_phone,
    build_collection_reminder_sms,
    send_sms_via_gateway,
    is_sms_gateway_configured,
    places_match,
    sendScheduleReminder,
    sendScheduleUpdate,
    sendAnnouncement
)

main_bp = Blueprint('main', __name__)


def _get_default_schedules():
    """Returns existing collection schedules without auto-inserting sample schedules."""
    return CollectionSchedule.query.order_by(CollectionSchedule.id.asc()).all()


def _get_default_announcements():
    """Returns existing community announcements without auto-inserting sample announcements."""
    return Announcement.query.order_by(Announcement.id.desc()).all()


def dispatch_schedule_sms_reminders(schedule):
    """
    Automatically identifies verified residents whose registered place/barangay matches
    `schedule.barangay` (using strict place-based matching, e.g., 'Poblacion Ward 1' only
    notifies numbers associated with 'Poblacion Ward 1'), prevents duplicate notifications
    for the same schedule, and sends SMS reminders via Semaphore.
    """
    all_residents = User.query.filter_by(
        role='resident',
        account_status='active'
    ).all()

    matched_residents = [
        r for r in all_residents
        if places_match(r.barangay, schedule.barangay)
        or (schedule.area_name and places_match(r.barangay, schedule.area_name))
    ]
    unverified_count = sum(1 for r in matched_residents if not r.phone_number or not r.is_phone_verified)

    svc_result = sendScheduleReminder(schedule)

    bgy_label = schedule.barangay if schedule.barangay.lower().startswith('barangay') else f"Barangay {schedule.barangay}"
    sms_text = build_collection_reminder_sms(
        barangay_name=schedule.barangay,
        collection_date=schedule.collection_day,
        collection_time=schedule.collection_time or '07:00 AM',
        waste_type=schedule.waste_type,
        area_name=schedule.area_name
    )

    for res in matched_residents:
        if res.phone_number and res.is_phone_verified:
            db.session.add(Notification(
                recipient_user_id=res.id,
                related_report_id=None,
                title=f"SMS Collection Reminder ({bgy_label})",
                notification_message=sms_text
            ))
    db.session.commit()

    return {
        'total_matched': len(matched_residents),
        'sent_count': svc_result.get('sent_count', 0),
        'logged_no_gateway': svc_result.get('failed_count', 0),
        'skipped_duplicate': svc_result.get('skipped_count', 0),
        'skipped_unverified': unverified_count
    }


@main_bp.route('/')
def index():
    """
    If authenticated, redirects user directly to their role-specific dashboard.
    If unauthenticated, renders public overview with live GIS map and Sign In / Sign Up CTA.
    """
    if current_user.is_authenticated:
        return redirect_by_role(current_user)

    reports = WasteReport.query.order_by(WasteReport.submission_timestamp.desc()).limit(30).all()
    total_reports = WasteReport.query.count()
    pending_count = WasteReport.query.filter_by(current_status='Pending').count()
    in_progress_count = WasteReport.query.filter_by(current_status='In Progress').count()
    outstanding_reports = pending_count + in_progress_count
    addressed_reports = WasteReport.query.filter(
        WasteReport.current_status.in_(['Collected', 'Cleaned', 'Completed'])
    ).count()

    schedules = _get_default_schedules()

    return render_template(
        'shared/landing.html',
        reports=reports,
        total_reports=total_reports,
        pending_count=pending_count,
        in_progress_count=in_progress_count,
        completed_count=addressed_reports,
        outstanding_reports=outstanding_reports,
        addressed_reports=addressed_reports,
        schedules=schedules[:5],
        landmarks=POBLACION_LANDMARKS
    )


@main_bp.route('/schedules', methods=['GET', 'POST'])
@login_required
def schedules():
    """
    Role-Based Waste Collection Schedule Management & SMS Reminder Dispatch:
    - ADMIN: Create/manage schedules and dispatch SMS reminders to verified barangay residents.
    - GARBAGE COLLECTOR: View assigned schedules/areas and update collection status.
    - RESIDENT: View upcoming schedules for their registered barangay.
    """
    if request.method == 'POST':
        if not current_user.is_admin:
            flash('Access denied. Only administrators can create or modify collection schedules.', 'danger')
            return redirect(url_for('main.schedules'))

        barangay = request.form.get('barangay', 'Poblacion Ward 1').strip() or 'Poblacion Ward 1'
        area_name = request.form.get('area_name', '').strip() or 'Barangay Poblacion Ward 1'
        waste_type = request.form.get('waste_type', 'Residual Waste').strip()
        schedule_type = request.form.get('schedule_type', 'weekly').strip().lower()
        weekly_days = [d.strip() for d in request.form.getlist('weekly_days') if d.strip()]
        raw_collection_day = request.form.get('collection_day', '').strip()
        collection_time = request.form.get('collection_time', '7:00 AM').strip()
        assigned_personnel = request.form.get('assigned_personnel', 'Danilo Santos').strip()
        vehicle_unit = request.form.get('vehicle_unit', 'Truck MGL-01').strip()
        status = request.form.get('status', 'On Schedule').strip()
        auto_sms = request.form.get('send_sms_now') == '1'

        is_weekly = (schedule_type == 'weekly')
        if is_weekly:
            if weekly_days:
                recurrence_days = ', '.join(weekly_days)
                collection_day = f"Every {recurrence_days}"
            elif raw_collection_day:
                recurrence_days = raw_collection_day
                collection_day = raw_collection_day if raw_collection_day.lower().startswith('every') else f"Every {raw_collection_day}"
            else:
                flash('Please select at least one day of the week for a weekly garbage collection schedule.', 'danger')
                return redirect(url_for('main.schedules'))
        else:
            recurrence_days = None
            collection_day = raw_collection_day
            if not collection_day:
                flash('Please specify a collection date or choose Weekly Recurring days.', 'danger')
                return redirect(url_for('main.schedules'))

        if barangay and collection_day:
            sched = CollectionSchedule(
                barangay=barangay,
                area_name=area_name,
                waste_type=waste_type,
                collection_day=collection_day,
                collection_time=collection_time,
                is_weekly=is_weekly,
                recurrence_days=recurrence_days,
                assigned_personnel=assigned_personnel,
                vehicle_unit=vehicle_unit,
                status=status
            )
            db.session.add(sched)
            db.session.commit()

            if auto_sms:
                res_summary = dispatch_schedule_sms_reminders(sched)
                if res_summary['sent_count'] > 0:
                    flash(
                        f"{'Weekly' if is_weekly else 'Scheduled'} collection published and {res_summary['sent_count']} SMS reminder(s) sent to verified residents in Barangay {barangay}!",
                        'success'
                    )
                elif res_summary['logged_no_gateway'] > 0:
                    flash(
                        f"{'Weekly' if is_weekly else 'Scheduled'} collection published for Barangay {barangay}. {res_summary['logged_no_gateway']} verified resident(s) queued in SMS log "
                        "(SMS could not be sent via live gateway).",
                        'warning'
                    )
                else:
                    flash(
                        f"{'Weekly' if is_weekly else 'Scheduled'} collection published for Barangay {barangay}. (0 verified residents matched or already notified).",
                        'info'
                    )
            else:
                flash(f"{'Weekly' if is_weekly else 'Collection'} schedule for Barangay {barangay} ({waste_type}) published!", 'success')
            return redirect(url_for('main.schedules'))

    all_schedules = _get_default_schedules()
    personnel_list = User.query.filter_by(role='personnel').all()
    sms_logs = []
    if current_user.is_admin:
        sms_logs = SmsNotificationLog.query.filter(
            SmsNotificationLog.message_type.in_(['schedule_reminder', 'schedule_update'])
        ).order_by(
            SmsNotificationLog.created_at.desc()
        ).limit(15).all()
    elif current_user.is_resident:
        sms_logs = SmsNotificationLog.query.filter(
            SmsNotificationLog.user_id == current_user.id,
            SmsNotificationLog.message_type.in_(['schedule_reminder', 'schedule_update'])
        ).order_by(SmsNotificationLog.created_at.desc()).limit(10).all()

    return render_template(
        'shared/schedules.html',
        schedules=all_schedules,
        personnel_list=personnel_list,
        barangay_choices=MINGLANILLA_BARANGAYS,
        sms_logs=sms_logs,
        gateway_configured=is_sms_gateway_configured()
    )


@main_bp.route('/schedules/<int:schedule_id>/send-sms', methods=['POST'])
@login_required
def send_schedule_sms(schedule_id):
    """Admin action to trigger SMS reminders to verified residents in the schedule's barangay."""
    if not current_user.is_admin:
        flash('Access denied. Administrator privileges required to dispatch SMS reminders.', 'danger')
        return redirect(url_for('main.schedules'))

    sched = CollectionSchedule.query.get_or_404(schedule_id)
    summary = dispatch_schedule_sms_reminders(sched)

    if summary['sent_count'] > 0:
        flash(
            f"Dispatched {summary['sent_count']} SMS reminder(s) to verified residents in Barangay {sched.barangay}! "
            f"(Skipped: {summary['skipped_duplicate']} duplicate, {summary['skipped_unverified']} unverified).",
            'success'
        )
    elif summary['logged_no_gateway'] > 0:
        flash(
            f"Identified {summary['logged_no_gateway']} verified resident(s) in Barangay {sched.barangay} and recorded in SMS Log, "
            f"but no carrier SMS was sent because SMS_API_KEY is not configured in .env. "
            f"(Skipped: {summary['skipped_duplicate']} duplicate, {summary['skipped_unverified']} unverified).",
            'warning'
        )
    elif summary['skipped_duplicate'] > 0:
        flash(
            f"Duplicate prevention: All {summary['skipped_duplicate']} verified resident(s) in Barangay {sched.barangay} "
            "have already received the SMS reminder for this schedule.",
            'info'
        )
    else:
        flash(
            f"No verified residents found in Barangay {sched.barangay} (Unverified skipped: {summary['skipped_unverified']}).",
            'warning'
        )
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/<int:schedule_id>/status', methods=['POST'])
@login_required
def update_schedule_status(schedule_id):
    """Allows Admin or Garbage Collector to update a collection schedule status (and optionally date/time), triggering place-based SMS schedule updates."""
    if not (current_user.is_admin or current_user.is_personnel):
        flash('Access denied. Only administrators and garbage collectors can update schedule statuses.', 'danger')
        return redirect(url_for('main.schedules'))

    sched = CollectionSchedule.query.get_or_404(schedule_id)
    new_status = request.form.get('status', sched.status).strip()
    new_day = request.form.get('collection_day', '').strip()
    new_time = request.form.get('collection_time', '').strip()
    notify_sms = request.form.get('notify_sms', '1') != '0'

    changed = False
    if new_day and new_day != sched.collection_day:
        sched.collection_day = new_day
        changed = True
    if new_time and new_time != sched.collection_time:
        sched.collection_time = new_time
        changed = True
    if new_status and new_status != sched.status:
        sched.status = new_status
        changed = True

    db.session.commit()

    if changed and notify_sms:
        upd_res = sendScheduleUpdate(sched)
        if upd_res['sent_count'] > 0:
            flash(
                f"Schedule for Barangay {sched.barangay} updated to '{sched.status}' and {upd_res['sent_count']} Semaphore SMS update(s) dispatched to verified recipients in {sched.barangay}.",
                'success'
            )
        else:
            flash(
                f"Schedule for {sched.area_name} updated to '{sched.status}' (SMS update logged for {upd_res['matched_residents']} resident(s) in {sched.barangay}).",
                'info'
            )
    else:
        flash(f'Schedule for {sched.area_name} updated to {sched.status}.', 'info')
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/<int:schedule_id>/edit', methods=['POST'])
@login_required
def edit_schedule(schedule_id):
    """Admin route to update a garbage collection schedule's date/days, time, area, or status and notify verified residents in that place via SMS."""
    if not current_user.is_admin:
        flash('Access denied. Only administrators can edit collection schedules.', 'danger')
        return redirect(url_for('main.schedules'))

    sched = CollectionSchedule.query.get_or_404(schedule_id)
    sched.barangay = request.form.get('barangay', sched.barangay).strip() or sched.barangay
    sched.area_name = request.form.get('area_name', sched.area_name).strip() or sched.area_name
    sched.waste_type = request.form.get('waste_type', sched.waste_type).strip() or sched.waste_type

    weekly_days = [d.strip() for d in request.form.getlist('weekly_days') if d.strip()]
    if weekly_days:
        sched.is_weekly = True
        sched.recurrence_days = ', '.join(weekly_days)
        sched.collection_day = f"Every {sched.recurrence_days}"
    else:
        new_day = request.form.get('collection_day', sched.collection_day).strip() or sched.collection_day
        sched.collection_day = new_day
        if 'is_weekly' in request.form:
            sched.is_weekly = request.form.get('is_weekly') == '1'

    sched.collection_time = request.form.get('collection_time', sched.collection_time).strip() or sched.collection_time
    sched.assigned_personnel = request.form.get('assigned_personnel', sched.assigned_personnel).strip() or sched.assigned_personnel
    sched.vehicle_unit = request.form.get('vehicle_unit', sched.vehicle_unit).strip() or sched.vehicle_unit
    sched.status = request.form.get('status', sched.status).strip() or sched.status
    db.session.commit()

    upd_res = sendScheduleUpdate(sched)
    if upd_res['sent_count'] > 0:
        flash(
            f"Schedule for Barangay {sched.barangay} updated and {upd_res['sent_count']} SMS notification(s) sent to verified recipients in {sched.barangay}!",
            'success'
        )
    else:
        flash(
            f"Schedule for Barangay {sched.barangay} updated ({upd_res['matched_residents']} verified resident(s) in {sched.barangay} logged).",
            'info'
        )
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/<int:schedule_id>/delete', methods=['POST'])
@login_required
def delete_schedule(schedule_id):
    """Admin route to delete a collection schedule safely while keeping SMS audit history."""
    if not current_user.is_admin:
        flash('Access denied. Only administrators can delete collection schedules.', 'danger')
        return redirect(url_for('main.schedules'))

    sched = CollectionSchedule.query.get_or_404(schedule_id)
    SmsNotificationLog.query.filter_by(schedule_id=sched.id).update({'schedule_id': None})
    db.session.delete(sched)
    db.session.commit()
    flash(f'Collection schedule "{sched.area_name} — {sched.collection_day}" has been removed.', 'info')
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/setup-weekly-ward1', methods=['POST'])
@login_required
def setup_weekly_ward1():
    """
    One-click Admin action to set up a standard weekly garbage collection schedule
    for Barangay Poblacion Ward 1 (Biodegradable, Residual Waste, Recyclable, and Special/Clean-Up).
    Skips any entry that already matches the same waste type and collection day.
    """
    if not current_user.is_admin:
        flash('Access denied. Only administrators can configure the weekly schedule.', 'danger')
        return redirect(url_for('main.schedules'))

    notify_sms = request.form.get('send_sms_now') == '1'
    assigned_collector = request.form.get('assigned_personnel', 'Danilo Santos').strip() or 'Danilo Santos'
    vehicle_unit = request.form.get('vehicle_unit', 'Truck MGL-01').strip() or 'Truck MGL-01'

    weekly_plan = [
        {
            'area_name': 'Poblacion Ward 1 (Caballero St. & Public Market Sector)',
            'waste_type': 'Biodegradable',
            'recurrence_days': 'Monday, Thursday',
            'collection_day': 'Every Monday, Thursday',
            'collection_time': '6:30 AM',
        },
        {
            'area_name': 'Poblacion Ward 1 (Residential Puroks & Highway Junction)',
            'waste_type': 'Residual Waste',
            'recurrence_days': 'Tuesday, Friday',
            'collection_day': 'Every Tuesday, Friday',
            'collection_time': '7:00 AM',
        },
        {
            'area_name': 'Poblacion Ward 1 (MRF Recyclable Recovery Route)',
            'waste_type': 'Recyclable',
            'recurrence_days': 'Wednesday',
            'collection_day': 'Every Wednesday',
            'collection_time': '7:30 AM',
        },
        {
            'area_name': 'Poblacion Ward 1 (Lower Coastal & Special Clean-Up)',
            'waste_type': 'Special Waste',
            'recurrence_days': 'Saturday',
            'collection_day': 'Every Saturday',
            'collection_time': '6:00 AM',
        }
    ]

    created_schedules = []
    for item in weekly_plan:
        exists = CollectionSchedule.query.filter_by(
            barangay='Poblacion Ward 1',
            waste_type=item['waste_type'],
            collection_day=item['collection_day']
        ).first()
        if not exists:
            sched = CollectionSchedule(
                barangay='Poblacion Ward 1',
                area_name=item['area_name'],
                waste_type=item['waste_type'],
                collection_day=item['collection_day'],
                collection_time=item['collection_time'],
                is_weekly=True,
                recurrence_days=item['recurrence_days'],
                assigned_personnel=assigned_collector,
                vehicle_unit=vehicle_unit,
                status='On Schedule'
            )
            db.session.add(sched)
            created_schedules.append(sched)

    db.session.commit()

    if not created_schedules:
        flash('Standard weekly garbage collection schedule for Barangay Poblacion Ward 1 is already active.', 'info')
        return redirect(url_for('main.schedules'))

    total_sms_sent = 0
    if notify_sms:
        for sched in created_schedules:
            res = dispatch_schedule_sms_reminders(sched)
            total_sms_sent += res.get('sent_count', 0)

    flash(
        f"Weekly garbage collection schedule created for Barangay Poblacion Ward 1 ({len(created_schedules)} weekly route(s) added"
        + (f", {total_sms_sent} SMS notification(s) sent)." if notify_sms else ")."),
        'success'
    )
    return redirect(url_for('main.schedules'))


@main_bp.route('/announcements', methods=['GET', 'POST'])
@login_required
def announcements():
    """Waste Segregation Information, Education & Community Announcements with Place-Based SMS Broadcast."""
    if request.method == 'POST':
        if not current_user.is_admin:
            flash('Access denied. Only administrators can publish community announcements.', 'danger')
            return redirect(url_for('main.announcements'))

        title = request.form.get('title', '').strip()
        category = request.form.get('category', 'Community Advisory').strip()
        content = request.form.get('content', '').strip()
        event_date = request.form.get('event_date', 'Effective Immediately').strip()
        location = request.form.get('location', 'Barangay Poblacion Ward 1, Minglanilla').strip()
        target_barangay = request.form.get('target_barangay', 'Poblacion Ward 1').strip() or 'Poblacion Ward 1'
        send_sms = request.form.get('send_sms_announcement') == '1'

        if title and content:
            ann = Announcement(
                title=title,
                category=category,
                content=content,
                event_date=event_date,
                location=location or f"Barangay {target_barangay}, Minglanilla"
            )
            db.session.add(ann)
            db.session.commit()

            if send_sms:
                sms_res = sendAnnouncement(title=title, content=content, target_barangay=target_barangay)
                if sms_res['sent_count'] > 0:
                    flash(
                        f"Announcement published and {sms_res['sent_count']} Semaphore SMS notification(s) sent to verified residents in {target_barangay}!",
                        'success'
                    )
                else:
                    flash(
                        f"Announcement published! ({sms_res['matched_residents']} verified resident(s) in {target_barangay} logged in SMS history).",
                        'info'
                    )
            else:
                flash('Community announcement published!', 'success')
            return redirect(url_for('main.announcements'))

    all_announcements = _get_default_announcements()
    return render_template(
        'shared/announcements.html',
        announcements=all_announcements,
        barangay_choices=MINGLANILLA_BARANGAYS
    )


@main_bp.route('/analytics')
@login_required
def analytics():
    """Dashboard Analytics & Printable Summary Reports (Restricted to Administrators)."""
    if not current_user.is_admin:
        flash('Access denied. System analytics are restricted to Administrators.', 'danger')
        return redirect_by_role(current_user)

    all_reports = WasteReport.query.order_by(WasteReport.submission_timestamp.desc()).all()
    total_reports = len(all_reports)
    pending_count = sum(1 for r in all_reports if r.current_status == 'Pending')
    in_progress_count = sum(1 for r in all_reports if r.current_status == 'In Progress')
    completed_count = sum(1 for r in all_reports if r.is_addressed)
    collected_count = sum(1 for r in all_reports if r.current_status == 'Collected')
    cleaned_count = sum(1 for r in all_reports if r.current_status == 'Cleaned')

    resolution_rate = round((completed_count / total_reports) * 100, 1) if total_reports > 0 else 0.0

    category_counts = {}
    for r in all_reports:
        category_counts[r.waste_category] = category_counts.get(r.waste_category, 0) + 1

    schedules = _get_default_schedules()
    history_records = ReportStatusHistory.query.order_by(ReportStatusHistory.timestamp.desc()).limit(15).all()

    return render_template(
        'shared/analytics.html',
        reports=all_reports,
        total_reports=total_reports,
        pending_count=pending_count,
        in_progress_count=in_progress_count,
        completed_count=completed_count,
        collected_count=collected_count,
        cleaned_count=cleaned_count,
        resolution_rate=resolution_rate,
        category_counts=category_counts,
        schedules=schedules,
        history_records=history_records
    )


@main_bp.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    """
    Account Profile & Phone Number Management:
    Allows authenticated users to update their Philippine mobile number (09XXXXXXXXX or +639XXXXXXXXX)
    and registered Barangay, requiring SMS OTP verification before marking the new number verified.
    """
    form = UpdatePhoneForm()
    if form.validate_on_submit():
        new_phone = normalize_ph_phone(form.phone_number.data)
        phone_changed = (new_phone != current_user.phone_number)
        if form.barangay.data:
            current_user.barangay = form.barangay.data

        current_user.phone_number = new_phone
        if phone_changed or not current_user.is_phone_verified:
            current_user.is_phone_verified = False
            db.session.commit()
            issue_and_send_otp(current_user)
            return redirect(url_for('auth.verify_otp'))

        db.session.commit()
        flash('Account settings updated!', 'success')
        return redirect(url_for('main.settings'))

    if request.method == 'GET':
        form.phone_number.data = current_user.phone_number or ''
        form.barangay.data = current_user.barangay or 'Poblacion Ward 1'

    users = User.query.order_by(User.id.asc()).all() if current_user.is_admin else []
    sms_logs = SmsNotificationLog.query.filter_by(user_id=current_user.id).order_by(
        SmsNotificationLog.created_at.desc()
    ).limit(8).all()

    return render_template(
        'shared/settings.html',
        form=form,
        users=users,
        sms_logs=sms_logs,
        gateway_configured=is_sms_gateway_configured()
    )


@main_bp.route('/about')
def about():
    """Project background, RRL synthesis, and scope & limitations based on Deliverables 1 and 2 & LinisLink Guide."""
    return render_template('shared/about.html', landmarks=POBLACION_LANDMARKS)
