# 03 — Backend Implementation & Complete API Reference

---

## 1. FastAPI Architecture Overview

- **Entry Point:** [backend/main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py) (`FastAPI(title="GeoPulse API", version="2.0.0")`), defining **80 HTTP route handlers** directly on `app` (single-file router architecture importing modular services & adapters; there are no separate `APIRouter` files).
- **Lifecycle Hooks (`startup_event` / `shutdown_event`, lines 145–160):**
  1. `validate_secret_configuration()` -> Aborts startup cleanly (`RuntimeError`) if `SECRET_KEY` is missing, `< 16` chars, or a known placeholder (`_INSECURE_SECRET_DEFAULTS`).
  2. `models.Base.metadata.create_all(bind=engine)` -> Ensures tables exist cleanly (without seeding fake farmers or sample parcels).
  3. `initialize_firebase()` -> Loads `FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY` or `FIREBASE_CREDENTIALS` path; validates `service_account` keys cleanly or sets `_is_simulation_mode = True`.
  4. `notification_scheduler.start()` -> Launches background `asyncio` task checking every 30s for the `06:00 IST` evaluation pass.
- **CORS Configuration (`main.py` lines 86–100):** Reads `CORS_ALLOWED_ORIGINS`. When `*` (default dev), sets `allow_credentials=False` safely; when explicit origins are provided, sets `allow_credentials=True`.
- **Database Sessions (`backend/database.py`):** SQLAlchemy `SessionLocal(autocommit=False, autoflush=False)`. Dependency `get_db()` opens a session per request and always closes it in `finally`. If `DATABASE_URL` uses `postgresql://`/`postgres://`, connects with pooling (`pool_size=10, max_overflow=20, pool_pre_ping=True`) and executes `SELECT 1` on startup (no silent fallback to SQLite). If `DATABASE_URL` is unset, falls back to local `backend/geopulse.db` SQLite.
- **Migrations (`backend/alembic/`):** 4 revisions:
  - `34cf2b656a5e_init_postgres_schema.py` (core tables)
  - `ac4eec925d5a_add_fcm_notifications_subsystem.py` (`registered_devices`, `notification_preferences`, `notification_events`, `notification_deliveries`)
  - `d4f92a11c8b2_add_farmer_observations.py` (`farmer_observations`)
  - `e7b3c91a4d10_add_land_validation_fields.py` (`fields.land_validation_*` + `field_validations`)
- **Rate Limiting (`backend/services/rate_limiter.py`):** Thread-safe sliding window in-memory limiter (`InMemoryRateLimiter`) protecting `/auth/register` (`10/60s`), `/auth/login` (`10/60s`), `/auth/forgot-password` (`5/60s`), and `/auth/reset-password` (`5/60s`), ignoring `X-Forwarded-For`/`X-Real-IP` unless client IP is in `TRUSTED_PROXIES`.
- **Error Handling & Security:**
  - Auth failures -> `401 Unauthorized`
  - Cross-user IDOR access (`get_field_with_ownership`, lines 344–351) -> `403 Forbidden`
  - Missing resource -> `404 Not Found`
  - Invalid parcel land suitability (`_enforce_parcel_validation`, lines 457–497) -> `422 Unprocessable Entity` with structured payload `{ detail: { code: "LAND_<STATUS>", message, validation } }`
  - Rate limit exceeded -> `429 Too Many Requests` (`Retry-After` header)
  - Upstream outage when no safe fallback exists -> `503 Service Unavailable`
  - Admin/internal scheduler endpoints -> `require_admin_or_internal` using constant-time `hmac.compare_digest` on `X-Internal-Token` or `X-Admin-Token` (`403` when unset).

---

## 2. Core Farmer-Facing API Reference (Verified in `backend/main.py`)

### Authentication & Profile
| Method | Route | Purpose | Inputs | Response | Auth | DB Tables | Android / Web Callers | Source Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Create farmer account & JWT | `UserCreate` JSON | `Token` (`access_token`, `user`) | Public (10/60s limit) | `users` | Android `CreateAccountActivity`; Web `RegisterPage` | `main.py:register` |
| `POST` | `/api/v1/auth/login` | Verify PBKDF2 password & issue JWT (auto-upgrades 100k->600k hash) | `UserLogin` JSON | `Token` | Public (10/60s limit) | `users` | Android `LoginActivity`; Web `LoginPage` | `main.py:login` |
| `POST` | `/api/v1/auth/logout` | Acknowledge sign-out | None | JSON notice | Optional | None | Web `AuthContext` | `main.py:logout` |
| `POST` | `/api/v1/auth/forgot-password` | Check SMTP & send 60-min reset token if configured | `ForgotPasswordRequest` | `{status, email_sent, message}` | Public (5/60s limit) | `users` | Android `ForgotPasswordActivity`; Web `ForgotPasswordPage` | `main.py:forgot_password` |
| `POST` | `/api/v1/auth/reset-password` | Consume signed `password_reset` JWT | `ResetPasswordRequest` | `{status, message}` | Public (token-verified) | `users` | Direct/future reset link | `main.py:reset_password` |
| `GET` | `/api/v1/auth/me` | Fetch farmer profile | Bearer JWT | `UserResponse` | Strict JWT | `users` | Web `AuthContext`; Android `getCurrentUser` declared | `main.py:get_current_user_profile` |
| `PUT` | `/api/v1/auth/me` | Update name, farm name, language, theme | `UserUpdate` JSON | `UserResponse` | Strict JWT | `users` | Web `SettingsPage` | `main.py:update_profile` |

