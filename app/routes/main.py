import csv
import io
from collections import OrderedDict
from datetime import datetime, date, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, Response
from flask_login import current_user, login_required
from app.models import (
    db, User, WasteReport, CollectionSchedule, CollectionZone,
    CollectionActivity, Announcement, ReportStatusHistory,
    SmsNotificationLog, Notification,
    OUTSTANDING_REPORT_STATUSES, ADDRESSED_REPORT_STATUSES, REJECTED_REPORT_STATUSES
)
from app.forms import UpdatePhoneForm, ChangePasswordForm, MINGLANILLA_BARANGAYS
from app.routes.auth import issue_and_send_otp, redirect_by_role
from app.utils.security import operations_required, log_user_activity
from app.utils.geo import POBLACION_LANDMARKS
from app.utils.sms import (
    normalize_ph_phone,
    build_collection_reminder_sms,
    is_sms_gateway_configured,
    get_sms_provider,
    places_match,
    sendScheduleReminder,
    sendScheduleUpdate,
    sendAnnouncement
)

main_bp = Blueprint('main', __name__)

VALID_SCHEDULE_STATUSES = ('On Schedule', 'In Progress', 'Completed', 'Delayed', 'Missed')
VALID_ACTIVITY_STATUSES = ('Scheduled', 'In Progress', 'Completed', 'Delayed', 'Missed')


def _get_default_schedules():
    """Returns existing collection schedules without auto-inserting sample schedules."""
    return CollectionSchedule.query.order_by(CollectionSchedule.id.asc()).all()


def _get_default_announcements():
    """Returns existing community announcements without auto-inserting sample announcements."""
    return Announcement.query.order_by(Announcement.id.desc()).all()


def dispatch_schedule_sms_reminders(schedule):
    """
    Identifies verified residents whose registered place/barangay matches `schedule.barangay`,
    prevents duplicate notifications for the same schedule, and sends SMS reminders.
    """
    all_residents = User.query.filter_by(role='resident', account_status='active').all()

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
    pending_count = WasteReport.query.filter(
        WasteReport.current_status.in_(['Submitted', 'Pending', 'Pending Review', 'Approved', 'Assigned'])
    ).count()
    in_progress_count = WasteReport.query.filter_by(current_status='In Progress').count()
    outstanding_reports = WasteReport.query.filter(
        WasteReport.current_status.in_(OUTSTANDING_REPORT_STATUSES)
    ).count()
    addressed_reports = WasteReport.query.filter(
        WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES)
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


@main_bp.route('/notifications')
@login_required
def all_notifications():
    """Unified in-app notifications feed accessible to ALL 4 authenticated roles."""
    notifs = Notification.query.filter_by(recipient_user_id=current_user.id).order_by(
        Notification.created_timestamp.desc()
    ).all()

    for n in notifs:
        n.read_status = True
    db.session.commit()

    return render_template('shared/notifications.html', notifications=notifs)


