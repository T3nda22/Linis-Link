import os
import secrets
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app, session
from flask_login import login_user, logout_user, login_required, current_user
from app.models import db, User
from app.forms import LoginForm, ResidentRegistrationForm, OtpVerificationForm
from app.utils.sms import (
    normalize_ph_phone,
    is_sms_gateway_configured,
    sendOTP
)

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

DEV_TEST_OTP_CODE = '444792'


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


def issue_and_send_otp(user, enforce_cooldown: bool = False):
    """
    Generates a new random 6-digit OTP for the user (5-minute expiry), invalidates any previous OTP,
    attempts delivery via the official Semaphore SMS Gateway, logs the redacted attempt,
    and flashes an accurate status message without ever exposing the generated OTP.
    """
    user.is_phone_verified = False
    result = sendOTP(user, enforce_cooldown=enforce_cooldown)

    if result.get('status') == 'cooldown':
        flash(result.get('message', 'Please wait before requesting another OTP.'), 'warning')
        return False, result

    if result.get('success'):
        flash(
            f"A 6-digit SMS OTP code has been sent via Semaphore to {user.phone_number}. "
            f"It will expire in {result.get('expires_in_minutes', 5)} minutes.",
            'success'
        )
    else:
        flash(
            f"Semaphore SMS Gateway Status ({result.get('status')}): {result.get('provider_response')}",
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
                flash('Your account has been deactivated or suspended. Please contact an administrator.', 'danger')
                return render_template('auth/login.html', form=form)

            login_user(user, remember=form.remember_me.data)

            if user.is_resident and not user.is_phone_verified and not getattr(user, 'is_guest', False):
                flash('Please verify your Philippine mobile number with your 6-digit OTP code.', 'info')
                return redirect(url_for('auth.verify_otp'))

            flash(f'Welcome back, {user.full_name}!', 'success')

            next_page = request.args.get('next')
            if next_page and next_page.startswith('/') and not next_page.startswith('/auth'):
                return redirect(next_page)
            return redirect_by_role(user)
        else:
            flash('Invalid email/username or password. Please try again.', 'danger')

    return render_template('auth/login.html', form=form)


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """
    Dedicated Sign Up page requiring a valid Philippine mobile number
    (09XXXXXXXXX, +639XXXXXXXXX, or 639XXXXXXXXX) and registered Barangay,
    followed by Semaphore SMS OTP verification.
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
            phone_number=normalized_phone,
            is_phone_verified=False,
            role='resident',
            account_status='active'
        )
        user.set_password(form.password.data)
        db.session.add(user)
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
    - Supports fixed dev testing code 444792 ONLY in local development mode
    """
    if current_user.is_phone_verified:
        flash('Your mobile number is already verified.', 'info')
        return redirect_by_role(current_user)

    cooldown_cfg = int(current_app.config.get('OTP_RESEND_COOLDOWN_SECONDS', 60))
    max_attempts = int(current_app.config.get('OTP_MAX_ATTEMPTS', 5))

    # Issue initial OTP if user has no active OTP hash/code and hasn't exhausted attempts
    if not current_user.otp_hash and not current_user.otp_code and current_user.otp_failed_attempts == 0:
        issue_and_send_otp(current_user, enforce_cooldown=False)

    form = OtpVerificationForm()
    if form.validate_on_submit():
        entered_code = form.otp_code.data.strip()
        now = datetime.utcnow()

        if current_user.otp_failed_attempts >= max_attempts:
            flash(
                f'Maximum incorrect verification attempts ({max_attempts}) exceeded. '
                f'Please click "Resend OTP Code" to generate a new OTP.',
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
                # Invalidate the OTP after reaching max failed attempts
                current_user.otp_hash = None
                current_user.otp_code = None
                current_user.otp_expires_at = None
                db.session.commit()
                flash(
                    f'Maximum incorrect OTP attempts ({max_attempts}) reached. '
                    f'Your OTP has been invalidated for security. Please request a new OTP code.',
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
        db.session.commit()

        flash(
            f'Phone number {current_user.phone_number} verified! '
            f'You will now receive Semaphore SMS waste collection notifications for Barangay {current_user.barangay}.',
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
    """
    Generates and sends a fresh 6-digit OTP code to the user's phone number,
    enforcing the 60-second resend cooldown and invalidating any previous OTP.
    """
    if not current_user.phone_number:
        flash('Please provide a valid Philippine mobile number in Settings first.', 'warning')
        return redirect(url_for('main.settings'))

    issue_and_send_otp(current_user, enforce_cooldown=True)
    return redirect(url_for('auth.verify_otp'))


@auth_bp.route('/guest-login', methods=['GET', 'POST'])
def guest_login():
    """
    Allows residents/visitors in Barangay Poblacion Ward 1 to access the Resident Portal
    and pinpoint full bins on the GIS map without creating an account.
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
        db.session.commit()
        session['guest_user_id'] = guest_user.id

    login_user(guest_user)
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
    logout_user()
    session.pop('guest_user_id', None)
    flash('You have been signed out safely.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/demo-login/<role>')
def demo_login(role):
    """Test helper route used by automated test suite."""
    role_map = {
        'admin': 'admin@ecotrack.ph',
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
    if user.is_admin:
        return redirect(url_for('admin.dashboard'))
    elif user.is_personnel:
        return redirect(url_for('personnel.dashboard'))
    else:
        return redirect(url_for('resident.dashboard'))
