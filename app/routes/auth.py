import os
import secrets
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, session, abort
from flask_login import login_user, logout_user, login_required, current_user
from app.models import db, User
from app.forms import (
    LoginForm,
    ResidentRegistrationForm,
    OtpVerificationForm,
    ForgotPasswordForm,
    ResetPasswordForm
)
from app.utils.security import is_safe_redirect_url, log_user_activity
from app.utils.sms import (
    normalize_ph_phone,
    is_sms_gateway_configured,
    get_sms_provider,
    sendOTP
)

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

DEV_TEST_OTP_CODE = '444792'


def _provider_label() -> str:
    provider = get_sms_provider()
    labels = {'mocean': 'Mocean', 'semaphore': 'Semaphore', 'philsms': 'PhilSMS', 'twilio': 'Twilio'}
    return labels.get(provider, provider.upper())


def is_dev_test_otp_allowed() -> bool:
    """
    The fixed testing code 444792 must ONLY work in local development/testing mode.
    Never allow this fixed code when FLASK_ENV or app config is production.
    """
    flask_env = os.environ.get('FLASK_ENV', 'development').strip().lower()
    if flask_env == 'production':
        return False
    if not current_app.config.get('ALLOW_DEV_TEST_OTP', False):
        return False
    return True


def issue_and_send_otp(user, enforce_cooldown: bool = False, mark_unverified: bool = True):
    """
    Generates a new random 6-digit OTP for the user (5-minute expiry), invalidates any previous OTP,
    attempts delivery via the configured SMS Gateway, logs the redacted attempt,
    and flashes an accurate status message without ever exposing the generated OTP.
    """
    if mark_unverified:
        user.is_phone_verified = False
    result = sendOTP(user, enforce_cooldown=enforce_cooldown)
    provider = _provider_label()

    if result.get('status') == 'cooldown':
        flash(result.get('message', 'Please wait before requesting another OTP.'), 'warning')
        return False, result

    if result.get('success'):
        flash(
            f"A 6-digit SMS OTP code has been sent via {provider} to {user.phone_number}. "
            f"It will expire in {result.get('expires_in_minutes', 5)} minutes.",
            'success'
        )
    else:
        flash(
            f"{provider} SMS Gateway Status ({result.get('status')}): {result.get('provider_response')}",
            'warning'
        )
    return result.get('success', False), result


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Dedicated Login page (separate from authenticated dashboard layout)."""
    if current_user.is_authenticated:
        return redirect_by_role(current_user)

    form = LoginForm()
    if form.validate_on_submit():
        login_val = form.login_id.data.strip().lower()
        user = User.query.filter(
            (db.func.lower(User.email) == login_val) | (db.func.lower(User.username) == login_val)
        ).first()

        if user and user.check_password(form.password.data):
            if user.account_status != 'active':
                log_user_activity(
                    'login_blocked_suspended',
                    f'Suspended account attempted login: {user.username}',
                    target_type='User',
                    target_id=user.id,
                    user=user
                )
                db.session.commit()
                flash('Your account has been deactivated or suspended. Please contact an administrator.', 'danger')
                return render_template('auth/login.html', form=form)

            login_user(user, remember=form.remember_me.data)
            log_user_activity(
                'login',
                f'User {user.username} ({user.role_display_name}) signed in.',
                target_type='User',
                target_id=user.id,
                user=user
            )
            db.session.commit()

            if user.is_resident and not user.is_phone_verified and not getattr(user, 'is_guest', False):
                flash('Please verify your Philippine mobile number with your 6-digit OTP code.', 'info')
                return redirect(url_for('auth.verify_otp'))

            flash(f'Welcome back, {user.full_name}!', 'success')

            next_page = request.args.get('next')
            if is_safe_redirect_url(next_page) and not next_page.startswith('/auth'):
                return redirect(next_page)
            return redirect_by_role(user)
        else:
            log_user_activity(
                'login_failed',
                f'Failed login attempt for identifier "{login_val}".'
            )
            db.session.commit()
            flash('Invalid email/username or password. Please try again.', 'danger')

    return render_template('auth/login.html', form=form)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """
    Dedicated Sign Up page requiring a valid Philippine mobile number
    (09XXXXXXXXX, +639XXXXXXXXX, or 639XXXXXXXXX) and registered Barangay,
    followed by SMS OTP verification.
    """
    if current_user.is_authenticated:
        return redirect_by_role(current_user)

    form = ResidentRegistrationForm()
    if form.validate_on_submit():
        normalized_phone = normalize_ph_phone(form.phone_number.data)
        user = User(
            full_name=form.full_name.data.strip(),
            email=form.email.data.strip().lower(),
            username=form.username.data.strip(),
            barangay=form.barangay.data,
            household_address=(form.household_address.data or '').strip() or None,
            phone_number=normalized_phone,
            is_phone_verified=False,
            role='resident',
            account_status='active'
        )
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.flush()
        log_user_activity(
            'register',
            f'New resident account registered: {user.username} ({user.barangay}).',
            target_type='User',
            target_id=user.id,
            user=user
        )
        db.session.commit()

        login_user(user)
        issue_and_send_otp(user, enforce_cooldown=False)
        return redirect(url_for('auth.verify_otp'))

    return render_template('auth/register.html', form=form)


@auth_bp.route('/verify-otp', methods=['GET', 'POST'])
@login_required
def verify_otp():
    """
    Dedicated SMS OTP Verification page.
    - 5-minute OTP expiration
    - 60-second resend cooldown
    - Maximum 5 incorrect verification attempts before invalidating the OTP
    - Supports fixed dev testing code 444792 ONLY in local development/testing mode
    """
    if current_user.is_phone_verified:
        flash('Your mobile number is already verified.', 'info')
        return redirect_by_role(current_user)

    cooldown_cfg = int(current_app.config.get('OTP_RESEND_COOLDOWN_SECONDS', 60))
    max_attempts = int(current_app.config.get('OTP_MAX_ATTEMPTS', 5))

    if not current_user.otp_hash and not current_user.otp_code and current_user.otp_failed_attempts == 0:
        issue_and_send_otp(current_user, enforce_cooldown=False)

    form = OtpVerificationForm()
    if form.validate_on_submit():
        entered_code = form.otp_code.data.strip()
        now = datetime.utcnow()

        if current_user.otp_failed_attempts >= max_attempts:
            flash(
                f'Maximum incorrect verification attempts ({max_attempts}) exceeded. '
                'Please click "Resend OTP Code" to generate a new OTP.',
                'danger'
            )
            return render_template(
                'auth/verify_otp.html',
                form=form,
                gateway_configured=is_sms_gateway_configured(),
                dev_test_otp_allowed=is_dev_test_otp_allowed(),
                cooldown_remaining=current_user.seconds_until_otp_resend(cooldown_cfg),
                attempts_remaining=0
            )

        has_active_otp = bool(current_user.otp_hash or current_user.otp_code)
        if not has_active_otp or not current_user.otp_expires_at or now > current_user.otp_expires_at:
            flash('Your OTP code has expired (valid for 5 minutes). Please click "Resend OTP Code" to receive a new code.', 'danger')
            return render_template(
                'auth/verify_otp.html',
                form=form,
                gateway_configured=is_sms_gateway_configured(),
                dev_test_otp_allowed=is_dev_test_otp_allowed(),
                cooldown_remaining=current_user.seconds_until_otp_resend(cooldown_cfg),
                attempts_remaining=max(0, max_attempts - current_user.otp_failed_attempts)
            )

        is_valid_real_otp = current_user.check_otp(entered_code)
        is_valid_dev_otp = is_dev_test_otp_allowed() and entered_code == DEV_TEST_OTP_CODE

        if not (is_valid_real_otp or is_valid_dev_otp):
            current_user.otp_failed_attempts = (current_user.otp_failed_attempts or 0) + 1
            remaining_attempts = max(0, max_attempts - current_user.otp_failed_attempts)

            if current_user.otp_failed_attempts >= max_attempts:
                current_user.otp_hash = None
                current_user.otp_code = None
                current_user.otp_expires_at = None
                db.session.commit()
                flash(
                    f'Maximum incorrect OTP attempts ({max_attempts}) reached. '
                    'Your OTP has been invalidated for security. Please request a new OTP code.',
                    'danger'
                )
            else:
                db.session.commit()
                flash(
                    f'Invalid OTP code entered. You have {remaining_attempts} attempt(s) remaining.',
                    'danger'
                )

            return render_template(
                'auth/verify_otp.html',
                form=form,
                gateway_configured=is_sms_gateway_configured(),
                dev_test_otp_allowed=is_dev_test_otp_allowed(),
                cooldown_remaining=current_user.seconds_until_otp_resend(cooldown_cfg),
                attempts_remaining=remaining_attempts
            )

        current_user.is_phone_verified = True
        current_user.is_guest = False
        current_user.clear_otp()
        log_user_activity(
            'otp_verified',
            f'Verified mobile number {current_user.phone_number}.',
            target_type='User',
            target_id=current_user.id,
            user=current_user
        )
        db.session.commit()

        flash(
            f'Phone number {current_user.phone_number} verified! '
            f'You will now receive {_provider_label()} SMS waste collection notifications for Barangay {current_user.barangay}.',
            'success'
        )
        return redirect_by_role(current_user)

    return render_template(
        'auth/verify_otp.html',
        form=form,
        gateway_configured=is_sms_gateway_configured(),
        dev_test_otp_allowed=is_dev_test_otp_allowed(),
        cooldown_remaining=current_user.seconds_until_otp_resend(cooldown_cfg),
        attempts_remaining=max(0, max_attempts - (current_user.otp_failed_attempts or 0))
    )


@auth_bp.route('/resend-otp', methods=['POST'])
@login_required
def resend_otp():
    """Generates and sends a fresh 6-digit OTP code enforcing the 60-second cooldown."""
    if not current_user.phone_number:
        flash('Please provide a valid Philippine mobile number in Settings first.', 'warning')
        return redirect(url_for('main.settings'))

    issue_and_send_otp(current_user, enforce_cooldown=True)
    return redirect(url_for('auth.verify_otp'))


@auth_bp.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """
    Password Recovery Step 1 (P5):
    Accepts email, username, or Philippine mobile number and dispatches a 6-digit
    recovery OTP to the account's registered mobile number.
    """
    if current_user.is_authenticated:
        return redirect_by_role(current_user)

    form = ForgotPasswordForm()
    if form.validate_on_submit():
        raw_id = form.identifier.data.strip()
        lower_id = raw_id.lower()
        normalized_phone = normalize_ph_phone(raw_id)

        query = User.query.filter(
            (db.func.lower(User.email) == lower_id) |
            (db.func.lower(User.username) == lower_id)
        )
        user = query.first()
        if not user and normalized_phone:
            user = User.query.filter_by(phone_number=normalized_phone).first()

        if user and not user.is_guest and user.account_status == 'active' and user.phone_number:
            session['pwd_reset_user_id'] = user.id
            issue_and_send_otp(user, enforce_cooldown=True, mark_unverified=False)
            log_user_activity(
                'password_reset_requested',
                f'Password recovery OTP requested for {user.username}.',
                target_type='User',
                target_id=user.id,
                user=user
            )
            db.session.commit()
            return redirect(url_for('auth.reset_password'))

        flash(
            'If an active account with a registered Philippine mobile number matches your details, '
            'a 6-digit recovery OTP has been dispatched.',
            'info'
        )
        return redirect(url_for('auth.forgot_password'))

    return render_template('auth/forgot_password.html', form=form)


@auth_bp.route('/reset-password', methods=['GET', 'POST'])
def reset_password():
    """
    Password Recovery Step 2 (P5):
    Verifies the 6-digit OTP (5-min expiry, 5-attempt lockout) and updates the account password.
    """
    if current_user.is_authenticated:
        return redirect_by_role(current_user)

    reset_uid = session.get('pwd_reset_user_id')
    user = db.session.get(User, reset_uid) if reset_uid else None
    if not user or user.is_guest or user.account_status != 'active':
        flash('Please request a password recovery code first.', 'warning')
        return redirect(url_for('auth.forgot_password'))

    max_attempts = int(current_app.config.get('OTP_MAX_ATTEMPTS', 5))
    form = ResetPasswordForm()

    if form.validate_on_submit():
        entered_code = form.otp_code.data.strip()
        now = datetime.utcnow()

        if (user.otp_failed_attempts or 0) >= max_attempts:
            flash('Maximum OTP attempts exceeded. Please request a new recovery OTP.', 'danger')
            return redirect(url_for('auth.forgot_password'))

        has_active_otp = bool(user.otp_hash or user.otp_code)
        if not has_active_otp or not user.otp_expires_at or now > user.otp_expires_at:
            flash('Your recovery OTP has expired. Please request a new code.', 'danger')
            return redirect(url_for('auth.forgot_password'))

        is_valid_real_otp = user.check_otp(entered_code)
        is_valid_dev_otp = is_dev_test_otp_allowed() and entered_code == DEV_TEST_OTP_CODE

        if not (is_valid_real_otp or is_valid_dev_otp):
            user.otp_failed_attempts = (user.otp_failed_attempts or 0) + 1
            remaining = max(0, max_attempts - user.otp_failed_attempts)
            if user.otp_failed_attempts >= max_attempts:
                user.clear_otp()
                user.otp_failed_attempts = max_attempts
                flash('Maximum recovery OTP attempts reached. Please request a new code.', 'danger')
            else:
                flash(f'Invalid recovery OTP code. You have {remaining} attempt(s) remaining.', 'danger')
            db.session.commit()
            return render_template(
                'auth/reset_password.html',
                form=form,
                masked_phone=_mask_phone(user.phone_number),
                dev_test_otp_allowed=is_dev_test_otp_allowed(),
                gateway_configured=is_sms_gateway_configured()
            )

        user.set_password(form.new_password.data)
        user.clear_otp()
        session.pop('pwd_reset_user_id', None)
        log_user_activity(
            'password_reset_completed',
            f'Password successfully reset via SMS OTP for {user.username}.',
            target_type='User',
            target_id=user.id,
            user=user
        )
        db.session.commit()

        flash('Your password has been reset successfully! You may now sign in with your new password.', 'success')
        return redirect(url_for('auth.login'))

    return render_template(
        'auth/reset_password.html',
        form=form,
        masked_phone=_mask_phone(user.phone_number),
        dev_test_otp_allowed=is_dev_test_otp_allowed(),
        gateway_configured=is_sms_gateway_configured()
    )


def _mask_phone(phone: str) -> str:
    if not phone or len(phone) < 7:
        return '***'
    return f"{phone[:6]}****{phone[-3:]}"


@auth_bp.route('/guest-login', methods=['POST'])
def guest_login():
    """
    POST-only guest access for residents/visitors in Barangay Poblacion Ward 1
    to pinpoint full bins on the GIS map without creating a full account.
    """
    if current_user.is_authenticated:
        return redirect_by_role(current_user)

    guest_user = None
    existing_guest_id = session.get('guest_user_id')
    if existing_guest_id:
        candidate = db.session.get(User, existing_guest_id)
        if candidate and candidate.is_guest and candidate.account_status == 'active':
            guest_user = candidate

    if not guest_user:
        suffix = secrets.token_hex(3).upper()
        guest_username = f"guest_{suffix.lower()}"
        guest_user = User(
            full_name=f"Guest Resident ({suffix})",
            email=f"{guest_username}@guest.linislink.local",
            username=guest_username,
            role='resident',
            barangay='Poblacion Ward 1',
            phone_number=None,
            is_phone_verified=False,
            is_guest=True,
            account_status='active'
        )
        guest_user.set_password(secrets.token_urlsafe(16))
        db.session.add(guest_user)
        db.session.flush()
        session['guest_user_id'] = guest_user.id

    login_user(guest_user)
    log_user_activity(
        'guest_login',
        f'Guest resident session started ({guest_user.username}).',
        target_type='User',
        target_id=guest_user.id,
        user=guest_user
    )
    db.session.commit()

    flash(
        'Signed in as Guest Resident for Barangay Poblacion Ward 1. '
        'You can pinpoint full bins on the GIS map and view weekly collection schedules without an account.',
        'info'
    )
    return redirect(url_for('resident.dashboard'))


@auth_bp.route('/logout')
@login_required
def logout():
    """Logs the user out and redirects to the dedicated Login page."""
    log_user_activity(
        'logout',
        f'User {current_user.username} signed out.',
        target_type='User',
        target_id=current_user.id,
        user=current_user
    )
    db.session.commit()
    logout_user()
    session.pop('guest_user_id', None)
    flash('You have been signed out safely.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/demo-login/<role>')
def demo_login(role):
    """
    Automated test helper route strictly restricted to TESTING mode.
    Returns 404 in development and production environments.
    """
    if not current_app.config.get('TESTING', False):
        abort(404)

    role_map = {
        'admin': 'admin@ecotrack.ph',
        'officer': 'officer@ecotrack.ph',
        'personnel': 'collector1@ecotrack.ph',
        'resident': 'juan.delacruz@gmail.com'
    }
    target_email = role_map.get(role)
    if not target_email:
        return redirect(url_for('auth.login'))
    user = User.query.filter_by(email=target_email).first()
    if not user:
        return redirect(url_for('auth.login'))
    login_user(user)
    return redirect_by_role(user)


def redirect_by_role(user):
    """Redirects authenticated user to their role-specific dashboard."""
    if user.is_admin or user.is_officer:
        return redirect(url_for('admin.dashboard'))
    elif user.is_personnel:
        return redirect(url_for('personnel.dashboard'))
    else:
        return redirect(url_for('resident.dashboard'))