### Fields, Geospatial Mapping & Land Suitability
| Method | Route | Purpose | Inputs | Response | Auth | DB Tables | Android / Web Callers | Source Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/fields` | List all parcels owned by farmer | Bearer JWT | `List[FieldSchema]` | Strict JWT | `fields` | Android all tabs/modules; Web `FieldsPage`, `Layout` | `main.py:list_fields` |
| `POST` | `/api/v1/fields/validate-land` | Pre-validate WKT/point/field before registration | `LandValidationRequest` | `LandValidationResponse` | Strict JWT (403 if `field_id` unowned) | `field_validations` (`fields` if `field_id`) | Android `FullGisMapTab`; Web `FieldsPage` | `main.py:validate_candidate_land` |
| `POST` | `/api/v1/fields/{field_id}/validate-land` | Re-validate saved field & update suitability flags | `field_id` path | `LandValidationResponse` | Strict JWT + Ownership | `fields`, `field_validations` | Web `FieldsPage` ("Re-check Parcel") | `main.py:revalidate_existing_field` |
| `POST` | `/api/v1/fields/draw` | Parse WKT, compute geodesic acres/centroid, validate & create field | Query params (`name, crop_type, boundary_wkt, sowing_date, soil_type`) | `FieldSchema` (or 422 `LAND_*`) | Strict JWT | `fields`, `field_validations` | Android `FullGisMapTab`; Web `FieldsPage`, `DashboardPage` | `main.py:create_drawn_field` |
| `POST` | `/api/v1/fields` | Direct JSON parcel create (also strictly validated—zero bypass) | `FieldCreate` JSON | `FieldSchema` (or 422) | Strict JWT | `fields`, `field_validations` | Direct API / parity protection | `main.py:create_field` |
| `PUT` | `/api/v1/fields/{field_id}` | Edit crop, sowing date, status, or geometry (re-validates if geometry moves) | `FieldUpdate` JSON | `FieldSchema` (or 422) | Strict JWT + Ownership | `fields`, `field_validations` | Web `FieldsPage` edit modal | `main.py:update_field` |
| `DELETE` | `/api/v1/fields/{field_id}` | Delete owned field | `field_id` path | `{message}` | Strict JWT + Ownership | `fields` (cascades) | Web `FieldsPage` | `main.py:delete_field` |
| `GET` | `/api/v1/fields/geojson` | Export owned parcels as GeoJSON `FeatureCollection` | Bearer JWT | GeoJSON (`geometry: null` if missing) | Strict JWT | `fields`, `satellite_records`, `soil_moisture` | Android `Map` & `Screen30`; Web `FieldsPage` & `SettingsPage` | `main.py:get_fields_geojson` |
| `POST` | `/api/v1/fields/spatial-query` | Find owned parcels enclosing `(lat, lon)` | Query `lat, lon` | `List[FieldSchema]` | Strict JWT | `fields` | Web `FieldsPage` ("Check Location") | `main.py:spatial_query` |

### Telemetry, Weather, Hydrology, Intelligence & Observations
| Method | Route | Purpose | Inputs | Response | Auth | DB Tables | Android / Web Callers | Source Ref |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/dashboard` | Aggregated home summary (fields, weather, alerts, mandi, tasks) | Optional `field_id` | `DashboardSummaryResponse` | Strict JWT | Multiple (`fields`, `weather`, `alerts`, `advisory_tasks`, `mandi_prices`) | Android `Screen7` / `PremiumHomeScreen`; Web `DashboardPage` | `main.py` lines 363–448 |
| `GET` | `/api/v1/intelligence/unified/{field_id}` | Master multi-tier synthesis for all variables & recs + suitability check | Optional `question, language` | Unified dict | Strict JWT + Ownership | `fields`, `farmer_observations`, `satellite_records`, `weather`, `soil_moisture`, `mandi_prices` | Web `DashboardPage`; declared on Android | `main.py` lines 2668–2685 |
| `POST` | `/api/v1/intelligence/agronomist-ask` | Natural-language question router returning structured 8-field AI brief | `{field_id, question, language}` | Unified + `ai_advisory` | Strict JWT + Ownership | Same as unified | Android `Screen26`; Web `AdvisoryPage` | `main.py` lines 2686–2743 |
| `GET` | `/api/v1/fields/{field_id}/irrigation` | FAO-56 water balance depth (mm), Litres, m³, schedule | Query `irrigation_method, soil_type, growth_stage` | Irrigation JSON (guarded if blocked) | Strict JWT + Ownership | `fields`, `farmer_observations`, `soil_moisture`, `weather` | Android `Screen7`, `Screen13`; Web `IrrigationSoilPage` | `main.py` line 1487 |
| `GET` | `/api/v1/fields/{field_id}/sowing-recommendation` | ICAR/TNAU variety, seed rate kg/ha & parcel total kg/bags | Query `season, soil_type` | Seed guide (guarded if blocked) | Strict JWT + Ownership | `fields`, `field_validations` | Android `Screen7`, `Screen16`, `Screen18`; Web `WeatherPage` | `main.py` line 1512 |
| `GET` | `/api/v1/satellite/health/{field_id}` | Copernicus Sentinel-2 NDVI/NDWI/canopy health (returns `ndvi_value: null` if blocked/unavailable) | `field_id` | `SatelliteRecordSchema` | Strict JWT + Ownership | `fields`, `satellite_records` | Android `PremiumHome`, `Screen11/16/20/24/26`; Web `SatelliteYieldPage` | `main.py` line 770 |
| `GET` | `/api/v1/satellite/moisture/{field_id}` | Root-zone moisture hierarchy (Sensor -> User Obs -> NWP -> DB -> NDMI -> Heuristic) | `field_id` | `SoilMoistureSchema` | Strict JWT + Ownership | `fields`, `farmer_observations`, `soil_moisture` | Android `PremiumHome`, `Screen12/19/25/26`; Web `IrrigationSoilPage` | `main.py` line 894 |
| `GET` | `/api/v1/satellite/history/{field_id}` | Multi-pass historical NDVI/NDWI trend series | `field_id` | `SatelliteHistoryResponse` | Strict JWT + Ownership | `fields`, `satellite_records` | Web `SatelliteYieldPage` | `main.py` line 949 |
| `GET` | `/api/v1/satellite/multi-source/{field_id}` | Compare ESA Sentinel-2 + ISRO Bhoonidhi candidates honestly | Query `priority_need` | Selected obs + candidates | Strict JWT + Ownership | `fields` | Web `SatelliteYieldPage` | `main.py` line 1700 |
| `GET` | `/api/v1/weather/current` | Current + 24h hourly + 7-day forecast with freshness flags | Optional `field_id` / `lat, lon` | `WeatherSchema` | Optional (`403` if unowned `field_id`) | `fields`, `weather` | Android `PremiumHome`, `Screen14`; Web `WeatherPage` | `main.py` line 1026 |
| `GET` | `/api/v1/weather/spray-window` | Evaluate wind, gusts, rain risk, temp, Stull $\Delta T$ | Optional `field_id, operation_type, lat, lon` | `SprayWindowResponse` | Optional (`403` if unowned `field_id`) | `fields` | Android `Screen7`, `Screen14/19`; Web `WeatherPage` | `main.py` line 1155 |
| `GET` | `/api/v1/weather/history` | Historical Open-Meteo ERA5 7-day daily summary | Optional `field_id, lat, lon, days_back` | History dict (`503` if down) | Optional (`403` if unowned `field_id`) | `fields` | Android `Screen14` | `main.py` line 1216 |
| `POST` | `/api/v1/fertilizer/calculate` | ICAR/TNAU Urea/DAP/MOP split calculator with optional N-P-K lab overrides | `FertilizerCalculateRequest` | `FertilizerCalculateResponse` | Optional (`403` if `field_id` unowned) | `fields`, `farm_expenses` | Android `Screen20`; Web `NutritionMarketPage` | `main.py` line 1334 |
| `GET` | `/api/v1/intelligence/yield-estimate/{field_id}` | ICAR benchmark range adjusted by weather/NDVI | `field_id` | Yield scenario JSON | Strict JWT + Ownership | `fields`, `satellite_records` | Web `SatelliteYieldPage` | `main.py` line 2744 |
| `GET` | `/api/v1/intelligence/market-guidance` | Multi-tier mandi price guidance (Live -> User Obs -> DB -> Historical band) | Query `commodity, district, state, field_id` | Market JSON | Optional (`403` if `field_id` unowned) | `fields`, `farmer_observations`, `mandi_prices` | Android `Screen27`; Web `NutritionMarketPage` | `main.py` line 2755 |
| `GET`/`POST` | `/api/v1/fields/{field_id}/observations` | Log/list farmer field checks (`soil_sensor`, `soil_moisture`, `soil_test`, `market_price`, etc.) | `FarmerObservationCreate` | `FarmerObservationSchema` | Strict JWT + Ownership | `farmer_observations` | Android `Screen26`; Web `IrrigationSoilPage`, `AdvisoryPage` | `main.py` lines 2568, 2626 |
| `GET`/`POST` | `/api/v1/advisory/tasks` & `/{id}/complete` | Manage farmer to-do list & complete tasks | JSON task create | `AdvisoryTaskSchema` | Strict JWT + Ownership | `advisory_tasks` | Web `AdvisoryPage` | `main.py` lines 1262–1310 |
| `GET`/`POST` | `/api/v1/budget/summary` & `/expenses` | Track farm expenses & breakdown | `FarmExpenseCreate` | `BudgetSummaryResponse` / list | Strict JWT (+ Field ownership check) | `farm_expenses` | Android `Screen22`; Web `NutritionMarketPage` | `main.py` lines 1361–1415 |
| `POST`/`GET`/`PUT` | `/api/v1/notifications/*` | Register FCM token, evaluate 7 rules, list EN/TA alerts, update quiet hours, mark read | Preference/Device/Query inputs | Events/Status/Preferences | Strict JWT (`scheduler/trigger` & `scheduler/status` require Admin/Internal Token) | `registered_devices`, `notification_preferences`, `notification_events`, `notification_deliveries` | Android `GeoPulseFirebaseMessagingService`, `Screen7`, `Screen28`; Web `NotificationsPage` | `main.py` lines 2059–2420 |

