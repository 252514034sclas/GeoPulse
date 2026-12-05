"""
Safe local contributor sandbox seeder for GeoPulse (SQLite development mode).

Creates one local test farmer account and two pre-validated agricultural parcels
(Paddy Rice and Cotton) plus sample farmer check-ins so contributors can explore
API routes, Android UI, or GeoPulse-Web locally without any external API keys.

Usage:
    cd backend
    python scripts/seed_contributor_sandbox.py
"""

import os
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(BACKEND_DIR / ".env")

import database  # noqa: E402
import models  # noqa: E402
from services.auth_service import hash_password  # noqa: E402


def main() -> None:
    if database.IS_POSTGRES and "--allow-postgres" not in sys.argv:
        raise SystemExit(
            "Refusing to seed PostgreSQL by default. Unset DATABASE_URL to use local SQLite "
            "or pass --allow-postgres intentionally on a non-production database."
        )

    database.Base.metadata.create_all(bind=database.engine)
    db = database.SessionLocal()

    email = os.getenv("GEOPULSE_SANDBOX_EMAIL", "sandbox.farmer@geopulse.local").strip().lower()
    raw_password = os.getenv("GEOPULSE_SANDBOX_PASSWORD", "").strip() or secrets.token_urlsafe(12)

    try:
        user = db.query(models.UserModel).filter(models.UserModel.email == email).first()
        if not user:
            user = models.UserModel(
                email=email,
                full_name="Sandbox Contributor Farmer",
                hashed_password=hash_password(raw_password),
                farm_name="Cauvery Contributor Sandbox Farm",
                preferred_language="en",
                theme_preference="LIGHT",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"[Sandbox] Created local farmer account: {email}")
            print(f"[Sandbox] Generated one-time dev password: {raw_password}")
        else:
            print(f"[Sandbox] Reusing existing local farmer account: {email}")

        existing_fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).count()
        if existing_fields == 0:
            now_utc = datetime.now(timezone.utc)
            paddy = models.FieldModel(
                user_id=user.id,
                name="Sandbox Paddy Plot",
                crop_type="Paddy (Rice)",
                area_acres=2.5,
                soil_type="Clay Loam",
                sowing_date=(now_utc - timedelta(days=32)).strftime("%Y-%m-%d"),
                status="Active",
                latitude=10.8155,
                longitude=79.1650,
                boundary="POLYGON((79.1635 10.8145, 79.1665 10.8145, 79.1665 10.8165, 79.1635 10.8165, 79.1635 10.8145))",
                land_validation_status="AGRICULTURAL",
                land_validation_confidence="HIGH",
                land_validation_score=0.92,
                land_validation_summary="Sandbox farmland fixture for local contributor testing.",
            )
            cotton = models.FieldModel(
                user_id=user.id,
                name="Sandbox Cotton Plot",
                crop_type="Cotton",
                area_acres=3.0,
                soil_type="Black Cotton",
                sowing_date=(now_utc - timedelta(days=52)).strftime("%Y-%m-%d"),
                status="Active",
                latitude=11.0168,
                longitude=76.9558,
                boundary="POLYGON((76.9545 11.0155, 76.9575 11.0155, 76.9575 11.0180, 76.9545 11.0180, 76.9545 11.0155))",
                land_validation_status="AGRICULTURAL",
                land_validation_confidence="HIGH",
                land_validation_score=0.89,
                land_validation_summary="Sandbox farmland fixture for local contributor testing.",
            )
            db.add_all([paddy, cotton])
            db.commit()
            db.refresh(paddy)

            obs = models.FarmerObservationModel(
                user_id=user.id,
                field_id=paddy.id,
                observation_type="soil_moisture",
                observed_value=82.0,
                observed_text="Sandbox check: 2-3 cm standing water in paddy bunds.",
                unit="%",
                source_label="Farmer Field Check-In",
                information_type="USER_REPORTED",
                recorded_at=now_utc.replace(tzinfo=None),
            )
            db.add(obs)
            db.commit()
            print("[Sandbox] Seeded Sandbox Paddy Plot, Sandbox Cotton Plot, and initial field check.")
        else:
            print(f"[Sandbox] Account already has {existing_fields} field(s); skipping duplicate creation.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
