"""
LinisLink (ECO TRACK) — Official Semaphore SMS Gateway Service Module
- Supports Philippine mobile formats: 09XXXXXXXXX, +639XXXXXXXXX, and 639XXXXXXXXX
- Normalizes phone numbers to canonical +639XXXXXXXXX (database) and 09XXXXXXXXX (Semaphore API)
- Provides reusable service functions:
    * sendOTP(user)
    * sendScheduleReminder(schedule)
    * sendScheduleUpdate(schedule, change_summary=None)
    * sendAnnouncement(title, content, target_barangay='All Barangays')
    * sendReportNotification(report, new_status, remarks=None)
    * verifySemaphoreConnection()
- Enforces strict place-based (barangay/ward) and role-based recipient filtering
- Never exposes API keys or raw OTPs in logs, responses, or frontend UI
- Never claims an SMS was delivered when only queued/accepted or when the gateway fails
"""

import os
import re
import json
import secrets
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timedelta
from flask import current_app, has_app_context

# Accepts 09XXXXXXXXX (11 digits), +639XXXXXXXXX (13 chars), or 639XXXXXXXXX (12 digits)
PH_PHONE_REGEX = re.compile(r'^(?:09\d{9}|\+?639\d{9})$')

PLACEHOLDER_KEYS = {
    '',
    'YOUR_MOCEAN_API_TOKEN',
    'YOUR_NEW_SEMAPHORE_API_KEY',
    'YOUR_SEMAPHORE_API_KEY',
    'YOUR_API_KEY',
    'CHANGE_ME',
    'PLACEHOLDER',
    'NONE',
    'NULL',
}

MOCEAN_SMS_URL = 'https://rest.moceanapi.com/rest/2/sms'
MOCEAN_BALANCE_URL = 'https://rest.moceanapi.com/rest/2/account/balance?mocean-resp-format=json'
SEMAPHORE_MESSAGES_URL = 'https://api.semaphore.co/api/v4/messages'
SEMAPHORE_ACCOUNT_URL = 'https://api.semaphore.co/api/v4/account'


def _get_config_value(key: str, default: str = '') -> str:
    """Read configuration from active Flask app config first, falling back to environment variables."""
    val = os.environ.get(key, '')
    if has_app_context():
        cfg_val = current_app.config.get(key)
        if cfg_val is not None and str(cfg_val).strip() != '':
            val = str(cfg_val)
    return str(val or default).strip()


def get_sms_provider() -> str:
    return (_get_config_value('SMS_PROVIDER', 'mocean') or 'mocean').lower()


def get_mocean_api_token() -> str:
    token = _get_config_value('MOCEAN_API_TOKEN', '')
    if token.upper() in PLACEHOLDER_KEYS:
        return ''
    return token


def get_sms_api_key() -> str:
    key = _get_config_value('SMS_API_KEY', '') or _get_config_value('SEMAPHORE_API_KEY', '')
    if key.upper() in PLACEHOLDER_KEYS:
        return ''
    return key


def get_sms_sender_name() -> str:
    return _get_config_value('SMS_SENDER_NAME', 'LINISLINK') or 'LINISLINK'


def redact_sensitive_text(text: str, api_key: str = None, otp_code: str = None) -> str:
    """Strip API tokens/keys and raw OTP codes from any log or provider response string."""
    if not text:
        return ''
    sanitized = str(text)
    for secret_val in (api_key, get_mocean_api_token(), get_sms_api_key()):
        if secret_val and len(secret_val) >= 4:
            sanitized = sanitized.replace(secret_val, '[REDACTED-API-TOKEN]')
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
    """
    Validates that a phone number strictly matches Philippine mobile formats:
    - 09XXXXXXXXX (11 digits)
    - +639XXXXXXXXX (13 characters)
    - 639XXXXXXXXX (12 digits)
    """
    cleaned = clean_phone_input(raw_phone)
    return bool(PH_PHONE_REGEX.match(cleaned))


def normalize_ph_phone(raw_phone):
    """
    Normalizes a valid Philippine mobile number to canonical +639XXXXXXXXX format
    for database uniqueness across 09XXXXXXXXX, 639XXXXXXXXX, and +639XXXXXXXXX.
    Returns None if invalid.
    """
    cleaned = clean_phone_input(raw_phone)
    if not PH_PHONE_REGEX.match(cleaned):
        return None
    if cleaned.startswith('09'):
        return '+63' + cleaned[1:]
    if cleaned.startswith('639'):
        return '+' + cleaned
    return cleaned


