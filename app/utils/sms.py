"""
LinisLink (ECO TRACK) — TextBee SMS Gateway Service Module (https://textbee.dev)
- Exclusively uses TextBee REST API v1 (`x-api-key` header)
- Supports Philippine mobile formats: 09XXXXXXXXX, +639XXXXXXXXX, and 639XXXXXXXXX
- Normalizes phone numbers to canonical +639XXXXXXXXX (database & TextBee recipients)
- Provides reusable service functions:
    * sendOTP(user)
    * sendScheduleReminder(schedule)
    * sendScheduleUpdate(schedule, change_summary=None)
    * sendAnnouncement(title, content, target_barangay='Poblacion Ward 1')
    * sendReportNotification(report, new_status, remarks=None)
    * verifyTextBeeConnection() / verifySemaphoreConnection() (compat alias)
- Enforces strict place-based (barangay/ward) and role-based recipient filtering
- Never exposes TEXTBEE_API_KEY or raw OTPs in logs, responses, or frontend UI
"""

import os
import re
import json
import secrets
import urllib.request
import urllib.parse
import urllib.error
from datetime import timedelta
from flask import current_app, has_app_context

# Accepts 09XXXXXXXXX (11 digits), +639XXXXXXXXX (13 chars), or 639XXXXXXXXX (12 digits)
PH_PHONE_REGEX = re.compile(r'^(?:09\d{9}|\+?639\d{9})$')

PLACEHOLDER_KEYS = {
    '',
    'YOUR_TEXTBEE_API_KEY',
    'YOUR_API_KEY',
    'CHANGE_ME',
    'PLACEHOLDER',
    'NONE',
    'NULL',
}

TEXTBEE_BASE_URL = 'https://api.textbee.dev/api/v1/gateway'
TEXTBEE_SEND_SMS_URL = f'{TEXTBEE_BASE_URL}/send-sms'
TEXTBEE_DEVICES_URL = f'{TEXTBEE_BASE_URL}/devices'


def _get_config_value(key: str, default: str = '') -> str:
    """Read configuration from active Flask app config first, falling back to environment variables."""
    val = os.environ.get(key, '')
    if has_app_context():
        cfg_val = current_app.config.get(key)
        if cfg_val is not None:
            val = str(cfg_val)
    return str(val or default).strip()


def get_sms_provider() -> str:
    return 'textbee'


def get_textbee_api_key() -> str:
    key = _get_config_value('TEXTBEE_API_KEY', '')
    if key.upper() in PLACEHOLDER_KEYS:
        return ''
    return key


def get_textbee_device_id() -> str:
    dev = _get_config_value('TEXTBEE_DEVICE_ID', '')
    if dev.upper() in PLACEHOLDER_KEYS:
        return ''
    return dev


def get_sms_sender_name() -> str:
    return _get_config_value('SMS_SENDER_NAME', 'LINISLINK') or 'LINISLINK'


def redact_sensitive_text(text: str, api_key: str = None, otp_code: str = None) -> str:
    """Strip TextBee API key and raw OTP codes from any log or provider response string."""
    if not text:
        return ''
    sanitized = str(text)
    for secret_val in (api_key, get_textbee_api_key()):
        if secret_val and len(secret_val) >= 4:
            sanitized = sanitized.replace(secret_val, '[REDACTED-API-KEY]')
    if otp_code and len(str(otp_code)) >= 4:
        sanitized = sanitized.replace(str(otp_code), '[REDACTED-OTP]')
    return sanitized


def clean_phone_input(raw_phone) -> str:
    """Strips spaces, dashes, and parentheses from phone input while preserving leading '+'."""
    if not raw_phone:
        return ''
    raw = str(raw_phone).strip()
    if raw.startswith('+'):
        return '+' + re.sub(r'[\s\-().]', '', raw[1:])
    return re.sub(r'[\s\-().]', '', raw)


def is_valid_ph_phone(raw_phone) -> bool:
    """Validates Philippine mobile formats: 09XXXXXXXXX, +639XXXXXXXXX, or 639XXXXXXXXX."""
    cleaned = clean_phone_input(raw_phone)
    return bool(PH_PHONE_REGEX.match(cleaned))


