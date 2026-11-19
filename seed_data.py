"""
Database initialization, user account seeding, sample waste reports, collection schedules,
and community announcements for:
LinisLink — A Community-Based Waste Collection and Management Monitoring System
Piloted in Barangay Poblacion, Minglanilla, Cebu.
"""

from datetime import datetime, timedelta
from app import create_app
from app.models import db, User, WasteReport, ReportStatusHistory, Notification, CollectionSchedule, Announcement

app = create_app('development')


def seed_all():
    with app.app_context():
        db.drop_all()
        db.create_all()

        # 1. Seed System Users for the Roles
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
                'title': 'Overflowing Waste Bin',
                'waste_category': 'Overflowing Bin',
                'location_description': 'Poblacion Proper, Near Minglanilla Public Market',
                'description': 'Public waste bin at Poblacion Proper market entrance is overflowing and needs immediate collection.',
                'latitude': 10.2440,
                'longitude': 123.7972,
                'status': 'Pending',
                'submitted_ago_hours': 2
            },
            {
                'tracking_code': 'LL-2026-102B',
                'resident': maria,
                'title': 'Uncollected Garbage',
                'waste_category': 'Uncollected Garbage',
                'location_description': 'Poblacion Ward 3, Immaculate Heart of Mary Parish Plaza',
                'description': 'Stacked garbage bags along the roadside pickup point awaiting collection truck.',
                'latitude': 10.2452,
                'longitude': 123.7963,
                'status': 'In Progress',
                'resolved_by': danilo,
                'collection_notes': 'Assigned to Danilo Santos (Truck MGL-01) — collection crew en route.',
                'submitted_ago_hours': 3,
                'resolved_ago_hours': 1
            },
            {
                'tracking_code': 'LL-2026-103C',
                'resident': juan,
                'title': 'Improper Waste Disposal',
                'waste_category': 'Scattered Waste',
                'location_description': 'Near Main Road, Poblacion Ward 1 (Caballero St.)',
                'description': 'Unsegregated plastic and residual waste bags left beside the corner receptacle.',
                'latitude': 10.2445,
                'longitude': 123.7980,
                'status': 'Collected',
                'resolved_by': danilo,
                'collection_notes': 'Collected 45 kg of residual waste and cleared roadside corner.',
                'submitted_ago_hours': 5,
                'resolved_ago_hours': 2
            },
            {
                'tracking_code': 'LL-2026-104D',
                'resident': maria,
                'title': 'Full Garbage Bin',
                'waste_category': 'Full Garbage Bin',
                'location_description': 'Poblacion Ward 4 Barangay Hall Corner, Minglanilla',
                'description': 'Pinpointed full community garbage bin in Ward 4 awaiting pickup.',
                'latitude': 10.2466,
                'longitude': 123.7941,
                'status': 'Pending',
                'submitted_ago_hours': 4
            },
            {
                'tracking_code': 'LL-2026-105E',
                'resident': juan,
                'title': 'Bins Needing Cleaning',
                'waste_category': 'Bins Needing Cleaning',
                'location_description': 'Poblacion Ward 2 (Ward 2-Tulay Road), Minglanilla',
                'description': 'Roadside waste bin requires emptying and sanitation.',
                'latitude': 10.2430,
                'longitude': 123.7940,
                'status': 'In Progress',
                'resolved_by': ramon,
                'collection_notes': 'Ramon Fernandez dispatched with Eco-Truck MGL-02.',
                'submitted_ago_hours': 6,
                'resolved_ago_hours': 2
            },
            {
                'tracking_code': 'LL-2026-106F',
                'resident': maria,
                'title': 'Full Garbage Bin',
                'waste_category': 'Full Garbage Bin',
                'location_description': 'Minglanilla Central Elementary School, Poblacion Ward 2',
                'description': 'Pinpointed bin outside the school gate requiring collection and cleaning.',
                'latitude': 10.2435,
                'longitude': 123.7955,
                'status': 'Cleaned',
                'resolved_by': ramon,
                'collection_notes': 'Bin emptied, sanitized, and surrounding sidewalk swept clean.',
                'submitted_ago_hours': 9,
                'resolved_ago_hours': 6
            },
            {
                'tracking_code': 'LL-2026-107G',
                'resident': juan,
                'title': 'Overflowing Waste Bin',
                'waste_category': 'Overflowing Bin',
                'location_description': 'Poblacion Ward 3 Barangay Hall (Villordon St.)',
                'description': 'Full recyclable and residual bin along Villordon Street.',
                'latitude': 10.2461,
                'longitude': 123.7963,
                'status': 'Pending',
                'submitted_ago_hours': 7
            },
            {
                'tracking_code': 'LL-2026-108H',
                'resident': maria,
                'title': 'Full Garbage Bin',
                'waste_category': 'Full Garbage Bin',
                'location_description': 'Minglanilla Municipal Hall Perimeter, Poblacion Ward 3',
                'description': 'Public waste bin near municipal plaza walkway.',
                'latitude': 10.2458,
                'longitude': 123.7968,
                'status': 'Collected',
                'resolved_by': danilo,
                'collection_notes': 'Collected during morning scheduled route and transported to Minglanilla MRF.',
                'submitted_ago_hours': 12,
                'resolved_ago_hours': 8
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
                resolved_timestamp=res_time if sr['status'] in ('Collected', 'Cleaned') else None,
                collection_notes=sr.get('collection_notes'),
                submission_timestamp=sub_time,
                last_updated_timestamp=res_time or sub_time
            )
            db.session.add(report)
            db.session.flush()

            db.session.add(ReportStatusHistory(
                report_id=report.id,
                previous_status='None',
                new_status='Pending',
                updated_by_user_id=sr['resident'].id,
                timestamp=sub_time,
                note='Resident pinpointed waste location on the LinisLink GIS map.'
            ))

            if sr['status'] in ('In Progress', 'Collected', 'Cleaned') and sr.get('resolved_by'):
                db.session.add(ReportStatusHistory(
                    report_id=report.id,
                    previous_status='Pending',
                    new_status=sr['status'],
                    updated_by_user_id=sr['resolved_by'].id,
                    timestamp=res_time or now,
                    note=sr.get('collection_notes')
                ))
                db.session.add(Notification(
                    recipient_user_id=sr['resident'].id,
                    related_report_id=report.id,
                    title=f"Report {sr['status']} ({report.tracking_code})",
                    notification_message=f"Your report at {report.location_description} is now {sr['status']} ({sr['resolved_by'].full_name}).",
                    read_status=False,
                    created_timestamp=res_time or now
                ))

        # 3. Seed Collection Schedules matching the LinisLink UI Mockup & PDF Module B
        schedules = [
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
        db.session.add_all(schedules)

        # 4. Seed Community Announcements & Clean-Up Drives (LinisLink PDF Module G & 4.D)
        announcements = [
            Announcement(
                title='Minglanilla Poblacion Weekend Community Clean-Up Drive',
                category='Clean-Up Drive',
                content='Join Barangay Poblacion officials, youth volunteers, and LinisLink coordinators for our monthly street and drainage clean-up starting at Minglanilla Town Plaza.',
                event_date='Saturday, 06:00 AM - 10:00 AM',
                location='Minglanilla Town Plaza & Poblacion Wards 1–4'
            ),
            Announcement(
                title='RA 9003 Household & Market Waste Segregation Reminder',
                category='Segregation Advisory',
                content='All households and commercial stalls in Minglanilla Poblacion are reminded to separate Biodegradable, Recyclable, and Residual waste prior to scheduled truck collection.',
                event_date='Effective Daily',
                location='Municipality of Minglanilla, Cebu'
            ),
            Announcement(
                title='Special Recyclable & Bulky Waste Recovery Schedule',
                category='Collection Schedule',
                content='Residents with recyclable materials (PET bottles, cardboard, metal, glass) may pinpoint their collection point on the LinisLink map every Saturday for MRF pickup.',
                event_date='Every Saturday',
                location='Barangay Poblacion Wards 1–4'
            )
        ]
        db.session.add_all(announcements)

        db.session.commit()
        print("LinisLink database initialized with 5 user accounts, 8 sample Minglanilla reports, 5 schedules, and 3 announcements!")


if __name__ == '__main__':
    seed_all()
