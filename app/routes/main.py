from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user, login_required
from app.models import db, User, WasteReport, CollectionSchedule, Announcement, ReportStatusHistory
from app.utils.geo import POBLACION_LANDMARKS

main_bp = Blueprint('main', __name__)


def _get_default_schedules():
    schedules = CollectionSchedule.query.order_by(CollectionSchedule.id.asc()).all()
    if not schedules:
        defaults = [
            CollectionSchedule(
                area_name='Poblacion Proper',
                waste_type='Residual Waste',
                collection_day='Apr. 25, 2026 (Fri)',
                collection_time='06:00 AM - 08:30 AM',
                assigned_personnel='Danilo Santos',
                vehicle_unit='Truck MGL-01',
                status='On Schedule'
            ),
            CollectionSchedule(
                area_name='San Francisco / Ward 2',
                waste_type='Recyclable',
                collection_day='Apr. 26, 2026 (Sat)',
                collection_time='06:30 AM - 09:00 AM',
                assigned_personnel='Ramon Fernandez',
                vehicle_unit='Eco-Truck MGL-02',
                status='On Schedule'
            ),
            CollectionSchedule(
                area_name='Talima / Ward 3',
                waste_type='Biodegradable',
                collection_day='Apr. 27, 2026 (Sun)',
                collection_time='06:00 AM - 08:30 AM',
                assigned_personnel='Danilo Santos',
                vehicle_unit='Truck MGL-01',
                status='On Schedule'
            ),
            CollectionSchedule(
                area_name='Poblacion Ward 1 (Public Market)',
                waste_type='Biodegradable',
                collection_day='Apr. 28, 2026 (Mon)',
                collection_time='05:30 AM - 08:00 AM',
                assigned_personnel='Ramon Fernandez',
                vehicle_unit='Truck MGL-01',
                status='On Schedule'
            ),
            CollectionSchedule(
                area_name='Poblacion Ward 4',
                waste_type='Residual Waste',
                collection_day='Apr. 29, 2026 (Tue)',
                collection_time='06:00 AM - 09:00 AM',
                assigned_personnel='Danilo Santos',
                vehicle_unit='Eco-Truck MGL-02',
                status='On Schedule'
            )
        ]
        db.session.add_all(defaults)
        db.session.commit()
        schedules = CollectionSchedule.query.order_by(CollectionSchedule.id.asc()).all()
    return schedules


def _get_default_announcements():
    items = Announcement.query.order_by(Announcement.id.desc()).all()
    if not items:
        defaults = [
            Announcement(
                title='Minglanilla Poblacion Weekend Community Clean-Up Drive',
                category='Clean-Up Drive',
                content='Join Barangay Poblacion officials, youth volunteers, and LinisLink coordinators for our monthly coastal and street clean-up starting at Minglanilla Plaza.',
                event_date='Saturday, 06:00 AM - 10:00 AM',
                location='Minglanilla Town Plaza & Poblacion Wards 1–4'
            ),
            Announcement(
                title='Strict Enforcement of RA 9003 Household Waste Segregation',
                category='Segregation Advisory',
                content='All households and commercial stalls near Minglanilla Public Market are reminded to separate Biodegradable, Recyclable, and Residual waste prior to scheduled truck collection.',
                event_date='Effective Daily',
                location='Municipality of Minglanilla, Cebu'
            ),
            Announcement(
                title='Special Bulky & Recyclable Collection Request Schedule',
                category='Collection Schedule',
                content='Residents with bulky or recyclable waste may pinpoint their location on the LinisLink GIS map every Saturday for dedicated MRF recovery pickup.',
                event_date='Every Saturday',
                location='Barangay Poblacion Wards 1–4'
            )
        ]
        db.session.add_all(defaults)
        db.session.commit()
        items = Announcement.query.order_by(Announcement.id.desc()).all()
    return items


@main_bp.route('/')
def index():
    """LinisLink Main Dashboard with live GIS map, KPI cards, Recent Reports, and Upcoming Collection Schedule."""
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
def schedules():
    """Waste Collection Schedule Management (LinisLink PDF Module B)."""
    if request.method == 'POST':
        area_name = request.form.get('area_name', '').strip()
        waste_type = request.form.get('waste_type', 'Residual Waste').strip()
        collection_day = request.form.get('collection_day', '').strip()
        collection_time = request.form.get('collection_time', '06:00 AM - 09:00 AM').strip()
        assigned_personnel = request.form.get('assigned_personnel', 'Danilo Santos').strip()
        vehicle_unit = request.form.get('vehicle_unit', 'Truck MGL-01').strip()
        status = request.form.get('status', 'On Schedule').strip()

        if area_name and collection_day:
            sched = CollectionSchedule(
                area_name=area_name,
                waste_type=waste_type,
                collection_day=collection_day,
                collection_time=collection_time,
                assigned_personnel=assigned_personnel,
                vehicle_unit=vehicle_unit,
                status=status
            )
            db.session.add(sched)
            db.session.commit()
            flash(f'Collection schedule for {area_name} ({waste_type}) published!', 'success')
            return redirect(url_for('main.schedules'))

    all_schedules = _get_default_schedules()
    personnel_list = User.query.filter_by(role='personnel').all()
    return render_template(
        'shared/schedules.html',
        schedules=all_schedules,
        personnel_list=personnel_list
    )


@main_bp.route('/schedules/<int:schedule_id>/status', methods=['POST'])
def update_schedule_status(schedule_id):
    """Updates a collection schedule status (On Schedule, In Progress, Completed, Delayed)."""
    sched = CollectionSchedule.query.get_or_404(schedule_id)
    new_status = request.form.get('status', 'On Schedule')
    sched.status = new_status
    db.session.commit()
    flash(f'Schedule for {sched.area_name} updated to {new_status}.', 'info')
    return redirect(url_for('main.schedules'))


@main_bp.route('/announcements', methods=['GET', 'POST'])
def announcements():
    """Waste Segregation Information, Education & Community Announcements (LinisLink PDF Module G & 4.D)."""
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        category = request.form.get('category', 'Community Advisory').strip()
        content = request.form.get('content', '').strip()
        event_date = request.form.get('event_date', 'Effective Immediately').strip()
        location = request.form.get('location', 'Barangay Poblacion, Minglanilla').strip()
        if title and content:
            ann = Announcement(
                title=title,
                category=category,
                content=content,
                event_date=event_date,
                location=location
            )
            db.session.add(ann)
            db.session.commit()
            flash('Community announcement published!', 'success')
            return redirect(url_for('main.announcements'))

    all_announcements = _get_default_announcements()
    return render_template('shared/announcements.html', announcements=all_announcements)


@main_bp.route('/analytics')
def analytics():
    """Dashboard Analytics & Printable Summary Reports (LinisLink PDF Module H)."""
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


@main_bp.route('/settings')
def settings():
    """System Settings, Role Switcher, and Account Overview."""
    users = User.query.order_by(User.id.asc()).all()
    return render_template('shared/settings.html', users=users)


@main_bp.route('/about')
def about():
    """Project background, RRL synthesis, and scope & limitations based on Deliverables 1 and 2 & LinisLink Guide."""
    return render_template('shared/about.html', landmarks=POBLACION_LANDMARKS)