def format_ph_phone_local(raw_phone) -> str:
    """
    Converts any valid Philippine mobile number (+639XXXXXXXXX, 639XXXXXXXXX, 09XXXXXXXXX)
    to local 11-digit 09XXXXXXXXX format preferred by Semaphore API.
    """
    normalized = normalize_ph_phone(raw_phone)
    if not normalized:
        return ''
    return '0' + normalized[3:]


def format_phone_for_semaphore(raw_phone) -> str:
    """Returns the 09XXXXXXXXX format required by Semaphore PH API."""
    return format_ph_phone_local(raw_phone)


def format_phone_for_mocean(raw_phone) -> str:
    """
    Returns the 639XXXXXXXXX format (country code without leading '+')
    required by Mocean REST API v2 `mocean-to` parameter.
    """
    normalized = normalize_ph_phone(raw_phone)
    if not normalized:
        return ''
    return normalized.lstrip('+')


def normalize_place_key(place_name: str) -> str:
    """
    Canonicalizes a barangay/ward/place name for strict place-based SMS filtering.
    Examples:
      'Barangay Poblacion Ward 1' -> 'poblacion ward 1'
      'Poblacion Ward 1'          -> 'poblacion ward 1'
      'Ward 1'                    -> 'poblacion ward 1'
      'Poblacion Ward 2'          -> 'poblacion ward 2'
      'Poblacion Proper'          -> 'poblacion proper'
      'Tulay'                     -> 'tulay'
    """
    if not place_name:
        return ''
    cleaned = re.sub(r'\s+', ' ', str(place_name).strip().lower())
    cleaned = re.sub(r'^(?:barangay|brgy\.?)\s+', '', cleaned)
    # Remove trailing ', minglanilla' or ' minglanilla' if present
    cleaned = re.sub(r',?\s*minglanilla(?:\s*,\s*cebu)?$', '', cleaned).strip()
    # If specified as 'ward 1' or 'ward 1 - ...', normalize to 'poblacion ward X'
    ward_match = re.match(r'^(?:poblacion\s+)?ward\s*(\d+)\b', cleaned)
    if ward_match:
        return f"poblacion ward {ward_match.group(1)}"
    if cleaned == 'poblacion':
        return 'poblacion proper'
    return cleaned


def places_match(user_place: str, target_place: str) -> bool:
    """
    Determines whether a user's registered place/barangay matches a collection schedule's
    or announcement's designated place.
    - 'Poblacion Ward 1' matches 'Poblacion Ward 1' or 'Ward 1',
      and NEVER matches 'Poblacion Ward 2', 'Poblacion Proper', 'Tulay', etc.
    """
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
    """
    Formats the SMS waste collection reminder message for residents in the matching place.
    """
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
    """
    Formats the SMS schedule update message when collection dates, times, or statuses change.
    """
    bgy_clean = str(barangay_name or 'your area').strip()
    bgy_display = bgy_clean if bgy_clean.lower().startswith('barangay') else f"Barangay {bgy_clean}"
    waste_part = f" ({waste_type})" if waste_type else ""
    return (
        f"LINISLINK: Your garbage collection schedule{waste_part} in {bgy_display} has been updated "
        f"to {collection_date} at {collection_time} (Status: {status}). "
        f"Please check your LinisLink account for the latest schedule."
    )


def build_report_update_sms(tracking_code, barangay_name, new_status):
    """
    Formats the SMS notification sent to a resident when their submitted waste report is updated.
    """
    return (
        f"LINISLINK: Your waste collection report ({tracking_code}) in {barangay_name} "
        f"has been updated to '{new_status}'. Please log in to LinisLink to view its current status."
    )


def is_sms_gateway_configured() -> bool:
    """Checks whether real SMS gateway credentials are configured (and not a placeholder)."""
    provider = get_sms_provider()
    if provider == 'mocean':
        return bool(get_mocean_api_token())
    if provider == 'twilio':
        sid = _get_config_value('TWILIO_ACCOUNT_SID', '')
        token = _get_config_value('TWILIO_AUTH_TOKEN', '')
        from_num = _get_config_value('TWILIO_FROM_NUMBER', '')
        return bool(sid and token and from_num)
    return bool(get_sms_api_key())


