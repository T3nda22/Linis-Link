"""
Database initialization for:
LinisLink (ECO TRACK) — A Community-Based Waste Collection and Management Monitoring System
Exclusively targeting Barangay Poblacion Ward 1, Minglanilla, Cebu.

Seeds ONLY the Administrator and Garbage Collector accounts for Barangay Poblacion Ward 1
(0 Resident accounts and 0 sample data) so new Resident registration and SMS OTP verification
can be tested cleanly from scratch.
"""

from app import create_app
from app.models import db, User

app = create_app('development')


def seed_all():
    with app.app_context():
        db.drop_all()
        db.create_all()

        # Seed only Admin and Garbage Collector staff accounts for Barangay Poblacion Ward 1
        users_data = [
            {
                'full_name': 'Engr. Roberto Alcantara',
                'email': 'admin@ecotrack.ph',
                'username': 'admin',
                'password': 'AdminPass123!',
                'role': 'admin',
                'phone_number': '+639175550100',
                'barangay': 'Poblacion Ward 1',
                'assigned_area': 'Barangay Poblacion Ward 1',
                'is_phone_verified': True,
                'account_status': 'active'
            },
            {
                'full_name': 'Danilo Santos',
                'email': 'collector1@ecotrack.ph',
                'username': 'danilo_collector',
                'password': 'CollectorPass123!',
                'role': 'personnel',
                'phone_number': '+639185550201',
                'barangay': 'Poblacion Ward 1',
                'assigned_area': 'Poblacion Ward 1',
                'is_phone_verified': True,
                'account_status': 'active'
            },
            {
                'full_name': 'Ramon Fernandez',
                'email': 'collector2@ecotrack.ph',
                'username': 'ramon_collector',
                'password': 'CollectorPass123!',
                'role': 'personnel',
                'phone_number': '+639185550202',
                'barangay': 'Poblacion Ward 1',
                'assigned_area': 'Poblacion Ward 1',
                'is_phone_verified': True,
                'account_status': 'active'
            }
        ]

        for u in users_data:
            user = User(
                full_name=u['full_name'],
                email=u['email'],
                username=u['username'],
                role=u['role'],
                phone_number=u['phone_number'],
                barangay=u['barangay'],
                assigned_area=u['assigned_area'],
                is_phone_verified=u['is_phone_verified'],
                account_status=u['account_status']
            )
            user.set_password(u['password'])
            db.session.add(user)

        db.session.commit()
        print("LinisLink database reset for Barangay Poblacion Ward 1: 1 Admin + 2 Garbage Collector accounts seeded (0 Resident accounts, 0 sample data)!")


if __name__ == '__main__':
    seed_all()
