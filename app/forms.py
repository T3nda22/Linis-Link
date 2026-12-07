from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from flask_login import current_user
from wtforms import (
    StringField, PasswordField, BooleanField, SubmitField,
    TextAreaField, SelectField, HiddenField
)
from wtforms.validators import (
    DataRequired, Email, Length, EqualTo, ValidationError, Optional
)
from app.models import User
from app.utils.geo import is_point_in_poblacion
from app.utils.sms import is_valid_ph_phone, normalize_ph_phone

MINGLANILLA_BARANGAYS = [
    ('Poblacion Ward 1', 'Barangay Poblacion Ward 1')
]

STAFF_ROLE_CHOICES = [
    ('personnel', 'Waste Collector / Collection Personnel'),
    ('officer', 'Barangay Administrator / Waste Management Officer'),
    ('admin', 'System Administrator')
]


def _check_phone_duplicate(raw_phone, exclude_user_id=None):
    """Validates PH phone format and checks if normalized phone is already registered."""
    if not is_valid_ph_phone(raw_phone):
        raise ValidationError(
            'Invalid Philippine mobile number. Use 09XXXXXXXXX, +639XXXXXXXXX, or 639XXXXXXXXX.'
        )
    normalized = normalize_ph_phone(raw_phone)
    local_fmt = '0' + normalized[3:] if normalized.startswith('+639') else normalized
    no_plus_fmt = normalized.lstrip('+')
    query = User.query.filter(User.phone_number.in_([normalized, local_fmt, no_plus_fmt]))
    if exclude_user_id is not None:
        query = query.filter(User.id != exclude_user_id)
    if query.first():
        raise ValidationError('This mobile phone number is already registered to another account.')


class LoginForm(FlaskForm):
    """User authentication form supporting email or username."""
    login_id = StringField('Email or Username', validators=[DataRequired(), Length(max=120)])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Keep me logged in')
    submit = SubmitField('Sign In')


class ResidentRegistrationForm(FlaskForm):
    """Resident sign-up form requiring a valid, unique Philippine mobile number and barangay."""
    full_name = StringField('Full Name', validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField('Email Address', validators=[DataRequired(), Email(), Length(max=120)])
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=50)])
    barangay = SelectField('Barangay', choices=MINGLANILLA_BARANGAYS, default='Poblacion Ward 1', validators=[DataRequired()])
    household_address = StringField('Purok / Street / Household Address (Optional)', validators=[Optional(), Length(max=200)])
    phone_number = StringField(
        'Philippine Mobile Number',
        validators=[DataRequired(message='A Philippine mobile number is required for SMS OTP verification.')]
    )
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6, message='Password must be at least 6 characters')])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password', message='Passwords must match')])
    submit = SubmitField('Create Account & Send OTP')

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.lower().strip()).first():
            raise ValidationError('This email address is already registered.')

    def validate_username(self, field):
        if User.query.filter_by(username=field.data.strip()).first():
            raise ValidationError('This username is already taken. Please choose another.')

    def validate_phone_number(self, field):
        _check_phone_duplicate(field.data)


class OtpVerificationForm(FlaskForm):
    """Form for verifying a 6-digit SMS OTP code."""
    otp_code = StringField('6-Digit OTP Verification Code', validators=[
        DataRequired(message='Please enter the 6-digit OTP code.'),
        Length(min=6, max=6, message='OTP code must be exactly 6 digits.')
    ])
    submit = SubmitField('Verify Phone Number')


class ForgotPasswordForm(FlaskForm):
    """Initiates password recovery via registered email, username, or Philippine mobile number."""
    identifier = StringField('Email, Username, or Mobile Number', validators=[
        DataRequired(message='Please enter your registered email, username, or mobile number.'),
        Length(max=120)
    ])
    submit = SubmitField('Send Recovery OTP')


class ResetPasswordForm(FlaskForm):
    """Completes password recovery using the 6-digit OTP and new password."""
    otp_code = StringField('6-Digit Recovery OTP Code', validators=[
        DataRequired(message='Please enter the 6-digit recovery OTP.'),
        Length(min=6, max=6, message='OTP code must be exactly 6 digits.')
    ])
    new_password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=6, message='Password must be at least 6 characters.')
    ])
    confirm_password = PasswordField('Confirm New Password', validators=[
        DataRequired(),
        EqualTo('new_password', message='Passwords must match.')
    ])
    submit = SubmitField('Reset Password')


class ChangePasswordForm(FlaskForm):
    """Allows authenticated users to change their password."""
    current_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=6, message='New password must be at least 6 characters.')
    ])
    confirm_password = PasswordField('Confirm New Password', validators=[
        DataRequired(),
        EqualTo('new_password', message='Passwords must match.')
    ])
    submit = SubmitField('Update Password')