def _classify_mocean_error(http_code: int, status_val, err_msg: str):
    """Classifies Mocean API error codes/messages into actionable status categories."""
    lower = (err_msg or '').lower()
    if http_code in (401, 403) or str(status_val) == '1' or 'authorization' in lower or 'token' in lower or 'credential' in lower:
        return 'invalid_api_key', f'Mocean API Token rejected: {err_msg}'
    if str(status_val) == '2' or 'credit' in lower or 'balance' in lower or 'insufficient' in lower:
        return 'insufficient_credits', f'Mocean insufficient credits: {err_msg}'
    if 'trial' in lower or 'whitelist' in lower or 'test' in lower or 'country' in lower or 'permission' in lower:
        return 'account_restriction', f'Mocean account restriction: {err_msg}'
    if 'number' in lower or 'destination' in lower or 'receiver' in lower or str(status_val) in ('4', '6'):
        return 'invalid_number', f'Mocean destination number error: {err_msg}'
    if http_code and http_code >= 500:
        return 'service_error', f'Mocean service error (HTTP {http_code}): {err_msg}'
    return 'gateway_error', f'Mocean API error (status={status_val}): {err_msg}'


def _post_mocean_message(api_token: str, mocean_number: str, message_body: str, sender_name: str = 'LINISLINK'):
    """Low-level POST request to Mocean Official REST API v2 (/rest/2/sms) using Bearer token."""
    form_data = {
        'mocean-from': sender_name or 'LINISLINK',
        'mocean-to': mocean_number,
        'mocean-text': message_body,
        'mocean-resp-format': 'json'
    }
    payload = urllib.parse.urlencode(form_data).encode('utf-8')
    req = urllib.request.Request(MOCEAN_SMS_URL, data=payload, method='POST')
    req.add_header('Authorization', f'Bearer {api_token}')
    req.add_header('Content-Type', 'application/x-www-form-urlencoded')
    req.add_header('Accept', 'application/json')
    with urllib.request.urlopen(req, timeout=12) as resp:
        resp_body = resp.read().decode('utf-8', errors='replace')
        return resp.status, resp_body


def _classify_semaphore_error(http_code: int, body_text: str):
    """Classifies Semaphore error responses into specific actionable status codes."""
    lower = (body_text or '').lower()
    if http_code in (401, 403) or 'invalid api' in lower or 'apikey' in lower or 'unauthorized' in lower:
        return 'invalid_api_key', 'Semaphore API key was rejected or is invalid. Verify SMS_API_KEY in .env.'
    if 'credit' in lower or 'balance' in lower or 'insufficient' in lower:
        return 'insufficient_credits', 'Insufficient Semaphore SMS credits. Please top up your Semaphore account.'
    if 'number' in lower or 'recipient' in lower:
        return 'invalid_number', 'Semaphore rejected the recipient mobile number format.'
    if http_code and http_code >= 500:
        return 'service_error', f'Semaphore service unavailable (HTTP {http_code}). Please try again later.'
    return 'gateway_error', f'Semaphore API error (HTTP {http_code}): {body_text[:180]}'


def _post_semaphore_message(api_key: str, semaphore_number: str, message_body: str, sender_name: str = None):
    """Low-level POST request to Semaphore /api/v4/messages."""
    form_data = {
        'apikey': api_key,
        'number': semaphore_number,
        'message': message_body,
    }
    if sender_name:
        form_data['sendername'] = sender_name
    payload = urllib.parse.urlencode(form_data).encode('utf-8')
    req = urllib.request.Request(SEMAPHORE_MESSAGES_URL, data=payload, method='POST')
    req.add_header('Content-Type', 'application/x-www-form-urlencoded')
    req.add_header('Accept', 'application/json')
    with urllib.request.urlopen(req, timeout=12) as resp:
        resp_body = resp.read().decode('utf-8', errors='replace')
        return resp.status, resp_body


