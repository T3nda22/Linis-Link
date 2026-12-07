from collections import OrderedDict
from flask import Blueprint, jsonify, request
from flask_login import current_user
from app.models import (
    User, WasteReport, CollectionActivity, Notification,
    OUTSTANDING_REPORT_STATUSES, ADDRESSED_REPORT_STATUSES, REJECTED_REPORT_STATUSES
)
from app.utils.geo import get_poblacion_geojson, validate_coordinates, get_nearest_landmark_label

api_bp = Blueprint('api', __name__, url_prefix='/api')

COLLECTOR_VISIBLE_STATUSES = ('Approved', 'Assigned', 'In Progress', 'Collected', 'Cleaned', 'Completed')


@api_bp.route('/boundary')
def service_boundary():
    """Returns the GeoJSON boundary for Barangay Poblacion Ward 1, Minglanilla."""
    return jsonify(get_poblacion_geojson())


@api_bp.route('/validate-coords', methods=['GET', 'POST'])
def validate_coords():
    """
    Validates coordinates against the Barangay Poblacion Ward 1 service boundary in real-time.
    Supports both query parameters (?lat=...&lng=...) and JSON body.
    """
    if request.method == 'POST' and request.is_json:
        data = request.get_json() or {}
        lat = data.get('lat')
        lng = data.get('lng')
    else:
        lat = request.args.get('lat')
        lng = request.args.get('lng')

    is_valid, error_msg = validate_coordinates(lat, lng)

    return jsonify({
        'valid': is_valid,
        'inside_poblacion': is_valid,
        'location_label': get_nearest_landmark_label(lat, lng) if is_valid else None,
        'message': error_msg if not is_valid else 'Coordinates are within Barangay Poblacion Ward 1, Minglanilla.'
    })


@api_bp.route('/reports-geojson')
def reports_geojson():
    """
    Returns GeoJSON points for shared Leaflet GIS map markers.
    - Officers & Administrators view all reports with staff details.
    - Garbage Collection Personnel view approved/assigned/active/addressed reports (plus AssignedToMe filter).
    - Residents & public visitors view sanitized non-rejected markers.
    """
    status_filter = request.args.get('status')
    category_filter = request.args.get('category')

    query = WasteReport.query

    if current_user.is_authenticated and current_user.is_personnel:
        query = query.filter(WasteReport.current_status.in_(COLLECTOR_VISIBLE_STATUSES))
    elif not (current_user.is_authenticated and current_user.is_operations_staff):
        query = query.filter(~WasteReport.current_status.in_(REJECTED_REPORT_STATUSES))

    if status_filter and status_filter != 'all':
        if status_filter == 'AssignedToMe' and current_user.is_authenticated and current_user.is_personnel:
            query = query.filter(
                WasteReport.assigned_to_user_id == current_user.id,
                WasteReport.current_status.in_(OUTSTANDING_REPORT_STATUSES)
            )
        elif status_filter in ('Outstanding', 'outstanding'):
            query = query.filter(WasteReport.current_status.in_(OUTSTANDING_REPORT_STATUSES))
        elif status_filter in ('Pending', 'Pending Review'):
            query = query.filter(WasteReport.current_status.in_(['Submitted', 'Pending', 'Pending Review']))
        elif status_filter in ('Addressed', 'addressed', 'Completed'):
            query = query.filter(WasteReport.current_status.in_(ADDRESSED_REPORT_STATUSES))
        elif status_filter == 'Rejected':
            query = query.filter(WasteReport.current_status.in_(REJECTED_REPORT_STATUSES))
        else:
            query = query.filter(WasteReport.current_status == status_filter)

    if category_filter and category_filter != 'all':
        query = query.filter(WasteReport.waste_category == category_filter)

    reports = query.order_by(WasteReport.submission_timestamp.desc()).all()

    is_staff = current_user.is_authenticated and (
        current_user.is_admin or current_user.is_officer or current_user.is_personnel
    )
    features = [r.to_geojson_feature(public_view=not is_staff) for r in reports]

    return jsonify({
        'type': 'FeatureCollection',
        'features': features
    })