class UpdatePhoneForm(FlaskForm):
    """Allows users to manage their profile (name, email, household address, phone, barangay) in Settings."""
    full_name = StringField('Full Name', validators=[Optional(), Length(min=2, max=120)])
    email = StringField('Email Address', validators=[Optional(), Email(), Length(max=120)])
    household_address = StringField('Purok / Street / Household Address', validators=[Optional(), Length(max=200)])
    phone_number = StringField('Philippine Mobile Number (09XXXXXXXXX or +639XXXXXXXXX)', validators=[
        DataRequired(message='Mobile number is required.')
    ])
    barangay = SelectField('Barangay', choices=MINGLANILLA_BARANGAYS, default='Poblacion Ward 1', validators=[Optional()])
    submit = SubmitField('Save Profile & Verify Phone')

    def validate_email(self, field):
        if field.data:
            uid = current_user.id if current_user.is_authenticated else None
            q = User.query.filter_by(email=field.data.lower().strip())
            if uid is not None:
                q = q.filter(User.id != uid)
            if q.first():
                raise ValidationError('This email address is already registered to another account.')

    def validate_phone_number(self, field):
        uid = current_user.id if current_user.is_authenticated else None
        _check_phone_duplicate(field.data, exclude_user_id=uid)


class ReportSubmissionForm(FlaskForm):
    """
    Waste report submission form allowing residents of Barangay Poblacion Ward 1, Minglanilla
    to pinpoint full garbage bins on a GIS map and attach details and an optional photo.
    """
    title = StringField('Concern Title', validators=[
        Optional(),
        Length(max=140)
    ])
    waste_category = SelectField('Waste Concern Type', choices=[
        ('Full Garbage Bin', 'Full Garbage Bin In Need of Collection'),
        ('Overflowing Bin', 'Overflowing Public Garbage Bin'),
        ('Uncollected Garbage', 'Uncollected Garbage / Delayed Pickup'),
        ('Bins Needing Cleaning', 'Garbage Bin In Need of Cleaning / Sanitation'),
        ('Scattered Waste', 'Scattered Waste Around Bin Area'),
        ('Other Waste Concern', 'Other Waste-Related Concern')
    ], default='Full Garbage Bin', validators=[Optional()])
    zone_name = StringField('Barangay Zone / Purok', validators=[Optional(), Length(max=120)])
    location_description = StringField('Location in Barangay Poblacion Ward 1, Minglanilla (Auto-detected)', validators=[
        Optional(),
        Length(max=250)
    ])
    description = TextAreaField('Description / Remarks', validators=[
        Optional(),
        Length(max=1000)
    ])
    latitude = HiddenField('Latitude', validators=[DataRequired()])
    longitude = HiddenField('Longitude', validators=[DataRequired()])
    photo = FileField('Upload Photo of Reported Bin (Optional)', validators=[
        Optional(),
        FileAllowed(['jpg', 'jpeg', 'png', 'webp'], 'Only images (.jpg, .jpeg, .png, .webp) are allowed.')
    ])
    submit = SubmitField('Submit Pinpointed Bin')

    def validate_latitude(self, field):
        try:
            float(field.data)
        except (ValueError, TypeError):
            raise ValidationError('Please pinpoint a valid bin location on the interactive map.')

    def validate_longitude(self, field):
        try:
            lng = float(field.data)
            lat = float(self.latitude.data)
        except (ValueError, TypeError):
            raise ValidationError('Please pinpoint a valid bin location on the interactive map.')

        if not is_point_in_poblacion(lat, lng):
            raise ValidationError(
                'The selected coordinates are outside Barangay Poblacion Ward 1, Minglanilla. '
                'Please pinpoint a location within the highlighted green boundary on the map.'
            )


class PersonnelMarkReportForm(FlaskForm):
    """Form used by Garbage Collection Personnel to mark a reported bin as In Progress, Cleaned, or Collected."""
    resolution_status = SelectField('Mark Bin Status As', choices=[
        ('In Progress', 'Mark as In Progress (Collection Crew En Route)'),
        ('Collected', 'Mark as Collected (Garbage bin emptied / collected)'),
        ('Cleaned', 'Mark as Cleaned (Garbage bin and surrounding area cleaned)')
    ], default='Collected', validators=[DataRequired()])
    collection_notes = TextAreaField('Collection / Cleaning Remarks (Optional)', validators=[
        Optional(),
        Length(max=500)
    ])
    proof_photo = FileField('Photo After Cleaning / Collection (Optional)', validators=[
        FileAllowed(['jpg', 'jpeg', 'png', 'webp'], 'Only images (.jpg, .jpeg, .png, .webp) are allowed.')
    ])
    submit = SubmitField('Confirm Status Update')


class CreatePersonnelForm(FlaskForm):
    """System Admin form to register a new staff account (Collector, Waste Management Officer, or System Admin)."""
    full_name = StringField('Staff Full Name', validators=[DataRequired(), Length(min=2, max=120)])
    email = StringField('Email Address', validators=[DataRequired(), Email(), Length(max=120)])
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=50)])
    role = SelectField('Account Role', choices=STAFF_ROLE_CHOICES, default='personnel', validators=[Optional()])
    phone_number = StringField('Philippine Mobile Number (09XXXXXXXXX or +639XXXXXXXXX)', validators=[DataRequired()])
    assigned_area = SelectField('Assigned Barangay / Route Zone', choices=MINGLANILLA_BARANGAYS, default='Poblacion Ward 1', validators=[Optional()])
    password = PasswordField('Initial Password', validators=[DataRequired(), Length(min=6)])
    submit = SubmitField('Create Staff Account')

    def validate_email(self, field):
        if User.query.filter_by(email=field.data.lower().strip()).first():
            raise ValidationError('This email address is already in use.')

    def validate_username(self, field):
        if User.query.filter_by(username=field.data.strip()).first():
            raise ValidationError('This username is already taken.')

    def validate_phone_number(self, field):
        _check_phone_duplicate(field.data)
