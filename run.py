import os
from app import create_app
from app.models import db, User, WasteReport

# Create application instance
app = create_app(os.environ.get('FLASK_ENV', 'development'))


def ensure_initialized():
    """Ensures tables, test user credentials, and sample reports exist upon startup."""
    with app.app_context():
        db.create_all()

        if User.query.count() == 0 or WasteReport.query.count() == 0:
            from seed_data import seed_all
            seed_all()


if __name__ == '__main__':
    ensure_initialized()
    print("=" * 65)
    print("  Linis-Link: Waste Management System for Minglanilla, Cebu")
    print("  Piloted in Barangay Poblacion, Minglanilla, Cebu")
    print("  Local PC:      http://127.0.0.1:5000")
    print("=" * 65)
    app.run(host='0.0.0.0', port=5000, debug=True)
