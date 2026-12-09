import os
from pathlib import Path
from dotenv import load_dotenv

# Base directory of the application
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables from .env file
load_dotenv(BASE_DIR / '.env')


class Config:
    """Base application configuration."""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'ecotrack-poblacion-minglanilla-secret-2026')
    
    # Database Configuration:
    # Unified default SQLite location in instance/ecotrack.db (matching DATABASE_URL=sqlite:///ecotrack.db).
    # To use MySQL: set DATABASE_URL=mysql+pymysql://username:password@localhost:3306/ecotrack_db in .env
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        f"sqlite:///{BASE_DIR / 'instance' / 'ecotrack.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session & CSRF Cookie Hardening
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    WTF_CSRF_TIME_LIMIT = 3600
    
    # File Uploads Configuration
    UPLOAD_FOLDER = BASE_DIR / 'app' / 'static' / 'uploads'
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB max file size
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}
    
    # Service Area Information - Exclusively Barangay Poblacion Ward 1, Minglanilla, Cebu, Philippines
    SERVICE_AREA_NAME = "Barangay Poblacion Ward 1, Minglanilla, Cebu"
    MUNICIPALITY = "Minglanilla"
    PROVINCE = "Cebu"
    COUNTRY = "Philippines"
    
    # Map Default Center (Poblacion Ward 1 Barangay Hall / Caballero St. area)
    DEFAULT_MAP_LAT = 10.2445
    DEFAULT_MAP_LNG = 123.7980
    DEFAULT_MAP_ZOOM = 17

    # Official TextBee SMS Gateway Configuration (https://textbee.dev)
    SMS_PROVIDER = os.environ.get('SMS_PROVIDER', 'textbee')
    TEXTBEE_API_KEY = os.environ.get('TEXTBEE_API_KEY', '')
    TEXTBEE_DEVICE_ID = os.environ.get('TEXTBEE_DEVICE_ID', '')
    SMS_SENDER_NAME = os.environ.get('SMS_SENDER_NAME', 'LINISLINK')

    # OTP Security Policy
    OTP_EXPIRY_MINUTES = 5
    OTP_RESEND_COOLDOWN_SECONDS = 60
    OTP_MAX_ATTEMPTS = 5
    ALLOW_DEV_TEST_OTP = False


class DevelopmentConfig(Config):
    DEBUG = True
    ALLOW_DEV_TEST_OTP = True


class ProductionConfig(Config):
    DEBUG = False
    ALLOW_DEV_TEST_OTP = False


class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False
    ALLOW_DEV_TEST_OTP = True
    SMS_PROVIDER = 'textbee'
    TEXTBEE_API_KEY = 'YOUR_TEXTBEE_API_KEY'
    TEXTBEE_DEVICE_ID = ''


config_by_name = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