@api_bp.route('/reports/stats')
def reports_stats():
    """
    Live database aggregate statistics endpoint for authorized Officers & System Administrators.
    Returns real counts from SQLAlchemy tables (zero hardcoded/mocked figures).
    """
    if not current_user.is_authenticated:
        return jsonify({'error': 'Authentication required.'}), 401
    if not current_user.is_operations_staff:
        return jsonify({'error': 'Forbidden. Officer or Administrator privileges required.'}), 403

    all_reports = WasteReport.query.order_by(WasteReport.submission_timestamp.desc()).all()
    all_activities = CollectionActivity.query.all()

    total_reports = len(all_reports)
    pending_review = sum(1 for r in all_reports if r.current_status in ('Submitted', 'Pending', 'Pending Review'))
    approved = sum(1 for r in all_reports if r.current_status == 'Approved')
    assigned = sum(1 for r in all_reports if r.current_status == 'Assigned')
    in_progress = sum(1 for r in all_reports if r.current_status == 'In Progress')
    outstanding = sum(1 for r in all_reports if r.is_outstanding)
    collected = sum(1 for r in all_reports if r.current_status == 'Collected')
    cleaned = sum(1 for r in all_reports if r.current_status == 'Cleaned')
    addressed = sum(1 for r in all_reports if r.is_addressed)
    rejected = sum(1 for r in all_reports if r.is_rejected)

    non_rejected = max(0, total_reports - rejected)
    resolution_rate = round((addressed / non_rejected) * 100, 1) if non_rejected > 0 else 0.0

    by_category = {}
    by_zone = {}
    by_date = OrderedDict()
    for r in all_reports:
        by_category[r.waste_category] = by_category.get(r.waste_category, 0) + 1
        z = (r.zone_name or r.location_description or 'Barangay Poblacion Ward 1').strip()
        by_zone.setdefault(z, {'total': 0, 'outstanding': 0, 'addressed': 0, 'rejected': 0})
        by_zone[z]['total'] += 1
        if r.is_addressed:
            by_zone[z]['addressed'] += 1
        elif r.is_rejected:
            by_zone[z]['rejected'] += 1
        else:
            by_zone[z]['outstanding'] += 1

        d_key = r.submission_timestamp.strftime('%Y-%m-%d') if r.submission_timestamp else 'Unknown'
        by_date.setdefault(d_key, {'total': 0, 'outstanding': 0, 'addressed': 0})
        by_date[d_key]['total'] += 1
        if r.is_addressed:
            by_date[d_key]['addressed'] += 1
        elif r.is_outstanding:
            by_date[d_key]['outstanding'] += 1

    return jsonify({
        'residents': {
            'registered': User.query.filter_by(role='resident', is_guest=False).count(),
            'active_collectors': User.query.filter_by(role='personnel', account_status='active').count()
        },
        'reports': {
            'total': total_reports,
            'pending_review': pending_review,
            'approved': approved,
            'assigned': assigned,
            'in_progress': in_progress,
            'outstanding': outstanding,
            'addressed': addressed,
            'collected': collected,
            'cleaned': cleaned,
            'rejected': rejected,
            'resolution_rate': resolution_rate
        },
        'collection_activities': {
            'total': len(all_activities),
            'scheduled': sum(1 for a in all_activities if a.status == 'Scheduled'),
            'in_progress': sum(1 for a in all_activities if a.status == 'In Progress'),
            'completed': sum(1 for a in all_activities if a.status == 'Completed'),
            'delayed': sum(1 for a in all_activities if a.status == 'Delayed'),
            'missed': sum(1 for a in all_activities if a.status == 'Missed')
        },
        'by_category': by_category,
        'by_zone': by_zone,
        'by_date': dict(by_date)
    })


@api_bp.route('/notifications/unread-count')
def unread_notifications_count():
    """Returns number of unread notifications for navbar badge."""
    if not current_user.is_authenticated:
        return jsonify({'count': 0})
    count = Notification.query.filter_by(
        recipient_user_id=current_user.id,
        read_status=False
    ).count()
    return jsonify({'count': count})
