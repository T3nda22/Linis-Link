"""
Database initialization for:
LinisLink (ECO TRACK) — A Community-Based Waste Collection and Management Monitoring System
Exclusively targeting Barangay Poblacion Ward 1, Minglanilla, Cebu.

Seeds default staff accounts for all operational staff roles:
- 1 System Administrator (admin@ecotrack.ph)
- 1 Barangay Administrator / Waste Management Officer (officer@ecotrack.ph)
- 2 Garbage Collection Personnel (collector1@ecotrack.ph, collector2@ecotrack.ph)
- 5 Default Barangay Poblacion Ward 1 Collection Zones
(0 Resident accounts and 0 sample reports so new Resident registration and SMS OTP
verification can be tested cleanly from scratch.)
"""

import os
import sys
from app import create_app
from app.models import db, User, CollectionZone


DEFAULT_STAFF = [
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
        'full_name': 'Kag. Elena Villamor',
        'email': 'officer@ecotrack.ph',
        'username': 'wmo_officer',
        'password': 'OfficerPass123!',
        'role': 'officer',
        'phone_number': '+639175550150',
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

DEFAULT_ZONES = [
    {
        'barangay': 'Poblacion Ward 1',
        'zone_name': 'Zone 1 — Barangay Hall & Caballero St.',
        'streets_or_landmarks': 'Poblacion Ward 1 Barangay Hall, Caballero St. commercial & residential corridor',
        'assigned_collector_name': 'Danilo Santos'
    },
    {
        'barangay': 'Poblacion Ward 1',
        'zone_name': 'Zone 2 — Minglanilla Public Market Sector',
        'streets_or_landmarks': 'Minglanilla Public Market perimeter, market access roads',
        'assigned_collector_name': 'Danilo Santos'
    },
    {
        'barangay': 'Poblacion Ward 1',
        'zone_name': 'Zone 3 — National Highway Junction & Puroks',
        'streets_or_landmarks': 'Ward 1 National Highway Junction and interior residential puroks',
        'assigned_collector_name': 'Ramon Fernandez'
    },
    {
        'barangay': 'Poblacion Ward 1',
        'zone_name': 'Zone 4 — Lower Coastal Purok',
        'streets_or_landmarks': 'Poblacion Ward 1 Lower Coastal Purok & shoreline streets',
        'assigned_collector_name': 'Ramon Fernandez'
    },
    {
        'barangay': 'Poblacion Ward 1',
        'zone_name': 'Zone 5 — MRF Recyclable Recovery Sector',
        'streets_or_landmarks': 'Materials Recovery Facility (MRF) drop-off and recyclable collection points',
        'assigned_collector_name': 'Danilo Santos'
    }
]


def seed_all(target_app=None, reset: bool = False):
    """
    Seeds default staff accounts and Poblacion Ward 1 collection zones.
    Only drops existing tables when `reset=True` is explicitly requested.
    """
    app = target_app or create_app(os.environ.get('FLASK_ENV', 'development'))
    with app.app_context():
        if reset:
            db.drop_all()
        db.create_all()

        created_users = 0
        for u in DEFAULT_STAFF:
            existing = User.query.filter(
                (User.email == u['email']) | (User.username == u['username'])
            ).first()
            if not existing:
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
                created_users += 1

        created_zones = 0
        for z in DEFAULT_ZONES:
            if not CollectionZone.query.filter_by(zone_name=z['zone_name']).first():
                db.session.add(CollectionZone(**z))
                created_zones += 1

        db.session.commit()
        print(
            f"LinisLink database initialized for Barangay Poblacion Ward 1: "
            f"{created_users} staff account(s) and {created_zones} collection zone(s) added "
            f"(reset={reset})."
        )


if __name__ == '__main__':
    do_reset = '--reset' in sys.argv
    seed_all(reset=do_reset)