@main_bp.route('/schedules', methods=['GET', 'POST'])
@login_required
def schedules():
    """
    Role-Based Waste Collection Schedule, Zone & Collection Activity Management (P1):
    - OFFICER / ADMIN: Create/edit/delete schedules, manage zones, log collection runs, dispatch SMS reminders.
    - GARBAGE COLLECTOR: View schedules, update schedule run status (On Schedule/In Progress/Completed/Delayed/Missed), log activities.
    - RESIDENT: View upcoming schedules and collection activity status for Barangay Poblacion Ward 1.
    """
    if request.method == 'POST':
        if not current_user.is_operations_staff:
            flash('Access denied. Only Waste Management Officers and Administrators can create or modify collection schedules.', 'danger')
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
        if status not in VALID_SCHEDULE_STATUSES:
            status = 'On Schedule'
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
            db.session.flush()

            # Log initial scheduled activity entry
            db.session.add(CollectionActivity(
                schedule_id=sched.id,
                barangay=barangay,
                zone_name=area_name,
                waste_type=waste_type,
                activity_date=date.today(),
                status='Scheduled' if status == 'On Schedule' else status,
                collector_name=assigned_personnel,
                vehicle_unit=vehicle_unit,
                notes=f'Schedule published ({collection_day} at {collection_time}).',
                recorded_by_user_id=current_user.id
            ))
            log_user_activity(
                'schedule_create',
                f'Created collection schedule for {area_name} ({waste_type}, {collection_day}).',
                target_type='CollectionSchedule',
                target_id=sched.id
            )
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
    zones = CollectionZone.query.filter_by(is_active=True).order_by(CollectionZone.zone_name.asc()).all()
    recent_activities = CollectionActivity.query.order_by(
        CollectionActivity.activity_date.desc(),
        CollectionActivity.created_at.desc()
    ).limit(20).all()
    personnel_list = User.query.filter_by(role='personnel', account_status='active').all()

    sms_logs = []
    if current_user.is_operations_staff:
        sms_logs = SmsNotificationLog.query.filter(
            SmsNotificationLog.message_type.in_(['schedule_reminder', 'schedule_update'])
        ).order_by(SmsNotificationLog.created_at.desc()).limit(15).all()
    elif current_user.is_resident:
        sms_logs = SmsNotificationLog.query.filter(
            SmsNotificationLog.user_id == current_user.id,
            SmsNotificationLog.message_type.in_(['schedule_reminder', 'schedule_update'])
        ).order_by(SmsNotificationLog.created_at.desc()).limit(10).all()

    activity_counts = {
        'Scheduled': CollectionActivity.query.filter_by(status='Scheduled').count(),
        'In Progress': CollectionActivity.query.filter_by(status='In Progress').count(),
        'Completed': CollectionActivity.query.filter_by(status='Completed').count(),
        'Missed': CollectionActivity.query.filter_by(status='Missed').count(),
        'Delayed': CollectionActivity.query.filter_by(status='Delayed').count(),
    }

    return render_template(
        'shared/schedules.html',
        schedules=all_schedules,
        zones=zones,
        recent_activities=recent_activities,
        activity_counts=activity_counts,
        personnel_list=personnel_list,
        barangay_choices=MINGLANILLA_BARANGAYS,
        sms_logs=sms_logs,
        gateway_configured=is_sms_gateway_configured()
    )


