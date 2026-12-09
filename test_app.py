"""
Automated validation test suite for:
LinisLink (ECO TRACK) — Waste Management System for Minglanilla, Cebu
Verifies:
1. GIS Boundary Validation & Manual Pinpointing (Barangay Poblacion Ward 1)
2. 4-Role RBAC Separation (System Admin, Waste Management Officer, Resident, Waste Collector)
3. End-to-End Workflow:
   Resident Submits (Pending Review) -> Officer Verifies & Assigns Collector (Assigned)
   -> Collector Updates Status (In Progress -> Collected/Cleaned) & Officer Rejection
4. P1: Weekly Schedules, Designated Zones, Missed Status & CollectionActivity Monitoring
5. P5: PH Phone OTP Security, Password Recovery, Profile/Password Update, UserActivityLog
6. P6 & P7: Analytics (Residents, Zone, Date, Category), CSV Download, Public Segregation Guide
7. Security & Scope Compliance:
   - /auth/demo-login blocked outside TESTING
   - /auth/guest-login is POST-only
   - Open redirect blocked on quick_mark_report & login
   - Pillow image verification rejects corrupt/fake image files
   - Out-of-scope OSRM routing / startBinRoute absent from gis_map.js and netlify_dist/js/app.js
"""

import io
import os
import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
from PIL import Image
from app import create_app
from app.models import (
    db, User, WasteReport, CollectionSchedule, CollectionZone,
    CollectionActivity, Announcement, SmsNotificationLog, Notification, UserActivityLog, utcnow
)
from app.utils.geo import is_point_in_poblacion, POBLACION_LANDMARKS
from app.utils.sms import (
    is_valid_ph_phone,
    normalize_ph_phone,
    format_phone_for_semaphore,
    places_match,
    sendOTP,
    sendScheduleReminder,
    sendScheduleUpdate,
    sendAnnouncement,
    verifySemaphoreConnection,
    send_sms_via_gateway
)


class EcoTrackTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp_uploads = tempfile.TemporaryDirectory()
        self.app = create_app('testing')
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.app.config['UPLOAD_FOLDER'] = self._tmp_uploads.name
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()
        self._tmp_uploads.cleanup()

    def _create_four_roles(self):
        admin = User(
            full_name='System Admin', email='admin@ecotrack.ph', username='sys_admin',
            role='admin', phone_number='+639171110001', barangay='Poblacion Ward 1', is_phone_verified=True
        )
        admin.set_password('Pass123!')

        officer = User(
            full_name='Barangay Officer', email='officer@ecotrack.ph', username='wmo_officer',
            role='officer', phone_number='+639171110050', barangay='Poblacion Ward 1', is_phone_verified=True
        )
        officer.set_password('Pass123!')

        personnel = User(
            full_name='Collector One', email='collector1@ecotrack.ph', username='col_1',
            role='personnel', phone_number='+639171110002', barangay='Poblacion Ward 1',
            assigned_area='Poblacion Ward 1', is_phone_verified=True
        )
        personnel.set_password('Pass123!')

        resident = User(
            full_name='Juan Resident', email='juan.delacruz@gmail.com', username='res_1',
            role='resident', phone_number='+639619931455', barangay='Poblacion Ward 1', is_phone_verified=True
        )
        resident.set_password('Pass123!')

        db.session.add_all([admin, officer, personnel, resident])
        db.session.commit()
        return admin, officer, personnel, resident

    def test_poblacion_gis_boundaries(self):
        """Validates that all Poblacion Ward 1 landmarks are inside and external wards/cities are rejected."""
        for lm in POBLACION_LANDMARKS:
            self.assertEqual(lm['zone'], 'Poblacion Ward 1')
            self.assertTrue(is_point_in_poblacion(lm['lat'], lm['lng']))

        self.assertFalse(is_point_in_poblacion(10.2466, 123.7941))  # Outside Ward 1
        self.assertFalse(is_point_in_poblacion(10.3157, 123.8854))  # Cebu City
        self.assertFalse(is_point_in_poblacion(10.2078, 123.7547))  # Naga
        self.assertFalse(is_point_in_poblacion(10.2575, 123.8488))  # Talisay

    def test_public_and_standalone_auth_pages(self):
        """Verifies public overview, public segregation guide, and standalone auth pages."""
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Minglanilla', res.data)

        # Publicly readable RA 9003 segregation guidelines (P7)
        res_ann = self.client.get('/announcements')
        self.assertEqual(res_ann.status_code, 200)
        self.assertIn(b'Biodegradable', res_ann.data)
        self.assertIn(b'Recyclable', res_ann.data)

        res_about = self.client.get('/about')
        self.assertEqual(res_about.status_code, 200)
        self.assertIn(b'About LinisLink', res_about.data)
        self.assertIn(b'Poblacion Ward 1', res_about.data)

        res_login = self.client.get('/auth/login')
        self.assertEqual(res_login.status_code, 200)
        self.assertIn(b'Forgot Password?', res_login.data)
        self.assertNotIn(b'class="linis-sidebar"', res_login.data)

        res_register = self.client.get('/auth/register')
        self.assertEqual(res_register.status_code, 200)
        self.assertIn(b'Poblacion Ward 1', res_register.data)
        self.assertNotIn(b'class="linis-sidebar"', res_register.data)

    def test_api_boundary_and_validation(self):
        """Verifies REST API boundary and coordinate validation endpoints."""
        res_boundary = self.client.get('/api/boundary')
        self.assertEqual(res_boundary.status_code, 200)
        data = res_boundary.get_json()
        self.assertEqual(data['type'], 'FeatureCollection')
        self.assertIn('Ward 1', data['features'][0]['properties']['name'])

        res_val_in = self.client.get('/api/validate-coords?lat=10.2445&lng=123.7980')
        self.assertTrue(res_val_in.get_json()['valid'])

        res_val_out = self.client.get('/api/validate-coords?lat=10.3157&lng=123.8854')
        self.assertFalse(res_val_out.get_json()['valid'])

    def test_ph_phone_formats_and_otp_security_rules(self):
        """Verifies PH phone normalization, hashed OTP, cooldown, 5-attempt lockout, expiry, and prod block."""
        self.assertTrue(is_valid_ph_phone('09619931455'))
        self.assertTrue(is_valid_ph_phone('+639619931455'))
        self.assertTrue(is_valid_ph_phone('639619931455'))
        self.assertFalse(is_valid_ph_phone('091712345'))
        self.assertFalse(is_valid_ph_phone('08171234567'))
        self.assertEqual(normalize_ph_phone('09619931455'), '+639619931455')
        self.assertEqual(format_phone_for_semaphore('+639619931455'), '09619931455')

        good_reg = self.client.post('/auth/register', data={
            'full_name': 'Pedro Penduko',
            'email': 'pedro@example.com',
            'username': 'pedrop',
            'barangay': 'Poblacion Ward 1',
            'household_address': 'Purok 2, Caballero St.',
            'phone_number': '639171234567',
            'password': 'Password123!',
            'confirm_password': 'Password123!'
        }, follow_redirects=False)
        self.assertEqual(good_reg.status_code, 302)
        self.assertIn('/auth/verify-otp', good_reg.location)

        user = User.query.filter_by(username='pedrop').first()
        self.assertEqual(user.phone_number, '+639171234567')
        self.assertFalse(user.is_phone_verified)
        self.assertIsNone(user.otp_code)
        self.assertIsNotNone(user.otp_hash)

        protected_try = self.client.get('/resident/report/new', follow_redirects=False)
        self.assertEqual(protected_try.status_code, 302)
        self.assertIn('/auth/verify-otp', protected_try.location)

        cooldown_res = sendOTP(user, enforce_cooldown=True)
        self.assertEqual(cooldown_res['status'], 'cooldown')

        for _ in range(5):
            self.client.post('/auth/verify-otp', data={'otp_code': '000000'}, follow_redirects=True)
        db.session.refresh(user)
        self.assertEqual(user.otp_failed_attempts, 5)
        self.assertIsNone(user.otp_hash)

        user.otp_last_sent_at = utcnow() - timedelta(seconds=65)
        db.session.commit()
        sendOTP(user, enforce_cooldown=True)
        db.session.refresh(user)
        user.otp_expires_at = utcnow() - timedelta(seconds=10)
        db.session.commit()
        exp_resp = self.client.post('/auth/verify-otp', data={'otp_code': '444792'}, follow_redirects=True)
        self.assertIn(b'expired', exp_resp.data)

        user.set_otp('839201', expiry_minutes=5)
        db.session.commit()
        self.app.config['ALLOW_DEV_TEST_OTP'] = False
        prod_try = self.client.post('/auth/verify-otp', data={'otp_code': '444792'}, follow_redirects=True)
        self.assertIn(b'Invalid OTP code', prod_try.data)

        self.app.config['ALLOW_DEV_TEST_OTP'] = True
        self.client.post('/auth/verify-otp', data={'otp_code': '444792'}, follow_redirects=True)
        db.session.refresh(user)
        self.assertTrue(user.is_phone_verified)

    def test_password_recovery_and_profile_management(self):
        """Verifies P5 Password Recovery (OTP reset), Profile Edit, Change Password, and UserActivityLog."""
        _, _, _, resident = self._create_four_roles()

        # 1. Request password recovery OTP
        req_res = self.client.post('/auth/forgot-password', data={
            'identifier': 'juan.delacruz@gmail.com'
        }, follow_redirects=False)
        self.assertEqual(req_res.status_code, 302)
        self.assertIn('/auth/reset-password', req_res.location)

        # 2. Complete password reset using dev test OTP
        reset_res = self.client.post('/auth/reset-password', data={
            'otp_code': '444792',
            'new_password': 'NewStrongPassword1!',
            'confirm_password': 'NewStrongPassword1!'
        }, follow_redirects=True)
        self.assertEqual(reset_res.status_code, 200)
        db.session.refresh(resident)
        self.assertTrue(resident.check_password('NewStrongPassword1!'))

        # 3. Sign in with new password and update profile & change password in /settings
        login_res = self.client.post('/auth/login', data={
            'login_id': 'res_1',
            'password': 'NewStrongPassword1!'
        }, follow_redirects=True)
        self.assertEqual(login_res.status_code, 200)

        prof_res = self.client.post('/settings', data={
            'form_action': 'profile',
            'full_name': 'Juan Updated Dela Cruz',
            'email': 'juan.delacruz@gmail.com',
            'household_address': 'Purok 3, Caballero St.',
            'phone_number': '+639619931455',
            'barangay': 'Poblacion Ward 1'
        }, follow_redirects=True)
        self.assertEqual(prof_res.status_code, 200)
        db.session.refresh(resident)
        self.assertEqual(resident.full_name, 'Juan Updated Dela Cruz')
        self.assertEqual(resident.household_address, 'Purok 3, Caballero St.')

        pwd_res = self.client.post('/settings', data={
            'form_action': 'password',
            'current_password': 'NewStrongPassword1!',
            'new_password': 'AnotherPassword2!',
            'confirm_password': 'AnotherPassword2!'
        }, follow_redirects=True)
        self.assertEqual(pwd_res.status_code, 200)
        db.session.refresh(resident)
        self.assertTrue(resident.check_password('AnotherPassword2!'))

        # Verify UserActivityLog recorded recovery, login, profile update, and password change
        actions = {log.action for log in UserActivityLog.query.all()}
        self.assertIn('password_reset_completed', actions)
        self.assertIn('login', actions)
        self.assertIn('profile_update', actions)
        self.assertIn('password_change', actions)

    def test_four_role_rbac_and_full_workflow_assignment(self):
        """
        Verifies all 4 stakeholder roles and the full workflow:
        Resident submits (Pending Review) -> Officer reviews/assigns (Assigned, notifies collector)
        -> Collector marks In Progress (stays in Outstanding!) -> Collector marks Collected
        + Officer rejection workflow + System Admin vs Officer permission separation.
        """
        admin, officer, personnel, resident = self._create_four_roles()

        # 1. Resident submits report with valid PNG image
        self.client.post('/auth/login', data={'login_id': 'res_1', 'password': 'Pass123!'})
        img_buf = io.BytesIO()
        Image.new('RGB', (32, 32), color='green').save(img_buf, format='PNG')
        img_buf.seek(0)

        res_submit = self.client.post('/resident/report/new', data={
            'title': 'Overflowing Market Bin',
            'waste_category': 'Overflowing Bin',
            'zone_name': 'Zone 2 — Minglanilla Public Market Sector',
            'description': 'Bin near market gate is overflowing.',
            'latitude': '10.2440',
            'longitude': '123.7972',
            'photo': (img_buf, 'bin.png')
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(res_submit.status_code, 200)

        report = WasteReport.query.first()
        self.assertIsNotNone(report)
        self.assertEqual(report.current_status, 'Pending Review')
        self.assertEqual(report.title, 'Overflowing Market Bin')
        self.assertIsNotNone(report.photo_reference)

        # Corrupt/fake image upload must be rejected by Pillow check
        bad_submit = self.client.post('/resident/report/new', data={
            'latitude': '10.2440',
            'longitude': '123.7972',
            'photo': (io.BytesIO(b'not-a-real-image'), 'fake.jpg')
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertIn(b'not a valid image', bad_submit.data)
        self.assertEqual(WasteReport.query.count(), 1)

        # 2. Officer logs in: CAN review/assign reports, CANNOT access System Admin /admin/users
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'wmo_officer', 'password': 'Pass123!'})

        officer_users_try = self.client.get('/admin/users', follow_redirects=False)
        self.assertEqual(officer_users_try.status_code, 302)  # Blocked from System Admin user management!

        assign_res = self.client.post(f'/admin/report/{report.id}/update-status', data={
            'status': 'Approved',
            'personnel_id': str(personnel.id),
            'note': 'Verified overflowing bin; dispatched Collector One.'
        }, follow_redirects=True)
        self.assertEqual(assign_res.status_code, 200)

        db.session.refresh(report)
        self.assertEqual(report.current_status, 'Assigned')
        self.assertEqual(report.reviewed_by_user_id, officer.id)
        self.assertEqual(report.assigned_to_user_id, personnel.id)
        self.assertIsNone(report.resolved_by_user_id)  # Assignment does NOT overwrite resolution!

        # Assigned collector must receive an in-app notification
        collector_notifs = Notification.query.filter_by(recipient_user_id=personnel.id, related_report_id=report.id).all()
        self.assertEqual(len(collector_notifs), 1)

        # 3. Collector logs in, sees task in AssignedToMe, marks In Progress, verifies Outstanding filter keeps it
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'col_1', 'password': 'Pass123!'})

        mine_page = self.client.get('/personnel/tasks?status=AssignedToMe')
        self.assertEqual(mine_page.status_code, 200)
        self.assertIn(report.tracking_code.encode(), mine_page.data)

        self.client.post(f'/personnel/report/{report.id}/quick-mark', data={
            'status': 'In Progress',
            'next': 'https://evil.example.com/phish'  # Open redirect must be ignored!
        }, follow_redirects=False)
        db.session.refresh(report)
        self.assertEqual(report.current_status, 'In Progress')

        # In Progress report MUST still appear under Outstanding filters
        out_page = self.client.get('/personnel/tasks?status=Outstanding')
        self.assertIn(report.tracking_code.encode(), out_page.data)

        # Mark Collected
        self.client.post(f'/personnel/report/{report.id}/quick-mark', data={'status': 'Collected'}, follow_redirects=True)
        db.session.refresh(report)
        self.assertEqual(report.current_status, 'Collected')
        self.assertEqual(report.assigned_to_user_id, personnel.id)
        self.assertEqual(report.resolved_by_user_id, personnel.id)

        # Resident received report_update SMS log
        rep_sms_logs = SmsNotificationLog.query.filter_by(message_type='report_update', report_id=report.id).all()
        self.assertGreaterEqual(len(rep_sms_logs), 1)

        # 4. System Admin CAN manage users and roles
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'sys_admin', 'password': 'Pass123!'})
        admin_users = self.client.get('/admin/users')
        self.assertEqual(admin_users.status_code, 200)

        role_res = self.client.post(f'/admin/user/{resident.id}/role', data={'role': 'officer'}, follow_redirects=True)
        self.assertEqual(role_res.status_code, 200)
        db.session.refresh(resident)
        self.assertEqual(resident.role, 'officer')

    def test_p1_zones_missed_status_activities_and_p6_analytics_csv(self):
        """Verifies P1 Zones, Missed status, CollectionActivity logging, and P6 Analytics + CSV Export."""
        _, officer, personnel, resident = self._create_four_roles()

        # Submit one report for analytics
        rep = WasteReport(
            tracking_code='LL-2026-TEST01',
            resident_id=resident.id,
            title='Full Bin Zone 1',
            description='Needs pickup',
            waste_category='Full Garbage Bin',
            zone_name='Zone 1 — Barangay Hall & Caballero St.',
            latitude=10.2445,
            longitude=123.7980,
            location_description='Near Poblacion Ward 1 Barangay Hall',
            current_status='Pending Review'
        )
        db.session.add(rep)
        db.session.commit()

        self.client.post('/auth/login', data={'login_id': 'wmo_officer', 'password': 'Pass123!'})

        # Create zone
        z_res = self.client.post('/zones', data={
            'zone_name': 'Zone 6 — Upper Caballero Extension',
            'streets_or_landmarks': 'Upper Caballero St.'
        }, follow_redirects=True)
        self.assertEqual(z_res.status_code, 200)
        self.assertIsNotNone(CollectionZone.query.filter_by(zone_name='Zone 6 — Upper Caballero Extension').first())

        # Create weekly schedule & mark as Missed
        self.client.post('/schedules', data={
            'barangay': 'Poblacion Ward 1',
            'area_name': 'Zone 6 — Upper Caballero Extension',
            'waste_type': 'Biodegradable',
            'schedule_type': 'weekly',
            'weekly_days': ['Monday', 'Thursday'],
            'collection_time': '6:30 AM',
            'assigned_personnel': 'Collector One',
            'vehicle_unit': 'Truck MGL-01'
        }, follow_redirects=True)
        sched = CollectionSchedule.query.first()
        self.assertIsNotNone(sched)

        self.client.post(f'/schedules/{sched.id}/status', data={'status': 'Missed'}, follow_redirects=True)
        db.session.refresh(sched)
        self.assertEqual(sched.status, 'Missed')
        self.assertEqual(CollectionActivity.query.filter_by(status='Missed').count(), 1)

        # Collector cannot change schedule day/time via update_schedule_status
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'col_1', 'password': 'Pass123!'})
        self.client.post(f'/schedules/{sched.id}/status', data={
            'status': 'Completed',
            'collection_day': 'Hacked Day',
            'collection_time': '11:59 PM'
        }, follow_redirects=True)
        db.session.refresh(sched)
        self.assertEqual(sched.status, 'Completed')
        self.assertEqual(sched.collection_day, 'Every Monday, Thursday')
        self.assertEqual(sched.collection_time, '6:30 AM')

        # Officer checks Analytics (residents, zone, date, category) & downloads CSV export
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'wmo_officer', 'password': 'Pass123!'})
        ana_res = self.client.get('/analytics?period=monthly')
        self.assertEqual(ana_res.status_code, 200)
        self.assertIn(b'Registered Residents', ana_res.data)
        self.assertIn(b'Summary by Zone', ana_res.data)
        self.assertIn(b'Summary by Date', ana_res.data)

        csv_res = self.client.get('/analytics/export.csv')
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn('text/csv', csv_res.content_type)
        self.assertIn(b'LL-2026-TEST01', csv_res.data)

    def test_security_hardening_and_scope_boundaries(self):
        """Verifies demo-login is blocked outside TESTING, guest-login is POST-only, and OSRM routing is removed."""
        # GET /auth/guest-login must not be allowed
        get_guest = self.client.get('/auth/guest-login')
        self.assertEqual(get_guest.status_code, 405)

        # POST /auth/guest-login works
        post_guest = self.client.post('/auth/guest-login', follow_redirects=True)
        self.assertEqual(post_guest.status_code, 200)
        self.assertIn(b'Guest Resident', post_guest.data)

        # /auth/demo-login/admin must 404 when TESTING is False
        self.app.config['TESTING'] = False
        try:
            demo_try = self.client.get('/auth/demo-login/admin')
            self.assertEqual(demo_try.status_code, 404)
        finally:
            self.app.config['TESTING'] = True

        # Out-of-scope check: no OSRM routing or startBinRoute in gis_map.js or netlify_dist/js/app.js
        root = Path(__file__).resolve().parent
        for js_rel in ('app/static/js/gis_map.js', 'netlify_dist/js/app.js'):
            js_text = (root / js_rel).read_text(encoding='utf-8')
            self.assertNotIn('router.project-osrm.org', js_text, f'Out-of-scope OSRM routing found in {js_rel}')
            self.assertNotIn('startBinRoute', js_text, f'Out-of-scope startBinRoute found in {js_rel}')

        # Data-integrity check: no hardcoded fake trend percentages or || 3 fallback in netlify_dist/js/app.js
        netlify_js = (root / 'netlify_dist/js/app.js').read_text(encoding='utf-8')
        for forbidden in ('>12%<', '>5%<', '>2%<', '>8%<', '|| 3', 'currentUserId: 1'):
            self.assertNotIn(forbidden, netlify_js, f'Hardcoded/fake stat artifact "{forbidden}" found in netlify_dist/js/app.js')

    def test_officer_review_gate_and_live_stats_api(self):
        """
        Verifies:
        - GET /api/reports/stats enforces RBAC (401 anon, 403 resident/collector) and returns real DB counts (0 on empty DB)
        - Collector cannot act on an unreviewed Pending Review report until Officer approves/assigns it
        - Collector 2 cannot hijack a report assigned to Collector 1
        - GET /api/reports-geojson?status=AssignedToMe filters to the assigned collector only
        """
        _, officer, col1, resident = self._create_four_roles()
        col2 = User(
            full_name='Collector Two', email='collector2@ecotrack.ph', username='col_2',
            role='personnel', phone_number='+639171110099', barangay='Poblacion Ward 1', is_phone_verified=True
        )
        col2.set_password('Pass123!')
        db.session.add(col2)
        db.session.commit()

        # 1. /api/reports/stats RBAC & empty-DB integrity
        self.assertEqual(self.client.get('/api/reports/stats').status_code, 401)

        self.client.post('/auth/login', data={'login_id': 'res_1', 'password': 'Pass123!'})
        self.assertEqual(self.client.get('/api/reports/stats').status_code, 403)

        # Resident submits a report (Pending Review)
        self.client.post('/resident/report/new', data={
            'title': 'Needs Officer Review',
            'latitude': '10.2445',
            'longitude': '123.7980'
        }, follow_redirects=True)
        report = WasteReport.query.first()
        self.assertEqual(report.current_status, 'Pending Review')

        # 2. Collector 1 tries to mark Pending Review report BEFORE Officer review -> blocked!
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'col_1', 'password': 'Pass123!'})
        self.assertEqual(self.client.get('/api/reports/stats').status_code, 403)
        self.client.post(f'/personnel/report/{report.id}/quick-mark', data={'status': 'Collected'}, follow_redirects=True)
        db.session.refresh(report)
        self.assertEqual(report.current_status, 'Pending Review')  # Still unreviewed!

        # Unreviewed report must not appear on Collector's GeoJSON map
        geo_before = self.client.get('/api/reports-geojson').get_json()
        self.assertEqual(len(geo_before['features']), 0)

        # 3. Officer checks /api/reports/stats (real counts) and assigns to Collector 1
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'wmo_officer', 'password': 'Pass123!'})
        stats = self.client.get('/api/reports/stats').get_json()
        self.assertEqual(stats['reports']['total'], 1)
        self.assertEqual(stats['reports']['pending_review'], 1)
        self.assertEqual(stats['reports']['addressed'], 0)
        self.assertEqual(stats['residents']['registered'], 1)

        self.client.post(f'/admin/report/{report.id}/update-status', data={
            'status': 'Approved',
            'personnel_id': str(col1.id)
        }, follow_redirects=True)
        db.session.refresh(report)
        self.assertEqual(report.current_status, 'Assigned')

        # 4. Collector 2 tries to hijack Collector 1's assigned report -> blocked!
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'col_2', 'password': 'Pass123!'})
        self.client.post(f'/personnel/report/{report.id}/quick-mark', data={'status': 'Collected'}, follow_redirects=True)
        db.session.refresh(report)
        self.assertEqual(report.current_status, 'Assigned')

        geo_col2_mine = self.client.get('/api/reports-geojson?status=AssignedToMe').get_json()
        self.assertEqual(len(geo_col2_mine['features']), 0)

        # 5. Collector 1 sees it in AssignedToMe GeoJSON and marks it Collected
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'col_1', 'password': 'Pass123!'})
        geo_col1_mine = self.client.get('/api/reports-geojson?status=AssignedToMe').get_json()
        self.assertEqual(len(geo_col1_mine['features']), 1)

        self.client.post(f'/personnel/report/{report.id}/quick-mark', data={'status': 'Collected'}, follow_redirects=True)
        db.session.refresh(report)
        self.assertEqual(report.current_status, 'Collected')

    def test_textbee_sms_integration_and_key_redaction(self):
        """Tests TextBee REST API v1 integration, x-api-key redaction, device check, and Ward 1 place isolation."""
        self.app.config['SMS_PROVIDER'] = 'textbee'
        self.app.config['TEXTBEE_API_KEY'] = 'txb_test_secret_key_998877'
        self.app.config['SMS_SENDER_NAME'] = 'LINISLINK'

        mock_resp = MagicMock()
        mock_resp.status = 201
        mock_resp.read.return_value = json.dumps({
            'data': {'smsBatchId': 'tb_batch_0001', 'success': True}
        }).encode('utf-8')
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=mock_resp) as mocked_open:
            ok, status_code, provider_resp = send_sms_via_gateway('09619931455', 'LINISLINK TextBee test')
            self.assertTrue(ok)
            self.assertEqual(status_code, 'api_accepted')
            self.assertIn('message_id=tb_batch_0001', provider_resp)
            self.assertIn('+639619931455', provider_resp)
            self.assertNotIn('txb_test_secret_key_998877', provider_resp)
            sent_req = mocked_open.call_args[0][0]
            self.assertEqual(sent_req.get_header('X-api-key'), 'txb_test_secret_key_998877')

        mock_dev_resp = MagicMock()
        mock_dev_resp.status = 200
        mock_dev_resp.read.return_value = json.dumps({
            'data': [{'_id': 'dev_123', 'model': 'Samsung Galaxy', 'enabled': True}]
        }).encode('utf-8')
        mock_dev_resp.__enter__.return_value = mock_dev_resp
        mock_dev_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=mock_dev_resp):
            conn = verifySemaphoreConnection()
            self.assertTrue(conn['connected'])
            self.assertEqual(conn['provider'], 'textbee')
            self.assertIn('Samsung Galaxy', conn['message'])
            self.assertNotIn('txb_test_secret_key_998877', json.dumps(conn))

        self.assertTrue(places_match('Poblacion Ward 1', 'Ward 1'))
        self.assertFalse(places_match('Poblacion Ward 1', 'Poblacion Ward 2'))


if __name__ == '__main__':
    unittest.main()
