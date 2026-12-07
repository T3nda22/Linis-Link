import os
from app import create_app
from app.models import db, User, CollectionZone

# Create application instance using FLASK_ENV (defaults to development locally)
app = create_app(os.environ.get('FLASK_ENV', 'development'))


def ensure_initialized():
    """
    Ensures database tables and default staff accounts/zones exist upon startup
    without ever dropping existing data.
    """
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance'), exist_ok=True)
    with app.app_context():
        db.create_all()
        if User.query.count() == 0 or CollectionZone.query.count() == 0:
            from seed_data import seed_all
            seed_all(target_app=app, reset=False)


if __name__ == '__main__':
    ensure_initialized()
    is_debug = bool(app.config.get('DEBUG', False))
    print("=" * 65)
    print("  LinisLink (ECO TRACK): Waste Management System — Minglanilla, Cebu")
    print("  Piloted in Barangay Poblacion Ward 1, Minglanilla, Cebu")
    print("  Local PC:      http://127.0.0.1:5000")
    print("=" * 65)
    app.run(host='0.0.0.0', port=5000, debug=is_debug)
