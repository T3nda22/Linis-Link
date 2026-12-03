import os
from sqlalchemy.exc import OperationalError
from app import create_app
from app.models import db, User, WasteReport, CollectionSchedule, SmsNotificationLog

# Create application instance
app = create_app(os.environ.get('FLASK_ENV', 'development'))


def ensure_initialized():
    """Ensures database tables and default role accounts exist upon startup (without sample data)."""
    with app.app_context():
        try:
            db.create_all()
            if User.query.count() == 0:
                from seed_data import seed_all
                seed_all()
        except OperationalError:
            db.session.rollback()
            from seed_data import seed_all
            seed_all()


if __name__ == '__main__':
    ensure_initialized()
    print("=" * 65)
    print("  LinisLink (ECO TRACK): Waste Management System — Minglanilla, Cebu")
    print("  Piloted in Barangay Poblacion, Minglanilla, Cebu")
    print("  Local PC:      http://127.0.0.1:5000")
    print("=" * 65)
    app.run(host='0.0.0.0', port=5000, debug=True)
