# 08 — Database Schema, Migrations & Security Architecture

---

## 1. PostgreSQL Tables & Relational Relationships (`15 ORM Models` in [`models.py`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/models.py))

```mermaid
erDiagram
    users ||--o{ fields : owns
    users ||--o{ advisory_tasks : owns
    users ||--o{ farm_expenses : logs
    users ||--o{ registered_devices : registers
    users ||--|| notification_preferences : configures
    users ||--o{ notification_events : receives
    users ||--o{ farmer_observations : submits
    users ||--o{ field_validations : triggers

    fields ||--o{ alerts : generates
    fields ||--o{ notification_events : triggers
    fields ||--o{ farmer_observations : tracks
    fields ||--o{ field_validations : audits
    registered_devices ||--o{ notification_deliveries : receives
    notification_events ||--o{ notification_deliveries : logged_as
```

| Table (`__tablename__`) | Primary Key | Key Columns & Foreign Keys (`FK`) | Notes |
| :--- | :--- | :--- | :--- |
| **`users`** | `id` | `email` (unique indexed), `full_name`, `hashed_password`, `farm_name`, `preferred_language`, `theme_preference` | Core farmer identity |
| **`fields`** | `id` | `user_id` (`FK -> users.id`), `name`, `crop_type`, `soil_type`, `area_acres`, `sowing_date`, `latitude`, `longitude`, `boundary` (WKT `Text`), `land_validation_status`, `land_validation_confidence`, `land_validation_score`, `land_validated_at`, `land_validation_summary`, `land_validation_sources_json` | Stores farmer parcels & latest suitability verdict |
| **`field_validations`** | `id` | `user_id` (`FK -> users.id CASCADE`), `field_id` (`FK -> fields.id CASCADE`, nullable for rejected pre-checks), `boundary_wkt`, `status`, `confidence`, `suitability_score`, `building_count`, `minor_farm_structures_count`, `building_coverage_pct`, `built_up_pct`, `cropland_pct`, `mean_ndvi`, `mean_ndbi`, `sources_json`, `missing_sources_json`, `validated_at` | Immutable geospatial suitability & provenance audit log |
| **`satellite_records`** | `id` | `field_id` (`indexed`), `recorded_date`, `ndvi_value`, `ndwi_value`, `chlorophyll_spad`, `health_status`, `is_sample`, `disclaimer` | Verified pixel passes (never sample data when `is_sample=False`) |
| **`soil_moisture`** | `id` | `field_id` (`indexed`), `moisture_percentage`, `depth_cm`, `status`, `data_source`, `recorded_at` | Historic parcel moisture records |
| **`farmer_observations`** | `id` | `user_id` (`FK -> users.id CASCADE`), `field_id` (`FK -> fields.id CASCADE`), `observation_type`, `observed_value`, `observed_text`, `payload_json`, `information_type` (`USER_REPORTED` / `MEASURED`), `recorded_at` | Field probes, feel checks, Soil Health Card N-P-K, mandi offers |
| **`weather`** | `id` | `location`, `temperature_c`, `humidity_percent`, `precipitation_mm`, `wind_speed_kmh`, `spray_safe`, `updated_at` | Weather cache fallback (`<= 48h`) |
| **`alerts`** | `id` | `field_id` (`FK -> fields.id`), `severity`, `category`, `message`, `is_resolved` | Legacy field alert summaries |
| **`advisory_tasks`** | `id` | `user_id` (`FK -> users.id`), `field_id` (`FK -> fields.id`), `task_type`, `title`, `priority`, `is_completed` | Farmer work checklist |
| **`farm_expenses`** | `id` | `user_id` (`FK -> users.id`), `field_id` (`FK -> fields.id`), `category`, `amount`, `expense_date` | Expense ledger (`Budget`) |
| **`mandi_prices`** | `id` | `commodity`, `mandi_name`, `min_price`, `max_price`, `modal_price`, `recorded_date` | Cached market prices |
| **`fertilizer_guides`** | `id` | `crop_type`, `vigor_tier`, `urea_kg_per_acre`, `dap_kg_per_acre`, `mop_kg_per_acre` | Reference NPK lookup table |
| **`registered_devices`** | `id` | `user_id` (`FK -> users.id CASCADE`), `fcm_token` (unique `512`), `device_type`, `is_active` | FCM device registration & stale deactivation |
| **`notification_preferences`** | `id` | `user_id` (`FK -> users.id CASCADE`, unique), `quiet_hours_start` (`22:00`), `quiet_hours_end` (`06:00`), `language`, category flags, `min_priority` | Per-farmer quiet hours (IST) & channel prefs |
| **`notification_events`** | `id` | `user_id` (`FK -> users.id CASCADE`), `field_id` (`FK -> fields.id SET NULL`), `category`, `priority`, `deduplication_key`, `title_en/ta`, `message_en/ta`, `is_read`, `read_at` | Cooldown/deduplicated bilingual alerts inbox |
| **`notification_deliveries`** | `id` | `notification_id` (`FK -> notification_events.id CASCADE`), `device_id` (`FK -> registered_devices.id CASCADE`), `fcm_channel_id`, `delivery_status`, `error_message` | Full FCM push attempt audit trail |

