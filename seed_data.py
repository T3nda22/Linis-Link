"""
Database initialization, user account seeding, and sample pinpointed bin reports for:
Linis-Link — A Proposed Waste Management System for Minglanilla, Cebu
Piloted in Barangay Poblacion, Minglanilla, Cebu.
"""

from datetime import datetime, timedelta
from app import create_app
from app.models import db, User, WasteReport, ReportStatusHistory, Notification

app = create_app('development')


def seed_all():
    with app.app_context():
        db.drop_all()
        db.create_all()

        # 1. Seed System Users for the 3 Roles (Administrator, Garbage Collection Personnel, Resident)
        users_data = [
            {
                'full_name': 'Engr. Roberto Alcantara',
                'email': 'admin@ecotrack.ph',
                'username': 'admin',
                'password': 'AdminPass123!',
                'role': 'admin',
                'phone_number': '0917-555-0100',
                'account_status': 'active'
            },
            {
                'full_name': 'Danilo Santos',
                'email': 'collector1@ecotrack.ph',
                'username': 'danilo_collector',
                'password': 'CollectorPass123!',
                'role': 'personnel',
                'phone_number': '0918-555-0201',
                'account_status': 'active'
            },
            {
                'full_name': 'Ramon Fernandez',
                'email': 'collector2@ecotrack.ph',
                'username': 'ramon_collector',
                'password': 'CollectorPass123!',
                'role': 'personnel',
                'phone_number': '0918-555-0202',
                'account_status': 'active'
            },
            {
                'full_name': 'Juan Dela Cruz',
                'email': 'juan.delacruz@gmail.com',
                'username': 'juandc',
                'password': 'ResidentPass123!',
                'role': 'resident',
                'phone_number': '0919-555-0301',
                'account_status': 'active'
            },
            {
                'full_name': 'Maria Clara Santos',
                'email': 'maria.santos@gmail.com',
                'username': 'mariaclara',
                'password': 'ResidentPass123!',
                'role': 'resident',
                'phone_number': '0919-555-0302',
                'account_status': 'active'
            }
        ]

        created_users = {}
        for u in users_data:
            user = User(
                full_name=u['full_name'],
                email=u['email'],
                username=u['username'],
                role=u['role'],
                phone_number=u['phone_number'],
                account_status=u['account_status']
            )
            user.set_password(u['password'])
            db.session.add(user)
            db.session.flush()
            created_users[u['username']] = user

        admin = created_users['admin']
        danilo = created_users['danilo_collector']
        ramon = created_users['ramon_collector']
        juan = created_users['juandc']
        maria = created_users['mariaclara']

        now = datetime.utcnow()

        # 2. Seed Realistic Sample Pinpointed Garbage Bin Reports in Minglanilla Poblacion
        sample_reports = [
            {
                'tracking_code': 'LL-2026-101A',
                'resident': juan,
                'title': 'Full Garbage Bin',
                'waste_category': 'Full Garbage Bin',
                'location_description': 'Near Minglanilla Public Market, Poblacion Ward 1, Minglanilla',
                'description': 'Pinpointed full garbage bin at Near Minglanilla Public Market, Poblacion Ward 1 (10.244000, 123.797200).',
                'latitude': 10.2440,
                'longitude': 123.7972,
                'status': 'Pending',
                'submitted_ago_hours': 2
            },
            {
                'tracking_code': 'LL-2026-102B',
                'resident': maria,
                'title': 'Full Garbage Bin',
                'waste_category': 'Overflowing Bin',
                'location_description': 'Near Immaculate Heart of Mary Parish Church, Poblacion Ward 3, Minglanilla',
                'description': 'Pinpointed full garbage bin near the parish plaza roadside collection point.',
                'latitude': 10.2452,
                'longitude': 123.7963,
                'status': 'Pending',
                'submitted_ago_hours': 3
            },
            {
                'tracking_code': 'LL-2026-103C',
                'resident': juan,
                'title': 'Full Garbage Bin',
                'waste_category': 'Full Garbage Bin',
                'location_description': 'Near Poblacion Ward 1 Barangay Hall (Caballero St.), Minglanilla',
                'description': 'Pinpointed full garbage bin along Caballero St. awaiting collection.',
                'latitude': 10.2445,
                'longitude': 123.7980,
                'status': 'Pending',
                'submitted_ago_hours': 5
            },
            {
                'tracking_code': 'LL-2026-104D',
                'resident': maria,
                'title': 'Full Garbage Bin',
                'waste_category': 'Bins Needing Cleaning',
                'location_description': 'Near Poblacion Ward 4 Barangay Hall, Poblacion Ward 4, Minglanilla',
                'description': 'Pinpointed garbage bin in Ward 4 that is full and in need of cleaning.',
                'latitude': 10.2466,
                'longitude': 123.7941,
                'status': 'Pending',
                'submitted_ago_hours': 6
            },
            {
                'tracking_code': 'LL-2026-105E',
                'resident': juan,
                'title': 'Full Garbage Bin',
                'waste_category': 'Full Garbage Bin',
                'location_description': 'Near Minglanilla Municipal Hall, Poblacion Ward 3, Minglanilla',
                'description': 'Pinpointed full garbage bin near the municipal hall perimeter.',
                'latitude': 10.2458,
                'longitude': 123.7968,
                'status': 'Collected',
                'resolved_by': danilo,
                'collection_notes': 'Garbage bin emptied and collected during Poblacion morning route.',
                'submitted_ago_hours': 12,
                'resolved_ago_hours': 8
            },
            {
                'tracking_code': 'LL-2026-106F',
                'resident': maria,
                'title': 'Full Garbage Bin',
                'waste_category': 'Bins Needing Cleaning',
                'location_description': 'Near Minglanilla Central Elementary School, Poblacion Ward 2, Minglanilla',
                'description': 'Pinpointed bin outside the school gate requiring collection and cleaning.',
                'latitude': 10.2435,
                'longitude': 123.7955,
                'status': 'Cleaned',
                'resolved_by': ramon,
                'collection_notes': 'Bin emptied, sanitized, and surrounding sidewalk swept clean.',
                'submitted_ago_hours': 18,
                'resolved_ago_hours': 14
            }
        ]

        for sr in sample_reports:
            sub_time = now - timedelta(hours=sr['submitted_ago_hours'])
            res_time = (now - timedelta(hours=sr['resolved_ago_hours'])) if sr.get('resolved_ago_hours') else None

            report = WasteReport(
                tracking_code=sr['tracking_code'],
                resident_id=sr['resident'].id,
                title=sr['title'],
                description=sr['description'],
                waste_category=sr['waste_category'],
                latitude=sr['latitude'],
                longitude=sr['longitude'],
                location_description=sr['location_description'],
                current_status=sr['status'],
                resolved_by_user_id=sr['resolved_by'].id if sr.get('resolved_by') else None,
                resolved_timestamp=res_time,
                collection_notes=sr.get('collection_notes'),
                submission_timestamp=sub_time,
                last_updated_timestamp=res_time or sub_time
            )
            db.session.add(report)
            db.session.flush()

            # Initial submission history
            db.session.add(ReportStatusHistory(
                report_id=report.id,
                previous_status='None',
                new_status='Pending',
                updated_by_user_id=sr['resident'].id,
                timestamp=sub_time,
                note='Resident pinpointed full garbage bin on the GIS map and submitted report.'
            ))

            if sr['status'] in ('Collected', 'Cleaned') and sr.get('resolved_by'):
                db.session.add(ReportStatusHistory(
                    report_id=report.id,
                    previous_status='Pending',
                    new_status=sr['status'],
                    updated_by_user_id=sr['resolved_by'].id,
                    timestamp=res_time,
                    note=sr.get('collection_notes')
                ))
                db.session.add(Notification(
                    recipient_user_id=sr['resident'].id,
                    related_report_id=report.id,
                    title=f"Bin Marked as {sr['status']} ({report.tracking_code})",
                    notification_message=f"Your reported bin at {report.location_description} was marked as {sr['status']} by {sr['resolved_by'].full_name}.",
                    read_status=False,
                    created_timestamp=res_time
                ))

        db.session.commit()
        print("Linis-Link database initialized with 5 user accounts and 6 sample Minglanilla Poblacion reports!")


if __name__ == '__main__':
    seed_all()