def normalize_ph_phone(raw_phone):
    """Normalizes a valid Philippine mobile number to canonical +639XXXXXXXXX format."""
    cleaned = clean_phone_input(raw_phone)
    if not PH_PHONE_REGEX.match(cleaned):
        return None
    if cleaned.startswith('09'):
        return '+63' + cleaned[1:]
    if cleaned.startswith('639'):
        return '+' + cleaned
    return cleaned


def format_ph_phone_local(raw_phone) -> str:
    """Converts any valid Philippine mobile number to local 11-digit 09XXXXXXXXX format."""
    normalized = normalize_ph_phone(raw_phone)
    if not normalized:
        return ''
    return '0' + normalized[3:]


def format_phone_for_semaphore(raw_phone) -> str:
    """Backward-compatible helper returning local 09XXXXXXXXX format."""
    return format_ph_phone_local(raw_phone)


def normalize_place_key(place_name: str) -> str:
    """Canonicalizes a barangay/ward/place name for strict place-based SMS filtering."""
    if not place_name:
        return ''
    cleaned = re.sub(r'\s+', ' ', str(place_name).strip().lower())
    cleaned = re.sub(r'^(?:barangay|brgy\.?)\s+', '', cleaned)
    cleaned = re.sub(r',?\s*minglanilla(?:\s*,\s*cebu)?$', '', cleaned).strip()
    ward_match = re.match(r'^(?:poblacion\s+)?ward\s*(\d+)\b', cleaned)
    if ward_match:
        return f"poblacion ward {ward_match.group(1)}"
    if cleaned == 'poblacion':
        return 'poblacion proper'
    return cleaned


def places_match(user_place: str, target_place: str) -> bool:
    """Determines whether a user's registered barangay matches a schedule/announcement place."""
    if not user_place or not target_place:
        return False
    target_norm = normalize_place_key(target_place)
    if target_norm in ('all', 'all barangays', 'all areas', 'municipality-wide'):
        return True
    user_norm = normalize_place_key(user_place)
    return bool(user_norm and target_norm and user_norm == target_norm)


def generate_otp_code() -> str:
    """Generates a cryptographically secure 6-digit numeric OTP code."""
    return f"{secrets.randbelow(900000) + 100000:06d}"


def build_collection_reminder_sms(barangay_name, collection_date, collection_time, waste_type=None, area_name=None):
    bgy_clean = str(barangay_name or 'your area').strip()
    bgy_display = bgy_clean if bgy_clean.lower().startswith('barangay') else f"Barangay {bgy_clean}"
    area_part = f" ({area_name})" if area_name and normalize_place_key(area_name) != normalize_place_key(bgy_clean) else ""
    waste_part = f" for {waste_type}" if waste_type else ""
    return (
        f"LINISLINK: Reminder! Your scheduled garbage collection{waste_part} in {bgy_display}{area_part} "
        f"is scheduled for {collection_date} at {collection_time}. "
        f"Please prepare your waste properly. Thank you!"
    )


def build_schedule_update_sms(barangay_name, collection_date, collection_time, status='On Schedule', waste_type=None):
    bgy_clean = str(barangay_name or 'your area').strip()
    bgy_display = bgy_clean if bgy_clean.lower().startswith('barangay') else f"Barangay {bgy_clean}"
    waste_part = f" ({waste_type})" if waste_type else ""
    return (
        f"LINISLINK: Your garbage collection schedule{waste_part} in {bgy_display} has been updated "
        f"to {collection_date} at {collection_time} (Status: {status}). "
        f"Please check your LinisLink account for the latest schedule."
    )


def build_report_update_sms(tracking_code, barangay_name, new_status):
    return (
        f"LINISLINK: Your waste collection report ({tracking_code}) in {barangay_name} "
        f"has been updated to '{new_status}'. Please log in to LinisLink to view its current status."
    )


def is_sms_gateway_configured() -> bool:
    """Checks whether a real TEXTBEE_API_KEY is configured."""
    return bool(get_textbee_api_key())


