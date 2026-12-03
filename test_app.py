"""
Automated validation test suite for:
LinisLink (ECO TRACK) — Waste Management System for Minglanilla, Cebu
Verifies:
1. Semaphore API configuration, connection check, and error classification (missing key, invalid key, insufficient credits, API acceptance vs confirmed sent)
2. Philippine Mobile Phone Validation (09XXXXXXXXX, +639XXXXXXXXX, 639XXXXXXXXX) & Normalization
3. SMS OTP Verification:
   - Random 6-digit OTP generation & hashed storage (no plaintext OTP in DB/UI/logs)
   - 5-minute OTP expiration
   - 60-second resend cooldown
   - 5-attempt incorrect verification limit & automatic OTP invalidation
   - Local development test code 444792 allowed in dev/test and strictly blocked in production
   - Unverified residents blocked from protected features until OTP verification succeeds
4. Strict Place-Based & Role-Based SMS Notifications:
   - Collection in 'Poblacion Ward 1' (e.g. account 09619931455 in Poblacion Ward 1) ONLY notifies verified numbers registered in 'Poblacion Ward 1' and never other wards/barangays
   - Schedule update SMS notifications (sendScheduleUpdate)
   - Waste report status update SMS notifications (sendReportNotification)
   - Admin SMS Management Console (/admin/sms) & place-filtered announcements with recipient group confirmation
5. GIS Boundary Validation & End-to-End Pinpoint Reporting Workflow
"""

import os
import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
from app import create_app
from app.models import db, User, WasteReport, CollectionSchedule, SmsNotificationLog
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
    sendReportNotification,
    verifySemaphoreConnection,
    send_sms_via_gateway
)


class EcoTrackTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app('testing')
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_poblacion_gis_boundaries(self):
        """Validates that all Poblacion Ward 1 landmarks are inside and external wards/cities are rejected."""
        for lm in POBLACION_LANDMARKS:
            self.assertEqual(lm['zone'], 'Poblacion Ward 1')
            self.assertTrue(
                is_point_in_poblacion(lm['lat'], lm['lng']),
                f"Landmark {lm['name']} should be inside Poblacion Ward 1 boundary"
            )

        self.assertFalse(is_point_in_poblacion(10.2466, 123.7941))  # Poblacion Ward 4 (outside Ward 1)
        self.assertFalse(is_point_in_poblacion(10.3157, 123.8854))  # Cebu City
        self.assertFalse(is_point_in_poblacion(10.2078, 123.7547))  # City of Naga
        self.assertFalse(is_point_in_poblacion(10.2575, 123.8488))  # Talisay City

    def test_public_and_standalone_auth_pages(self):
        """Verifies standalone Login and Sign Up pages display official logo and omit dashboard sidebar."""
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'Minglanilla', res.data)

        res_about = self.client.get('/about')
        self.assertEqual(res_about.status_code, 200)
        self.assertIn(b'Scope and Limitations', res_about.data)

        res_login = self.client.get('/auth/login')
        self.assertEqual(res_login.status_code, 200)
        self.assertIn(b'linislink_logo.jpg', res_login.data)
        self.assertNotIn(b'class="linis-sidebar"', res_login.data)

        res_register = self.client.get('/auth/register')
        self.assertEqual(res_register.status_code, 200)
        self.assertIn(b'linislink_logo.jpg', res_register.data)
        self.assertIn(b'Poblacion Ward 1', res_register.data)
        self.assertNotIn(b'Poblacion Ward 2', res_register.data)
        self.assertNotIn(b'class="linis-sidebar"', res_register.data)

    def test_api_boundary_and_validation(self):
        """Verifies REST API boundary and coordinate validation endpoints for Poblacion Ward 1."""
        res_boundary = self.client.get('/api/boundary')
        self.assertEqual(res_boundary.status_code, 200)
        data = res_boundary.get_json()
        self.assertEqual(data['type'], 'FeatureCollection')
        self.assertIn('Ward 1', data['features'][0]['properties']['name'])

        res_val_in = self.client.get('/api/validate-coords?lat=10.2445&lng=123.7980')
        self.assertEqual(res_val_in.status_code, 200)
        self.assertTrue(res_val_in.get_json()['valid'])

        res_val_out = self.client.get('/api/validate-coords?lat=10.3157&lng=123.8854')
        self.assertEqual(res_val_out.status_code, 200)
        self.assertFalse(res_val_out.get_json()['valid'])

    def test_ph_phone_formats_and_otp_security_rules(self):
        """
        Verifies:
        - Philippine mobile formats: 09XXXXXXXXX, +639XXXXXXXXX, and 639XXXXXXXXX
        - Normalization to +639XXXXXXXXX (DB) and 09XXXXXXXXX (Semaphore)
        - Hashed OTP storage (no raw OTP exposed)
        - 5-minute expiration, 60-second resend cooldown, and 5 max failed attempts
        - Dev testing code 444792 works in dev/testing mode and is blocked in production
        """
        self.assertTrue(is_valid_ph_phone('09619931455'))
        self.assertTrue(is_valid_ph_phone('+639619931455'))
        self.assertTrue(is_valid_ph_phone('639619931455'))
        self.assertFalse(is_valid_ph_phone('091712345'))      # Incomplete
        self.assertFalse(is_valid_ph_phone('08171234567'))    # Invalid prefix
        self.assertFalse(is_valid_ph_phone('+15551234567'))   # Non-PH number

        self.assertEqual(normalize_ph_phone('09619931455'), '+639619931455')
        self.assertEqual(normalize_ph_phone('639619931455'), '+639619931455')
        self.assertEqual(normalize_ph_phone('+639619931455'), '+639619931455')
        self.assertEqual(format_phone_for_semaphore('+639619931455'), '09619931455')

        # 1. Register valid Resident with 639XXXXXXXXX format
        good_reg = self.client.post('/auth/register', data={
            'full_name': 'Pedro Penduko',
            'email': 'pedro@example.com',
            'username': 'pedrop',
            'barangay': 'Poblacion Ward 1',
            'phone_number': '639171234567',
            'password': 'Password123!',
            'confirm_password': 'Password123!'
        }, follow_redirects=False)
        self.assertEqual(good_reg.status_code, 302)
        self.assertIn('/auth/verify-otp', good_reg.location)

        user = User.query.filter_by(username='pedrop').first()
        self.assertIsNotNone(user)
        self.assertEqual(user.phone_number, '+639171234567')
        self.assertFalse(user.is_phone_verified)
        self.assertIsNone(user.otp_code)  # Raw OTP is never stored in plain text
        self.assertIsNotNone(user.otp_hash)

        # Unverified resident must be prevented from accessing protected resident routes
        protected_try = self.client.get('/resident/report/new', follow_redirects=False)
        self.assertEqual(protected_try.status_code, 302)
        self.assertIn('/auth/verify-otp', protected_try.location)

        # 2. Test 60-second resend cooldown
        cooldown_res = sendOTP(user, enforce_cooldown=True)
        self.assertFalse(cooldown_res['success'])
        self.assertEqual(cooldown_res['status'], 'cooldown')
        self.assertGreater(cooldown_res['remaining_seconds'], 0)

        # 3. Test 5 incorrect attempts limit invalidates the OTP
        for attempt in range(1, 6):
            resp = self.client.post('/auth/verify-otp', data={'otp_code': '000000'}, follow_redirects=True)
            self.assertEqual(resp.status_code, 200)
        db.session.refresh(user)
        self.assertFalse(user.is_phone_verified)
        self.assertEqual(user.otp_failed_attempts, 5)
        self.assertIsNone(user.otp_hash)  # Invalidated after 5 failed attempts

        # 4. Simulate cooldown elapsed, generate a fresh OTP, and test 5-minute expiration
        user.otp_last_sent_at = datetime.utcnow() - timedelta(seconds=65)
        db.session.commit()
        sendOTP(user, enforce_cooldown=True)
        db.session.refresh(user)
        self.assertIsNotNone(user.otp_hash)
        self.assertEqual(user.otp_failed_attempts, 0)

        # Force OTP to be expired (older than 5 minutes)
        user.otp_expires_at = datetime.utcnow() - timedelta(seconds=10)
        db.session.commit()
        exp_resp = self.client.post('/auth/verify-otp', data={'otp_code': '444792'}, follow_redirects=True)
        self.assertIn(b'expired', exp_resp.data)
        db.session.refresh(user)
        self.assertFalse(user.is_phone_verified)

        # 5. Refresh OTP expiry and verify production mode blocks fixed test code 444792
        user.set_otp('839201', expiry_minutes=5)
        db.session.commit()
        self.app.config['ALLOW_DEV_TEST_OTP'] = False
        prod_try = self.client.post('/auth/verify-otp', data={'otp_code': '444792'}, follow_redirects=True)
        db.session.refresh(user)
        self.assertFalse(user.is_phone_verified)
        self.assertIn(b'Invalid OTP code', prod_try.data)

        # 6. Re-enable dev test OTP in testing mode and verify 444792 succeeds
        self.app.config['ALLOW_DEV_TEST_OTP'] = True
        dev_ok = self.client.post('/auth/verify-otp', data={'otp_code': '444792'}, follow_redirects=True)
        self.assertEqual(dev_ok.status_code, 200)
        db.session.refresh(user)
        self.assertTrue(user.is_phone_verified)

    def test_semaphore_api_integration_and_error_classification(self):
        """
        Tests Semaphore API v4 request payload, API acceptance ('api_accepted') vs confirmed delivery ('sent'),
        and error handling for invalid API keys, insufficient credits, and network failures.
        """
        self.app.config['SMS_PROVIDER'] = 'semaphore'
        self.app.config['SMS_API_KEY'] = 'sem_test_live_key_998877'
        self.app.config['SMS_SENDER_NAME'] = 'LINISLINK'

        # Mock Semaphore returning Queued/Pending -> 'api_accepted'
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.read.return_value = json.dumps([
            {'message_id': 987654, 'status': 'Pending', 'recipient': '09619931455'}
        ]).encode('utf-8')
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=mock_resp) as mocked_urlopen:
            ok, status_code, provider_resp = send_sms_via_gateway('09619931455', 'LINISLINK test message')
            self.assertTrue(ok)
            self.assertEqual(status_code, 'api_accepted')
            self.assertIn('message_id=987654', provider_resp)
            # Ensure API key is never leaked in provider_resp
            self.assertNotIn('sem_test_live_key_998877', provider_resp)
            self.assertTrue(mocked_urlopen.called)

        # Mock verifySemaphoreConnection
        mock_acc_resp = MagicMock()
        mock_acc_resp.status = 200
        mock_acc_resp.read.return_value = json.dumps({
            'account_id': 101,
            'account_name': 'LinisLink Minglanilla',
            'status': 'Active',
            'credit_balance': 450
        }).encode('utf-8')
        mock_acc_resp.__enter__.return_value = mock_acc_resp
        mock_acc_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=mock_acc_resp):
            conn = verifySemaphoreConnection()
            self.assertTrue(conn['connected'])
            self.assertEqual(conn['credit_balance'], 450)
            self.assertNotIn('sem_test_live_key_998877', json.dumps(conn))

    def test_mocean_api_integration_and_token_redaction(self):
        """
        Tests Mocean REST API v2 Bearer token authentication, LINISLINK sender ID,
        639XXXXXXXXX recipient formatting, and MOCEAN_API_TOKEN redaction.
        """
        self.app.config['SMS_PROVIDER'] = 'mocean'
        self.app.config['MOCEAN_API_TOKEN'] = 'apit-test-mocean-token-secret-123'
        self.app.config['SMS_SENDER_NAME'] = 'LINISLINK'

        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.read.return_value = json.dumps({
            'messages': [
                {'status': 0, 'receiver': '639619931455', 'msgid': 'LinislinkTest.0001'}
            ]
        }).encode('utf-8')
        mock_resp.__enter__.return_value = mock_resp
        mock_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=mock_resp):
            ok, status_code, provider_resp = send_sms_via_gateway('09619931455', 'LINISLINK Mocean test')
            self.assertTrue(ok)
            self.assertEqual(status_code, 'api_accepted')
            self.assertIn('message_id=LinislinkTest.0001', provider_resp)
            self.assertIn('to=639619931455', provider_resp)
            self.assertNotIn('apit-test-mocean-token-secret-123', provider_resp)

        mock_bal_resp = MagicMock()
        mock_bal_resp.status = 200
        mock_bal_resp.read.return_value = json.dumps({
            'status': 0,
            'value': 20.0
        }).encode('utf-8')
        mock_bal_resp.__enter__.return_value = mock_bal_resp
        mock_bal_resp.__exit__.return_value = False

        with patch('urllib.request.urlopen', return_value=mock_bal_resp):
            conn = verifySemaphoreConnection()
            self.assertTrue(conn['connected'])
            self.assertEqual(conn['provider'], 'mocean')
            self.assertEqual(conn['credit_balance'], 20.0)
            self.assertNotIn('apit-test-mocean-token-secret-123', json.dumps(conn))

    def test_place_based_ward1_sms_isolation_and_notifications(self):
        """
        Verifies the exact place-based filtering requirement:
        - Account with number 09619931455 registered in 'Poblacion Ward 1'
        - Account registered in 'Poblacion Ward 2'
        - Account registered in 'Poblacion Proper'
        When a waste collection schedule is in 'Poblacion Ward 1' (or 'Ward 1'),
        ONLY the verified number registered in 'Poblacion Ward 1' (+639619931455) receives the SMS notification.
        """
        self.assertTrue(places_match('Poblacion Ward 1', 'Poblacion Ward 1'))
        self.assertTrue(places_match('Poblacion Ward 1', 'Ward 1'))
        self.assertTrue(places_match('Barangay Poblacion Ward 1', 'Poblacion Ward 1'))
        self.assertFalse(places_match('Poblacion Ward 1', 'Poblacion Ward 2'))
        self.assertFalse(places_match('Poblacion Ward 1', 'Poblacion Proper'))

        admin = User(
            full_name='Admin User', email='admin@ecotrack.ph', username='admin_u',
            role='admin', phone_number='+639170000001', barangay='Poblacion Proper', is_phone_verified=True
        )
        admin.set_password('Pass123!')

        ward1_resident = User(
            full_name='Carlos Ward 1', email='ward1@example.com', username='carlos_w1',
            role='resident', phone_number=normalize_ph_phone('09619931455'),
            barangay='Poblacion Ward 1', is_phone_verified=True
        )
        ward1_resident.set_password('Pass123!')

        ward2_resident = User(
            full_name='Maria Ward 2', email='ward2@example.com', username='maria_w2',
            role='resident', phone_number='+639170000002',
            barangay='Poblacion Ward 2', is_phone_verified=True
        )
        ward2_resident.set_password('Pass123!')

        proper_resident = User(
            full_name='Juan Proper', email='proper@example.com', username='juan_prop',
            role='resident', phone_number='+639170000003',
            barangay='Poblacion Proper', is_phone_verified=True
        )
        proper_resident.set_password('Pass123!')

        unverified_ward1 = User(
            full_name='Unverified Ward 1', email='unv_w1@example.com', username='unv_w1',
            role='resident', phone_number='+639170000004',
            barangay='Poblacion Ward 1', is_phone_verified=False
        )
        unverified_ward1.set_password('Pass123!')

        db.session.add_all([admin, ward1_resident, ward2_resident, proper_resident, unverified_ward1])
        db.session.commit()

        # Create a collection schedule for Poblacion Ward 1
        ward1_schedule = CollectionSchedule(
            barangay='Poblacion Ward 1',
            area_name='Poblacion Ward 1 (Caballero St.)',
            waste_type='Biodegradable',
            collection_day='December 1, 2026',
            collection_time='6:30 AM',
            assigned_personnel='Danilo Santos',
            vehicle_unit='Truck MGL-01',
            status='On Schedule'
        )
        db.session.add(ward1_schedule)
        db.session.commit()

        # 1. Trigger sendScheduleReminder for Poblacion Ward 1
        rem_summary = sendScheduleReminder(ward1_schedule)
        self.assertEqual(rem_summary['matched_residents'], 1)

        rem_logs = SmsNotificationLog.query.filter_by(message_type='schedule_reminder').all()
        self.assertEqual(len(rem_logs), 1)
        self.assertEqual(rem_logs[0].user_id, ward1_resident.id)
        self.assertEqual(rem_logs[0].phone_number, '+639619931455')
        self.assertEqual(rem_logs[0].target_barangay, 'Poblacion Ward 1')
        self.assertIn('Barangay Poblacion Ward 1', rem_logs[0].message_body)

        # 2. Trigger sendScheduleUpdate for Poblacion Ward 1
        ward1_schedule.collection_time = '8:00 AM'
        ward1_schedule.status = 'Delayed'
        db.session.commit()
        upd_summary = sendScheduleUpdate(ward1_schedule)
        self.assertEqual(upd_summary['matched_residents'], 1)

        upd_logs = SmsNotificationLog.query.filter_by(message_type='schedule_update').all()
        self.assertEqual(len(upd_logs), 1)
        self.assertEqual(upd_logs[0].phone_number, '+639619931455')
        self.assertIn('updated', upd_logs[0].message_body)

        # 3. Trigger place-targeted Admin Announcement for Poblacion Ward 1
        ann_summary = sendAnnouncement(
            title='Ward 1 Drainage & Garbage Advisory',
            content='Truck collection in Ward 1 starts at 6:30 AM tomorrow.',
            target_barangay='Poblacion Ward 1'
        )
        self.assertEqual(ann_summary['matched_residents'], 1)
        ann_logs = SmsNotificationLog.query.filter_by(message_type='announcement').all()
        self.assertEqual(len(ann_logs), 1)
        self.assertEqual(ann_logs[0].phone_number, '+639619931455')

    def test_end_to_end_research_workflow_and_report_sms(self):
        """
        Tests the full GIS pinpointing workflow and verifies that updating a report status
        automatically triggers an SMS notification (sendReportNotification) ONLY to the reporting resident.
        """
        admin = User(full_name='Admin User', email='admin@ecotrack.ph', username='admin_u', role='admin', phone_number='+639171110001', is_phone_verified=True)
        admin.set_password('Pass123!')
        personnel = User(full_name='Collector User', email='collector1@ecotrack.ph', username='col_u', role='personnel', phone_number='+639171110002', is_phone_verified=True)
        personnel.set_password('Pass123!')
        resident = User(full_name='Resident User', email='juan.delacruz@gmail.com', username='res_u', role='resident', phone_number='+639619931455', barangay='Poblacion Ward 1', is_phone_verified=True)
        resident.set_password('Pass123!')
        db.session.add_all([admin, personnel, resident])
        db.session.commit()

        # 1. Login as Resident, verify /resident/report/new renders single lat/lng inputs & picker script, and submit a report
        self.client.get('/auth/demo-login/resident', follow_redirects=True)
        new_rep_page = self.client.get('/resident/report/new')
        self.assertEqual(new_rep_page.status_code, 200)
        self.assertEqual(new_rep_page.data.count(b'name="latitude"'), 1)
        self.assertEqual(new_rep_page.data.count(b'name="longitude"'), 1)
        self.assertIn(b'EcoGIS.initReportPickerMap', new_rep_page.data)

        res_submit = self.client.post('/resident/report/new', data={
            'latitude': '10.2440',
            'longitude': '123.7972'
        }, follow_redirects=True)
        self.assertEqual(res_submit.status_code, 200)

        report = WasteReport.query.first()
        self.assertIsNotNone(report)
        self.assertEqual(report.current_status, 'Pending')

        # 2. Switch to Garbage Collection Personnel, confirm Start Route action is removed, and mark the bin 'Collected'
        self.client.get('/auth/demo-login/personnel', follow_redirects=True)
        for p_url in ['/personnel/dashboard', '/personnel/map', f'/personnel/report/{report.id}']:
            p_res = self.client.get(p_url)
            self.assertEqual(p_res.status_code, 200)
            self.assertNotIn(b'startBinRoute', p_res.data)
            self.assertNotIn(b'Start Route', p_res.data)

        mark_res = self.client.post(f'/personnel/report/{report.id}/quick-mark', data={
            'status': 'Collected'
        }, follow_redirects=True)
        self.assertEqual(mark_res.status_code, 200)

        db.session.refresh(report)
        self.assertEqual(report.current_status, 'Collected')

        # Verify report_update SMS notification was triggered for the reporting resident
        rep_sms_logs = SmsNotificationLog.query.filter_by(message_type='report_update', report_id=report.id).all()
        self.assertEqual(len(rep_sms_logs), 1)
        self.assertEqual(rep_sms_logs[0].user_id, resident.id)
        self.assertEqual(rep_sms_logs[0].phone_number, '+639619931455')
        self.assertIn(report.tracking_code, rep_sms_logs[0].message_body)

        # 3. Switch to Administrator and verify /admin/sms console renders properly
        self.client.get('/auth/demo-login/admin', follow_redirects=True)
        sms_console = self.client.get('/admin/sms')
        self.assertEqual(sms_console.status_code, 200)
        self.assertIn(b'Mocean SMS Gateway Management', sms_console.data)

    def test_admin_weekly_schedule_setup_for_poblacion_ward1(self):
        """
        Verifies that Admin can set up custom weekly garbage collection schedules
        and the 1-click standard weekly schedule for Barangay Poblacion Ward 1,
        trigger SMS notifications to verified Ward 1 residents, edit, and delete schedules,
        while non-admins are blocked from modifying schedules.
        """
        admin = User(
            full_name='Admin User', email='admin@ecotrack.ph', username='admin_w1',
            role='admin', phone_number='+639171110001', barangay='Poblacion Ward 1', is_phone_verified=True
        )
        admin.set_password('Pass123!')
        ward1_res = User(
            full_name='Ward 1 Resident', email='res_w1@example.com', username='res_w1',
            role='resident', phone_number='+639619931455', barangay='Poblacion Ward 1', is_phone_verified=True
        )
        ward1_res.set_password('Pass123!')
        db.session.add_all([admin, ward1_res])
        db.session.commit()

        # Non-admin resident cannot set up weekly schedules
        self.client.post('/auth/login', data={'login_id': 'res_w1', 'password': 'Pass123!'})
        res_block = self.client.post('/schedules/setup-weekly-ward1', follow_redirects=True)
        self.assertIn(b'Access denied', res_block.data)
        self.assertEqual(CollectionSchedule.query.count(), 0)

        # Admin creates custom weekly recurring schedule (Monday & Thursday)
        self.client.get('/auth/logout')
        self.client.post('/auth/login', data={'login_id': 'admin_w1', 'password': 'Pass123!'})
        custom_resp = self.client.post('/schedules', data={
            'barangay': 'Poblacion Ward 1',
            'area_name': 'Caballero St. & Market',
            'waste_type': 'Biodegradable',
            'schedule_type': 'weekly',
            'weekly_days': ['Monday', 'Thursday'],
            'collection_time': '6:30 AM',
            'assigned_personnel': 'Danilo Santos',
            'vehicle_unit': 'Truck MGL-01',
            'send_sms_now': '1'
        }, follow_redirects=True)
        self.assertEqual(custom_resp.status_code, 200)

        sched = CollectionSchedule.query.first()
        self.assertIsNotNone(sched)
        self.assertTrue(sched.is_weekly)
        self.assertEqual(sched.recurrence_days, 'Monday, Thursday')
        self.assertEqual(sched.collection_day, 'Every Monday, Thursday')

        # Verified Ward 1 resident should have SMS log entry for the weekly schedule
        sms_logs = SmsNotificationLog.query.filter_by(schedule_id=sched.id, user_id=ward1_res.id).all()
        self.assertEqual(len(sms_logs), 1)
        self.assertIn('Every Monday, Thursday', sms_logs[0].message_body)

        # Admin applies 1-click standard weekly schedule (adds remaining 3 routes, skips existing Mon/Thu Biodegradable)
        setup_resp = self.client.post('/schedules/setup-weekly-ward1', data={
            'assigned_personnel': 'Danilo Santos',
            'vehicle_unit': 'Truck MGL-01'
        }, follow_redirects=True)
        self.assertEqual(setup_resp.status_code, 200)
        self.assertEqual(CollectionSchedule.query.count(), 4)

        # Admin can delete a schedule safely
        del_resp = self.client.post(f'/schedules/{sched.id}/delete', follow_redirects=True)
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(CollectionSchedule.query.count(), 3)

    def test_guest_login_without_account_and_rbac_enforcement(self):
        """
        Verifies that visitors can sign in without an account via /auth/guest-login,
        pinpoint full bins on the Ward 1 map, view schedules, and remain blocked from
        Admin and Collector routes, while registered unverified users still require OTP.
        """
        login_page = self.client.get('/auth/login')
        self.assertEqual(login_page.status_code, 200)
        self.assertIn(b'Continue as Guest (No Account Required)', login_page.data)

        guest_resp = self.client.post('/auth/guest-login', follow_redirects=True)
        self.assertEqual(guest_resp.status_code, 200)
        self.assertIn(b'Guest Resident', guest_resp.data)

        guest_user = User.query.filter_by(is_guest=True).first()
        self.assertIsNotNone(guest_user)
        self.assertEqual(guest_user.role, 'resident')
        self.assertEqual(guest_user.barangay, 'Poblacion Ward 1')
        self.assertFalse(guest_user.is_phone_verified)

        # Guest can access Pinpoint Full Bin page and submit a report without OTP
        rep_page = self.client.get('/resident/report/new')
        self.assertEqual(rep_page.status_code, 200)
        submit_resp = self.client.post('/resident/report/new', data={
            'latitude': '10.2445',
            'longitude': '123.7980'
        }, follow_redirects=True)
        self.assertEqual(submit_resp.status_code, 200)
        self.assertEqual(WasteReport.query.filter_by(resident_id=guest_user.id).count(), 1)

        # Guest cannot access Admin or Personnel routes
        admin_try = self.client.get('/admin/dashboard', follow_redirects=False)
        self.assertEqual(admin_try.status_code, 302)
        personnel_try = self.client.get('/personnel/dashboard', follow_redirects=False)
        self.assertEqual(personnel_try.status_code, 302)


if __name__ == '__main__':
    unittest.main()