def send_sms_via_gateway(recipient_phone: str, message_body: str, redact_token: str = None):
    """
    Sends an SMS to a Philippine mobile number (09XXXXXXXXX, +639XXXXXXXXX, or 639XXXXXXXXX)
    using the official Semaphore API v4 (or fallback provider if configured).

    Returns tuple: (success: bool, status_code: str, provider_response: str)
    - Distinguishes between API acceptance ('api_accepted' when Queued/Pending)
      and confirmed delivery ('sent').
    - Never claims an SMS was sent when SMS_API_KEY is missing or a placeholder.
    """
    normalized = normalize_ph_phone(recipient_phone)
    if not normalized:
        return False, 'invalid_number', 'Invalid Philippine mobile number format. Use 09XXXXXXXXX or +639XXXXXXXXX.'

    semaphore_number = format_phone_for_semaphore(normalized)
    provider = get_sms_provider()
    api_key = get_sms_api_key()
    sender_name = get_sms_sender_name()

    if not is_sms_gateway_configured():
        missing_var = 'MOCEAN_API_TOKEN' if provider == 'mocean' else 'SMS_API_KEY'
        return (
            False,
            'api_key_missing',
            f'{provider.upper()} credentials not configured. Set your actual {missing_var} in .env to enable live SMS delivery.'
        )

    try:
        if provider == 'mocean':
            mocean_token = get_mocean_api_token()
            mocean_to = format_phone_for_mocean(normalized)
            http_status, resp_body = _post_mocean_message(
                api_token=mocean_token,
                mocean_number=mocean_to,
                message_body=message_body,
                sender_name=sender_name
            )
            safe_body = redact_sensitive_text(resp_body, api_key=mocean_token, otp_code=redact_token)
            try:
                parsed = json.loads(resp_body)
            except Exception:
                parsed = None

            if isinstance(parsed, dict):
                # Check if messages array is returned
                msgs = parsed.get('messages')
                if isinstance(msgs, list) and len(msgs) > 0 and isinstance(msgs[0], dict):
                    first_msg = msgs[0]
                    msg_status = first_msg.get('status')
                    msg_id = first_msg.get('msgid')
                    err_msg = redact_sensitive_text(first_msg.get('err_msg', ''), api_key=mocean_token, otp_code=redact_token)
                    if str(msg_status) == '0':
                        return True, 'api_accepted', f"Accepted by Mocean SMS (message_id={msg_id}, sender={sender_name}, to={mocean_to})"
                    # If custom sender ID LINISLINK is restricted, retry once with 'MOCEAN'
                    if sender_name and sender_name.upper() != 'MOCEAN' and ('from' in err_msg.lower() or 'sender' in err_msg.lower()):
                        http_status2, resp_body2 = _post_mocean_message(
                            api_token=mocean_token,
                            mocean_number=mocean_to,
                            message_body=message_body,
                            sender_name='MOCEAN'
                        )
                        try:
                            parsed2 = json.loads(resp_body2)
                            first2 = parsed2.get('messages', [{}])[0]
                            if str(first2.get('status')) == '0':
                                return True, 'api_accepted', f"Accepted by Mocean SMS (message_id={first2.get('msgid')}, sender=MOCEAN)"
                        except Exception:
                            pass
                    err_code, classified_msg = _classify_mocean_error(http_status, msg_status, err_msg or safe_body)
                    return False, err_code, classified_msg

                # Top-level status error (e.g. {"status": 22, "err_msg": "..."})
                top_status = parsed.get('status')
                top_err = redact_sensitive_text(parsed.get('err_msg', ''), api_key=mocean_token, otp_code=redact_token)
                if str(top_status) == '0':
                    return True, 'api_accepted', f"Accepted by Mocean SMS: {safe_body[:160]}"
                err_code, classified_msg = _classify_mocean_error(http_status, top_status, top_err or safe_body)
                return False, err_code, classified_msg

            if 200 <= http_status < 300:
                return True, 'api_accepted', f"Accepted by Mocean SMS: {safe_body[:160]}"
            err_code, classified_msg = _classify_mocean_error(http_status, http_status, safe_body)
            return False, err_code, classified_msg

        elif provider == 'semaphore':
            try:
                http_status, resp_body = _post_semaphore_message(
                    api_key=api_key,
                    semaphore_number=semaphore_number,
                    message_body=message_body,
                    sender_name=sender_name
                )
            except urllib.error.HTTPError as first_err:
                err_text = first_err.read().decode('utf-8', errors='replace') if first_err.fp else str(first_err)
                # If custom sendername (e.g. LINISLINK) is not yet approved on the user's Semaphore account,
                # retry once without sendername so Semaphore uses its default approved sender ID.
                if sender_name and ('sender' in err_text.lower() or first_err.code == 422):
                    http_status, resp_body = _post_semaphore_message(
                        api_key=api_key,
                        semaphore_number=semaphore_number,
                        message_body=message_body,
                        sender_name=None
                    )
                else:
                    raise first_err

            safe_body = redact_sensitive_text(resp_body, api_key=api_key, otp_code=redact_token)

            if 200 <= http_status < 300:
                try:
                    parsed = json.loads(resp_body)
                except Exception:
                    parsed = None

                # Semaphore returns a list of message records on success
                if isinstance(parsed, list) and len(parsed) > 0 and isinstance(parsed[0], dict):
                    first_msg = parsed[0]
                    msg_id = first_msg.get('message_id')
                    sem_status = str(first_msg.get('status', 'Pending')).strip().lower()
                    if sem_status == 'sent':
                        return True, 'sent', f"Semaphore confirmed sent (message_id={msg_id})"
                    elif sem_status in ('pending', 'queued', 'processing'):
                        return True, 'api_accepted', f"Accepted & queued by Semaphore (message_id={msg_id}, status={first_msg.get('status')})"
                    elif sem_status in ('failed', 'refunded'):
                        return False, 'gateway_error', f"Semaphore reported status '{first_msg.get('status')}' (message_id={msg_id})"
                    return True, 'api_accepted', f"Accepted by Semaphore (message_id={msg_id}, status={first_msg.get('status')})"

                # If Semaphore returned an error dict on HTTP 200
                if isinstance(parsed, dict):
                    err_code, err_msg = _classify_semaphore_error(http_status, safe_body)
                    return False, err_code, err_msg

                return True, 'api_accepted', f"Accepted by Semaphore PH: {safe_body[:160]}"

            err_code, err_msg = _classify_semaphore_error(http_status, safe_body)
            return False, err_code, err_msg

        elif provider == 'philsms':
            url = 'https://app.philsms.com/api/v3/sms/send'
            payload = json.dumps({
                'recipient': normalized.lstrip('+'),
                'sender_id': sender_name,
                'type': 'plain',
                'message': message_body
            }).encode('utf-8')
            req = urllib.request.Request(url, data=payload, method='POST')
            req.add_header('Authorization', f'Bearer {api_key}')
            req.add_header('Content-Type', 'application/json')
            req.add_header('Accept', 'application/json')
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp_body = redact_sensitive_text(
                    resp.read().decode('utf-8', errors='replace'),
                    api_key=api_key,
                    otp_code=redact_token
                )
                if 200 <= resp.status < 300:
                    return True, 'api_accepted', f'Accepted by PhilSMS: {resp_body[:160]}'
                return False, 'gateway_error', f'PhilSMS HTTP {resp.status}: {resp_body[:160]}'

        elif provider == 'twilio':
            sid = _get_config_value('TWILIO_ACCOUNT_SID', '')
            token = _get_config_value('TWILIO_AUTH_TOKEN', '')
            from_num = _get_config_value('TWILIO_FROM_NUMBER', '')
            url = f'https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json'
            payload = urllib.parse.urlencode({
                'To': normalized,
                'From': from_num,
                'Body': message_body
            }).encode('utf-8')
            import base64
            auth_hdr = base64.b64encode(f'{sid}:{token}'.encode('utf-8')).decode('ascii')
            req = urllib.request.Request(url, data=payload, method='POST')
            req.add_header('Authorization', f'Basic {auth_hdr}')
            req.add_header('Content-Type', 'application/x-www-form-urlencoded')
            with urllib.request.urlopen(req, timeout=10) as resp:
                resp_body = redact_sensitive_text(
                    resp.read().decode('utf-8', errors='replace'),
                    api_key=token,
                    otp_code=redact_token
                )
                if 200 <= resp.status < 300:
                    return True, 'api_accepted', f'Accepted by Twilio: {resp_body[:160]}'
                return False, 'gateway_error', f'Twilio HTTP {resp.status}: {resp_body[:160]}'

        else:
            return False, 'unsupported_provider', f'Unsupported SMS_PROVIDER "{provider}". Use semaphore.'

    except urllib.error.HTTPError as e:
        raw_err = e.read().decode('utf-8', errors='replace') if e.fp else str(e)
        safe_err = redact_sensitive_text(raw_err, api_key=api_key, otp_code=redact_token)
        if provider == 'mocean':
            try:
                err_json = json.loads(raw_err)
                top_status = err_json.get('status', e.code)
                top_err = redact_sensitive_text(err_json.get('err_msg', safe_err), otp_code=redact_token)
                err_code, err_msg = _classify_mocean_error(e.code, top_status, top_err)
                return False, err_code, err_msg
            except Exception:
                err_code, err_msg = _classify_mocean_error(e.code, e.code, safe_err)
                return False, err_code, err_msg
        err_code, err_msg = _classify_semaphore_error(e.code, safe_err)
        return False, err_code, err_msg
    except urllib.error.URLError as e:
        safe_reason = redact_sensitive_text(str(e.reason), api_key=api_key, otp_code=redact_token)
        return False, 'network_error', f'Network connection to {provider.upper()} failed: {safe_reason}'
    except Exception as e:
        safe_exc = redact_sensitive_text(str(e), api_key=api_key, otp_code=redact_token)
        return False, 'service_error', f'SMS service unexpected error: {safe_exc}'