@main_bp.route('/zones', methods=['POST'])
@login_required
@operations_required
def create_zone():
    """Creates a designated barangay collection zone/street within Barangay Poblacion Ward 1."""
    zone_name = (request.form.get('zone_name') or '').strip()
    streets = (request.form.get('streets_or_landmarks') or '').strip()
    collector = (request.form.get('assigned_collector_name') or '').strip() or None

    if not zone_name:
        flash('Please provide a zone or street name.', 'danger')
        return redirect(url_for('main.schedules'))

    if CollectionZone.query.filter_by(zone_name=zone_name).first():
        flash(f'Collection zone "{zone_name}" already exists.', 'warning')
        return redirect(url_for('main.schedules'))

    zone = CollectionZone(
        barangay='Poblacion Ward 1',
        zone_name=zone_name,
        streets_or_landmarks=streets,
        assigned_collector_name=collector
    )
    db.session.add(zone)
    db.session.flush()
    log_user_activity(
        'zone_create',
        f'Added collection zone "{zone_name}" in Barangay Poblacion Ward 1.',
        target_type='CollectionZone',
        target_id=zone.id
    )
    db.session.commit()
    flash(f'Collection zone "{zone_name}" added!', 'success')
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/activities', methods=['POST'])
@login_required
def record_collection_activity():
    """
    Logs an individual scheduled, ongoing (In Progress), missed, delayed, or completed
    waste collection activity with optional quantity and disposal facility notes.
    Accessible by Officers, Administrators, and Collection Personnel.
    """
    if not (current_user.is_operations_staff or current_user.is_personnel):
        flash('Access denied. Only authorized staff can record collection activities.', 'danger')
        return redirect(url_for('main.schedules'))

    schedule_id = request.form.get('schedule_id', type=int)
    sched = db.session.get(CollectionSchedule, schedule_id) if schedule_id else None

    zone_name = (request.form.get('zone_name') or (sched.area_name if sched else '')).strip()
    waste_type = (request.form.get('waste_type') or (sched.waste_type if sched else 'Residual Waste')).strip()
    status = (request.form.get('status') or 'Completed').strip()
    if status not in VALID_ACTIVITY_STATUSES:
        status = 'Completed'

    date_str = (request.form.get('activity_date') or '').strip()
    try:
        act_date = datetime.strptime(date_str, '%Y-%m-%d').date() if date_str else date.today()
    except ValueError:
        act_date = date.today()

    collector_name = (request.form.get('collector_name') or (sched.assigned_personnel if sched else current_user.full_name)).strip()
    vehicle_unit = (request.form.get('vehicle_unit') or (sched.vehicle_unit if sched else 'Truck MGL-01')).strip()
    estimated_qty = (request.form.get('estimated_quantity') or '').strip() or None
    destination = (request.form.get('disposal_destination') or 'Minglanilla Materials Recovery Facility (MRF)').strip()
    notes = (request.form.get('notes') or '').strip() or None

    if not zone_name:
        flash('Please specify a zone or collection area.', 'danger')
        return redirect(url_for('main.schedules'))

    activity = CollectionActivity(
        schedule_id=sched.id if sched else None,
        barangay=sched.barangay if sched else 'Poblacion Ward 1',
        zone_name=zone_name,
        waste_type=waste_type,
        activity_date=act_date,
        status=status,
        collector_user_id=current_user.id if current_user.is_personnel else None,
        collector_name=collector_name,
        vehicle_unit=vehicle_unit,
        estimated_quantity=estimated_qty,
        disposal_destination=destination,
        notes=notes,
        recorded_by_user_id=current_user.id
    )
    db.session.add(activity)
    if sched:
        sched.status = 'On Schedule' if status == 'Scheduled' else status
    db.session.flush()
    log_user_activity(
        'collection_activity_logged',
        f'Recorded {status} collection activity for {zone_name} ({waste_type}, {act_date}).',
        target_type='CollectionActivity',
        target_id=activity.id
    )
    db.session.commit()

    flash(f'Collection activity for {zone_name} logged as "{status}".', 'success')
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/<int:schedule_id>/send-sms', methods=['POST'])
@login_required
@operations_required
def send_schedule_sms(schedule_id):
    """Officer / Admin action to trigger SMS reminders to verified residents in the schedule's barangay."""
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
            f"but no carrier SMS was sent because gateway credentials are not configured in .env. "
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
    """
    Allows Officer/Admin or Garbage Collector to update a schedule's collection status
    (On Schedule, In Progress, Completed, Delayed, Missed) and automatically logs a CollectionActivity.
    Only Officers/Admins may alter schedule date/time here; personnel can update status only.
    """
    if not (current_user.is_operations_staff or current_user.is_personnel):
        flash('Access denied. Only officers, administrators, and garbage collectors can update schedule statuses.', 'danger')
        return redirect(url_for('main.schedules'))

    sched = CollectionSchedule.query.get_or_404(schedule_id)
    new_status = request.form.get('status', sched.status).strip()
    if new_status not in VALID_SCHEDULE_STATUSES:
        flash('Invalid collection status selected.', 'danger')
        return redirect(url_for('main.schedules'))

    new_day = request.form.get('collection_day', '').strip()
    new_time = request.form.get('collection_time', '').strip()
    notify_sms = request.form.get('notify_sms', '1') != '0'

    changed = False
    if current_user.is_operations_staff:
        if new_day and new_day != sched.collection_day:
            sched.collection_day = new_day
            changed = True
        if new_time and new_time != sched.collection_time:
            sched.collection_time = new_time
            changed = True

    if new_status != sched.status:
        sched.status = new_status
        changed = True

    # Record historical collection activity run whenever status is updated
    if changed:
        db.session.add(CollectionActivity(
            schedule_id=sched.id,
            barangay=sched.barangay,
            zone_name=sched.area_name,
            waste_type=sched.waste_type,
            activity_date=date.today(),
            status='Scheduled' if new_status == 'On Schedule' else new_status,
            collector_user_id=current_user.id if current_user.is_personnel else None,
            collector_name=sched.assigned_personnel,
            vehicle_unit=sched.vehicle_unit,
            notes=f'Schedule status updated to {new_status} by {current_user.full_name}.',
            recorded_by_user_id=current_user.id
        ))
        log_user_activity(
            'schedule_status_update',
            f'Updated schedule "{sched.area_name}" status to {new_status}.',
            target_type='CollectionSchedule',
            target_id=sched.id
        )

    db.session.commit()

    if changed and notify_sms:
        upd_res = sendScheduleUpdate(sched)
        if upd_res['sent_count'] > 0:
            flash(
                f"Schedule for Barangay {sched.barangay} updated to '{sched.status}' and {upd_res['sent_count']} SMS update(s) dispatched.",
                'success'
            )
        else:
            flash(
                f"Schedule for {sched.area_name} updated to '{sched.status}' (activity logged; {upd_res['matched_residents']} resident(s) in {sched.barangay}).",
                'info'
            )
    else:
        flash(f'Schedule for {sched.area_name} updated to {sched.status}.', 'info')
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/<int:schedule_id>/edit', methods=['POST'])
@login_required
@operations_required
def edit_schedule(schedule_id):
    """Officer / Admin route to edit a collection schedule and notify verified residents via SMS."""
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
    new_status = request.form.get('status', sched.status).strip() or sched.status
    if new_status in VALID_SCHEDULE_STATUSES:
        sched.status = new_status

    log_user_activity(
        'schedule_edit',
        f'Edited schedule #{sched.id} ({sched.area_name}, {sched.collection_day}, {sched.status}).',
        target_type='CollectionSchedule',
        target_id=sched.id
    )
    db.session.commit()

    upd_res = sendScheduleUpdate(sched)
    if upd_res['sent_count'] > 0:
        flash(
            f"Schedule for Barangay {sched.barangay} updated and {upd_res['sent_count']} SMS notification(s) sent!",
            'success'
        )
    else:
        flash(
            f"Schedule for Barangay {sched.barangay} updated ({upd_res['matched_residents']} verified resident(s) logged).",
            'info'
        )
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/<int:schedule_id>/delete', methods=['POST'])
@login_required
@operations_required
def delete_schedule(schedule_id):
    """Officer / Admin route to delete a collection schedule safely while keeping audit/activity history."""
    sched = CollectionSchedule.query.get_or_404(schedule_id)
    SmsNotificationLog.query.filter_by(schedule_id=sched.id).update({'schedule_id': None})
    CollectionActivity.query.filter_by(schedule_id=sched.id).update({'schedule_id': None})
    label = f"{sched.area_name} — {sched.collection_day}"
    log_user_activity(
        'schedule_delete',
        f'Deleted collection schedule "{label}".',
        target_type='CollectionSchedule',
        target_id=sched.id
    )
    db.session.delete(sched)
    db.session.commit()
    flash(f'Collection schedule "{label}" has been removed.', 'info')
    return redirect(url_for('main.schedules'))


