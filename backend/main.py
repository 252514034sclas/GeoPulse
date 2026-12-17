from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, status, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from time_utils import utc_now_naive
import hmac
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional
from shapely.geometry import Point, mapping
from shapely import wkt

import models
import schemas
from database import engine, get_db
from services.auth_service import (
    hash_password,
    verify_password,
    password_needs_rehash,
    validate_password_strength,
    generate_reset_token,
    hash_reset_token,
    PASSWORD_RESET_TOKEN_TTL_SECONDS,
    create_access_token,
    get_current_user_optional,
    get_current_user_strict,
    validate_secret_configuration,
    decode_access_token,
)
from services.email_service import is_smtp_configured, send_password_reset_email
from services.rate_limiter import rate_limiter
from services.satellite_engine import interpret_ndvi, interpret_ndwi
from services.weather_engine import evaluate_spray_safety
from services.fertilizer_calculator import calculate_fertilizer_dosage
from services.geospatial_engine import GeospatialEngine
from services.irrigation_engine import IrrigationEngine
from services.land_validation_service import LandValidationService
from services.seed_sowing_engine import SeedSowingEngine
from adapters.open_meteo_adapter import OpenMeteoAdapter
from adapters.copernicus_adapter import CopernicusSentinelAdapter
from adapters.isro_bhoonidhi_adapter import (
    IsroBhoonidhiAdapter,
    BhoonidhiAPIError,
    SUPPORTED_COLLECTIONS,
)
from adapters.nasa_power_adapter import NasaPowerAdapter
from adapters.agmarknet_adapter import AgmarknetAdapter
from services.multi_source_satellite_service import MultiSourceSatelliteService
from services.bhoonidhi_raster_service import BhoonidhiRasterService
from services.agri_knowledge_service import AgriculturalKnowledgeService
from services.disease_risk_service import DiseaseRiskService
from services.historical_archive_service import HistoricalArchiveService
from services.provider_registry import ProviderRegistry
from services.provider_health_monitor import ProviderHealthMonitor
from services.fcm_service import (
    send_fcm_notification,
    is_simulation_mode,
    get_fcm_configuration_status,
    initialize_firebase,
)
from services.notification_scheduler import (
    evaluate_user_fields,
    evaluate_all_active_users,
    get_or_create_user_preferences,
    notification_scheduler
)
from services.agricultural_prediction_engine import (
    AgriculturalPredictionEngine,
    DataClassification,
    ConfidenceLevel,
)
from services.unified_intelligence_service import UnifiedIntelligenceService
from services.fallback_matrix_service import FallbackMatrixService
from services.unified_contract import ContractResultType, build_unified_contract

# Create all database tables
models.Base.metadata.create_all(bind=engine)


def apply_phase1_schema_migrations() -> None:
    """Idempotently ensure columns required by Phase 1 auth/reset and Land Validation exist across SQLite and PostgreSQL."""
    try:
        inspector = inspect(engine)
        if "fields" in inspector.get_table_names():
            field_cols = {col["name"] for col in inspector.get_columns("fields")}
            missing_field_alters = [
                ("soil_type", "ALTER TABLE fields ADD COLUMN soil_type VARCHAR DEFAULT 'Loam'"),
                ("land_validation_status", "ALTER TABLE fields ADD COLUMN land_validation_status VARCHAR(32) DEFAULT 'UNCERTAIN'"),
                ("land_validation_confidence", "ALTER TABLE fields ADD COLUMN land_validation_confidence VARCHAR(24) DEFAULT 'LOW'"),
                ("land_validation_score", "ALTER TABLE fields ADD COLUMN land_validation_score FLOAT"),
                ("land_validated_at", "ALTER TABLE fields ADD COLUMN land_validated_at DATETIME" if engine.dialect.name == "sqlite" else "ALTER TABLE fields ADD COLUMN land_validated_at TIMESTAMP"),
                ("land_validation_summary", "ALTER TABLE fields ADD COLUMN land_validation_summary TEXT"),
                ("land_validation_sources_json", "ALTER TABLE fields ADD COLUMN land_validation_sources_json TEXT"),
            ]
            with engine.connect() as conn:
                for col_name, ddl in missing_field_alters:
                    if col_name not in field_cols:
                        conn.execute(text(ddl))
                conn.commit()
        if "users" in inspector.get_table_names():
            user_cols = {col["name"] for col in inspector.get_columns("users")}
            if "token_version" not in user_cols:
                with engine.connect() as conn:
                    conn.execute(text("ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1"))
                    conn.commit()
    except Exception as exc:
        logging.getLogger("geopulse.main").warning("Schema migration check skipped/failed: %s", exc)


apply_phase1_schema_migrations()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Fail safely if SECRET_KEY is missing or invalid before serving traffic.
    validate_secret_configuration()
    # Verify and create database tables without seeding dummy data
    models.Base.metadata.create_all(bind=engine)
    apply_phase1_schema_migrations()
    # Validate Firebase Admin SDK credentials during startup without exposing secrets
    initialize_firebase()
    # Start automated background notification scheduler
    notification_scheduler.start()
    try:
        yield
    finally:
        # Stop background notification scheduler cleanly
        notification_scheduler.stop()


app = FastAPI(
    title="GeoPulse API",
    description="Full Python Backend for GeoPulse Agricultural & Geospatial Intelligence App.",
    version="2.0.0",
    lifespan=lifespan,
)

_DEFAULT_CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
cors_origins_env = os.getenv("CORS_ALLOWED_ORIGINS", ",".join(_DEFAULT_CORS_ORIGINS)).strip()
if not cors_origins_env or cors_origins_env == "*":
    cors_origins = list(_DEFAULT_CORS_ORIGINS)
    cors_allow_credentials = True
else:
    cors_origins = [
        origin.strip().rstrip("/")
        for origin in cors_origins_env.split(",")
        if origin.strip() and origin.strip() != "*"
    ] or list(_DEFAULT_CORS_ORIGINS)
    cors_allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=cors_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attach defensive HTTP security headers on all API responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if request.url.path.startswith("/api/v1/auth/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


def require_admin_or_internal(request: Request) -> str:
    """
    Authorize internal/admin-only operational endpoints.

    Accepts either X-Internal-Token (INTERNAL_API_TOKEN) or X-Admin-Token
    (ADMIN_API_TOKEN). If neither environment secret is configured, the
    endpoint is closed rather than silently public.
    """
    internal = os.getenv("INTERNAL_API_TOKEN", "").strip()
    admin = os.getenv("ADMIN_API_TOKEN", "").strip()
    provided_internal = request.headers.get("X-Internal-Token", "")
    provided_admin = request.headers.get("X-Admin-Token", "")

    if internal and provided_internal and hmac.compare_digest(provided_internal, internal):
        return "internal"
    if admin and provided_admin and hmac.compare_digest(provided_admin, admin):
        return "admin"

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Admin/internal authorization required for this operational endpoint.",
    )


def field_boundary_wkt(field: models.FieldModel) -> str:
    """Return the field's stored WKT polygon, or a small honest bbox fallback."""
    if getattr(field, "boundary", None) and str(field.boundary).strip():
        return str(field.boundary).strip()
    lat = float(field.latitude or 0.0)
    lon = float(field.longitude or 0.0)
    d = 0.002
    return (
        f"POLYGON(({lon - d} {lat - d}, {lon + d} {lat - d}, "
        f"{lon + d} {lat + d}, {lon - d} {lat + d}, {lon - d} {lat - d}))"
    )


def wkt_to_geojson(boundary: str) -> Dict[str, Any]:
    geometry = wkt.loads(boundary)
    return mapping(geometry)


# -------------------------------------------------------------
# 1. Health Endpoint
# -------------------------------------------------------------
@app.get("/health", response_model=schemas.HealthResponse)
@app.get("/api/v1/health", response_model=schemas.HealthResponse)
def health_check():
    return {
        "status": "healthy",
        "version": "2.0.0",
        "timestamp": utc_now_naive().isoformat()
    }


@app.get("/api/v1/providers/health")
def get_providers_health():
    """
    Automated live provider health & data quality monitoring system.
    Tracks live API status, response latency, last acquisition timestamp,
    data freshness, and failure diagnoses across all 8 integrated providers.
    """
    return ProviderHealthMonitor.get_summary()