def _extract_message_id(provider_response: str):
    """Extracts message_id=... from provider_response if present."""
    if not provider_response:
        return None
    m = re.search(r'message_id=([A-Za-z0-9_\-]+)', str(provider_response))
    return m.group(1) if m else None


def verifyMoceanConnection():
    """
    Verifies Mocean API Token connectivity and remaining balance via
    GET https://rest.moceanapi.com/rest/2/account/balance?mocean-resp-format=json
    Never exposes MOCEAN_API_TOKEN in its return value.
    """
    provider = get_sms_provider()
    mocean_token = get_mocean_api_token()
    sender_name = get_sms_sender_name()

    if not mocean_token:
        return {
            'connected': False,
            'configured': False,
            'status': 'api_key_missing',
            'provider': 'mocean',
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'message': 'MOCEAN_API_TOKEN is not configured yet in .env.'
        }

    try:
        req = urllib.request.Request(MOCEAN_BALANCE_URL, method='GET')
        req.add_header('Authorization', f'Bearer {mocean_token}')
        req.add_header('Accept', 'application/json')
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode('utf-8', errors='replace')
            data = json.loads(body) if body else {}
            if isinstance(data, dict) and str(data.get('status', '')) == '0':
                bal = data.get('value')
                return {
                    'connected': True,
                    'configured': True,
                    'status': 'connected',
                    'provider': 'mocean',
                    'sender_name': sender_name,
                    'account_name': 'MoceanAPI Account',
                    'account_status': 'Active',
                    'credit_balance': bal,
                    'message': f"Connected to Mocean SMS API — Credit Balance: {bal}"
                }
            err_msg = redact_sensitive_text(data.get('err_msg', body) if isinstance(data, dict) else body)
            code, classified = _classify_mocean_error(resp.status, data.get('status') if isinstance(data, dict) else resp.status, err_msg)
            return {
                'connected': False,
                'configured': True,
                'status': code,
                'provider': 'mocean',
                'sender_name': sender_name,
                'account_name': None,
                'credit_balance': None,
                'message': classified
            }
    except urllib.error.HTTPError as e:
        raw_err = e.read().decode('utf-8', errors='replace') if e.fp else str(e)
        safe_err = redact_sensitive_text(raw_err, api_key=mocean_token)
        code, msg = _classify_mocean_error(e.code, e.code, safe_err)
        return {
            'connected': False,
            'configured': True,
            'status': code,
            'provider': 'mocean',
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'message': msg
        }
    except Exception as e:
        safe_err = redact_sensitive_text(str(e), api_key=mocean_token)
        return {
            'connected': False,
            'configured': True,
            'status': 'network_error',
            'provider': 'mocean',
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'message': f'Could not reach Mocean API: {safe_err}'
        }