*(Count Note: That is **16** model classes in `models.py` when counting `FieldValidationRecordModel` + `FarmerObservationModel` + original 14! Let's remember **16** exact ORM tables: `users`, `fields`, `field_validations`, `satellite_records`, `soil_moisture`, `farmer_observations`, `weather`, `alerts`, `advisory_tasks`, `farm_expenses`, `mandi_prices`, `fertilizer_guides`, `registered_devices`, `notification_preferences`, `notification_events`, `notification_deliveries`.)*

---

## 2. Database Engine, Pooling & Alembic Migrations

- **Engine Setup (`database.py`):** Normalizes `postgres://` / `postgresql://` to `postgresql+psycopg2://` (`pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`, `pool_recycle=3600`) and executes `SELECT 1` immediately at import—throwing `RuntimeError` rather than falling back silently if Postgres is down. Only uses SQLite when `DATABASE_URL` is absent.
- **Session Lifecycle:** `get_db()` yields a transactional `SessionLocal` and always calls `db.close()` in `finally`.
- **Alembic History (`backend/alembic/versions/`):** `34cf2b656a5e` -> `ac4eec925d5a` -> `d4f92a11c8b2` -> **`e7b3c91a4d10` (current head)**. Uses `ALEMBIC_DB_URL` or `SQLALCHEMY_DATABASE_URL` dynamically so secrets aren't hardcoded in `alembic.ini`.

---

## 3. Comprehensive Security Controls

1. **Password Hashing (`auth_service.py`):**
   - Uses **PBKDF2-HMAC-SHA256** (`hashlib.pbkdf2_hmac`) with **16-byte `os.urandom` salt** and **600,000 iterations** (OWASP recommended) stored as `pbkdf2:sha256:600000$<salt>$<key>`.
   - Uses constant-time `hmac.compare_digest` verification and automatically upgrades legacy 100k-iteration hashes cleanly on successful login (`password_needs_rehash`).
2. **JWT Authentication (`auth_service.py`):**
   - Custom stdlib HMAC-SHA256 implementation (`HS256` strictly enforced).
   - **Startup Fail-Safe (`validate_secret_configuration`):** Server refuses to boot (`RuntimeError`) if `SECRET_KEY` is blank, `< 16` chars, or matches known insecure placeholders.
   - Default expiration `604,800s` (7 days), strictly bounded `<= 30 days`. Password reset tokens carry `"scope": "password_reset"` and `3600s` TTL.
3. **Anti-IDOR & Ownership Isolation:**
   - Every field-scoped read, write, validation, observation, irrigation, sowing, satellite, expense, task, and notification route calls `get_field_with_ownership(field_id, user, db)` (returning `404` if nonexistent or **`403 Forbidden`** if owned by another user). Unauthenticated access returns **`401 Unauthorized`**.
   - Notification admin triggers (`/notifications/scheduler/status`, `/trigger`) enforce `require_admin_or_internal` via `hmac.compare_digest` against `INTERNAL_API_TOKEN` / `ADMIN_API_TOKEN` (closed `403` when unset).
4. **Rate Limiting & Proxy Spoofing Protection (`rate_limiter.py`):**
   - Sliding-window rate limit (`10/60s` login & register, `5/60s` password recovery -> `HTTP 429`).
   - Ignores spoofable `X-Forwarded-For` headers unless direct socket IP matches `TRUSTED_PROXIES`.
5. **Android Transport & Intent Security:**
   - `network_security_config.xml` sets `cleartextTrafficPermitted="false"`.
   - `MainActivity` enforces an explicit destination allowlist, ownership checks on `FIELD_ID`, and `sanitizeIntentExtras()` stripping sensitive extra keys.
6. **Secret Management & Credential Rotation History:**
   - Runtime credentials (`DATABASE_URL`, `SECRET_KEY`, `FIREBASE_CREDENTIALS*`, `BHOONIDHI_*`, `AGMARKNET_API_KEY`) live only in git-ignored `backend/.env` / OS environment variables.
   - Zero credentials/tokens are exposed in logs, FCM error payloads (`token[:12]` masked), or API health endpoints. *(Honest limitation: GitHub Actions / local dev still rely on developer rotation outside git history, and Android `UserSession` uses `MODE_PRIVATE` SharedPreferences rather than `EncryptedSharedPreferences`.)*