def _classify_textbee_error(http_code: int, body_text: str):
    """Classifies TextBee API error responses into actionable status categories."""
    lower = (body_text or '').lower()
    if http_code in (401, 403) or 'unauthorized' in lower or 'api key' in lower or 'invalid key' in lower:
        return 'invalid_api_key', 'TextBee API key was rejected or is invalid. Verify TEXTBEE_API_KEY in .env.'
    if 'device' in lower and ('not found' in lower or 'offline' in lower or 'no device' in lower or 'required' in lower):
        return 'no_device_connected', f'TextBee device issue: {body_text[:180]}. Open the TextBee Android app and ensure your phone is paired and online.'
    if 'recipient' in lower or 'number' in lower:
        return 'invalid_number', f'TextBee rejected recipient number: {body_text[:180]}'
    if http_code and http_code >= 500:
        return 'service_error', f'TextBee service error (HTTP {http_code}): {body_text[:180]}'
    return 'gateway_error', f'TextBee API error (HTTP {http_code}): {body_text[:180]}'


def _post_textbee_sms(api_key: str, recipient_e164: str, message_body: str, device_id: str = ''):
    """
    Low-level POST request to TextBee REST API v1.
    Uses /api/v1/gateway/send-sms (with optional deviceId in payload).
    If deviceId is set and /send-sms returns 404, falls back to /devices/{deviceId}/send-sms.
    """
    payload_obj = {
        'recipients': [recipient_e164],
        'message': message_body,
    }
    if device_id:
        payload_obj['deviceId'] = device_id

    payload = json.dumps(payload_obj).encode('utf-8')
    headers = {
        'x-api-key': api_key,
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'User-Agent': 'LinisLink-SMS/1.0'
    }

    req = urllib.request.Request(TEXTBEE_SEND_SMS_URL, data=payload, headers=headers, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, resp.read().decode('utf-8', errors='replace')
    except urllib.error.HTTPError as e:
        if e.code == 404 and device_id:
            alt_url = f"{TEXTBEE_DEVICES_URL}/{urllib.parse.quote(device_id)}/send-sms"
            alt_payload = json.dumps({'recipients': [recipient_e164], 'message': message_body}).encode('utf-8')
            alt_req = urllib.request.Request(alt_url, data=alt_payload, headers=headers, method='POST')
            with urllib.request.urlopen(alt_req, timeout=15) as resp2:
                return resp2.status, resp2.read().decode('utf-8', errors='replace')
        raise


def send_sms_via_gateway(recipient_phone: str, message_body: str, redact_token: str = None):
    """
    Sends an SMS to a Philippine mobile number (+639XXXXXXXXX) using TextBee REST API v1.
    Returns tuple: (success: bool, status_code: str, provider_response: str)
    """
    normalized = normalize_ph_phone(recipient_phone)
    if not normalized:
        return False, 'invalid_number', 'Invalid Philippine mobile number format. Use 09XXXXXXXXX or +639XXXXXXXXX.'

    api_key = get_textbee_api_key()
    device_id = get_textbee_device_id()

    if not api_key:
        return (
            False,
            'api_key_missing',
            'TEXTBEE_API_KEY is not configured. Set your actual TEXTBEE_API_KEY in .env to enable live SMS delivery.'
        )

    try:
        http_status, resp_body = _post_textbee_sms(
            api_key=api_key,
            recipient_e164=normalized,
            message_body=message_body,
            device_id=device_id
        )
        safe_body = redact_sensitive_text(resp_body, api_key=api_key, otp_code=redact_token)

        if 200 <= http_status < 300:
            batch_id = None
            try:
                parsed = json.loads(resp_body) if resp_body else {}
                data_obj = parsed.get('data', parsed) if isinstance(parsed, dict) else {}
                if isinstance(data_obj, dict):
                    batch_id = data_obj.get('smsBatchId') or data_obj.get('_id') or data_obj.get('id')
            except Exception:
                parsed = None

            if batch_id:
                return True, 'api_accepted', f"Accepted by TextBee SMS (message_id={batch_id}, to={normalized})"
            return True, 'api_accepted', f"Accepted by TextBee SMS (to={normalized}): {safe_body[:160]}"

        err_code, err_msg = _classify_textbee_error(http_status, safe_body)
        return False, err_code, err_msg

    except urllib.error.HTTPError as e:
        raw_err = e.read().decode('utf-8', errors='replace') if e.fp else str(e)
        safe_err = redact_sensitive_text(raw_err, api_key=api_key, otp_code=redact_token)
        err_code, err_msg = _classify_textbee_error(e.code, safe_err)
        return False, err_code, err_msg
    except urllib.error.URLError as e:
        safe_reason = redact_sensitive_text(str(e.reason), api_key=api_key, otp_code=redact_token)
        return False, 'network_error', f'Network connection to TextBee failed: {safe_reason}'
    except Exception as e:
        safe_exc = redact_sensitive_text(str(e), api_key=api_key, otp_code=redact_token)
        return False, 'service_error', f'TextBee SMS service unexpected error: {safe_exc}'


def _extract_message_id(provider_response: str):
    """Extracts message_id=... from provider_response if present."""
    if not provider_response:
        return None
    m = re.search(r'message_id=([A-Za-z0-9_\-]+)', str(provider_response))
    return m.group(1) if m else None


def verifyTextBeeConnection():
    """
    Verifies TextBee API connectivity and checks paired Android gateway devices via
    GET https://api.textbee.dev/api/v1/gateway/devices
    Never exposes TEXTBEE_API_KEY in its return value.
    """
    api_key = get_textbee_api_key()
    sender_name = get_sms_sender_name()

    if not api_key:
        return {
            'connected': False,
            'configured': False,
            'status': 'api_key_missing',
            'provider': 'textbee',
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'devices': [],
            'message': 'TEXTBEE_API_KEY is not configured yet in .env.'
        }

    try:
        headers = {
            'x-api-key': api_key,
            'Accept': 'application/json',
            'User-Agent': 'LinisLink-SMS/1.0'
        }
        req = urllib.request.Request(TEXTBEE_DEVICES_URL, headers=headers, method='GET')
        with urllib.request.urlopen(req, timeout=12) as resp:
            body = resp.read().decode('utf-8', errors='replace')
            parsed = json.loads(body) if body else {}
            if isinstance(parsed, list):
                devices = parsed
            elif isinstance(parsed, dict):
                devices = parsed.get('data') if isinstance(parsed.get('data'), list) else parsed.get('devices', [])
                if not isinstance(devices, list):
                    devices = []
            else:
                devices = []

            enabled_devices = [d for d in devices if isinstance(d, dict) and d.get('enabled', True)]
            if enabled_devices:
                first_dev = enabled_devices[0]
                dev_label = first_dev.get('model') or first_dev.get('brand') or first_dev.get('_id') or 'Android Gateway'
                return {
                    'connected': True,
                    'configured': True,
                    'status': 'connected',
                    'provider': 'textbee',
                    'sender_name': sender_name,
                    'account_name': f"TextBee ({dev_label})",
                    'credit_balance': f"{len(enabled_devices)} Device(s) Ready",
                    'devices': [{'id': d.get('_id') or d.get('id'), 'model': d.get('model'), 'enabled': d.get('enabled', True)} for d in enabled_devices],
                    'message': f"Connected to TextBee SMS Gateway — {len(enabled_devices)} Android device(s) paired ({dev_label})."
                }

            return {
                'connected': True,
                'configured': True,
                'status': 'no_device_paired',
                'provider': 'textbee',
                'sender_name': sender_name,
                'account_name': 'TextBee Account',
                'credit_balance': '0 Devices Paired',
                'devices': [],
                'message': 'TextBee API key is valid, but no Android gateway device is registered yet. Pair your phone in the TextBee Android app.'
            }
    except urllib.error.HTTPError as e:
        raw_err = e.read().decode('utf-8', errors='replace') if e.fp else str(e)
        safe_err = redact_sensitive_text(raw_err, api_key=api_key)
        code, msg = _classify_textbee_error(e.code, safe_err)
        return {
            'connected': False,
            'configured': True,
            'status': code,
            'provider': 'textbee',
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'devices': [],
            'message': msg
        }
    except Exception as e:
        safe_err = redact_sensitive_text(str(e), api_key=api_key)
        return {
            'connected': False,
            'configured': True,
            'status': 'network_error',
            'provider': 'textbee',
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'devices': [],
            'message': f'Could not reach TextBee API: {safe_err}'
        }


def verifySemaphoreConnection():
    """Backward-compatible alias delegating to verifyTextBeeConnection()."""
    return verifyTextBeeConnection()


def sendOTP(user, enforce_cooldown: bool = True):
    """
    Reusable Backend SMS Service function: sendOTP(user)
    - Enforces 60-second resend cooldown (when enforce_cooldown=True)
    - Generates a random 6-digit OTP, stores it hashed with a 5-minute expiration
    - Sends the OTP via TextBee SMS API
    - Redacts the OTP code in SmsNotificationLog
    """
    from app.models import db, SmsNotificationLog

    if not user or not user.phone_number:
        return {
            'success': False,
            'status': 'invalid_number',
            'message': 'No valid Philippine mobile number is registered on this account.'
        }

    normalized_phone = normalize_ph_phone(user.phone_number)
    if not normalized_phone:
        return {
            'success': False,
            'status': 'invalid_number',
            'message': 'Registered phone number is not a valid Philippine mobile format (09XXXXXXXXX or +639XXXXXXXXX).'
        }

    cooldown_seconds = 60
    expiry_minutes = 5
    if has_app_context():
        cooldown_seconds = int(current_app.config.get('OTP_RESEND_COOLDOWN_SECONDS', 60))
        expiry_minutes = int(current_app.config.get('OTP_EXPIRY_MINUTES', 5))

    if enforce_cooldown:
        remaining = user.seconds_until_otp_resend(cooldown_seconds=cooldown_seconds)
        if remaining > 0:
            return {
                'success': False,
                'status': 'cooldown',
                'remaining_seconds': remaining,
                'message': f'Please wait {remaining} seconds before requesting another OTP.'
            }

    otp_code = generate_otp_code()
    user.phone_number = normalized_phone
    user.set_otp(otp_code, expiry_minutes=expiry_minutes)

    sms_body = (
        f"LINISLINK: Your verification code is {otp_code}. "
        f"This OTP expires in {expiry_minutes} minutes. Do not share this code with anyone."
    )
    redacted_body = (
        f"LINISLINK: Your verification code is [REDACTED-OTP]. "
        f"This OTP expires in {expiry_minutes} minutes. Do not share this code with anyone."
    )

    ok, status_code, provider_resp = send_sms_via_gateway(
        normalized_phone,
        sms_body,
        redact_token=otp_code
    )

    log_entry = SmsNotificationLog(
        user_id=user.id,
        target_barangay=user.barangay,
        phone_number=normalized_phone,
        message_type='otp',
        message_body=redacted_body,
        delivery_status=status_code,
        semaphore_message_id=_extract_message_id(provider_resp),
        provider_response=redact_sensitive_text(provider_resp, otp_code=otp_code)
    )
    db.session.add(log_entry)
    db.session.commit()

    return {
        'success': ok,
        'status': status_code,
        'provider_response': log_entry.provider_response,
        'expires_in_minutes': expiry_minutes,
        'cooldown_seconds': cooldown_seconds,
        'message': (
            f'A 6-digit OTP has been sent via TextBee SMS to {normalized_phone}.'
            if ok else
            f'OTP generated, but live SMS delivery could not be completed ({log_entry.provider_response}).'
        )
    }


def sendScheduleReminder(schedule):
    """Sends place-based TextBee SMS schedule reminders to verified residents and assigned collectors."""
    from app.models import db, User, SmsNotificationLog

    if not schedule:
        return {'sent_count': 0, 'skipped_count': 0, 'failed_count': 0, 'matched_residents': 0}

    all_verified_users = User.query.filter(
        User.account_status == 'active',
        User.is_phone_verified.is_(True),
        User.phone_number.isnot(None)
    ).all()

    matching_residents = [
        u for u in all_verified_users
        if u.role == 'resident' and (
            places_match(u.barangay, schedule.barangay)
            or (schedule.area_name and places_match(u.barangay, schedule.area_name))
        )
    ]

    matching_collectors = [
        u for u in all_verified_users
        if u.role == 'personnel' and (
            (schedule.assigned_personnel and u.full_name.strip().lower() == schedule.assigned_personnel.strip().lower())
            or places_match(u.barangay, schedule.barangay)
            or (u.assigned_area and places_match(u.assigned_area, schedule.barangay))
        )
    ]

    resident_msg = build_collection_reminder_sms(
        barangay_name=schedule.barangay,
        collection_date=schedule.collection_day,
        collection_time=schedule.collection_time or '07:00 AM',
        waste_type=schedule.waste_type,
        area_name=schedule.area_name
    )

    collector_msg = (
        f"LINISLINK COLLECTOR REMINDER: You are assigned to {schedule.waste_type} collection "
        f"in Barangay {schedule.barangay} ({schedule.area_name}) on {schedule.collection_day} "
        f"at {schedule.collection_time or '07:00 AM'} ({schedule.vehicle_unit or 'Assigned Truck'})."
    )

    sent_count = 0
    skipped_count = 0
    failed_count = 0

    recipients = [(r, resident_msg) for r in matching_residents] + [(c, collector_msg) for c in matching_collectors]
    seen_user_ids = set()

    for recipient, msg_body in recipients:
        if recipient.id in seen_user_ids:
            continue
        seen_user_ids.add(recipient.id)

        existing = SmsNotificationLog.query.filter(
            SmsNotificationLog.user_id == recipient.id,
            SmsNotificationLog.schedule_id == schedule.id,
            SmsNotificationLog.message_type == 'schedule_reminder',
            SmsNotificationLog.delivery_status.in_(['sent', 'api_accepted'])
        ).first()
        if existing:
            skipped_count += 1
            continue

        ok, status_code, provider_resp = send_sms_via_gateway(recipient.phone_number, msg_body)
        log = SmsNotificationLog(
            user_id=recipient.id,
            schedule_id=schedule.id,
            target_barangay=schedule.barangay,
            phone_number=recipient.phone_number,
            message_type='schedule_reminder',
            message_body=msg_body,
            delivery_status=status_code,
            semaphore_message_id=_extract_message_id(provider_resp),
            provider_response=redact_sensitive_text(provider_resp)
        )
        db.session.add(log)
        if ok:
            sent_count += 1
        else:
            failed_count += 1

    db.session.commit()
    return {
        'sent_count': sent_count,
        'skipped_count': skipped_count,
        'failed_count': failed_count,
        'matched_residents': len(matching_residents),
        'matched_collectors': len(matching_collectors),
        'target_place': schedule.barangay
    }


def sendScheduleUpdate(schedule, change_summary: str = None):
    """Sends place-based TextBee SMS updates when a collection schedule changes."""
    from app.models import db, User, SmsNotificationLog

    if not schedule:
        return {'sent_count': 0, 'failed_count': 0, 'matched_residents': 0}

    all_verified_users = User.query.filter(
        User.account_status == 'active',
        User.is_phone_verified.is_(True),
        User.phone_number.isnot(None)
    ).all()

    matching_residents = [
        u for u in all_verified_users
        if u.role == 'resident' and (
            places_match(u.barangay, schedule.barangay)
            or (schedule.area_name and places_match(u.barangay, schedule.area_name))
        )
    ]

    matching_collectors = [
        u for u in all_verified_users
        if u.role == 'personnel' and (
            (schedule.assigned_personnel and u.full_name.strip().lower() == schedule.assigned_personnel.strip().lower())
            or places_match(u.barangay, schedule.barangay)
            or (u.assigned_area and places_match(u.assigned_area, schedule.barangay))
        )
    ]

    resident_msg = build_schedule_update_sms(
        barangay_name=schedule.barangay,
        collection_date=schedule.collection_day,
        collection_time=schedule.collection_time or '07:00 AM',
        status=schedule.status,
        waste_type=schedule.waste_type
    )
    if change_summary:
        resident_msg = f"{resident_msg} Note: {change_summary}"

    collector_msg = (
        f"LINISLINK COLLECTOR UPDATE: Schedule for Barangay {schedule.barangay} ({schedule.area_name}) "
        f"has been updated to {schedule.collection_day} at {schedule.collection_time or '07:00 AM'} "
        f"[Status: {schedule.status}]."
    )

    sent_count = 0
    failed_count = 0
    seen_user_ids = set()

    for recipient, msg_body in [(r, resident_msg) for r in matching_residents] + [(c, collector_msg) for c in matching_collectors]:
        if recipient.id in seen_user_ids:
            continue
        seen_user_ids.add(recipient.id)

        ok, status_code, provider_resp = send_sms_via_gateway(recipient.phone_number, msg_body)
        log = SmsNotificationLog(
            user_id=recipient.id,
            schedule_id=schedule.id,
            target_barangay=schedule.barangay,
            phone_number=recipient.phone_number,
            message_type='schedule_update',
            message_body=msg_body,
            delivery_status=status_code,
            semaphore_message_id=_extract_message_id(provider_resp),
            provider_response=redact_sensitive_text(provider_resp)
        )
        db.session.add(log)
        if ok:
            sent_count += 1
        else:
            failed_count += 1

    db.session.commit()
    return {
        'sent_count': sent_count,
        'failed_count': failed_count,
        'matched_residents': len(matching_residents),
        'matched_collectors': len(matching_collectors),
        'target_place': schedule.barangay
    }


def sendAnnouncement(title: str, content: str, target_barangay: str = 'Poblacion Ward 1'):
    """Sends a place-based TextBee SMS announcement to verified residents."""
    from app.models import db, User, SmsNotificationLog, utcnow

    clean_title = (title or 'Community Advisory').strip()
    clean_content = (content or '').strip()
    target_place = (target_barangay or 'Poblacion Ward 1').strip()

    place_label = target_place if target_place.lower() == 'all barangays' else f"Brgy. {target_place}"
    sms_body = f"LINISLINK ANNOUNCEMENT ({place_label}): {clean_title} - {clean_content}"
    if len(sms_body) > 300:
        sms_body = sms_body[:297] + '...'

    verified_residents = User.query.filter(
        User.role == 'resident',
        User.account_status == 'active',
        User.is_phone_verified.is_(True),
        User.phone_number.isnot(None)
    ).all()

    matching_residents = [
        r for r in verified_residents
        if places_match(r.barangay, target_place)
    ]

    recent_cutoff = utcnow() - timedelta(minutes=15)
    sent_count = 0
    skipped_count = 0
    failed_count = 0

    for resident in matching_residents:
        duplicate = SmsNotificationLog.query.filter(
            SmsNotificationLog.user_id == resident.id,
            SmsNotificationLog.message_type == 'announcement',
            SmsNotificationLog.message_body == sms_body,
            SmsNotificationLog.created_at >= recent_cutoff,
            SmsNotificationLog.delivery_status.in_(['sent', 'api_accepted'])
        ).first()
        if duplicate:
            skipped_count += 1
            continue

        ok, status_code, provider_resp = send_sms_via_gateway(resident.phone_number, sms_body)
        log = SmsNotificationLog(
            user_id=resident.id,
            target_barangay=target_place,
            phone_number=resident.phone_number,
            message_type='announcement',
            message_body=sms_body,
            delivery_status=status_code,
            semaphore_message_id=_extract_message_id(provider_resp),
            provider_response=redact_sensitive_text(provider_resp)
        )
        db.session.add(log)
        if ok:
            sent_count += 1
        else:
            failed_count += 1

    db.session.commit()
    return {
        'sent_count': sent_count,
        'skipped_count': skipped_count,
        'failed_count': failed_count,
        'matched_residents': len(matching_residents),
        'target_place': target_place,
        'message_body': sms_body
    }


def sendReportNotification(report, new_status: str = None, remarks: str = None):
    """Sends a TextBee SMS notification to the reporting resident when their report status changes."""
    from app.models import db, SmsNotificationLog

    if not report or not report.resident:
        return {'success': False, 'status': 'no_resident', 'message': 'Report has no associated resident.'}

    resident = report.resident
    if resident.account_status != 'active' or not resident.is_phone_verified or not resident.phone_number:
        return {
            'success': False,
            'status': 'unverified_or_missing_phone',
            'message': 'Resident phone number is not verified or missing.'
        }

    status_label = new_status or getattr(report, 'status_label', None) or report.current_status
    report_place = getattr(report, 'barangay', None) or resident.barangay or report.location_description or 'Minglanilla'
    sms_body = build_report_update_sms(
        tracking_code=report.tracking_code,
        barangay_name=report_place,
        new_status=status_label
    )

    ok, status_code, provider_resp = send_sms_via_gateway(resident.phone_number, sms_body)
    log = SmsNotificationLog(
        user_id=resident.id,
        report_id=report.id,
        target_barangay=report_place,
        phone_number=resident.phone_number,
        message_type='report_update',
        message_body=sms_body,
        delivery_status=status_code,
        semaphore_message_id=_extract_message_id(provider_resp),
        provider_response=redact_sensitive_text(provider_resp)
    )
    db.session.add(log)
    db.session.commit()

    return {
        'success': ok,
        'status': status_code,
        'provider_response': log.provider_response,
        'recipient_phone': resident.phone_number
    }