@main_bp.route('/schedules/setup-weekly-ward1', methods=['POST'])
@login_required
@operations_required
def setup_weekly_ward1():
    """One-click Officer / Admin action to populate the standard weekly Ward 1 schedule."""
    notify_sms = request.form.get('send_sms_now') == '1'
    assigned_collector = request.form.get('assigned_personnel', 'Danilo Santos').strip() or 'Danilo Santos'
    vehicle_unit = request.form.get('vehicle_unit', 'Truck MGL-01').strip() or 'Truck MGL-01'

    weekly_plan = [
        {
            'area_name': 'Zone 1 — Barangay Hall & Caballero St.',
            'waste_type': 'Biodegradable',
            'recurrence_days': 'Monday, Thursday',
            'collection_day': 'Every Monday, Thursday',
            'collection_time': '6:30 AM',
        },
        {
            'area_name': 'Zone 3 — National Highway Junction & Puroks',
            'waste_type': 'Residual Waste',
            'recurrence_days': 'Tuesday, Friday',
            'collection_day': 'Every Tuesday, Friday',
            'collection_time': '7:00 AM',
        },
        {
            'area_name': 'Zone 5 — MRF Recyclable Recovery Sector',
            'waste_type': 'Recyclable',
            'recurrence_days': 'Wednesday',
            'collection_day': 'Every Wednesday',
            'collection_time': '7:30 AM',
        },
        {
            'area_name': 'Zone 4 — Lower Coastal Purok',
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

    db.session.flush()
    for sched in created_schedules:
        db.session.add(CollectionActivity(
            schedule_id=sched.id,
            barangay=sched.barangay,
            zone_name=sched.area_name,
            waste_type=sched.waste_type,
            activity_date=date.today(),
            status='Scheduled',
            collector_name=assigned_collector,
            vehicle_unit=vehicle_unit,
            notes='Initialized via Quick Weekly Setup.',
            recorded_by_user_id=current_user.id
        ))
    if created_schedules:
        log_user_activity(
            'schedule_bulk_setup',
            f'Created {len(created_schedules)} standard weekly Ward 1 schedules.',
            target_type='CollectionSchedule'
        )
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
def announcements():
    """
    Waste Segregation Information, Education & Community Announcements (P7).
    - GET is publicly readable so all residents/visitors can access RA 9003 segregation guidelines.
    - POST is restricted to Waste Management Officers and System Administrators.
    """
    if request.method == 'POST':
        if not (current_user.is_authenticated and current_user.is_operations_staff):
            flash('Access denied. Only Waste Management Officers and Administrators can publish announcements.', 'danger')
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
            db.session.flush()
            log_user_activity(
                'announcement_create',
                f'Published community announcement "{title}" ({category}).',
                target_type='Announcement',
                target_id=ann.id
            )
            db.session.commit()

            if send_sms:
                sms_res = sendAnnouncement(title=title, content=content, target_barangay=target_barangay)
                if sms_res['sent_count'] > 0:
                    flash(
                        f"Announcement published and {sms_res['sent_count']} {get_sms_provider().upper()} SMS notification(s) sent to verified residents in {target_barangay}!",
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


@main_bp.route('/announcements/<int:announcement_id>/delete', methods=['POST'])
@login_required
@operations_required
def delete_announcement(announcement_id):
    """Allows Officer / Admin to delete an outdated announcement."""
    ann = Announcement.query.get_or_404(announcement_id)
    title = ann.title
    log_user_activity(
        'announcement_delete',
        f'Deleted announcement "{title}".',
        target_type='Announcement',
        target_id=ann.id
    )
    db.session.delete(ann)
    db.session.commit()
    flash(f'Announcement "{title}" removed.', 'info')
    return redirect(url_for('main.announcements'))


def _parse_analytics_date_filters():
    """Parses optional start_date, end_date, and period filters for analytics & exports."""
    period = request.args.get('period', 'all').strip().lower()
    start_str = request.args.get('start_date', '').strip()
    end_str = request.args.get('end_date', '').strip()

    start_dt = None
    end_dt = None

    if start_str:
        try:
            start_dt = datetime.strptime(start_str, '%Y-%m-%d')
        except ValueError:
            start_str = ''
    if end_str:
        try:
            end_dt = datetime.strptime(end_str, '%Y-%m-%d') + timedelta(days=1) - timedelta(seconds=1)
        except ValueError:
            end_str = ''

    if not start_dt and not end_dt:
        now = datetime.utcnow()
        if period == 'daily':
            start_dt = datetime(now.year, now.month, now.day)
        elif period == 'weekly':
            start_dt = now - timedelta(days=7)
        elif period == 'monthly':
            start_dt = now - timedelta(days=30)

    return period, start_str, end_str, start_dt, end_dt


@main_bp.route('/analytics')
@login_required
@operations_required
def analytics():
    """
    Dashboard Analytics & Printable/Downloadable Summary Reports (P6):
    - Restricted to Waste Management Officers & System Administrators
    - Totals for residents, reports, pending vs. addressed, and collection activities
    - Summaries by zone, date (daily/weekly/monthly/date-range), and waste category
    """
    period, start_str, end_str, start_dt, end_dt = _parse_analytics_date_filters()

    report_query = WasteReport.query
    activity_query = CollectionActivity.query
    if start_dt:
        report_query = report_query.filter(WasteReport.submission_timestamp >= start_dt)
        activity_query = activity_query.filter(CollectionActivity.activity_date >= start_dt.date())
    if end_dt:
        report_query = report_query.filter(WasteReport.submission_timestamp <= end_dt)
        activity_query = activity_query.filter(CollectionActivity.activity_date <= end_dt.date())

    all_reports = report_query.order_by(WasteReport.submission_timestamp.desc()).all()
    all_activities = activity_query.order_by(CollectionActivity.activity_date.desc()).all()

    total_residents = User.query.filter_by(role='resident', is_guest=False).count()
    total_collectors = User.query.filter_by(role='personnel', account_status='active').count()

    total_reports = len(all_reports)
    pending_count = sum(1 for r in all_reports if r.current_status in ('Submitted', 'Pending', 'Pending Review', 'Approved', 'Assigned'))
    in_progress_count = sum(1 for r in all_reports if r.current_status == 'In Progress')
    outstanding_count = sum(1 for r in all_reports if r.is_outstanding)
    completed_count = sum(1 for r in all_reports if r.is_addressed)
    collected_count = sum(1 for r in all_reports if r.current_status == 'Collected')
    cleaned_count = sum(1 for r in all_reports if r.current_status == 'Cleaned')
    rejected_count = sum(1 for r in all_reports if r.is_rejected)

    non_rejected = max(0, total_reports - rejected_count)
    resolution_rate = round((completed_count / non_rejected) * 100, 1) if non_rejected > 0 else 0.0

    # Summary by Waste Category
    category_counts = {}
    for r in all_reports:
        category_counts[r.waste_category] = category_counts.get(r.waste_category, 0) + 1

    # Summary by Zone / Area
    zone_counts = {}
    for r in all_reports:
        z = (r.zone_name or r.location_description or 'Barangay Poblacion Ward 1').strip()
        if z not in zone_counts:
            zone_counts[z] = {'total': 0, 'outstanding': 0, 'addressed': 0, 'rejected': 0}
        zone_counts[z]['total'] += 1
        if r.is_addressed:
            zone_counts[z]['addressed'] += 1
        elif r.is_rejected:
            zone_counts[z]['rejected'] += 1
        else:
            zone_counts[z]['outstanding'] += 1

    # Summary by Date (YYYY-MM-DD)
    date_summary = OrderedDict()
    for r in all_reports:
        d_key = r.submission_timestamp.strftime('%Y-%m-%d') if r.submission_timestamp else 'Unknown'
        if d_key not in date_summary:
            date_summary[d_key] = {'total': 0, 'addressed': 0, 'outstanding': 0}
        date_summary[d_key]['total'] += 1
        if r.is_addressed:
            date_summary[d_key]['addressed'] += 1
        elif r.is_outstanding:
            date_summary[d_key]['outstanding'] += 1

    # Collection Activities Summary (Scheduled / In Progress / Completed / Missed / Delayed)
    activity_summary = {
        'total': len(all_activities),
        'Scheduled': sum(1 for a in all_activities if a.status == 'Scheduled'),
        'In Progress': sum(1 for a in all_activities if a.status == 'In Progress'),
        'Completed': sum(1 for a in all_activities if a.status == 'Completed'),
        'Missed': sum(1 for a in all_activities if a.status == 'Missed'),
        'Delayed': sum(1 for a in all_activities if a.status == 'Delayed')
    }

    schedules = _get_default_schedules()
    history_records = ReportStatusHistory.query.order_by(ReportStatusHistory.timestamp.desc()).limit(15).all()

    return render_template(
        'shared/analytics.html',
        reports=all_reports,
        total_residents=total_residents,
        total_collectors=total_collectors,
        total_reports=total_reports,
        pending_count=pending_count,
        in_progress_count=in_progress_count,
        outstanding_count=outstanding_count,
        completed_count=completed_count,
        collected_count=collected_count,
        cleaned_count=cleaned_count,
        rejected_count=rejected_count,
        resolution_rate=resolution_rate,
        category_counts=category_counts,
        zone_counts=zone_counts,
        date_summary=date_summary,
        activity_summary=activity_summary,
        activities=all_activities[:15],
        schedules=schedules,
        history_records=history_records,
        selected_period=period,
        start_date=start_str,
        end_date=end_str
    )


@main_bp.route('/analytics/export.csv')
@login_required
@operations_required
def export_analytics_csv():
    """Downloadable CSV operational report for Waste Management Officers & System Administrators (P6)."""
    period, start_str, end_str, start_dt, end_dt = _parse_analytics_date_filters()

    query = WasteReport.query
    if start_dt:
        query = query.filter(WasteReport.submission_timestamp >= start_dt)
    if end_dt:
        query = query.filter(WasteReport.submission_timestamp <= end_dt)

    reports = query.order_by(WasteReport.submission_timestamp.desc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'Tracking Code', 'Submitted At', 'Title', 'Waste Category', 'Zone',
        'Location Description', 'Latitude', 'Longitude', 'Status', 'Monitoring State',
        'Resident', 'Assigned Collector', 'Resolved By', 'Resolved At', 'Notes'
    ])
    for r in reports:
        writer.writerow([
            r.tracking_code,
            r.submission_timestamp.strftime('%Y-%m-%d %H:%M:%S') if r.submission_timestamp else '',
            r.title,
            r.waste_category,
            r.zone_name or 'Barangay Poblacion Ward 1',
            r.location_description,
            r.latitude,
            r.longitude,
            r.current_status,
            r.monitoring_state_label,
            r.resident.full_name if r.resident else '',
            r.assigned_to.full_name if r.assigned_to else '',
            r.resolved_by.full_name if r.resolved_by else '',
            r.resolved_timestamp.strftime('%Y-%m-%d %H:%M:%S') if r.resolved_timestamp else '',
            r.collection_notes or ''
        ])

    log_user_activity(
        'analytics_csv_export',
        f'Exported {len(reports)} waste reports to CSV (period={period}).',
        target_type='Analytics'
    )
    db.session.commit()

    filename = f"linislink_waste_report_{date.today().isoformat()}.csv"
    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': f'attachment; filename="{filename}"'}
    )


@main_bp.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    """
    Account Profile, Phone Verification & Change Password Management (P5):
    - Allows authenticated users to update full name, email, household address, barangay, and phone number
    - Allows changing password securely with current password verification
    """
    form = UpdatePhoneForm()
    password_form = ChangePasswordForm()
    form_action = request.form.get('form_action', 'profile')

    if request.method == 'POST' and form_action == 'password':
        if password_form.validate_on_submit():
            if not current_user.check_password(password_form.current_password.data):
                flash('Current password is incorrect.', 'danger')
            else:
                current_user.set_password(password_form.new_password.data)
                log_user_activity(
                    'password_change',
                    f'User {current_user.username} changed their password.',
                    target_type='User',
                    target_id=current_user.id
                )
                db.session.commit()
                flash('Your password has been updated successfully.', 'success')
                return redirect(url_for('main.settings'))
    elif request.method == 'POST' and form.validate_on_submit():
        new_phone = normalize_ph_phone(form.phone_number.data)
        phone_changed = (new_phone != current_user.phone_number)

        if form.full_name.data and form.full_name.data.strip():
            current_user.full_name = form.full_name.data.strip()
        if form.email.data and form.email.data.strip():
            current_user.email = form.email.data.strip().lower()
        if form.household_address.data is not None:
            current_user.household_address = form.household_address.data.strip() or None
        if form.barangay.data:
            current_user.barangay = form.barangay.data

        current_user.phone_number = new_phone
        log_user_activity(
            'profile_update',
            f'User {current_user.username} updated profile settings.',
            target_type='User',
            target_id=current_user.id
        )

        if phone_changed or not current_user.is_phone_verified:
            current_user.is_phone_verified = False
            db.session.commit()
            issue_and_send_otp(current_user)
            return redirect(url_for('auth.verify_otp'))

        db.session.commit()
        flash('Account profile settings updated!', 'success')
        return redirect(url_for('main.settings'))

    if request.method == 'GET':
        form.full_name.data = current_user.full_name or ''
        form.email.data = current_user.email or ''
        form.household_address.data = current_user.household_address or ''
        form.phone_number.data = current_user.phone_number or ''
        form.barangay.data = current_user.barangay or 'Poblacion Ward 1'

    users = User.query.order_by(User.id.asc()).all() if current_user.is_admin else []
    sms_logs = SmsNotificationLog.query.filter_by(user_id=current_user.id).order_by(
        SmsNotificationLog.created_at.desc()
    ).limit(8).all()

    return render_template(
        'shared/settings.html',
        form=form,
        password_form=password_form,
        users=users,
        sms_logs=sms_logs,
        gateway_configured=is_sms_gateway_configured()
    )


@main_bp.route('/about')
def about():
    """Project background, RRL synthesis, and scope & limitations based on Deliverables 1-3 & LinisLink Guide."""
    return render_template('shared/about.html', landmarks=POBLACION_LANDMARKS)