---

## 3. End-to-End Request Traces (Client -> Backend -> PostgreSQL -> Response)

### Trace 1 (Android): Logging a Field Observation on Agronomist Screen (`Screen26Activity`)
1. Farmer taps **"Soil Feels Dry"** in `AgronomistChatModule` (`Screen26Activity` / `GeoComponents.kt`).
2. `coroutineScope.launch` invokes `GeoPulseRepository.submitObservation(fieldId, "soil_moisture", 28.0, "Topsoil dry")` on `Dispatchers.IO`.
3. `ApiClient`'s OkHttp interceptor automatically attaches `Authorization: Bearer <token>` from `UserSession.getToken(context)`.
4. `Retrofit` sends `POST /api/v1/fields/{fieldId}/observations` over HTTPS (`network_security_config.xml` blocks cleartext HTTP).
5. FastAPI checks `get_current_user_strict`, verifies ownership via `get_field_with_ownership(field_id, user, db)` (returning `403` if IDOR), inserts a `FarmerObservationModel` row (`information_type="USER_REPORTED"`) into PostgreSQL, commits, and returns `200 OK` JSON.
6. `Screen26Activity` immediately calls `repository.askAgronomist(fieldId, "Should I irrigate today?")`. FastAPI reads the newly committed row (`Tier 2A`) inside `UnifiedIntelligenceService.resolve_soil_moisture()` and updates watering advice cleanly with `USER_REPORTED` / `MODERATE` confidence badges.

### Trace 2 (Web): Pre-Checking & Saving a Field Boundary (`FieldsPage.tsx`)
1. Farmer marks 4 corners on `FieldMapLibre` (`FieldsPage.tsx`) and clicks **"Calculate Size & Save Field"**.
2. `drawMutation` first calls `apiClient.post("/api/v1/fields/validate-land", { boundary_wkt })` (Axios attaches `localStorage` JWT; Vite/Nginx forwards `/api` to `:8000`).
3. FastAPI runs `LandValidationService.validate_parcel` concurrently against Overpass, ESA WorldCover, and Sentinel-2, writes an immutable audit row to PostgreSQL `field_validations`, and returns `LandValidationResponse`.
4. If rejected (`can_register: false`), `FieldsPage.tsx` renders `<LandValidationCard />` immediately without creating any field; if valid, it submits `POST /api/v1/fields/draw`.
5. FastAPI re-enforces `_enforce_parcel_validation`, inserts `FieldModel` + `FieldValidationRecordModel` inside one PostgreSQL transaction, commits, and returns HTTP `200`.
6. TanStack Query invalidates `["fields"]`, `["geojson"]`, and `["dashboard"]`, updating the MapLibre `gp-fields` layer, mobile header selector, and farmer dashboard automatically.