# -------------------------------------------------------------
# 2. Authentication & Farmer Profile Endpoints
# -------------------------------------------------------------
@app.post("/api/v1/auth/register", response_model=schemas.Token)
def register(user_in: schemas.UserCreate, request: Request, db: Session = Depends(get_db)):
    rate_limiter.check_rate_limit(request, "register", max_requests=10, window_seconds=60)
    clean_email = user_in.email.strip().lower()
    if not clean_email or "@" not in clean_email or "." not in clean_email:
        raise HTTPException(status_code=400, detail="Invalid email address format")
    if not user_in.full_name or len(user_in.full_name.strip()) < 2:
        raise HTTPException(status_code=400, detail="Full name must be at least 2 characters")
    try:
        validate_password_strength(user_in.password, clean_email)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    existing = db.query(models.UserModel).filter(func.lower(models.UserModel.email) == clean_email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered")

    user = models.UserModel(
        email=clean_email,
        full_name=user_in.full_name.strip(),
        hashed_password=hash_password(user_in.password),
        phone=user_in.phone.strip() if user_in.phone else None,
        farm_name=user_in.farm_name.strip() if user_in.farm_name else "My Farm",
        total_area_ha=user_in.total_area_ha or 0.0,
        preferred_language=user_in.preferred_language or "en",
        theme_preference=user_in.theme_preference or "SYSTEM",
        token_version=1,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": user.email, "id": user.id, "tv": int(user.token_version or 1)})
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.post("/api/v1/auth/login", response_model=schemas.Token)
def login(login_in: schemas.UserLogin, request: Request, db: Session = Depends(get_db)):
    rate_limiter.check_rate_limit(request, "login", max_requests=10, window_seconds=60)
    clean_email = login_in.email.strip().lower()
    user = db.query(models.UserModel).filter(func.lower(models.UserModel.email) == clean_email).first()
    if not user or not verify_password(login_in.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    # Safe Password Migration: Upgrade legacy 100,000-iteration hashes to OWASP-standard 600,000 iterations
    if password_needs_rehash(user.hashed_password):
        user.hashed_password = hash_password(login_in.password)
        db.commit()

    token = create_access_token({"sub": user.email, "id": user.id, "tv": int(user.token_version or 1)})
    return {"access_token": token, "token_type": "bearer", "user": user}


@app.post("/api/v1/auth/logout")
def logout(user: Optional[models.UserModel] = Depends(get_current_user_optional)):
    """
    Statutory Client Session Termination.
    Notice: This clears the client session. Issued JWT bearer tokens expire
    automatically at their statutory token lifetime (ACCESS_TOKEN_EXPIRE_SECONDS).
    """
    return {
        "status": "LOGGED_OUT",
        "session_cleared": True,
        "server_jwt_revocation": "STATUTORY_EXPIRATION_ONLY",
        "message": "Client session cleared. Token will expire automatically at its statutory expiration time."
    }


@app.post("/api/v1/auth/forgot-password")
def forgot_password(payload: schemas.ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """
    Password reset request.
    Never enumerates account existence and discloses SMTP unavailability honestly.
    """
    rate_limiter.check_rate_limit(request, "forgot_password", max_requests=5, window_seconds=60)
    email = payload.email.strip().lower()

    if not is_smtp_configured():
        return {
            "status": "DELIVERY_UNAVAILABLE",
            "email_sent": False,
            "message": "Automated email recovery is currently not configured on this server. Please contact your system administrator or farm manager to reset your password."
        }

    start_time = time.perf_counter()
    user = db.query(models.UserModel).filter(func.lower(models.UserModel.email) == email).first()
    raw_token = generate_reset_token()
    token_hash = hash_reset_token(raw_token)
    now_utc = utc_now_naive()

    if user is not None:
        # Invalidate any unconsumed reset tokens for this account before issuing a new one.
        (
            db.query(models.PasswordResetTokenModel)
            .filter(
                models.PasswordResetTokenModel.user_id == user.id,
                models.PasswordResetTokenModel.used_at.is_(None),
                models.PasswordResetTokenModel.invalidated_at.is_(None),
            )
            .update({"invalidated_at": now_utc}, synchronize_session=False)
        )
        reset_row = models.PasswordResetTokenModel(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now_utc + timedelta(seconds=PASSWORD_RESET_TOKEN_TTL_SECONDS),
            created_at=now_utc,
        )
        db.add(reset_row)
        db.commit()

        sent, delivery_error = send_password_reset_email(user.email, raw_token)
        if not sent:
            logging.getLogger("geopulse.auth").error(
                "Password reset email delivery failed: %s",
                delivery_error,
            )
    else:
        # Equalize minimal compute when account does not exist so timing/errors never leak identity.
        _ = hash_reset_token(email)

    elapsed = time.perf_counter() - start_time
    if elapsed < 0.03:
        time.sleep(0.03 - elapsed)

    return {
        "status": "REQUEST_ACCEPTED",
        "email_sent": False,
        "message": "If an account with that email exists, recovery instructions will be sent."
    }


@app.post("/api/v1/auth/reset-password")
def reset_password(payload: schemas.ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    """Complete a password reset using an atomic, single-use, hashed reset token."""
    rate_limiter.check_rate_limit(request, "reset_password", max_requests=5, window_seconds=60)
    raw_token = (payload.token or "").strip()
    if len(raw_token) < 16:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    try:
        validate_password_strength(payload.new_password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    token_hash = hash_reset_token(raw_token)
    now_utc = utc_now_naive()

    token_record = (
        db.query(models.PasswordResetTokenModel)
        .filter(models.PasswordResetTokenModel.token_hash == token_hash)
        .first()
    )
    if (
        not token_record
        or token_record.used_at is not None
        or token_record.invalidated_at is not None
        or token_record.expires_at <= now_utc
    ):
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    user = db.query(models.UserModel).filter(models.UserModel.id == token_record.user_id).first()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    try:
        validate_password_strength(payload.new_password, user.email)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Atomic single-use token consumption prevents concurrent replay attacks.
    consumed = (
        db.query(models.PasswordResetTokenModel)
        .filter(
            models.PasswordResetTokenModel.id == token_record.id,
            models.PasswordResetTokenModel.used_at.is_(None),
            models.PasswordResetTokenModel.invalidated_at.is_(None),
            models.PasswordResetTokenModel.expires_at > now_utc,
        )
        .update({"used_at": now_utc}, synchronize_session=False)
    )
    if consumed != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="Invalid or expired password reset token.")

    (
        db.query(models.PasswordResetTokenModel)
        .filter(
            models.PasswordResetTokenModel.user_id == user.id,
            models.PasswordResetTokenModel.id != token_record.id,
            models.PasswordResetTokenModel.used_at.is_(None),
            models.PasswordResetTokenModel.invalidated_at.is_(None),
        )
        .update({"invalidated_at": now_utc}, synchronize_session=False)
    )

    user.hashed_password = hash_password(payload.new_password)
    user.token_version = int(getattr(user, "token_version", 1) or 1) + 1
    db.commit()
    return {"status": "PASSWORD_RESET", "message": "Password updated. Sign in with the new password."}


@app.get("/api/v1/auth/me", response_model=schemas.UserResponse)
def get_current_user_profile(user: models.UserModel = Depends(get_current_user_strict)):
    return user


@app.put("/api/v1/auth/me", response_model=schemas.UserResponse)
def update_profile(updates: schemas.UserUpdate, user: models.UserModel = Depends(get_current_user_strict), db: Session = Depends(get_db)):
    if updates.full_name is not None:
        user.full_name = updates.full_name.strip()
    if updates.phone is not None:
        user.phone = updates.phone.strip()
    if updates.farm_name is not None:
        user.farm_name = updates.farm_name.strip()
    if updates.total_area_ha is not None:
        user.total_area_ha = updates.total_area_ha
    if updates.preferred_language is not None:
        user.preferred_language = updates.preferred_language
    if updates.theme_preference is not None:
        user.theme_preference = updates.theme_preference

    db.commit()
    db.refresh(user)
    return user


def get_field_with_ownership(field_id: int, user: models.UserModel, db: Session) -> models.FieldModel:
    """Helper ensuring strict field existence and user ownership."""
    field = db.query(models.FieldModel).filter(models.FieldModel.id == field_id).first()
    if not field:
        raise HTTPException(status_code=404, detail="Field parcel not found")
    if field.user_id != user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this field parcel (anti-IDOR)")
    return field


# -------------------------------------------------------------
# 3. Aggregated Dashboard Endpoint
def _safe_mean(values: List[Optional[float]]) -> float:
    """Compute arithmetic mean over non-null values, returning 0.0 when empty."""
    valid = [float(v) for v in values if v is not None]
    return sum(valid) / len(valid) if valid else 0.0


# -------------------------------------------------------------
@app.get("/api/v1/dashboard", response_model=schemas.DashboardSummaryResponse)
def get_dashboard(
    lat: Optional[float] = Query(None, description="User device GPS latitude from Location SDK"),
    lon: Optional[float] = Query(None, description="User device GPS longitude from Location SDK"),
    field_id: Optional[int] = Query(None, description="Active selected field ID"),
    user: Optional[models.UserModel] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    if user:
        fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()
        farmer_name = user.full_name
        farm_name = user.farm_name or "My Farm"
    else:
        fields = []
        farmer_name = "Guest Farmer"
        farm_name = "My Farm"

    field_ids = [f.id for f in fields]

    weather = get_current_weather(lat=lat, lon=lon, field_id=field_id, user=user, db=db)
    mandi = db.query(models.MandiPriceModel).limit(4).all()

    moisture_records = db.query(models.SoilMoistureModel).filter(models.SoilMoistureModel.field_id.in_(field_ids)).all() if field_ids else []
    avg_moisture = _safe_mean([m.moisture_percentage for m in moisture_records])

    sat_records = db.query(models.SatelliteRecordModel).filter(models.SatelliteRecordModel.field_id.in_(field_ids)).all() if field_ids else []
    avg_vigor = _safe_mean([s.ndvi_value for s in sat_records])

    spray_safe = weather.spray_safe if weather else True

    dynamic_alerts = []
    now_utc = utc_now_naive()
    if fields:
        if weather and weather.wind_speed_kmh > 15.0:
            dynamic_alerts.append({
                "id": -1,
                "field_id": fields[0].id,
                "severity": "Medium",
                "message": f"High wind warning ({weather.wind_speed_kmh} km/h). Delay foliar sprays to prevent chemical drift.",
                "category": "Weather",
                "timestamp": now_utc,
                "is_resolved": False,
            })
        if weather and weather.precipitation_mm > 5.0:
            dynamic_alerts.append({
                "id": -2,
                "field_id": fields[0].id,
                "severity": "High",
                "message": f"Active rain detected ({weather.precipitation_mm} mm). Postpone irrigation.",
                "category": "Moisture",
                "timestamp": now_utc,
                "is_resolved": False,
            })

    db_alerts = db.query(models.AlertModel).filter(
        models.AlertModel.field_id.in_(field_ids),
        models.AlertModel.is_resolved == False
    ).all() if field_ids else []
    all_alerts = dynamic_alerts + list(db_alerts)

    tasks = db.query(models.AdvisoryTaskModel).filter(
        models.AdvisoryTaskModel.user_id == user.id,
        models.AdvisoryTaskModel.is_completed == False
    ).all() if user else []

    return {
        "farmer_name": farmer_name,
        "farm_name": farm_name,
        "total_fields": len(fields),
        "active_alerts_count": len(all_alerts),
        "average_soil_moisture": round(avg_moisture, 1),
        "average_crop_vigor": round(avg_vigor, 2),
        "spraying_safe_today": spray_safe,
        "system_status": "Operational (Multi-Source Satellite & GPS Tracking)",
        "data_disclaimer": "Metrics retrieved from Open-Meteo NWP forecasts and latest Copernicus Sentinel-2 STAC observations.",
        "fields": fields,
        "recent_alerts": all_alerts,
        "todays_tasks": tasks,
        "weather": weather,
        "mandi_highlights": mandi
    }


# -------------------------------------------------------------
# 4. Field Management & Geospatial Endpoints
# -------------------------------------------------------------
@app.get("/api/v1/fields", response_model=List[schemas.FieldSchema])
def list_fields(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    return db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()


def _enforce_parcel_validation(
    *,
    user_id: int,
    db: Session,
    boundary_wkt: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    area_acres: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Validate land suitability before field registration or boundary update.
    Raises HTTP 422 if the parcel is BUILT_UP, MIXED, UNCERTAIN, or UNAVAILABLE.
    """
    try:
        validation = LandValidationService.validate_parcel(
            boundary_wkt=boundary_wkt,
            latitude=latitude,
            longitude=longitude,
            area_acres=area_acres,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid parcel geometry: {exc}")

    if not validation["is_agricultural_valid"]:
        LandValidationService.record_validation_audit(
            db=db,
            user_id=user_id,
            validation_result=validation,
            boundary_wkt=boundary_wkt,
            field_id=None,
        )
        db.commit()
        raise HTTPException(
            status_code=422,
            detail={
                "code": f"LAND_{validation['status']}",
                "message": validation["farmer_message"],
                "validation": validation,
            },
        )
    return validation


def _ensure_no_duplicate_field(
    user_id: int,
    name: str,
    boundary_wkt: Optional[str],
    centroid_lat: Optional[float],
    centroid_lon: Optional[float],
    db: Session,
    exclude_field_id: Optional[int] = None,
) -> None:
    """Prevent duplicate resubmission of an already-registered parcel name or identical boundary-crop pair."""
    norm_name = (name or "").strip().lower()
    norm_wkt = " ".join((boundary_wkt or "").split()).lower()
    query = db.query(models.FieldModel).filter(models.FieldModel.user_id == user_id)
    if exclude_field_id is not None:
        query = query.filter(models.FieldModel.id != exclude_field_id)
    for f in query.all():
        same_name = bool(norm_name and (f.name or "").strip().lower() == norm_name)
        existing_wkt = " ".join((f.boundary or "").split()).lower()
        same_wkt = bool(norm_wkt and existing_wkt and norm_wkt == existing_wkt)
        if same_name:
            raise HTTPException(
                status_code=409,
                detail=f"A field named '{f.name}' is already registered on your farm. Choose a distinct plot name.",
            )
        if same_wkt and norm_name == (f.name or "").strip().lower():
            raise HTTPException(
                status_code=409,
                detail=f"This land boundary is already registered under '{f.name}'.",
            )


@app.post("/api/v1/fields/validate-land", response_model=schemas.LandValidationResponse)
def validate_candidate_land(
    req: schemas.LandValidationRequest,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Authoritative land-suitability validation shared across GeoPulse Android and Web.
    Detects buildings, built-up properties, paved surfaces, mixed farmland, or cloudy/uncertain land.
    """
    target_field = None
    wkt_in = req.boundary_wkt
    lat_in = req.latitude
    lon_in = req.longitude
    acres_in = req.area_acres

    if req.field_id is not None:
        target_field = get_field_with_ownership(req.field_id, user, db)
        if not wkt_in and lat_in is None:
            wkt_in = target_field.boundary
            lat_in = target_field.latitude
            lon_in = target_field.longitude
            acres_in = target_field.area_acres

    try:
        res = LandValidationService.validate_parcel(
            boundary_wkt=wkt_in,
            latitude=lat_in,
            longitude=lon_in,
            area_acres=acres_in,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if target_field is not None:
        LandValidationService.apply_validation_to_field(target_field, res, db)
    else:
        LandValidationService.record_validation_audit(
            db=db,
            user_id=user.id,
            validation_result=res,
            boundary_wkt=wkt_in,
            field_id=None,
        )
        db.commit()
    return res


@app.post("/api/v1/fields/{field_id}/validate-land", response_model=schemas.LandValidationResponse)
def revalidate_existing_field(
    field_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """Re-validate an owned existing field parcel and persist updated suitability metadata."""
    field = get_field_with_ownership(field_id, user, db)
    res = LandValidationService.validate_parcel(
        boundary_wkt=field.boundary,
        latitude=field.latitude,
        longitude=field.longitude,
        area_acres=field.area_acres,
    )
    LandValidationService.apply_validation_to_field(field, res, db)
    return res


@app.post("/api/v1/fields", response_model=schemas.FieldSchema)
def create_field(
    field_in: schemas.FieldCreate, 
    user: models.UserModel = Depends(get_current_user_strict), 
    db: Session = Depends(get_db)
):
    validation = _enforce_parcel_validation(
        user_id=user.id,
        db=db,
        boundary_wkt=field_in.boundary,
        latitude=field_in.latitude,
        longitude=field_in.longitude,
        area_acres=field_in.area_acres,
    )
    _ensure_no_duplicate_field(
        user_id=user.id,
        name=field_in.name,
        boundary_wkt=field_in.boundary,
        centroid_lat=field_in.latitude,
        centroid_lon=field_in.longitude,
        db=db,
    )
    new_field = models.FieldModel(
        user_id=user.id,
        name=field_in.name,
        crop_type=field_in.crop_type,
        soil_type=field_in.soil_type or "Loam",
        area_acres=field_in.area_acres,
        sowing_date=field_in.sowing_date or utc_now_naive().strftime("%Y-%m-%d"),
        status="Healthy",
        latitude=field_in.latitude,
        longitude=field_in.longitude,
        boundary=field_in.boundary,
        land_validation_status=validation["status"],
        land_validation_confidence=validation["confidence_level"],
        land_validation_score=validation.get("suitability_score"),
        land_validated_at=utc_now_naive(),
        land_validation_summary=validation["farmer_message"],
        land_validation_sources_json=json.dumps(validation.get("data_sources_used") or []),
    )
    db.add(new_field)
    db.flush()
    LandValidationService.record_validation_audit(
        db=db,
        user_id=user.id,
        validation_result=validation,
        boundary_wkt=field_in.boundary,
        field_id=new_field.id,
    )
    db.commit()
    db.refresh(new_field)
    return new_field


@app.get("/api/v1/fields/geojson")
def get_fields_geojson(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    from shapely.geometry import mapping
    fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()
    features = []
    for f in fields:
        geom = None
        if f.boundary:
            try:
                poly = wkt.loads(f.boundary)
                geom = mapping(poly)
            except Exception:
                geom = None

        sat = db.query(models.SatelliteRecordModel).filter(
            models.SatelliteRecordModel.field_id == f.id
        ).order_by(models.SatelliteRecordModel.recorded_date.desc()).first()

        moist = db.query(models.SoilMoistureModel).filter(
            models.SoilMoistureModel.field_id == f.id
        ).order_by(models.SoilMoistureModel.recorded_at.desc()).first()

        features.append({
            "type": "Feature",
            "id": f.id,
            "geometry": geom,
            "properties": {
                "id": f.id,
                "name": f.name,
                "crop_type": f.crop_type,
                "area_acres": f.area_acres,
                "area_hectares": round(f.area_acres / 2.47105, 2),
                "status": f.status,
                "sowing_date": f.sowing_date,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "boundary_wkt": f.boundary,
                "latest_satellite_date": sat.recorded_date if sat else None,
                "ndvi_value": sat.ndvi_value if sat else None,
                "health_status": sat.health_status if (sat and sat.health_status) else "Canopy Screening",
                "moisture_pct": moist.moisture_percentage if moist else None,
                "moisture_status": moist.status if (moist and moist.status) else "Weather Estimated",
                "disclaimer": (sat.disclaimer if (sat and sat.disclaimer) else "Agro-climatic canopy screening active until clear Sentinel-2 pass")
            }
        })
    return {
        "type": "FeatureCollection",
        "features": features
    }


@app.get("/api/v1/fields/{field_id}", response_model=schemas.FieldSchema)
def get_field_by_id(
    field_id: int, 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    return get_field_with_ownership(field_id, user, db)


@app.put("/api/v1/fields/{field_id}", response_model=schemas.FieldSchema)
def update_field(
    field_id: int, 
    updates: schemas.FieldUpdate, 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    field = get_field_with_ownership(field_id, user, db)
    requested_boundary = updates.boundary if updates.boundary is not None else updates.boundary_wkt

    geo_changed = (
        (requested_boundary is not None and requested_boundary != field.boundary)
        or (updates.latitude is not None and abs(updates.latitude - field.latitude) > 1e-6)
        or (updates.longitude is not None and abs(updates.longitude - field.longitude) > 1e-6)
    )
    validation: Optional[Dict[str, Any]] = None
    computed_area_acres = updates.area_acres
    computed_lat = updates.latitude
    computed_lon = updates.longitude
    if geo_changed:
        new_wkt = requested_boundary if requested_boundary is not None else field.boundary
        if requested_boundary is not None:
            try:
                poly = GeospatialEngine.parse_polygon(requested_boundary)
                area_info = GeospatialEngine.calculate_geodesic_area(poly)
                centroid_info = GeospatialEngine.get_centroid_and_bbox(poly)
                computed_area_acres = area_info["area_acres"] if updates.area_acres is None else updates.area_acres
                computed_lat = centroid_info["centroid_latitude"] if updates.latitude is None else updates.latitude
                computed_lon = centroid_info["centroid_longitude"] if updates.longitude is None else updates.longitude
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Invalid parcel geometry: {exc}")
        new_lat = computed_lat if computed_lat is not None else field.latitude
        new_lon = computed_lon if computed_lon is not None else field.longitude
        new_acres = computed_area_acres if computed_area_acres is not None else field.area_acres
        validation = _enforce_parcel_validation(
            user_id=user.id,
            db=db,
            boundary_wkt=new_wkt,
            latitude=new_lat,
            longitude=new_lon,
            area_acres=new_acres,
        )

    if updates.name is not None:
        field.name = updates.name
    if updates.crop_type is not None:
        field.crop_type = updates.crop_type
    if updates.soil_type is not None:
        field.soil_type = updates.soil_type
    if computed_area_acres is not None:
        field.area_acres = computed_area_acres
    if updates.sowing_date is not None:
        field.sowing_date = updates.sowing_date
    if updates.status is not None:
        field.status = updates.status
    if computed_lat is not None:
        field.latitude = computed_lat
    if computed_lon is not None:
        field.longitude = computed_lon
    if requested_boundary is not None:
        field.boundary = requested_boundary

    if validation is not None:
        LandValidationService.apply_validation_to_field(field, validation, db)
        return field

    field.updated_at = utc_now_naive()
    db.commit()
    db.refresh(field)
    return field


@app.delete("/api/v1/fields/{field_id}")
def delete_field(
    field_id: int, 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    field = get_field_with_ownership(field_id, user, db)
    db.delete(field)
    db.commit()
    return {"message": f"Field '{field.name}' deleted successfully"}


@app.post("/api/v1/fields/spatial-query", response_model=List[schemas.FieldSchema])
def spatial_query_fields(
    lat: float = Query(...), 
    lon: float = Query(...), 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """Point-in-polygon containment check using Shapely geometry for user's fields."""
    fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()
    point = Point(lon, lat)
    matching = []
    for f in fields:
        if f.boundary:
            try:
                poly = wkt.loads(f.boundary)
                if poly.contains(point) or poly.touches(point):
                    matching.append(f)
            except Exception:
                pass
    return matching


# -------------------------------------------------------------
# 5. Satellite Remote Sensing & Crop Vigor Endpoints
# -------------------------------------------------------------
@app.get("/api/v1/satellite/health/{field_id}", response_model=schemas.SatelliteRecordSchema)
def get_field_satellite_health(
    field_id: int, 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Live satellite crop vigor retrieval from European Space Agency (ESA) Sentinel-2 Level-2A.
    Queries STAC for the field's actual GPS boundary coordinates and calculates real NDVI on the fly.
    """
    field = get_field_with_ownership(field_id, user, db)
    allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
    if not allowed and gate is not None:
        return schemas.SatelliteRecordSchema(
            id=0,
            field_id=field_id,
            recorded_date=utc_now_naive().strftime("%Y-%m-%d"),
            ndvi_value=None,
            ndwi_value=None,
            chlorophyll_spad=None,
            canopy_cover_pct=None,
            health_status=f"Restricted ({gate['land_validation_status']})",
            layman_advice=gate["farmer_message"],
            is_sample=False,
            disclaimer="Satellite crop conclusions restricted until parcel agricultural suitability is verified.",
            provenance="GeoPulse Land Suitability Gate",
            data_type="UNAVAILABLE",
        )

    delta = 0.015
    adapter = CopernicusSentinelAdapter()
    try:
        scene = adapter.query_latest_scene(
            min_lon=field.longitude - delta,
            min_lat=field.latitude - delta,
            max_lon=field.longitude + delta,
            max_lat=field.latitude + delta,
            field_id=field_id,
        )
    except Exception as e:
        logger.error(f"Error querying Copernicus Sentinel scene for field {field_id}: {e}")
        scene = {
            "status": "UNAVAILABLE",
            "data_type": "UNAVAILABLE",
            "crop_health_index": None,
            "crop_water_status_index": None,
            "provenance": f"Copernicus STAC error: {str(e)}"
        }

    ndvi = scene.get("crop_health_index")
    ndwi = scene.get("crop_water_status_index")
    info = interpret_ndvi(ndvi)
    acquisition_time = scene.get("acquisition_time")
    acq_date = (acquisition_time or "")[:10]
    provenance = scene.get("provenance") or scene.get("message")
    data_type = scene.get("data_type") or (
        "MEASURED_FROM_DOWNLOADED_PIXELS" if ndvi is not None else "UNAVAILABLE"
    )

    record = db.query(models.SatelliteRecordModel).filter(
        models.SatelliteRecordModel.field_id == field_id
    ).order_by(models.SatelliteRecordModel.id.desc()).first()

    if ndvi is None:
        # Tier 2/3 Zero-Empty-Intelligence fallback: preserve ndvi_value=None if no real optical
        # pixel exists (never fabricate pixels), or surface latest verified historical observation.
        veg_fb = UnifiedIntelligenceService.resolve_vegetation(field=field, db=db)
        has_hist = veg_fb.get("ndvi_value") is not None and record is not None and record.ndvi_value is not None and not record.is_sample
        if has_hist:
            return schemas.SatelliteRecordSchema(
                id=record.id,
                field_id=field_id,
                recorded_date=record.recorded_date,
                ndvi_value=record.ndvi_value,
                ndwi_value=record.ndwi_value,
                chlorophyll_spad=record.chlorophyll_spad,
                canopy_cover_pct=record.canopy_cover_pct,
                health_status=f"{record.health_status} (Last Clear Pass · {record.recorded_date})",
                layman_advice=veg_fb["farmer_message"],
                is_sample=False,
                disclaimer=f"Recent passes cloud-obscured; showing last clear optical observation ({record.recorded_date}).",
                provenance=veg_fb["source"],
                data_type="HISTORICAL_ARCHIVE",
                cloud_mask_applied=scene.get("cloud_mask_applied"),
                is_cached=True,
                acquisition_time=record.recorded_date,
                contract=veg_fb.get("contract"),
            )
        return schemas.SatelliteRecordSchema(
            id=record.id if record else 0,
            field_id=field_id,
            recorded_date=acq_date or utc_now_naive().strftime("%Y-%m-%d"),
            ndvi_value=None,
            ndwi_value=None,
            chlorophyll_spad=None,
            canopy_cover_pct=None,
            health_status=veg_fb["display_value"],
            layman_advice=veg_fb["farmer_message"],
            is_sample=False,
            disclaimer=f"{veg_fb['source']} — {veg_fb['limitations']}",
            provenance=veg_fb["source"],
            data_type="CANOPY_SCREENING_FALLBACK",
            cloud_mask_applied=scene.get("cloud_mask_applied"),
            is_cached=bool(scene.get("is_cached")),
            acquisition_time=acquisition_time,
            contract=veg_fb.get("contract"),
        )

    if not record:
        record = models.SatelliteRecordModel(field_id=field_id)
        db.add(record)

    record.recorded_date = acq_date or utc_now_naive().strftime("%Y-%m-%d")
    record.ndvi_value = ndvi
    record.ndwi_value = ndwi
    record.chlorophyll_spad = info["chlorophyll_spad"]
    record.canopy_cover_pct = info["canopy_cover_pct"]
    record.health_status = info["status"]
    record.layman_advice = (
        f"{info['advice']} (Verified from {scene.get('satellite', 'Sentinel-2')} "
        f"scene {scene.get('scene_id', '')})"
    )
    record.disclaimer = provenance or "Copernicus Sentinel-2 MSI L2A STAC"
    record.is_sample = False

    db.commit()
    db.refresh(record)
    return schemas.SatelliteRecordSchema(
        id=record.id,
        field_id=record.field_id,
        recorded_date=record.recorded_date,
        ndvi_value=record.ndvi_value,
        ndwi_value=record.ndwi_value,
        chlorophyll_spad=record.chlorophyll_spad,
        canopy_cover_pct=record.canopy_cover_pct,
        health_status=record.health_status,
        layman_advice=record.layman_advice,
        is_sample=record.is_sample,
        disclaimer=record.disclaimer,
        provenance=provenance,
        data_type=data_type,
        cloud_mask_applied=scene.get("cloud_mask_applied"),
        is_cached=bool(scene.get("is_cached")),
        acquisition_time=acquisition_time,
        contract=build_unified_contract(
            result={"ndvi": record.ndvi_value, "ndwi": record.ndwi_value, "health_status": record.health_status},
            result_type=ContractResultType.OBSERVED,
            data_source=record.disclaimer or "Copernicus Sentinel-2 MSI L2A STAC",
            observation_date=record.recorded_date,
            prediction_horizon="Satellite overpass date (periodic 5-day optical revisit)",
            geographic_resolution="10 m Sentinel-2 parcel pixels",
            confidence_level="HIGH",
            fallback_used=False,
            limitations="Cloud cover and 5-day revisit spacing apply; optical surface reflectance only.",
            actionable_advisory=record.layman_advice,
        ),
    )


@app.get("/api/v1/satellite/moisture/{field_id}", response_model=schemas.SoilMoistureSchema)
def get_field_satellite_moisture(
    field_id: int, 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Field soil moisture resolution using the 5-tier Unified Intelligence hierarchy
    (sensor -> farmer/recent obs -> Open-Meteo FAO-56 water balance -> NDMI canopy proxy -> soil-crop baseline).
    Never leaves the farmer with a dead-end HTTP 503 error.
    """
    field = get_field_with_ownership(field_id, user, db)
    resolved = UnifiedIntelligenceService.resolve_soil_moisture(field=field, db=db)
    moisture_pct = float(resolved["value"])

    if moisture_pct >= 50.0:
        st = "Optimal"
    elif moisture_pct >= 30.0:
        st = "Moderate"
    else:
        st = "Moisture Deficit"

    moisture = db.query(models.SoilMoistureModel).filter(models.SoilMoistureModel.field_id == field_id).first()
    if not moisture:
        moisture = models.SoilMoistureModel(field_id=field_id)
        db.add(moisture)

    moisture.moisture_percentage = moisture_pct
    moisture.depth_cm = 28.0
    moisture.status = st
    moisture.watering_advice = resolved["farmer_message"]
    moisture.data_source = resolved["source"]
    moisture.recorded_at = resolved["timestamp"]
    db.commit()
    db.refresh(moisture)

    return schemas.SoilMoistureSchema(
        id=moisture.id,
        field_id=moisture.field_id,
        moisture_percentage=moisture.moisture_percentage,
        depth_cm=moisture.depth_cm,
        status=moisture.status,
        watering_advice=moisture.watering_advice,
        recorded_at=moisture.recorded_at,
        data_source=moisture.data_source,
        information_type=resolved["information_type"],
        confidence=resolved["confidence_level"],
        confidence_score=resolved["confidence_score"],
        fallback_level=resolved["fallback_level"],
        farmer_message=resolved["farmer_message"],
        assumptions=resolved["assumptions"],
        minimum_info_needed=resolved["minimum_info_needed"],
        limitations=resolved.get("limitations"),
        soil_hydraulic_profile=IrrigationEngine.get_soil_properties(field.soil_type or "Loam"),
        contract=resolved.get("contract"),
    )


@app.get("/api/v1/satellite/history/{field_id}", response_model=schemas.SatelliteHistoryResponse)
def get_field_satellite_history(
    field_id: int, 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Dynamic multi-temporal satellite observation timeline queried from Copernicus STAC
    using the field's actual bounding box coordinates.
    """
    field = get_field_with_ownership(field_id, user, db)
    allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
    if not allowed and gate is not None:
        return schemas.SatelliteHistoryResponse(
            field_id=field.id,
            field_name=field.name,
            crop_type=field.crop_type,
            latest_ndvi=None,
            growth_trend_pct=0.0,
            history=[],
        )

    delta = 0.015
    adapter = CopernicusSentinelAdapter()
    scenes = adapter.query_historical_scenes(
        min_lon=field.longitude - delta,
        min_lat=field.latitude - delta,
        max_lon=field.longitude + delta,
        max_lat=field.latitude + delta,
        days_back=90,
        limit=5,
        field_id=field_id,
    )

    history = [
        schemas.SatelliteRecordSchema(
            id=s.get("id", 0),
            field_id=field_id,
            recorded_date=s.get("recorded_date", ""),
            ndvi_value=s.get("ndvi_value"),
            ndwi_value=s.get("ndwi_value"),
            chlorophyll_spad=s.get("chlorophyll_spad"),
            canopy_cover_pct=s.get("canopy_cover_pct"),
            health_status=s.get("health_status", "Metadata Only"),
            layman_advice=s.get("layman_advice", "Scene metadata only; no index computed."),
            is_sample=False,
            disclaimer=s.get("disclaimer", "Satellite observation"),
            provenance=s.get("disclaimer"),
            data_type=s.get("data_type", "METADATA_ONLY"),
            cloud_mask_applied=None,
            is_cached=bool(s.get("is_cached", False)),
            acquisition_time=None,
        )
        for s in scenes
    ]

    first_val = history[0].ndvi_value if (history and history[0].ndvi_value is not None) else None
    last_val = history[-1].ndvi_value if (history and history[-1].ndvi_value is not None) else None
    if first_val is not None and last_val is not None and first_val > 0:
        trend = round(((last_val - first_val) / first_val) * 100, 1)
    else:
        trend = 0.0

    return {
        "field_id": field_id,
        "field_name": field.name,
        "crop_type": field.crop_type,
        "latest_ndvi": last_val,
        "growth_trend_pct": trend,
        "history": history
    }


# -------------------------------------------------------------
# 6. Weather & Safe Spraying Window Endpoints
# -------------------------------------------------------------
@app.get("/api/v1/weather", response_model=schemas.WeatherSchema)
@app.get("/api/v1/weather/current", response_model=schemas.WeatherSchema)
def get_current_weather(
    lat: Optional[float] = Query(None, description="User device GPS latitude from Android Location SDK"),
    lon: Optional[float] = Query(None, description="User device GPS longitude from Android Location SDK"),
    field_id: Optional[int] = Query(None, description="Optional target field ID to fetch field-specific weather"),
    user: Optional[models.UserModel] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Live hyperlocal weather observation.
    Accepts real-time device GPS coordinates, manual coordinates, or field_id.
    Validates coordinate bounds [-90, 90] and [-180, 180].
    Enforces anti-IDOR isolation when field_id is requested.
    """
    target_field = None
    if field_id is not None:
        if user is None:
            raise HTTPException(status_code=401, detail="Authentication required to request field-specific weather.")
        target_field = db.query(models.FieldModel).filter(models.FieldModel.id == field_id).first()
        if not target_field:
            raise HTTPException(status_code=404, detail="Field parcel not found.")
        if target_field.user_id != user.id:
            raise HTTPException(status_code=403, detail="Forbidden: You do not own this field parcel (anti-IDOR).")
        lat = target_field.latitude
        lon = target_field.longitude

    if lat is not None and lon is not None:
        if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
            raise HTTPException(status_code=400, detail=f"Coordinates out of bounds: lat={lat}, lon={lon}. Range [-90, 90], [-180, 180].")
    else:
        # Fall back to user's first registered field if available
        if user:
            user_field = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).first()
            if user_field:
                target_field = user_field
                lat = user_field.latitude
                lon = user_field.longitude
        if lat is None or lon is None:
            # Default to reference regional Tamil Nadu agricultural coordinate (Chennai / Kaveri Delta)
            lat = 13.0827
            lon = 80.2707

    live_weather = UnifiedIntelligenceService.resolve_weather(lat, lon, field=target_field, db=db)

    temp_val = float(live_weather.get("temperature_c") or 28.0)
    humid_val = float(live_weather.get("humidity_percent") or 65.0)
    precip_val = float(live_weather.get("precipitation_mm") or 0.0)
    wind_val = float(live_weather.get("wind_speed_kmh") or 10.0)
    gusts_val = float(live_weather.get("wind_gusts_kmh") if live_weather.get("wind_gusts_kmh") is not None else wind_val)

    # Update or get singleton database cache row safely
    weather_db = db.query(models.WeatherModel).first()
    if not weather_db:
        weather_db = models.WeatherModel()
        db.add(weather_db)

    loc_name = target_field.name if target_field else f"Lat: {lat:.4f}, Lon: {lon:.4f}"
    weather_db.location = loc_name

    weather_db.temperature_c = temp_val
    weather_db.humidity_percent = humid_val
    weather_db.precipitation_mm = precip_val
    weather_db.wind_speed_kmh = wind_val

    crop_name = target_field.crop_type if target_field else "general"
    spray_eval = evaluate_spray_safety(
        wind_kmh=wind_val,
        rain_prob_pct=live_weather.get("precipitation_probability_pct")
        if live_weather.get("precipitation_probability_pct") is not None else 0.0,
        temp_c=temp_val,
        humidity_pct=humid_val,
        crop_type=crop_name,
        operation_type="foliar_nutrient",
        wind_gusts_kmh=gusts_val
    )
    weather_db.spray_safe = spray_eval["is_safe_now"]
    weather_db.spray_advice = spray_eval["verdict"]
    weather_db.status_message = (
        f"{live_weather.get('farmer_message', 'Weather context active')} "
        f"({loc_name}: {temp_val:.1f}°C, Wind {wind_val:.1f} km/h, Humidity {humid_val:.0f}%)"
    )
    weather_db.data_source = live_weather.get("source") or live_weather.get("attribution") or "Open-Meteo High-Resolution NWP"
    weather_db.updated_at = utc_now_naive()
    db.commit()
    db.refresh(weather_db)

    # Return comprehensive schema response with explicit provenance
    return schemas.WeatherSchema(
        id=weather_db.id,
        location=loc_name,
        temperature_c=temp_val,
        apparent_temperature_c=live_weather.get("apparent_temperature_c"),
        humidity_percent=humid_val,
        precipitation_mm=precip_val,
        rain_next_24h_mm=live_weather.get("rain_next_24h_mm"),
        rain_next_48h_mm=live_weather.get("rain_next_48h_mm"),
        precipitation_probability_pct=live_weather.get("precipitation_probability_pct"),
        wind_speed_kmh=wind_val,
        wind_direction_deg=live_weather.get("wind_direction_deg"),
        wind_gusts_kmh=gusts_val,
        cloud_cover_pct=live_weather.get("cloud_cover_pct"),
        uv_index=live_weather.get("uv_index"),
        temp_min_c=live_weather.get("temp_min_c"),
        temp_max_c=live_weather.get("temp_max_c"),
        weather_code=live_weather.get("weather_code"),
        condition_text=live_weather.get("condition_text"),
        condition_text_ta=live_weather.get("condition_text_ta"),
        spray_safe=spray_eval["is_safe_now"],
        spray_advice=spray_eval["verdict"],
        spray_advice_ta=spray_eval.get("verdict_ta"),
        status_message=weather_db.status_message,
        data_source=weather_db.data_source,
        data_freshness_label=live_weather.get("data_freshness_label"),
        is_live=bool(live_weather.get("is_live", False)),
        is_cached=bool(live_weather.get("is_cached", False)),
        is_model_forecast=live_weather.get("information_type") == "PROVIDER_FORECAST",
        field_id=target_field.id if target_field else None,
        field_name=target_field.name if target_field else None,
        updated_at=weather_db.updated_at,
        hourly_forecast=live_weather.get("hourly_forecast"),
        daily_forecast=live_weather.get("daily_forecast"),
        information_type=live_weather.get("information_type"),
        confidence=live_weather.get("confidence_level"),
        fallback_level=live_weather.get("fallback_level"),
        farmer_message=live_weather.get("farmer_message"),
        assumptions=live_weather.get("assumptions"),
        contract=live_weather.get("contract"),
    )


@app.get("/api/v1/weather/spray-window", response_model=schemas.SprayWindowResponse)
def get_spray_window(
    crop_type: Optional[str] = Query(None, description="Target crop"),
    operation_type: str = Query("foliar_nutrient", description="herbicide, fungicide, or foliar_nutrient"),
    field_id: Optional[int] = Query(None, description="Optional target field ID"),
    lat: Optional[float] = Query(None, description="User device GPS latitude from Android Location SDK"),
    lon: Optional[float] = Query(None, description="User device GPS longitude from Android Location SDK"),
    user: Optional[models.UserModel] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Evaluates live spray window safety for the user's exact device GPS or field location.
    """
    target_field = None
    if field_id is not None:
        target_field = db.query(models.FieldModel).filter(models.FieldModel.id == field_id).first()
        if not target_field:
            raise HTTPException(status_code=404, detail="Field parcel not found.")
        if user and target_field.user_id != user.id:
            raise HTTPException(status_code=403, detail="Forbidden: You do not own this field parcel (anti-IDOR).")
        lat = target_field.latitude
        lon = target_field.longitude
        if not crop_type:
            crop_type = target_field.crop_type

    effective_crop = crop_type or "Corn"
    # Raises HTTP 503 when Open-Meteo is unreachable and no cached observation exists.
    weather = get_current_weather(lat=lat, lon=lon, field_id=field_id, user=user, db=db)
    wind = weather.wind_speed_kmh
    gusts = weather.wind_gusts_kmh if weather.wind_gusts_kmh is not None else wind
    rain_prob = weather.precipitation_probability_pct if weather.precipitation_probability_pct is not None else 0.0
    temp = weather.temperature_c
    humidity = weather.humidity_percent

    eval_res = evaluate_spray_safety(
        wind_kmh=wind,
        rain_prob_pct=rain_prob,
        temp_c=temp,
        humidity_pct=humidity,
        crop_type=effective_crop,
        operation_type=operation_type,
        wind_gusts_kmh=gusts
    )
    if (weather.fallback_level or 1) >= 4:
        eval_res["is_safe_now"] = False
        eval_res["verdict"] = (
            "Spray Gate Paused (Offline Weather Context): Live wind and rain radar are currently unavailable; "
            "verify calm field wind (< 15 km/h) and dry sky visually before chemical spraying."
        )
        eval_res["verdict_ta"] = (
            "தெளிப்பு பாதுகாப்பு எச்சரிக்கை: நேரடி காற்று/மழை தரவு தற்காலிகமாக கிடைக்கவில்லை. "
            "வயலில் காற்று வேகம் குறைவாகவும் மழை வாய்ப்பின்றியும் உள்ளதை உறுதி செய்த பின்னரே தெளிக்கவும்."
        )
    return schemas.SprayWindowResponse(
        is_safe_now=eval_res["is_safe_now"],
        current_wind_kmh=wind,
        current_humidity_pct=humidity,
        current_rain_prob_pct=rain_prob,
        verdict=eval_res["verdict"],
        verdict_ta=eval_res.get("verdict_ta"),
        recommended_hours=eval_res["recommended_hours"],
        recommended_hours_ta=eval_res.get("recommended_hours_ta"),
        cautions=eval_res["cautions"],
        cautions_ta=eval_res.get("cautions_ta"),
        current_wind_gusts_kmh=gusts,
        temperature_c=temp,
        field_id=target_field.id if target_field else None,
        field_name=target_field.name if target_field else None,
        contract=build_unified_contract(
            result={"is_safe_now": eval_res["is_safe_now"], "wind_kmh": wind, "gusts_kmh": gusts, "rain_prob_pct": rain_prob},
            result_type=(
                ContractResultType.RULE_BASED
                if (weather.fallback_level or 1) >= 4
                else ContractResultType.SCIENTIFICALLY_CALCULATED
            ),
            data_source=weather.data_source or "Open-Meteo + Weather Spray Engine",
            observation_date=(weather.updated_at.strftime("%Y-%m-%d") if weather.updated_at else None),
            prediction_horizon="Next 24h agricultural spray safety window",
            geographic_resolution="Field parcel / ~10 km NWP grid",
            confidence_level="LOW" if (weather.fallback_level or 1) >= 4 else "MODERATE",
            fallback_used=(weather.fallback_level or 1) >= 4,
            fallback_reason=weather.farmer_message if (weather.fallback_level or 1) >= 4 else None,
            limitations="Micro-climate wind gusts or sudden convective showers can deviate from NWP grid forecasts.",
            actionable_advisory=eval_res["verdict"],
        ),
    )


@app.get("/api/v1/weather/history")
def get_weather_history(
    field_id: Optional[int] = Query(None, description="Optional field ID for field-specific historical weather"),
    lat: Optional[float] = Query(None, description="WGS84 latitude"),
    lon: Optional[float] = Query(None, description="WGS84 longitude"),
    days_back: int = Query(7, ge=1, le=92, description="Number of past days to retrieve (1-92)"),
    user: Optional[models.UserModel] = Depends(get_current_user_optional),
    db: Session = Depends(get_db)
):
    """
    Real historical daily/hourly weather from the keyless Open-Meteo Archive API (ERA5 reanalysis).
    Accepts a field ID (auth + ownership required) or explicit coordinates. Values are never fabricated:
    when the archive has no observation for a timestamp, the field is null.
    """
    target_field = None
    if field_id is not None:
        if user is None:
            raise HTTPException(status_code=401, detail="Authentication required to request field-specific historical weather.")
        target_field = db.query(models.FieldModel).filter(models.FieldModel.id == field_id).first()
        if not target_field:
            raise HTTPException(status_code=404, detail="Field parcel not found.")
        if target_field.user_id != user.id:
            raise HTTPException(status_code=403, detail="Forbidden: You do not own this field parcel (anti-IDOR).")
        lat = target_field.latitude
        lon = target_field.longitude

    if lat is None or lon is None:
        raise HTTPException(status_code=400, detail="Either field_id or both lat and lon must be provided.")
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        raise HTTPException(status_code=400, detail=f"Coordinates out of bounds: lat={lat}, lon={lon}. Range [-90, 90], [-180, 180].")

    history = OpenMeteoAdapter.get_historical(lat, lon, days_back=days_back)
    if history.get("status") != "LIVE_SUCCESS":
        archive_hist = HistoricalArchiveService.get_nearest_era5_history(lat, lon, days_back=days_back)
        if archive_hist is not None:
            if target_field is not None:
                archive_hist["field_id"] = target_field.id
                archive_hist["field_name"] = target_field.name
            return archive_hist
        raise HTTPException(
            status_code=503,
            detail=history.get("error_note") or "Historical weather is temporarily unavailable from Open-Meteo.",
        )
    if target_field is not None:
        history["field_id"] = target_field.id
        history["field_name"] = target_field.name
    return history


# -------------------------------------------------------------
# 7. Advisory & Action Planner Endpoints
# -------------------------------------------------------------
@app.get("/api/v1/advisory/tasks", response_model=List[schemas.AdvisoryTaskSchema])
def get_advisory_tasks(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    return db.query(models.AdvisoryTaskModel).filter(models.AdvisoryTaskModel.user_id == user.id).all()


@app.post("/api/v1/advisory/tasks", response_model=schemas.AdvisoryTaskSchema)
def create_advisory_task(
    task_in: schemas.AdvisoryTaskCreate, 
    user: models.UserModel = Depends(get_current_user_strict), 
    db: Session = Depends(get_db)
):
    if task_in.field_id is not None:
        get_field_with_ownership(task_in.field_id, user, db)

    task = models.AdvisoryTaskModel(
        user_id=user.id,
        field_id=task_in.field_id,
        task_type=task_in.task_type,
        title=task_in.title,
        description=task_in.description,
        time_badge=task_in.time_badge or "Today",
        priority=task_in.priority or "High",
        is_completed=False
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@app.post("/api/v1/advisory/tasks/{task_id}/complete", response_model=schemas.AdvisoryTaskSchema)
def mark_task_complete(
    task_id: int, 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    task = db.query(models.AdvisoryTaskModel).filter(models.AdvisoryTaskModel.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.user_id is not None and task.user_id != user.id:
        raise HTTPException(status_code=403, detail="Forbidden: You do not own this advisory task")
    task.is_completed = True
    db.commit()
    db.refresh(task)
    return task


# -------------------------------------------------------------
# 8. Mandi Wholesale Market Rates Endpoints
# -------------------------------------------------------------
@app.get("/api/v1/mandi/rates", response_model=List[schemas.MandiPriceSchema])
def get_mandi_rates(commodity: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(models.MandiPriceModel)
    if commodity:
        query = query.filter(models.MandiPriceModel.commodity.ilike(f"%{commodity}%"))
    rows = query.all()
    if rows:
        return rows
    # Zero-Empty-Intelligence fallback: return verified archive / comparable benchmark row instead of []
    target_comm = commodity or "Paddy"
    mkt = UnifiedIntelligenceService.resolve_market(commodity=target_comm, db=db)
    return [
        schemas.MandiPriceSchema(
            id=0,
            commodity=mkt.get("commodity") or target_comm,
            mandi_name=mkt.get("source") or "Regional Benchmark",
            state="Tamil Nadu / Benchmark",
            min_price=float(mkt.get("min_price") or 0.0),
            max_price=float(mkt.get("max_price") or 0.0),
            modal_price=float(mkt.get("modal_price_per_quintal") or 0.0),
            price_unit="INR / Quintal (Reference)",
            trend_pct=0.0,
            recorded_date=str(mkt.get("timestamp") or utc_now_naive().strftime("%Y-%m-%d"))[:10],
        )
    ]


@app.get("/api/v1/mandi/rates/{commodity}", response_model=List[schemas.MandiPriceSchema])
def get_commodity_mandi_rates(commodity: str, db: Session = Depends(get_db)):
    rates = db.query(models.MandiPriceModel).filter(models.MandiPriceModel.commodity.ilike(f"%{commodity}%")).all()
    if rates:
        return rates
    # Zero-Empty-Intelligence fallback: serve verified archive / comparable regional benchmark instead of HTTP 404
    mkt = UnifiedIntelligenceService.resolve_market(commodity=commodity, db=db)
    return [
        schemas.MandiPriceSchema(
            id=0,
            commodity=mkt.get("commodity") or commodity,
            mandi_name=mkt.get("source") or "Regional Benchmark",
            state="Regional / APMC Benchmark",
            min_price=float(mkt.get("min_price") or 0.0),
            max_price=float(mkt.get("max_price") or 0.0),
            modal_price=float(mkt.get("modal_price_per_quintal") or 0.0),
            price_unit="INR / Quintal (Reference)",
            trend_pct=0.0,
            recorded_date=str(mkt.get("timestamp") or utc_now_naive().strftime("%Y-%m-%d"))[:10],
        )
    ]


# -------------------------------------------------------------
# 9. Fertilizer Dosage Calculator Endpoint
# -------------------------------------------------------------
@app.post("/api/v1/fertilizer/calculate", response_model=schemas.FertilizerCalculateResponse)
def calculate_fertilizer(
    req: schemas.FertilizerCalculateRequest,
    user: Optional[models.UserModel] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    field = None
    if req.field_id is not None and user is not None:
        field = get_field_with_ownership(req.field_id, user, db)
    return UnifiedIntelligenceService.resolve_fertilizer(
        crop_type=req.crop_type,
        area_acres=req.area_acres,
        vigor_status=req.vigor_status or "Moderate",
        soil_dryness=req.soil_dryness or "Normal",
        soil_texture=req.soil_texture or "loam",
        field=field,
        db=db,
        soil_test_n_kg_ha=req.soil_test_n_kg_ha,
        soil_test_p_kg_ha=req.soil_test_p_kg_ha,
        soil_test_k_kg_ha=req.soil_test_k_kg_ha,
        growth_stage=req.growth_stage,
    )


# -------------------------------------------------------------
# 10. Farm Budget & Expense Ledger Endpoints
# -------------------------------------------------------------
@app.get("/api/v1/budget/summary", response_model=schemas.BudgetSummaryResponse)
def get_budget_summary(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    expenses = db.query(models.FarmExpenseModel).filter(models.FarmExpenseModel.user_id == user.id).all()
    total_exp = sum([e.amount for e in expenses])

    cat_map = {}
    for e in expenses:
        cat_map[e.category] = cat_map.get(e.category, 0.0) + e.amount

    fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()
    total_acres = sum(f.area_acres for f in fields) if fields else 0.0
    expected_revenue = round(total_acres * 820.0, 2)
    net_profit = round(expected_revenue - total_exp, 2)
    margin = round((net_profit / expected_revenue) * 100, 1) if expected_revenue > 0 else 0.0

    return {
        "total_expenses": total_exp,
        "expected_revenue": expected_revenue,
        "net_profit": net_profit,
        "profit_margin_pct": margin,
        "expenses_by_category": cat_map,
        "recent_expenses": expenses
    }


@app.get("/api/v1/budget/expenses", response_model=List[schemas.FarmExpenseSchema])
def list_expenses(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    return db.query(models.FarmExpenseModel).filter(models.FarmExpenseModel.user_id == user.id).order_by(models.FarmExpenseModel.id.desc()).all()


@app.post("/api/v1/budget/expenses", response_model=schemas.FarmExpenseSchema)
def add_expense(
    expense_in: schemas.FarmExpenseCreate, 
    user: models.UserModel = Depends(get_current_user_strict), 
    db: Session = Depends(get_db)
):
    if expense_in.field_id is not None:
        get_field_with_ownership(expense_in.field_id, user, db)

    new_expense = models.FarmExpenseModel(
        user_id=user.id,
        field_id=expense_in.field_id,
        category=expense_in.category,
        amount=expense_in.amount,
        notes=expense_in.notes,
        expense_date=expense_in.expense_date or utc_now_naive().strftime("%Y-%m-%d")
    )
    db.add(new_expense)
    db.commit()
    db.refresh(new_expense)
    return new_expense


# -------------------------------------------------------------
# 11. Precision Land Marking, FAO-56 Irrigation & Seed Recommendations
# -------------------------------------------------------------
@app.post("/api/v1/fields/draw", response_model=schemas.FieldSchema)
def create_drawn_field(
    name: str = Query(..., description="Field name"),
    crop_type: str = Query("Corn (Dent)", description="Planted crop type"),
    boundary_wkt: str = Query(..., description="Drawn polygon boundary in WKT format"),
    sowing_date: Optional[str] = Query("2026-04-15", description="Sowing date YYYY-MM-DD"),
    soil_type: Optional[str] = Query("Loam", description="Soil texture class (sand, loam, clay loam, etc.)"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Accepts farmer-drawn polygon vertices from mobile map,
    computes geodesic surface area (Acres & Hectares) and centroid coordinates,
    and registers the field for the authenticated farmer.
    """
    try:
        poly = GeospatialEngine.parse_polygon(boundary_wkt)
        area_info = GeospatialEngine.calculate_geodesic_area(poly)
        centroid_info = GeospatialEngine.get_centroid_and_bbox(poly)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid geospatial polygon: {str(e)}")

    validation = _enforce_parcel_validation(
        user_id=user.id,
        db=db,
        boundary_wkt=boundary_wkt,
    )
    _ensure_no_duplicate_field(
        user_id=user.id,
        name=name,
        boundary_wkt=boundary_wkt,
        centroid_lat=centroid_info["centroid_latitude"],
        centroid_lon=centroid_info["centroid_longitude"],
        db=db,
    )

    actual_sowing = sowing_date if isinstance(sowing_date, str) else utc_now_naive().strftime("%Y-%m-%d")
    actual_crop = crop_type if isinstance(crop_type, str) else "Paddy (Rice)"
    actual_soil = soil_type if isinstance(soil_type, str) else "Loam"

    field = models.FieldModel(
        user_id=user.id,
        name=name.strip(),
        crop_type=actual_crop,
        soil_type=actual_soil,
        area_acres=area_info["area_acres"],
        sowing_date=actual_sowing,
        status="Healthy",
        latitude=centroid_info["centroid_latitude"],
        longitude=centroid_info["centroid_longitude"],
        boundary=boundary_wkt,
        land_validation_status=validation["status"],
        land_validation_confidence=validation["confidence_level"],
        land_validation_score=validation.get("suitability_score"),
        land_validated_at=utc_now_naive(),
        land_validation_summary=validation["farmer_message"],
        land_validation_sources_json=json.dumps(validation.get("data_sources_used") or []),
    )
    db.add(field)
    db.flush()
    LandValidationService.record_validation_audit(
        db=db,
        user_id=user.id,
        validation_result=validation,
        boundary_wkt=boundary_wkt,
        field_id=field.id,
    )
    db.commit()
    db.refresh(field)
    return field


@app.get("/api/v1/fields/{field_id}/irrigation")
def get_field_irrigation_recommendation(
    field_id: int,
    irrigation_method: str = Query("drip", description="drip, sprinkler, pivot, or flood"),
    soil_type: Optional[str] = Query(None, description="Optional soil texture override (sand, loam, clay loam, black cotton, etc.)"),
    growth_stage: Optional[str] = Query(None, description="Optional growth stage override (initial, mid_development, mid_flowering, late_maturity)"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Field-specific soil-water assessment using FAO-56 Crop Water Balance.
    Uses parcel-specific soil texture and dynamically calculates crop growth stage.
    """
    field = get_field_with_ownership(field_id, user, db)

    actual_method = irrigation_method if isinstance(irrigation_method, str) else "drip"
    return UnifiedIntelligenceService.resolve_irrigation(
        field=field,
        irrigation_method=actual_method,
        soil_type=soil_type,
        growth_stage=growth_stage,
        db=db,
    )


@app.get("/api/v1/fields/{field_id}/sowing-recommendation")
def get_field_sowing_recommendation(
    field_id: int,
    season: str = Query("Kharif", description="Kharif, Rabi, or Zaid"),
    soil_type: str = Query("Loam", description="Soil texture"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    AI-Powered Sowing and Seed Variety Recommendation.
    Answers: 'Which seed variety is suitable for my field and how many kg of seeds do I need?'
    Formula: Total Seed Required (kg) = Seed Rate (kg/ha) * Field Area (ha).
    """
    field = get_field_with_ownership(field_id, user, db)
    allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
    if not allowed and gate is not None:
        return {
            "crop_name": field.crop_type,
            "field_area_ha": 0.0,
            "field_area_acres": field.area_acres,
            "recommended_variety": f"Unavailable — parcel status is {gate['land_validation_status']}",
            "season": season,
            "duration": "N/A",
            "soil_suitability": gate["land_validation_status"],
            "recommended_sowing_window": "Verify cultivated farmland before sowing calculation",
            "soil_preparation_steps": gate["farmer_message"],
            "seed_rate_per_ha_kg": 0.0,
            "seed_rate_per_acre_kg": 0.0,
            "total_seed_required_kg": 0.0,
            "approx_bags_needed": "0 bags",
            "planting_geometry": "N/A",
            "sowing_depth": "N/A",
            "expected_yield_range": "Restricted",
            "total_water_requirement": "Restricted",
            "authoritative_source": "GeoPulse Land Suitability Gate",
            "suitability_blocked": True,
            "land_validation_status": gate["land_validation_status"],
            "farmer_message": gate["farmer_message"],
        }

    actual_season = season if isinstance(season, str) else "Kharif"
    actual_soil = soil_type if isinstance(soil_type, str) else "Loam"

    area_ha = round(field.area_acres / 2.47105, 3)
    rec = SeedSowingEngine.get_recommendation(
        crop_preference=field.crop_type,
        area_hectares=area_ha,
        soil_type=actual_soil,
        season=actual_season
    )
    try:
        from ml.inference.service import ml_inference_service
        wx = UnifiedIntelligenceService.resolve_weather(field.latitude, field.longitude, field=field, db=db)
        risks = ml_inference_service.predict_agro_weather_risks(field.latitude, field.longitude, wx)
        rec["ml_sowing_adequacy"] = (risks.get("predictions") or {}).get("sowing_14d_moisture_adequacy")
    except Exception:
        pass
    rec["contract"] = build_unified_contract(
        result={
            "recommended_variety": rec.get("recommended_variety"),
            "seed_rate_per_ha_kg": rec.get("seed_rate_per_ha_kg"),
            "total_seed_required_kg": rec.get("total_seed_required_kg"),
        },
        result_type=ContractResultType.SCIENTIFICALLY_CALCULATED,
        data_source=rec.get("authoritative_source") or "ICAR & TNAU Sowing Guide",
        observation_date=utc_now_naive().strftime("%Y-%m-%d"),
        prediction_horizon=f"{actual_season} sowing cycle",
        geographic_resolution=f"Field parcel ({area_ha:.2f} ha) / ICAR regional varieties",
        confidence_level="MODERATE" if "Not In Seed Database" not in (rec.get("crop_name") or "") else "LOW",
        fallback_used="Safe Agronomic Guard" in (rec.get("authoritative_source") or ""),
        limitations="Regional seed rates depend on germination test % and seed-bed moisture at sowing.",
        actionable_advisory=f"Prepare {rec.get('total_seed_required_kg')} kg of {rec.get('recommended_variety')} within {rec.get('recommended_sowing_window')}.",
    )
    return rec


@app.get("/api/v1/fields/{field_id}/satellite-live")
def get_live_copernicus_satellite(
    field_id: int, 
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Query live European Space Agency (ESA) Sentinel-2 MSI Level-2A scene
    for the exact bounding box of the farmer's drawn field.
    """
    field = get_field_with_ownership(field_id, user, db)
    allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
    if not allowed and gate is not None:
        return {
            "status": f"RESTRICTED_{gate['land_validation_status']}",
            "suitability_blocked": True,
            "land_validation_status": gate["land_validation_status"],
            "provider": "GeoPulse Land Suitability Gate",
            "message": gate["farmer_message"],
            "field_id": field_id,
        }

    delta = 0.01
    min_lon = field.longitude - delta
    min_lat = field.latitude - delta
    max_lon = field.longitude + delta
    max_lat = field.latitude + delta

    adapter = CopernicusSentinelAdapter()
    try:
        return adapter.query_latest_scene(
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat
        )
    except Exception as e:
        logger.error(f"Error querying Copernicus Sentinel scene for field {field_id}: {e}")
        return {
            "status": "UNAVAILABLE",
            "provider": "Copernicus Sentinel-2 Level-2A (ESA)",
            "message": f"Satellite query temporarily unavailable: {str(e)}",
            "field_id": field_id
        }


@app.get("/api/v1/weather/live")
def get_live_open_meteo_weather(
    lat: Optional[float] = Query(None, description="GPS latitude from mobile SDK"),
    lon: Optional[float] = Query(None, description="GPS longitude from mobile SDK"),
    db: Session = Depends(get_db)
):
    """Live high-resolution numerical weather prediction from Open-Meteo for user's GPS coordinates."""
    if lat is None or lon is None:
        # Use the documented regional reference coordinate; never borrow another user's field.
        lat = 13.0827
        lon = 80.2707
    return OpenMeteoAdapter.get_forecast(lat, lon)


@app.get("/api/v1/adapters/isro")
def get_isro_bhoonidhi_status(
    lat: Optional[float] = Query(None, description="GPS latitude"),
    lon: Optional[float] = Query(None, description="GPS longitude"),
):
    """ISRO Bhoonidhi / Bhuvan configuration status and EOS-04 SAR soil moisture retrieval for given coordinates."""
    if lat is None or lon is None:
        # Use documented regional reference coordinates; never read another farmer's parcel.
        lat = 13.0827
        lon = 80.2707
    adapter = IsroBhoonidhiAdapter()
    status_info = adapter.get_status()
    soil_sar = adapter.query_eos04_soil_moisture(lat, lon)
    return {
        "isro_provider_status": status_info,
        "eos04_sar_sample": soil_sar
    }


@app.get("/api/v1/adapters/nasa-power")
def get_nasa_power_agroclimate(
    lat: Optional[float] = Query(None, description="GPS latitude"),
    lon: Optional[float] = Query(None, description="GPS longitude"),
):
    """NASA POWER agroclimatology solar radiation and growing degree days for given coordinates."""
    if lat is None or lon is None:
        # Use documented regional reference coordinates; never read another farmer's parcel.
        lat = 13.0827
        lon = 80.2707
    return NasaPowerAdapter.get_agroclimatology(lat, lon)


# -------------------------------------------------------------
# 11. Legacy Endpoints Compatibility Bridges
# -------------------------------------------------------------
@app.get("/api/v1/alerts", response_model=List[schemas.AlertSchema])
def get_alerts(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    user_fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()
    field_ids = [f.id for f in user_fields]
    if not field_ids:
        return []
    return db.query(models.AlertModel).filter(models.AlertModel.field_id.in_(field_ids)).all()


@app.get("/api/v1/vegetation-health", response_model=List[schemas.VegetationHealthSchema])
def get_vegetation_health(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    user_fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()
    field_ids = [f.id for f in user_fields]
    if not field_ids:
        return []
    return db.query(models.VegetationHealthModel).filter(models.VegetationHealthModel.field_id.in_(field_ids)).all()


@app.get("/api/v1/soil-moisture", response_model=List[schemas.SoilMoistureSchema])
def get_soil_moisture(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    user_fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()
    field_ids = [f.id for f in user_fields]
    if not field_ids:
        return []
    return db.query(models.SoilMoistureModel).filter(models.SoilMoistureModel.field_id.in_(field_ids)).all()


# -------------------------------------------------------------
# 12. Multi-Source Satellite Intelligence (ISRO Bhoonidhi + Copernicus)
# -------------------------------------------------------------
@app.get("/api/v1/satellite/multi-source/{field_id}")
def get_multi_source_satellite_intelligence(
    field_id: int,
    priority_need: str = Query("crop_health", description="crop_health, soil_moisture, or all_weather"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Unified Dual-Provider Satellite Intelligence Engine.
    Concurrently evaluates ISRO Bhoonidhi (Resourcesat-2A, EOS-04 SAR) and ESA Copernicus Sentinel-2.
    Selects the best observation, reports provenance, and provides all candidate observations.
    """
    field = get_field_with_ownership(field_id, user, db)
    allowed, gate = LandValidationService.ensure_field_validated_for_analysis(field, db)
    if not allowed and gate is not None:
        return {
            "status": f"RESTRICTED_{gate['land_validation_status']}",
            "suitability_blocked": True,
            "land_validation_status": gate["land_validation_status"],
            "selected_observation": {},
            "candidates_summary": [],
            "selection_reasoning": gate["farmer_message"],
        }

    delta = 0.015
    min_lon = field.longitude - delta
    min_lat = field.latitude - delta
    max_lon = field.longitude + delta
    max_lat = field.latitude + delta

    boundary = field_boundary_wkt(field)
    service = MultiSourceSatelliteService()
    return service.evaluate_field_observations(
        min_lon=min_lon,
        min_lat=min_lat,
        max_lon=max_lon,
        max_lat=max_lat,
        crop_type=field.crop_type,
        priority_need=priority_need,
        field_id=field_id,
        field_boundary_wkt=boundary,
        field_boundary_geojson=wkt_to_geojson(boundary),
    )


@app.get("/api/v1/satellite/bhoonidhi/collections")
def list_bhoonidhi_collections():
    """Live ISRO / NRSC Bhoonidhi collection register (no hardcoded fallback)."""
    adapter = IsroBhoonidhiAdapter()
    collections = adapter.get_collections()
    return {
        "status": "SUCCESS" if collections else "UNAVAILABLE",
        "provider": "ISRO / NRSC Bhoonidhi",
        "total_collections": len(collections),
        "supported_collections": list(SUPPORTED_COLLECTIONS),
        "collections": collections,
        "message": None if collections else "Bhoonidhi catalogue is not reachable or credentials are not configured.",
    }


@app.post("/api/v1/satellite/bhoonidhi/search")
def search_bhoonidhi_products(
    field_id: Optional[int] = Query(None, description="Registered field ID; uses its exact boundary"),
    min_lon: Optional[float] = Query(None, description="Bounding box west"),
    min_lat: Optional[float] = Query(None, description="Bounding box south"),
    max_lon: Optional[float] = Query(None, description="Bounding box east"),
    max_lat: Optional[float] = Query(None, description="Bounding box north"),
    collection: Optional[str] = Query(None, description="Optional Bhoonidhi collection identifier"),
    limit: int = Query(10, ge=1, le=50),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Search the live Bhoonidhi STAC catalogue over a registered field polygon.

    Returns scene metadata only; NDVI/NDMI require the verified download and
    processing endpoint below.
    """
    target_field = None
    if field_id is not None:
        target_field = get_field_with_ownership(field_id, user, db)
        boundary = field_boundary_wkt(target_field)
        geometry = wkt_to_geojson(boundary)
        minx, miny, maxx, maxy = wkt.loads(boundary).bounds
        min_lon, min_lat, max_lon, max_lat = minx, miny, maxx, maxy
    elif min_lon is None or min_lat is None or max_lon is None or max_lat is None:
        first_field = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).first()
        if not first_field:
            raise HTTPException(status_code=400, detail="Provide field_id or a bounding box; no field is registered for this user.")
        boundary = field_boundary_wkt(first_field)
        geometry = wkt_to_geojson(boundary)
        minx, miny, maxx, maxy = wkt.loads(boundary).bounds
        min_lon, min_lat, max_lon, max_lat = minx, miny, maxx, maxy
    else:
        geometry = None

    adapter = IsroBhoonidhiAdapter()
    if not adapter.is_configured:
        return {
            "status": "UNAVAILABLE",
            "provider": "ISRO / NRSC Bhoonidhi",
            "products_count": 0,
            "products": [],
            "message": "BHOONIDHI_USER_ID and BHOONIDHI_PASSWORD are not configured on the backend.",
        }

    try:
        products = adapter.search_products(
            min_lon=min_lon,
            min_lat=min_lat,
            max_lon=max_lon,
            max_lat=max_lat,
            collections=[collection] if collection else list(SUPPORTED_COLLECTIONS),
            intersects=geometry,
            limit=limit,
        )
    except Exception as exc:
        logger.error("Bhoonidhi search failed: %s", exc)
        raise HTTPException(status_code=502, detail=f"Bhoonidhi search failed: {exc}")

    return {
        "status": "SUCCESS",
        "provider": "ISRO / NRSC Bhoonidhi",
        "field_id": field_id,
        "products_count": len(products),
        "products": products,
        "data_type": "METADATA_ONLY",
        "message": (
            "Scene metadata only. Use /api/v1/satellite/bhoonidhi/download with an Online=Y "
            "product to obtain measured NDVI/NDMI; Online=N requires Browse & Order."
        ),
    }


@app.post("/api/v1/satellite/bhoonidhi/download")
def download_and_process_bhoonidhi_product(
    request: Request,
    product_id: str = Query(..., description="Bhoonidhi product identifier"),
    collection: str = Query(..., description="Bhoonidhi collection identifier"),
    field_id: int = Query(..., description="Registered field ID used for polygon clipping"),
    online: Optional[str] = Query(None, description="Online flag from search (Y/N)"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Download an Online=Y product, validate archive integrity, and compute
    field-level NDVI/NDMI from the real LISS-III pixels.

    Online=N products are never downloaded; the official Browse & Order path is
    returned instead.
    """
    rate_limiter.check_rate_limit(request, "bhoonidhi_download", max_requests=3, window_seconds=300)
    field = get_field_with_ownership(field_id, user, db)

    if collection not in SUPPORTED_COLLECTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported collection '{collection}'. Supported: {list(SUPPORTED_COLLECTIONS)}",
        )

    adapter = IsroBhoonidhiAdapter()
    if not adapter.is_configured:
        raise HTTPException(status_code=503, detail="Bhoonidhi credentials are not configured on the backend.")

    if str(online or "").strip().upper() == "N":
        return adapter.request_order(product_id, collection)

    dest_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "bhoonidhi")
    try:
        downloaded = adapter.download_product(product_id, collection, dest_dir)
    except BhoonidhiAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    boundary = field_boundary_wkt(field)
    try:
        result = BhoonidhiRasterService.process_product_zip(
            zip_path=downloaded["path"],
            field_boundary_wkt=boundary,
            field_id=field_id,
            collection_id=collection,
            product_metadata=downloaded.get("metadata"),
        )
    except Exception as exc:
        logger.error("Bhoonidhi raster processing failed for %s: %s", product_id, exc)
        raise HTTPException(status_code=500, detail=f"Raster processing failed: {exc}")

    record_id = None
    if result.get("status") == "VERIFIED_REAL_RASTER":
        stats = result.get("field_statistics", {})
        ndvi_info = stats.get("ndvi", {})
        ndmi_info = stats.get("ndmi", {})
        meta = result.get("scene_metadata", {})
        mean_ndvi = ndvi_info.get("mean")
        mean_ndmi = ndmi_info.get("mean")

        sat_record = models.SatelliteRecordModel(field_id=field_id)
        acq_date = meta.get("acquisition_date") or utc_now_naive().strftime("%Y-%m-%d")
        sat_record.recorded_date = str(acq_date)[:10]
        sat_record.ndvi_value = mean_ndvi
        sat_record.ndwi_value = mean_ndmi

        if mean_ndvi is not None:
            canopy = int(round(max(0.0, min(100.0, (mean_ndvi - 0.1) / 0.75 * 100.0))))
            spad = round(max(0.0, min(65.0, mean_ndvi * 55.0 + 10.0)), 1)
            status_text = "Healthy" if mean_ndvi >= 0.40 else ("Moderate" if mean_ndvi >= 0.20 else "Stressed")
        else:
            canopy = None
            spad = None
            status_text = "Unknown"

        sat_record.chlorophyll_spad = spad
        sat_record.canopy_cover_pct = canopy
        sat_record.health_status = status_text
        sat_record.layman_advice = (
            f"ISRO Bhoonidhi {meta.get('satellite', 'Resourcesat')} LISS-3 observation "
            f"(NDVI {mean_ndvi:.2f}, NDMI {mean_ndmi:.2f})."
            if mean_ndvi is not None and mean_ndmi is not None
            else "ISRO Bhoonidhi observation recorded."
        )
        sat_record.disclaimer = result.get("provenance") or "ISRO / NRSC Bhoonidhi LISS-III"
        sat_record.is_sample = False

        db.add(sat_record)
        if status_text != "Unknown":
            field.status = status_text
        db.commit()
        db.refresh(sat_record)
        record_id = sat_record.id

    return {
        "download": {
            "product_id": downloaded["product_id"],
            "collection_id": downloaded["collection_id"],
            "size_bytes": downloaded["size_bytes"],
            "sha256": downloaded["sha256"],
            "integrity": downloaded["integrity"],
            "reused_existing": downloaded.get("reused_existing", False),
        },
        "processing": result,
        "database_record_id": record_id,
    }


@app.post("/api/v1/satellite/bhoonidhi/order")
def order_bhoonidhi_product(
    product_id: str = Query(...),
    collection: str = Query(...),
    user: models.UserModel = Depends(get_current_user_strict),
):
    """Return the official Browse & Order instructions for an Online=N product."""
    adapter = IsroBhoonidhiAdapter()
    return adapter.request_order(product_id, collection)


@app.post("/api/v1/satellite/bhoonidhi/auth-test")
def test_bhoonidhi_authentication(request: Request):
    """Admin/internal-only credential check against the Bhoonidhi token endpoint."""
    require_admin_or_internal(request)
    adapter = IsroBhoonidhiAdapter()
    token = adapter.authenticate()
    return {
        "is_configured": adapter.is_configured,
        "authenticated": bool(token),
        "message": "Bhoonidhi token acquired successfully." if token else (
            "Bhoonidhi credentials are not set in backend/.env."
            if not adapter.is_configured
            else "Bhoonidhi authentication failed with configured credentials."
        ),
    }


# -------------------------------------------------------------
# 13. AGMARKNET Mandi Commodity Market Rates
# -------------------------------------------------------------
@app.get("/api/v1/mandi/prices")
def get_mandi_prices(
    commodity: Optional[str] = Query(None, description="e.g. Maize, Paddy, Soybean, Cotton, Wheat"),
    district: Optional[str] = Query(None, description="Market district"),
    state: Optional[str] = Query(None, description="Market state"),
    db: Session = Depends(get_db),
):
    """
    Query current APMC wholesale mandi rates from the configured data.gov.in resource.
    Includes explicit zero-dead-end fallback guidance when the live feed is unavailable.
    """
    adapter = AgmarknetAdapter()
    prices = adapter.get_mandi_prices(commodity=commodity, district=district, state=state)
    fallback_guidance = None if prices else UnifiedIntelligenceService.resolve_market(
        commodity=commodity, district=district, state=state, db=db
    )
    return {
        "status": "AVAILABLE" if prices else "HISTORICAL_FALLBACK",
        "source": "AGMARKNET / data.gov.in" if prices else (fallback_guidance or {}).get("source", "Historical & Comparable Market Guide"),
        "is_configured": adapter.is_configured,
        "total_records": len(prices),
        "message": (
            "Verified current mandi records retrieved from data.gov.in."
            if prices else
            (fallback_guidance or {}).get("farmer_message") or "Showing verified historical and comparable regional market guidance (not live spot quotes)."
        ),
        "records": prices,
        "fallback_guidance": fallback_guidance,
        "contract": (
            (fallback_guidance or {}).get("contract")
            if not prices
            else build_unified_contract(
                result=prices[0],
                result_type=ContractResultType.OBSERVED,
                data_source="AGMARKNET / data.gov.in APMC Feed",
                observation_date=str((prices[0] or {}).get("arrival_date") or utc_now_naive().strftime("%Y-%m-%d"))[:10],
                prediction_horizon="Current verified wholesale clearing quote",
                geographic_resolution=f"{district or state or 'India'} APMC market",
                confidence_level="HIGH",
                fallback_used=False,
                limitations="Wholesale APMC quotes depend on lot grade and moisture %.",
                actionable_advisory="Compare latest APMC wholesale modal price against local transport and grading costs.",
            )
        ),
    }


# -------------------------------------------------------------
# 14. TNAU & ICAR Agricultural Knowledge & Advisory
# -------------------------------------------------------------
@app.get("/api/v1/knowledge/crop-advisory")
def get_crop_advisory(
    crop: str = Query("Corn (Dent)", description="Crop name: Corn, Soybean, Paddy, Wheat"),
    growth_stage: Optional[str] = Query(None, description="Current vegetative or reproductive stage")
):
    """
    Official research-backed agricultural advice from TNAU Agritech Portal & ICAR institutes.
    """
    return AgriculturalKnowledgeService.get_crop_advisory(crop, growth_stage)


# -------------------------------------------------------------
# 15. Master Provider Registry & Quality Ledger
# -------------------------------------------------------------
@app.get("/api/v1/providers/registry")
def get_providers_registry():
    """
    Complete Provider Registry for all 8 integrated data resources:
    Bhoonidhi, Copernicus, Open-Meteo, IMD, TNAU, ICAR, AGMARKNET, Kisan Call Center.
    """
    return ProviderRegistry.get_all_providers_status()


# ==============================================================================
# 16. Intelligent Farmer Notification & FCM Messaging Subsystem
# ==============================================================================

def _refresh_device_record(
    device: models.DeviceTokenModel,
    user: models.UserModel,
    request: schemas.DeviceRegisterRequest,
    db: Session,
) -> schemas.DeviceRegisterResponse:
    device.user_id = user.id
    device.device_type = request.device_type or "android"
    device.device_name = request.device_name or device.device_name
    device.app_version = request.app_version or device.app_version
    device.is_active = True
    device.updated_at = utc_now_naive()
    db.commit()
    db.refresh(device)
    return schemas.DeviceRegisterResponse(
        id=device.id,
        fcm_token=device.fcm_token,
        is_active=device.is_active,
        message="Device push token refreshed and associated with authenticated farmer.",
    )


@app.post("/api/v1/notifications/devices/register", response_model=schemas.DeviceRegisterResponse)
def register_device_token(
    request: schemas.DeviceRegisterRequest,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Register or refresh a device's Firebase Cloud Messaging (FCM) push token.
    Enforces strict user ownership, binds the device to the authenticated farmer,
    and handles concurrent token registration or re-assignment cleanly.
    """
    token_str = request.fcm_token.strip()
    if not token_str:
        raise HTTPException(status_code=400, detail="FCM registration token cannot be empty.")
    if len(token_str) < 20 or any(ch.isspace() for ch in token_str):
        raise HTTPException(
            status_code=422,
            detail="Invalid FCM registration token format: token must be at least 20 characters with no whitespace.",
        )

    existing_device = db.query(models.DeviceTokenModel).filter(
        models.DeviceTokenModel.fcm_token == token_str
    ).first()

    if existing_device:
        return _refresh_device_record(existing_device, user, request, db)

    new_device = models.DeviceTokenModel(
        user_id=user.id,
        fcm_token=token_str,
        device_type=request.device_type or "android",
        device_name=request.device_name or "Android Device",
        app_version=request.app_version or "1.0.0",
        is_active=True,
        created_at=utc_now_naive(),
        updated_at=utc_now_naive()
    )
    try:
        db.add(new_device)
        db.commit()
        db.refresh(new_device)
    except IntegrityError:
        db.rollback()
        existing_device = db.query(models.DeviceTokenModel).filter(
            models.DeviceTokenModel.fcm_token == token_str
        ).first()
        if existing_device:
            return _refresh_device_record(existing_device, user, request, db)
        raise

    return schemas.DeviceRegisterResponse(
        id=new_device.id,
        fcm_token=new_device.fcm_token,
        is_active=new_device.is_active,
        message="Device push token registered successfully."
    )


@app.post("/api/v1/notifications/devices/unregister")
def unregister_device_token(
    request: schemas.DeviceUnregisterRequest,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Deactivate a device's FCM token upon logout or uninstallation.
    """
    token_str = request.fcm_token.strip()
    device = db.query(models.DeviceTokenModel).filter(
        models.DeviceTokenModel.user_id == user.id,
        models.DeviceTokenModel.fcm_token == token_str
    ).first()

    if not device:
        return {"status": "not_found", "message": "Device token not associated with current user."}

    device.is_active = False
    device.updated_at = utc_now_naive()
    db.commit()

    return {"status": "deactivated", "message": "Device token deactivated successfully."}


@app.get("/api/v1/notifications/preferences", response_model=schemas.NotificationPreferenceSchema)
def get_notification_preferences(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Retrieve the farmer's notification preferences (quiet hours, language, categories, min priority).
    """
    pref = get_or_create_user_preferences(user.id, db)
    return pref


@app.put("/api/v1/notifications/preferences", response_model=schemas.NotificationPreferenceSchema)
def update_notification_preferences(
    update_data: schemas.NotificationPreferenceUpdate,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Update farmer notification preferences.
    """
    pref = get_or_create_user_preferences(user.id, db)

    for field, value in update_data.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(pref, field, value)

    pref.updated_at = utc_now_naive()
    db.commit()
    db.refresh(pref)
    return pref


@app.get("/api/v1/notifications/deliveries", response_model=List[schemas.NotificationDeliverySchema])
def get_notification_deliveries(
    limit: int = Query(50, ge=1, le=100),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Audit log: Retrieve push delivery attempts and status records for current farmer.
    """
    user_event_ids = [e.id for e in db.query(models.NotificationEventModel.id).filter(
        models.NotificationEventModel.user_id == user.id
    ).all()]

    if not user_event_ids:
        return []

    deliveries = db.query(models.NotificationDeliveryModel).filter(
        models.NotificationDeliveryModel.event_id.in_(user_event_ids)
    ).order_by(models.NotificationDeliveryModel.sent_at.desc()).limit(limit).all()

    return deliveries


@app.get("/api/v1/notifications/scheduler/status")
def get_scheduler_status(request: Request):
    """
    Admin/internal-only: real-time operational status, heartbeat, and execution
    history for the automated background notification scheduler daemon.
    """
    require_admin_or_internal(request)
    return notification_scheduler.get_status()


@app.get("/api/v1/notifications/fcm/status")
def get_fcm_status():
    """
    Get real-time Firebase Admin SDK configuration, credentials status, and HTTP v1 delivery mode.
    """
    return get_fcm_configuration_status()


@app.post("/api/v1/notifications/scheduler/trigger")
def trigger_scheduler_execution(
    request: Request,
    force: bool = Query(False, description="Force execution even if already executed today (admin/internal only)"),
    db: Session = Depends(get_db)
):
    """
    Admin/internal-only: trigger an immediate automated evaluation pass across
    all active farmers. Normal users cannot force a global run.
    """
    require_admin_or_internal(request)
    return notification_scheduler.trigger_scheduled_run(db=db, force=force)


@app.post("/api/v1/notifications/evaluate", response_model=schemas.NotificationEvaluationResponse)
def trigger_notification_evaluation(
    field_id: Optional[int] = Query(None, description="Optional target field ID"),
    bypass_quiet_hours: bool = Query(True, description="Bypass quiet hours for on-demand testing"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    On-Demand & Scheduled Notification Engine Evaluation.
    Evaluates all 7 agricultural decision rules for the farmer's fields,
    enforces deduplication and quiet-hour rules, creates notification records,
    and dispatches FCM push alerts to all active registered devices.
    """
    if field_id is not None:
        target_field = db.query(models.FieldModel).filter(models.FieldModel.id == field_id).first()
        if not target_field:
            raise HTTPException(status_code=404, detail="Field not found.")
        if target_field.user_id != user.id:
            raise HTTPException(status_code=403, detail="Access denied: Field does not belong to authenticated farmer.")

    res = evaluate_user_fields(
        user_id=user.id,
        db=db,
        target_field_id=field_id,
        bypass_quiet_hours=bypass_quiet_hours
    )
    return res


@app.post("/api/v1/notifications/read-all")
def mark_all_notifications_as_read(
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Mark all unread notifications for current farmer as read.
    """
    now = utc_now_naive()
    updated_count = db.query(models.NotificationEventModel).filter(
        models.NotificationEventModel.user_id == user.id,
        models.NotificationEventModel.is_read == False
    ).update({"is_read": True, "read_at": now})

    db.commit()
    return {"status": "success", "marked_read_count": updated_count}


@app.get("/api/v1/notifications", response_model=List[schemas.NotificationEventSchema])
def get_user_notifications(
    category: Optional[str] = Query(None, description="Irrigation, Weather, Spraying, Agronomy, CropHealth, Inspection"),
    field_id: Optional[int] = Query(None, description="Filter by specific field ID"),
    unread_only: bool = Query(False, description="Filter unread notifications only"),
    limit: int = Query(50, ge=1, le=100),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Retrieve historical and active intelligent notifications for the authenticated farmer.
    Enforces user isolation (anti-IDOR): a farmer only receives their own parcel advisories.
    Supports English and Tamil dynamic message rendering based on farmer preference.
    """
    if field_id is not None:
        target_field = db.query(models.FieldModel).filter(models.FieldModel.id == field_id).first()
        if not target_field:
            raise HTTPException(status_code=404, detail="Field not found.")
        if target_field.user_id != user.id:
            raise HTTPException(status_code=403, detail="Access denied: Field does not belong to authenticated farmer.")

    pref = get_or_create_user_preferences(user.id, db)
    farmer_lang = pref.language or user.preferred_language or "en"

    query = db.query(models.NotificationEventModel).filter(
        models.NotificationEventModel.user_id == user.id
    )

    if category:
        query = query.filter(models.NotificationEventModel.category == category)
    if field_id is not None:
        query = query.filter(models.NotificationEventModel.field_id == field_id)
    if unread_only:
        query = query.filter(models.NotificationEventModel.is_read == False)

    events = query.order_by(models.NotificationEventModel.created_at.desc()).limit(limit).all()

    # Format localized response schema
    results = []
    for ev in events:
        field_obj = db.query(models.FieldModel).filter(models.FieldModel.id == ev.field_id).first() if ev.field_id else None
        loc_title = ev.title_ta if farmer_lang == "ta" and ev.title_ta else ev.title_en
        loc_msg = ev.message_ta if farmer_lang == "ta" and ev.message_ta else ev.message_en

        results.append(schemas.NotificationEventSchema(
            id=ev.id,
            user_id=ev.user_id,
            field_id=ev.field_id,
            field_name=field_obj.name if field_obj else None,
            category=ev.category,
            priority=ev.priority,
            deduplication_key=ev.deduplication_key,
            title=loc_title,
            message=loc_msg,
            title_en=ev.title_en,
            title_ta=ev.title_ta,
            message_en=ev.message_en,
            message_ta=ev.message_ta,
            action_needed=ev.action_needed,
            recommended_datetime=ev.recommended_datetime,
            input_quantity=ev.input_quantity,
            reason=ev.reason,
            source=ev.source,
            source_data_timestamp=ev.source_data_timestamp,
            confidence=ev.confidence,
            created_at=ev.created_at,
            expires_at=ev.expires_at,
            is_read=ev.is_read,
            read_at=ev.read_at
        ))

    return results


@app.get("/api/v1/notifications/{notification_id}", response_model=schemas.NotificationEventSchema)
def get_notification_detail(
    notification_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Retrieve single notification with strict anti-IDOR isolation.
    """
    ev = db.query(models.NotificationEventModel).filter(
        models.NotificationEventModel.id == notification_id
    ).first()

    if not ev:
        raise HTTPException(status_code=404, detail="Notification not found.")
    if ev.user_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied: Cannot access notifications belonging to another farmer.")

    pref = get_or_create_user_preferences(user.id, db)
    farmer_lang = pref.language or user.preferred_language or "en"
    field_obj = db.query(models.FieldModel).filter(models.FieldModel.id == ev.field_id).first() if ev.field_id else None
    loc_title = ev.title_ta if farmer_lang == "ta" and ev.title_ta else ev.title_en
    loc_msg = ev.message_ta if farmer_lang == "ta" and ev.message_ta else ev.message_en

    return schemas.NotificationEventSchema(
        id=ev.id,
        user_id=ev.user_id,
        field_id=ev.field_id,
        field_name=field_obj.name if field_obj else None,
        category=ev.category,
        priority=ev.priority,
        deduplication_key=ev.deduplication_key,
        title=loc_title,
        message=loc_msg,
        title_en=ev.title_en,
        title_ta=ev.title_ta,
        message_en=ev.message_en,
        message_ta=ev.message_ta,
        action_needed=ev.action_needed,
        recommended_datetime=ev.recommended_datetime,
        input_quantity=ev.input_quantity,
        reason=ev.reason,
        source=ev.source,
        source_data_timestamp=ev.source_data_timestamp,
        confidence=ev.confidence,
        created_at=ev.created_at,
        expires_at=ev.expires_at,
        is_read=ev.is_read,
        read_at=ev.read_at
    )


@app.post("/api/v1/notifications/{notification_id}/read")
def mark_notification_as_read(
    notification_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Mark an individual notification as read.
    """
    ev = db.query(models.NotificationEventModel).filter(
        models.NotificationEventModel.id == notification_id
    ).first()

    if not ev:
        raise HTTPException(status_code=404, detail="Notification not found.")
    if ev.user_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied: Cannot update another farmer's notification.")

    ev.is_read = True
    ev.read_at = utc_now_naive()
    db.commit()

    return {"status": "success", "id": ev.id, "is_read": True}


# -------------------------------------------------------------
# 18. AI Agricultural Prediction Engine & Multi-Source Satellite Fallback
# -------------------------------------------------------------
@app.get("/api/v1/intelligence/field-status/{field_id}", response_model=schemas.FieldIntelligenceResponse)
def get_field_agricultural_intelligence(
    field_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Comprehensive Agricultural Intelligence & Satellite Fallback Synthesis.
    Combines multi-source satellite evaluation (Copernicus + Bhoonidhi), continuous
    FAO-56 hydrological water balance modeling, crop phenology, and bilingual
    English/Tamil dashboard.
    """
    field = get_field_with_ownership(field_id, user, db)
    engine = AgriculturalPredictionEngine()
    result = engine.get_full_field_intelligence(field_id=field.id, db=db)
    if result.get("status") == "FIELD_NOT_FOUND":
        raise HTTPException(status_code=404, detail=result.get("error"))
    return result


@app.get("/api/v1/intelligence/irrigation-prediction/{field_id}")
def get_irrigation_prediction(
    field_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Module A: FAO-56 Continuous Soil Water Balance & Irrigation Demand.
    Projects root-zone depletion from ET0, Kc, precipitation, and soil hydraulics.
    Outputs net/gross irrigation depths and volume in litres and m^3.
    """
    field = get_field_with_ownership(field_id, user, db)
    engine = AgriculturalPredictionEngine()
    intel = engine.get_full_field_intelligence(field_id=field.id, db=db)
    return intel["modules"]["irrigation_demand"]


@app.get("/api/v1/intelligence/water-stress-risk/{field_id}")
def get_water_stress_risk_prediction(
    field_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Module B: Crop Water Stress Risk Assessment.
    Computes depletion ratio (Dr/RAW), atmospheric Vapor Pressure Deficit (VPD),
    and precipitation deficits over 7-day and 14-day horizons.
    """
    field = get_field_with_ownership(field_id, user, db)
    engine = AgriculturalPredictionEngine()
    intel = engine.get_full_field_intelligence(field_id=field.id, db=db)
    return intel["modules"]["water_stress_risk"]


@app.get("/api/v1/intelligence/crop-growth/{field_id}")
def get_crop_growth_prediction(
    field_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Module C: Phenological Crop Growth Stage & Thermal Time (GDD).
    Calculates Growing Degree Days accumulated since sowing date and dynamic Kc.
    """
    field = get_field_with_ownership(field_id, user, db)
    engine = AgriculturalPredictionEngine()
    intel = engine.get_full_field_intelligence(field_id=field.id, db=db)
    return intel["modules"]["crop_growth_stage"]


@app.get("/api/v1/intelligence/spraying-suitability")
def get_spraying_suitability_prediction(
    field_id: Optional[int] = Query(None, description="Registered field ID"),
    lat: Optional[float] = Query(None, description="Latitude"),
    lon: Optional[float] = Query(None, description="Longitude"),
    operation_type: str = Query("foliar_nutrient", description="herbicide, fungicide, or foliar_nutrient"),
    crop_type: str = Query("Paddy (Rice)", description="Crop type"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Module D: Spraying Suitability & Stull Psychrometric Delta T.
    Evaluates wind speed, gusts, rain probability, temperature, and Delta T.
    """
    target_crop = crop_type
    target_lat = lat
    target_lon = lon

    if field_id is not None:
        field = get_field_with_ownership(field_id, user, db)
        target_crop = field.crop_type or crop_type
        target_lat = field.latitude
        target_lon = field.longitude

    if target_lat is None or target_lon is None:
        raise HTTPException(status_code=400, detail="Either field_id or both lat and lon must be provided.")

    weather_data = None
    try:
        weather_data = UnifiedIntelligenceService.resolve_weather(
            target_lat, target_lon, field=None, db=db
        )
    except Exception as exc:
        logger.warning("Weather resolution failed for spraying suitability: %s", exc)

    return AgriculturalPredictionEngine.evaluate_spraying_suitability(
        weather=weather_data,
        crop_type=target_crop,
        operation_type=operation_type
    )


@app.get("/api/v1/intelligence/vegetation-trend/{field_id}")
def get_vegetation_trend_prediction(
    field_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db)
):
    """
    Module E: Multi-Temporal Vegetation Trend Analysis.
    STRICT REQUIREMENT: Requires at least 2 valid historical satellite observations.
    Refuses to extrapolate if < 2 observations exist.
    """
    field = get_field_with_ownership(field_id, user, db)
    return AgriculturalPredictionEngine.evaluate_vegetation_trend(field=field, db=db)


# -------------------------------------------------------------
# 19. Unified AI-First Intelligence & Farmer Observations
# -------------------------------------------------------------
_VALID_OBS_TYPES = {
    "soil_moisture",
    "soil_sensor",
    "soil_test_npk",
    "weather",
    "rainfall",
    "crop_stage",
    "pest_disease",
    "pest_sighting",
    "yield_record",
    "market_price",
}


@app.post("/api/v1/fields/{field_id}/observations", response_model=schemas.FarmerObservationSchema)
def submit_farmer_observation(
    field_id: int,
    obs_in: schemas.FarmerObservationCreate,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Record a farmer field observation, soil-test reading, or AI assumption correction
    (tagged USER_REPORTED or MEASURED for downstream fallback synthesis).
    """
    field = get_field_with_ownership(field_id, user, db)
    obs_type = (obs_in.observation_type or "").strip().lower()
    if obs_type not in _VALID_OBS_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported observation_type '{obs_type}'. Allowed: {', '.join(sorted(_VALID_OBS_TYPES))}",
        )

    rec_dt = utc_now_naive()
    if obs_in.recorded_at:
        try:
            rec_dt = datetime.fromisoformat(obs_in.recorded_at.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            raise HTTPException(status_code=400, detail="recorded_at must be valid ISO-8601 timestamp.")

    info_type = "MEASURED" if obs_type in ("soil_sensor", "soil_test_npk") else "USER_REPORTED"
    row = models.FarmerObservationModel(
        user_id=user.id,
        field_id=field.id,
        observation_type=obs_type,
        observed_value=obs_in.observed_value,
        observed_text=obs_in.observed_text,
        unit=obs_in.unit,
        payload_json=json.dumps(obs_in.payload) if obs_in.payload is not None else None,
        source_label=obs_in.source_label or ("Lab / Sensor Reading" if info_type == "MEASURED" else "Farmer Field Report"),
        information_type=info_type,
        recorded_at=rec_dt,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return schemas.FarmerObservationSchema(
        id=row.id,
        user_id=row.user_id,
        field_id=row.field_id,
        observation_type=row.observation_type,
        observed_value=row.observed_value,
        observed_text=row.observed_text,
        unit=row.unit,
        payload=obs_in.payload,
        source_label=row.source_label,
        information_type=row.information_type,
        recorded_at=row.recorded_at,
        created_at=row.created_at,
    )


@app.get("/api/v1/fields/{field_id}/observations", response_model=List[schemas.FarmerObservationSchema])
def list_farmer_observations(
    field_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """List farmer observations and lab reports logged for a parcel."""
    field = get_field_with_ownership(field_id, user, db)
    rows = (
        db.query(models.FarmerObservationModel)
        .filter(models.FarmerObservationModel.field_id == field.id)
        .order_by(models.FarmerObservationModel.recorded_at.desc())
        .limit(50)
        .all()
    )
    out = []
    for r in rows:
        parsed_payload = None
        if r.payload_json:
            try:
                parsed_payload = json.loads(r.payload_json)
            except Exception:
                parsed_payload = None
        out.append(
            schemas.FarmerObservationSchema(
                id=r.id,
                user_id=r.user_id,
                field_id=r.field_id,
                observation_type=r.observation_type,
                observed_value=r.observed_value,
                observed_text=r.observed_text,
                unit=r.unit,
                payload=parsed_payload,
                source_label=r.source_label,
                information_type=r.information_type,
                recorded_at=r.recorded_at,
                created_at=r.created_at,
            )
        )
    return out


@app.get("/api/v1/intelligence/unified/{field_id}")
def get_unified_field_intelligence(
    field_id: int,
    question: Optional[str] = Query(None, description="Optional farmer question"),
    language: str = Query("en", description="en or ta"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Unified AI-First field intelligence combining all 9 context inputs with explicit
    fallback hierarchies, information_type tags, and confidence calibration.
    """
    field = get_field_with_ownership(field_id, user, db)
    return UnifiedIntelligenceService.build_unified_field_advisory(
        field=field, db=db, question=question, language=language
    )


@app.post("/api/v1/intelligence/agronomist-ask")
def ask_agronomist_ai(
    req: schemas.AgronomistQueryRequest,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Centralized zero-dead-end Agronomist AI query endpoint grounded in field telemetry,
    weather, FAO-56, ICAR/TNAU knowledge, market context, and farmer observations.
    """
    if req.field_id is not None:
        field = get_field_with_ownership(req.field_id, user, db)
        return UnifiedIntelligenceService.build_unified_field_advisory(
            field=field,
            db=db,
            question=req.question,
            language=req.language or "en",
        )

    fields = db.query(models.FieldModel).filter(models.FieldModel.user_id == user.id).all()
    if fields:
        return UnifiedIntelligenceService.build_unified_field_advisory(
            field=fields[0],
            db=db,
            question=req.question,
            language=req.language or "en",
        )

    crop = req.crop_type or "Paddy"
    knowledge = AgriculturalKnowledgeService.get_crop_advisory(crop)
    market = UnifiedIntelligenceService.resolve_market(commodity=crop, db=db)
    fert = UnifiedIntelligenceService.resolve_fertilizer(crop_type=crop, area_acres=0.0, db=db)
    return {
        "status": "SUCCESS",
        "field_id": None,
        "crop_type": crop,
        "official_knowledge_source": knowledge["official_source"],
        "government_helpline": knowledge["government_helpline"],
        "variables": {"market": market},
        "recommendations": {"fertilizer": fert["recommendation"]},
        "ai_advisory": {
            "question": req.question or "General crop advisory",
            "answer": (
                f"General {knowledge['crop']} Advisory (No parcel registered yet):\n"
                f"- Varieties: {', '.join(knowledge['recommended_varieties'][:3])}\n"
                f"- Nutrition Safety: {fert['farmer_message']}\n"
                f"- Market Reference: {market['farmer_message']}\n"
                "Register a field parcel in the GIS Map tab for field-specific FAO-56 water and spray timing."
            ),
            "information_type": "AI_INFERRED",
            "confidence_level": "LOW",
            "confidence_score": 0.40,
            "sources_used": [knowledge["official_source"], market["source"]],
            "minimum_info_needed": ["Register at least one field parcel with crop type and area"],
        },
    }


@app.get("/api/v1/intelligence/yield-estimate/{field_id}")
def get_field_yield_estimate(
    field_id: int,
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """3-tier Yield scenario estimate (explicitly labeled MODEL_ESTIMATED / HISTORICAL, never measured)."""
    field = get_field_with_ownership(field_id, user, db)
    return UnifiedIntelligenceService.resolve_yield(field=field, db=db)


@app.get("/api/v1/intelligence/market-guidance")
def get_market_fallback_guidance(
    commodity: Optional[str] = Query("Paddy"),
    district: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    field_id: Optional[int] = Query(None),
    user: Optional[models.UserModel] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """4-tier zero-dead-end market guidance distinguishing LIVE, HISTORICAL, USER_REPORTED, and MODEL_ESTIMATED."""
    field = get_field_with_ownership(field_id, user, db) if (field_id is not None and user is not None) else None
    return UnifiedIntelligenceService.resolve_market(
        commodity=commodity, district=district, state=state, field=field, db=db
    )


# -------------------------------------------------------------
# 19. Real-Data ML Registry, Crop Suitability & Weather Risks
# -------------------------------------------------------------
@app.get("/api/v1/ml/registry")
def get_ml_model_registry():
    """
    Expose transparent Model Cards, real dataset provenance, sample counts, held-out evaluation
    metrics, and live inference monitoring statistics (no secrets).
    """
    from ml.inference.service import ml_inference_service
    overview = dict(ml_inference_service.get_registry_overview())
    matrix = FallbackMatrixService.get_full_matrix()
    overview["fallback_matrix_summary"] = {
        "matrix_version": matrix["matrix_version"],
        "total_engines": matrix["total_engines"],
        "ml_registry_entries_covered": matrix["ml_registry_entries_covered"],
        "readiness_breakdown": matrix["readiness_breakdown"],
        "endpoint": "/api/v1/intelligence/fallback-matrix",
    }
    return overview


@app.get("/api/v1/intelligence/fallback-matrix")
def get_intelligence_fallback_matrix():
    """
    Expose the full Task 1 engine-wide fallback matrix across all 17 ML entries
    and all non-ML scientific / agronomic engines.
    """
    return FallbackMatrixService.get_full_matrix()


@app.get("/api/v1/intelligence/crop-recommendation")
def get_ml_crop_recommendation(
    field_id: Optional[int] = Query(None, description="Registered field ID"),
    lat: Optional[float] = Query(None, description="Latitude"),
    lon: Optional[float] = Query(None, description="Longitude"),
    soil_type: str = Query("Loam", description="Soil texture"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Climate-regional crop suitability ML recommendation trained on real ICRISAT 1990-2017
    district regimes & NASA POWER climate, adjusted for parcel soil texture and Soil Health Card NPK.
    """
    from ml.inference.service import ml_inference_service

    target_lat = lat
    target_lon = lon
    target_soil = soil_type
    soil_npk = None
    field = None

    if field_id is not None:
        field = get_field_with_ownership(field_id, user, db)
        target_lat = field.latitude
        target_lon = field.longitude
        target_soil = field.soil_type or soil_type
        obs = (
            db.query(models.FarmerObservationModel)
            .filter(
                models.FarmerObservationModel.field_id == field.id,
                models.FarmerObservationModel.observation_type == "soil_test_npk",
            )
            .order_by(models.FarmerObservationModel.recorded_at.desc())
            .first()
        )
        if obs and obs.payload_json:
            try:
                soil_npk = json.loads(obs.payload_json)
            except Exception:
                soil_npk = None

    if target_lat is None or target_lon is None:
        raise HTTPException(status_code=400, detail="Either field_id or both lat and lon must be provided.")

    wx = UnifiedIntelligenceService.resolve_weather(target_lat, target_lon, field=field, db=db)
    res = dict(ml_inference_service.predict_crop_suitability(
        latitude=target_lat,
        longitude=target_lon,
        weather_ctx=wx,
        soil_type=target_soil,
        soil_npk=soil_npk,
    ))
    ml_active = bool(res.get("ml_used") and not res.get("fallback_used"))
    res["contract"] = build_unified_contract(
        result={
            "top_recommendation": res.get("top_recommendation"),
            "ranked_crops": res.get("ranked_crops"),
        },
        result_type=ContractResultType.ML_PREDICTED if ml_active else ContractResultType.RULE_BASED,
        data_source="ICRISAT District Climate Regimes + NASA POWER + Parcel Soil",
        observation_date=utc_now_naive().strftime("%Y-%m-%d"),
        prediction_horizon="Seasonal climate-suitability envelope",
        geographic_resolution="District climate regime (~50 km); not plot lab assay",
        model_name=res.get("model_name") if ml_active else None,
        model_version=res.get("model_version") if ml_active else None,
        confidence_level="MODERATE" if ml_active else "LOW",
        fallback_used=bool(res.get("fallback_used") or not res.get("ml_used")),
        fallback_reason=("Coordinate outside Indian training envelope or ML artifact unavailable" if (res.get("fallback_used") or not res.get("ml_used")) else None),
        limitations=res.get("note") or "Regional climate regime does not measure parcel soil chemistry directly.",
        actionable_advisory=f"Top seasonal climate fit: {res.get('top_recommendation') or 'Verify locally with KVK'}.",
    )
    return res


@app.get("/api/v1/intelligence/weather-risks")
def get_ml_weather_risks(
    field_id: Optional[int] = Query(None, description="Registered field ID"),
    lat: Optional[float] = Query(None, description="Latitude"),
    lon: Optional[float] = Query(None, description="Longitude"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Calibrated ERA5 agricultural risk probabilities: 48h heavy rainfall, 48h heat stress,
    7d dry spell, 14d sowing moisture adequacy, and next-day morning spray suitability.
    """
    from ml.inference.service import ml_inference_service

    target_lat = lat
    target_lon = lon
    field = None
    if field_id is not None:
        field = get_field_with_ownership(field_id, user, db)
        target_lat = field.latitude
        target_lon = field.longitude

    if target_lat is None or target_lon is None:
        raise HTTPException(status_code=400, detail="Either field_id or both lat and lon must be provided.")

    wx = UnifiedIntelligenceService.resolve_weather(target_lat, target_lon, field=field, db=db)
    res = dict(ml_inference_service.predict_agro_weather_risks(
        latitude=target_lat,
        longitude=target_lon,
        weather_ctx=wx,
    ))
    ml_active = bool(res.get("ml_used"))
    preds = res.get("predictions") or {}
    first_pred = next(iter(preds.values()), {}) if preds else {}
    res["contract"] = build_unified_contract(
        result=res.get("predictions"),
        result_type=ContractResultType.ML_PREDICTED if ml_active else ContractResultType.REANALYSIS_ESTIMATED,
        data_source=wx.get("source") or "Open-Meteo NWP + ERA5 Agricultural Risk Models",
        observation_date=str(wx.get("timestamp") or utc_now_naive().strftime("%Y-%m-%d"))[:10],
        prediction_horizon="Next 48h heat/rain, next-morning spray, and 7d-14d moisture risk",
        geographic_resolution="~10 km NWP / ERA5 grid",
        model_name=first_pred.get("model_name") if ml_active else None,
        model_version=first_pred.get("model_version") if ml_active else None,
        confidence_level="MODERATE" if ml_active else "LOW",
        fallback_used=bool(res.get("downgraded_to_deterministic_nwp")),
        fallback_reason="Gated rare-event or non-beating risk models downgraded to deterministic NWP + safety gates" if res.get("downgraded_to_deterministic_nwp") else None,
        limitations="Grid weather probabilities do not replace local rain-gauge or wind observations before spraying.",
        actionable_advisory="Follow deterministic spray wind/rain gates alongside approved ERA5 heat and 7-day dry-spell probabilities.",
    )
    return res


@app.get("/api/v1/intelligence/disease-risk/{field_id}")
def get_field_disease_risk(
    field_id: int,
    language: str = Query("en", description="en or ta"),
    user: models.UserModel = Depends(get_current_user_strict),
    db: Session = Depends(get_db),
):
    """
    Agronomic pest & disease screening indicator computed from weather, growth stage,
    canopy observations, and farmer scouting notes (explicitly tagged RULE_BASED_SCREENING,
    NEVER a fabricated visual plant-pathology diagnosis).
    """
    field = get_field_with_ownership(field_id, user, db)
    weather_ctx = UnifiedIntelligenceService.resolve_weather(field.latitude, field.longitude, field=field, db=db)
    sm_ctx = UnifiedIntelligenceService.resolve_soil_moisture(field=field, db=db, weather_forecast=weather_ctx)
    sat = (
        db.query(models.SatelliteRecordModel)
        .filter(
            models.SatelliteRecordModel.field_id == field.id,
            models.SatelliteRecordModel.is_sample == False,  # noqa: E712
        )
        .order_by(models.SatelliteRecordModel.id.desc())
        .first()
    )
    observations = (
        db.query(models.FarmerObservationModel)
        .filter(models.FarmerObservationModel.field_id == field.id)
        .order_by(models.FarmerObservationModel.recorded_at.desc())
        .limit(5)
        .all()
    )
    spray_eval = evaluate_spray_safety(
        wind_kmh=float(weather_ctx.get("wind_speed_kmh") or 10.0),
        rain_prob_pct=float(weather_ctx.get("precipitation_probability_pct") or 15.0),
        temp_c=float(weather_ctx.get("temperature_c") or 29.0),
        humidity_pct=float(weather_ctx.get("humidity_percent") or 65.0),
        crop_type=field.crop_type or "general",
        wind_gusts_kmh=float(weather_ctx.get("wind_gusts_kmh") or weather_ctx.get("wind_speed_kmh") or 12.0),
    )
    if int(weather_ctx.get("fallback_level") or 1) >= 4:
        spray_eval["is_safe_now"] = False
    return DiseaseRiskService.evaluate_field_risk(
        field=field,
        weather_ctx=weather_ctx,
        spray_ctx=spray_eval,
        soil_moisture_ctx=sm_ctx,
        sat_record=sat,
        observations=observations,
        language=language,
    )