def verifySemaphoreConnection():
    """
    Verifies the active SMS gateway connection (Mocean by default, or Semaphore if SMS_PROVIDER=semaphore).
    Never exposes the API token/key in its return value.
    """
    provider = get_sms_provider()
    if provider == 'mocean':
        return verifyMoceanConnection()
    api_key = get_sms_api_key()
    sender_name = get_sms_sender_name()

    if not api_key:
        return {
            'connected': False,
            'configured': False,
            'status': 'api_key_missing',
            'provider': provider,
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'message': 'Semaphore API key is not configured yet (set SMS_API_KEY in .env).'
        }

    try:
        query = urllib.parse.urlencode({'apikey': api_key})
        req = urllib.request.Request(f"{SEMAPHORE_ACCOUNT_URL}?{query}", method='GET')
        req.add_header('Accept', 'application/json')
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode('utf-8', errors='replace')
            data = json.loads(body) if body else {}
            if isinstance(data, dict) and ('account_id' in data or 'account_name' in data or 'credit_balance' in data):
                return {
                    'connected': True,
                    'configured': True,
                    'status': 'connected',
                    'provider': provider,
                    'sender_name': sender_name,
                    'account_name': data.get('account_name'),
                    'account_status': data.get('status'),
                    'credit_balance': data.get('credit_balance'),
                    'message': f"Connected to Semaphore ({data.get('account_name', 'Account')}) — Balance: {data.get('credit_balance', 0)} credits."
                }
            return {
                'connected': False,
                'configured': True,
                'status': 'unexpected_response',
                'provider': provider,
                'sender_name': sender_name,
                'account_name': None,
                'credit_balance': None,
                'message': 'Semaphore account endpoint returned an unexpected format.'
            }
    except urllib.error.HTTPError as e:
        raw_err = e.read().decode('utf-8', errors='replace') if e.fp else str(e)
        safe_err = redact_sensitive_text(raw_err, api_key=api_key)
        code, msg = _classify_semaphore_error(e.code, safe_err)
        return {
            'connected': False,
            'configured': True,
            'status': code,
            'provider': provider,
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'message': msg
        }
    except Exception as e:
        safe_err = redact_sensitive_text(str(e), api_key=api_key)
        return {
            'connected': False,
            'configured': True,
            'status': 'network_error',
            'provider': provider,
            'sender_name': sender_name,
            'account_name': None,
            'credit_balance': None,
            'message': f'Could not reach Semaphore API: {safe_err}'
        }


def sendOTP(user, enforce_cooldown: bool = True):
    """
    Reusable Backend SMS Service function: sendOTP(user)
    - Enforces 60-second resend cooldown (when enforce_cooldown=True)
    - Generates a random 6-digit OTP
    - Invalidates any old OTP and stores the new OTP hashed with a 5-minute expiration
    - Sends the OTP to the user's registered Philippine mobile number via Semaphore
    - Redacts the OTP code in SmsNotificationLog so plaintext OTPs never appear in logs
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
            f'A 6-digit OTP has been sent via Semaphore SMS to {normalized_phone}.'
            if ok else
            f'OTP generated, but live SMS delivery could not be completed ({log_entry.provider_response}).'
        )
    }


def sendScheduleReminder(schedule):
    """
    Reusable Backend SMS Service function: sendScheduleReminder(schedule)
    - Automatically identifies verified residents whose registered place/barangay matches
      the collection schedule's barangay (e.g. 'Poblacion Ward 1' ONLY notifies 'Poblacion Ward 1').
    - Also notifies the assigned Garbage Collector (personnel) if they have a verified number.
    - Prevents duplicate notifications for the same user and schedule.
    """
    from app.models import db, User, SmsNotificationLog

    if not schedule:
        return {'sent_count': 0, 'skipped_count': 0, 'failed_count': 0, 'matched_residents': 0}

    all_verified_users = User.query.filter(
        User.account_status == 'active',
        User.is_phone_verified.is_(True),
        User.phone_number.isnot(None)
    ).all()

    # Strictly filter residents by place/barangay match
    matching_residents = [
        u for u in all_verified_users
        if u.role == 'resident' and (
            places_match(u.barangay, schedule.barangay)
            or (schedule.area_name and places_match(u.barangay, schedule.area_name))
        )
    ]

    # Filter assigned garbage collector(s)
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
    """
    Reusable Backend SMS Service function: sendScheduleUpdate(schedule, change_summary=None)
    - Triggered when an administrator updates a garbage collection schedule's date, time, or status.
    - Sends SMS ONLY to verified residents registered in that specific barangay/place
      and the assigned garbage collector.
    """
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
    """
    Reusable Backend SMS Service function: sendAnnouncement(title, content, target_barangay)
    - Sends an authorized administrator SMS announcement to verified residents in the
      specified barangay (default: 'Poblacion Ward 1').
    - Prevents duplicate identical announcement sends to the same resident within 15 minutes.
    """
    from app.models import db, User, SmsNotificationLog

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

    from app.models import utcnow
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
    """
    Reusable Backend SMS Service function: sendReportNotification(report, new_status)
    - Sends an SMS notification to the reporting resident when their submitted waste
      collection report status is updated (e.g. In Progress, Collected / Resolved).
    - Only notifies the resident who owns the report and only if their phone number is verified.
    """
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
