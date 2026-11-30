# GeoPulse — OpenCode Handover Inspection Report

**Inspection date:** 2026-11-27 (Asia/Kolkata)
**Inspector:** OpenCode (read-only inspection)
**Repository:** `C:\Users\SCAD LAB\AndroidStudioProjects\GeoPulse`
**Remote:** `https://github.com/252514034sclas/GeoPulse.git`
**Report status:** Read-only audit. No application code was modified, no commit/tag/reset/rebase/force-push/clean was performed.

---

## 0. How to read this report

Every material statement carries one of these labels:

| Label | Meaning |
|---|---|
| **VERIFIED** | Directly observed in the repository, executed locally, or confirmed by a live command/API call during this inspection. |
| **PARTIALLY VERIFIED** | Some direct evidence exists, but the claim could not be fully exercised (e.g. running process may predate working-tree edits, only one code path tested). |
| **NOT VERIFIED** | No direct evidence was obtained in this inspection. This is **not** a claim that it is false — only that it was not confirmed. |
| **BLOCKED** | Cannot be verified in this environment because it depends on credentials, cloud infrastructure, or hardware that is not available. |

Evidence was gathered from: `git`, filesystem inspection, Gradle test execution, live PostgreSQL queries, a running local backend at `127.0.0.1:8000`, `adb`, and the Android SDK `apksigner`.

**Important caveat:** the backend was already running when inspection began. Unless it was started with auto-reload, its responses may reflect an earlier code state than the current working tree. API observations are therefore labelled **PARTIALLY VERIFIED** where that distinction matters.

---

## 1. Executive summary

| Area | Status | Bottom line |
|---|---|---|
| Git repository / branch sync | **VERIFIED** | Branch is cleanly synced with its remote at `27ae770`; working tree has 3 modified + 1 untracked backend file. |
| Frozen tag `v1.0.0-rc1` | **VERIFIED** | Annotated tag object `2f54e62…` dereferences to the expected commit `2083d56…`. |
| Preserved RC-1 APK | **VERIFIED** | SHA-256 `49198BAC…` matches the documented authoritative artifact; signed by the production release key. |
| Current release APK | **PARTIALLY VERIFIED** | On-disk APK is the launcher-icon build (`0D7C…`), and it **predates** the last three commits and all uncommitted changes. |
| Android unit tests | **VERIFIED** | `--rerun-tasks` executed 25/25 tasks; 28/28 unit tests passed. |
| Backend tests | **VERIFIED** | 67/67 + 11/11 + 24/24 + isolation + empty-field suites passed against local PostgreSQL. |
| Physical-device acceptance | **NOT VERIFIED / CONTRADICTED** | Only `emulator-5554` is attached; the authoritative integrity report says no physical device was connected. Other docs claim physical hardware passes. |
| Live FCM remote push | **BLOCKED** | Backend is in simulation mode; no Firebase service-account credentials are configured. |
| Cloud scheduler | **BLOCKED** | In-process asyncio daemon only; no cloud cron/worker deployed. |
| Public cloud backend / HTTPS | **BLOCKED / NOT VERIFIED** | Backend runs locally on `127.0.0.1:8000`; no public deployment, TLS, backups, or secret management verified. |
| Data provenance | **PARTIALLY VERIFIED — with serious findings** | Weather and mandi behave as documented, but the satellite code path computes NDVI from **hardcoded reflectance constants**, and a tracked cache returns **Field 1 data for every field**. |

**Overall verdict:** the repository is internally buildable and the committed test suites pass, but the handover documentation **overstates** physical-device acceptance, FCM readiness, and satellite data authenticity. The release APK on disk does not represent the current `HEAD`. These are the highest-priority items to resolve before any production claim.

---

## 2. Repository, branch, and Git state

### 2.1 Verified Git facts

| Item | Value | Status |
|---|---|---|
| Current branch | `feature/farmer-workflow-navigation` | **VERIFIED** |
| `HEAD` | `27ae7706980f22f8030e67f79f4050b41bf32aed` | **VERIFIED** |
| `origin/feature/farmer-workflow-navigation` | `27ae7706980f22f8030e67f79f4050b41bf32aed` | **VERIFIED** (branch is synced) |
| Frozen tag | `v1.0.0-rc1` | **VERIFIED** |
| Tag object SHA | `2f54e627bf4de272bebd04ec730a6aa32cc2a4ae` | **VERIFIED** |
| Tag dereferences to | `2083d56afe126cc6d5182013f7c388b1cd5599ac` | **VERIFIED** (matches required baseline) |

Recent commits at `HEAD`:

```
27ae770  2026-11-27 11:18  feat(weather): complete end-to-end weather accuracy, alerts, and field-specific notification audit
9dddebb  2026-11-27 10:37  feat(localization): complete English and Tamil localization audit and reactive engine
4e7eceb  2026-11-27 09:43  fix(notifications): audit decision rules, IST quiet hours, and automated scheduler daemon
1b158e9  2026-11-26 14:56  feat(ui): set splash screen logo as Android application launcher icon
50c6346  2026-11-26 14:27  fix(map): enable edge-to-edge fullscreen map view with zero-recreation architecture and back navigation
0657d48  2026-11-26 13:52  docs: finalize handover freeze report with test breakdown and emulator disclosure
9d0424f  2026-11-26 10:00  Fix(auth/net): Update CreateAccountActivity with local session fallback and ADB reverse forwarding
ece933a  2026-11-26 09:37  docs: add final release integrity verification report
```

### 2.2 Working tree (uncommitted work preserved, not modified)

`git status --porcelain`:

```
 M backend/main.py
 M backend/services/fcm_service.py
 M backend/services/notification_scheduler.py
?? backend/test_production_delivery_closure.py
```

**VERIFIED.** These changes belong to the prior task and were left untouched. See §15.

### 2.3 Repository hygiene observations

| Observation | Status |
|---|---|
| `app/google-services.json` is tracked in Git. | **VERIFIED** (`git ls-files`). It contains Firebase project configuration; not a private key, but it is environment-specific and normally kept out of VCS. |
| `app/geopulse-release.jks` exists on disk (2,902 bytes) but is **not** tracked. | **VERIFIED** (`git ls-files` returned no match). |
| `keystore.properties` is not tracked. | **VERIFIED**. |
| `backend/.env` exists and is not tracked. | **VERIFIED**. Values were not printed. |
| `backend/real_raster_results.json` **is tracked**. | **VERIFIED** (`git ls-files`). This matters for §8.3. |

---

## 3. Frozen RC-1 tag and release artifact provenance

### 3.1 Preserved artifacts

Artifacts reside in:
`C:\Users\SCAD LAB\.gemini\antigravity\brain\6c5c0eea-ae91-4d92-be0b-8b3cc702481a\`

| Artifact | SHA-256 | Size (bytes) | Status |
|---|---|---|---|
| `app-release-integrity-verified.apk` | `49198BAC698DB4650AB06F45944F82E4165F2280C0EA480D9413C0F6A1440998` | 71,487,405 | **VERIFIED** (matches the authoritative preserved checksum) |
| `app-release-launcher-icon.apk` | `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` | 71,523,732 | **VERIFIED** |
| `app/build/outputs/apk/release/app-release.apk` (current build output) | `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` | 71,523,732 | **VERIFIED** |

**Signing certificate (verified with `apksigner verify --print-certs`):**

- DN: `CN=GeoPulse Production Release, OU=Agricultural Engineering, O=GeoPulse Technologies, L=Chennai, ST=Tamil Nadu, C=IN`
- Certificate SHA-256: `464070a93c24bfd9bf67f4b6e9f777cf470aec4009ea3c710c3d8e8f849f8143`
- Certificate SHA-1: `ca65756e62bfb98fbcad73b1d921c5fd1b4184e1`
- Certificate MD5: `db6c588f8d2c83d4c476da180d9dc93a`

### 3.2 APK lineage gap — important

The current release APK (`0D7C…`) was built **before** these commits:

- `4e7eceb` — notification decision rules / IST quiet hours / scheduler daemon
- `9dddebb` — localization audit
- `27ae770` — weather accuracy / notification audit

It also predates the three modified backend files and the new backend test file (those do not affect the APK, but the three Android-relevant commits do).

**Status: PARTIALLY VERIFIED.** The APK is a validly signed production-key artifact, but it is **not a build of `HEAD`**. Any acceptance statement about "the current build" must be qualified.

`apksigner` required manually setting `JAVA_HOME` to `C:\Program Files\Android\Android Studio\jbr`; `JAVA_HOME` is not set in the plain shell. This is an environment note, not an app defect.

### 3.3 Installed package on the emulator

| Property | Value | Status |
|---|---|---|
| Device | `emulator-5554`, `sdk_gphone16k_x86_64` | **VERIFIED** |
| Package | `com.geopulse.app`, `versionName=1.0`, `versionCode=1`, `targetSdk=37` | **VERIFIED** |
| Flags | `DEBUGGABLE` | **VERIFIED** |
| First install | 2026-11-27 10:22:37 | **VERIFIED** |
| Last update | 2026-11-27 11:10:00 | **VERIFIED** |

**VERIFIED:** the installed app on the emulator is a **debuggable build**, not the signed release APK. Therefore emulator interaction evidence cannot be used to claim validation of the release artifact.

---

## 4. Build configuration and Android architecture

### 4.1 Build configuration

| Setting | Value | Status |
|---|---|---|
| Application ID | `com.geopulse.app` | **VERIFIED** |
| `minSdk` | 26 | **VERIFIED** |
| `compileSdk` / `targetSdk` | 37 / 37 | **VERIFIED** |
| `versionCode` / `versionName` | 1 / `"1.0"` | **VERIFIED** |
| Release signing | `signingConfigs.release`, requires `keystore.properties` or env | **VERIFIED** |
| Minification | No `isMinifyEnabled` setting found in `app/build.gradle.kts` | **VERIFIED** (absent) |
| AGP / Gradle | 9.4.1 / 9.8.0 (per prior docs; not re-derived here) | **PARTIALLY VERIFIED** |

### 4.2 App architecture

- Single-module Android application, Kotlin + Jetpack Compose, with **32 activities**.
- Networking: Retrofit + OkHttp + Gson (`app/src/main/java/com/geopulse/app/network/ApiClient.kt`).
- Maps: MapLibre Native Android SDK with Compose interop.
- Push: Firebase Messaging service (`GeoPulseFirebaseMessagingService.kt`), 4 notification channels, deep links into Screens 11/12/13/14/18/28.
- Session: `UserSession` + `SharedPreferences`; field selection resolved via `UserSession.resolveSelectedField()`.
- Local persistence: `NotificationRepository` keeps an in-memory list plus read-ID `SharedPreferences`. **No Room/SQLite domain cache** was found. Offline behavior degrades to empty/placeholder states.
- Localization: English + Tamil resources; 80 keys each; unit test enforces key parity.

**Status: PARTIALLY VERIFIED.** The structure is confirmed by file inspection; no full architectural dependency graph was generated.

### 4.3 Navigation model

- Activity-per-screen (not Navigation Compose). Forward navigation uses explicit `Intent`s; backward integrity relies on `finish()` and `BackHandler`.
- Entry flow: `SplashActivity` → `WelcomeActivity` / `OnboardingActivity` → `LoginActivity` / `CreateAccountActivity` → `Screen7Activity` (dashboard) → feature screens 8–30.
- `Screen7Activity` accepts a `TARGET_TAB` extra and hosts the draggable bottom dock.
- 32 activities were enumerated; no duplicate-named activities.

**Status: VERIFIED** for inventory and intent-based model. **NOT VERIFIED** for exhaustive back-stack correctness on every screen; only the automated navigation tests and prior manual claims cover a subset.

---

## 5. Backend architecture and API surface

- Framework: FastAPI (`backend/main.py`), version reported by `/health` as `2.0.0`.
- ORM: SQLAlchemy 2.x; models in `backend/models.py`; schemas in `backend/schemas.py`.
- Migrations: Alembic, two revisions:
  - `34cf2b656a5e_init_postgres_schema.py`
  - `ac4eec925d5a_add_fcm_notifications_subsystem.py`
- Auth: custom PBKDF2-HMAC-SHA256 password hashing (600,000 iterations, legacy 100,000 supported) and HS256 JWT.
- Services: `services/` contains satellite engine, weather engine, irrigation engine, fertilizer calculator, seed/sowing engine, notification engine, scheduler, FCM service, provider health monitor, raster processing.
- Adapters: `adapters/` for Open-Meteo, Copernicus, ISRO Bhoonidhi, NASA POWER, AGMARKNET.

**Route inventory (VERIFIED):** 61 route decorators in `backend/main.py`.

Major groups:

| Group | Examples |
|---|---|
| Health | `GET /health` |
| Auth | `POST /api/v1/auth/register`, `/login`, `/logout`, `/forgot-password`; `GET/PUT /api/v1/auth/me` |
| Fields | `GET/POST /api/v1/fields`, `PUT/DELETE /api/v1/fields/{id}`, `POST /fields/draw`, `POST /fields/spatial-query`, `GET /fields/geojson` |
| Weather | `GET /api/v1/weather`, `/weather/current`, `/weather/live`, `/weather/spray-window` |
| Satellite | `GET /satellite/health/{field_id}`, `/satellite/history/{field_id}`, `/satellite/moisture/{field_id}`, `/satellite/multi-source/{field_id}`, `/satellite/bhoonidhi/collections`, `POST /satellite/bhoonidhi/search`, `/auth-test` |
| Notifications | `GET /notifications`, `/deliveries`, `/preferences`, `/scheduler/status`, `/fcm/status`; `POST /notifications/evaluate`, `/scheduler/trigger`, `/devices/register`, `/devices/unregister`, `/read-all` |
| Advisory / agronomy | `GET/POST /advisory/tasks`, `POST /fertilizer/calculate`, `GET /knowledge/crop-advisory` |
| Market | `GET /mandi/prices`, `/mandi/rates`, `/mandi/rates/{commodity}` |
| Budget | `GET/POST /budget/expenses`, `GET /budget/summary` |
| Providers | `GET /providers/health`, `/providers/registry` |
| Adapters | `GET /adapters/isro`, `/adapters/nasa-power` |

**Runtime check (PARTIALLY VERIFIED):** `GET /health` returned:

```json
{ "status": "healthy", "version": "2.0.0", "timestamp": "2026-11-27T06:58:23.278645" }
```

This confirms a backend was live on `127.0.0.1:8000` during inspection, not that it was built from the current working tree.

---

## 6. Data layer and local database state

### 6.1 Connection behavior

- `backend/database.py` reads `DATABASE_URL`; if present and PostgreSQL, it connects with pooling and **fails fast** (raises `RuntimeError`) if the connection fails. **VERIFIED.**
- If `DATABASE_URL` is **absent**, it silently falls back to SQLite at `backend/geopulse.db`. **VERIFIED.** The "zero silent fallback" guarantee only applies when PostgreSQL is configured; an unset variable still yields SQLite.
- `backend/main.py` calls `models.Base.metadata.create_all(bind=engine)` and then runs a raw `ALTER TABLE fields ADD COLUMN soil_type …` inside `try/except: pass`. **VERIFIED.** This duplicates/overrides Alembic and can mask schema errors.

### 6.2 Live PostgreSQL state at inspection time

Alembic head: `ac4eec925d5a` — **VERIFIED**.

| Table | Row count | Status |
|---|---:|---|
| `users` | 178 | **VERIFIED** |
| `fields` | 178 | **VERIFIED** |
| `notification_events` | 373 | **VERIFIED** |
| `notification_deliveries` | 58 | **VERIFIED** |
| `notification_preferences` | 178 | **VERIFIED** |
| `registered_devices` | 3 | **VERIFIED** |
| `satellite_records` | 43 | **VERIFIED** |

**Caveat:** counts grew during this inspection because executing the backend test suites writes real rows to the local development database. Prior counts (e.g. 170 users / 225 events) were lower. Tests are not isolated to a disposable database. This is a test-hygiene issue, not a production data issue.

**Data-semantics inconsistency (VERIFIED):** `notification_events.created_at` is not consistently "insert time". Some rows carry `2026-11-27 18:00` (a scheduled evening window) while others carry the actual insert time (`2026-11-27 06:58:31`). Any report that treats `created_at` as event occurrence time will mis-order events.

---

## 7. External integrations and data provenance

### 7.1 Integration status matrix

| Provider | Documented status | Observed evidence | Assessment |
|---|---|---|---|
| Open-Meteo NWP | Live | Live weather endpoints return data; adapter has in-memory verified cache and staleness flag | **PARTIALLY VERIFIED** (live call path exists; not independently cross-checked against provider) |
| Copernicus Sentinel-2 STAC | Live, authentic NDVI | STAC metadata is real, but NDVI/NDMI are computed from **fixed constants** (`red=0.082`, `nir=0.512`, `swir=0.168`) | **NOT VERIFIED as authentic** — see §8.3 |
| ISRO Bhoonidhi catalog | Catalog live; SAR not implemented | Adapter exposes SAR collections and labels sensors as SAR, but no backscatter processing | **PARTIALLY VERIFIED**; SAR **NOT IMPLEMENTED** |
| Copernicus Sentinel-1 SAR | Not implemented | No processing pipeline found | **NOT IMPLEMENTED** (consistent with `INTEGRATION_STATUS.md`) |
| AGMARKNET / data.gov.in | Partially verified, benchmark fallback | `GET /api/v1/mandi/prices?commodity=Paddy` returned `is_live: false`, `data_status: HISTORICAL_BENCHMARK_REFERENCE`, date `2026-11-15` | **VERIFIED** as a clearly labelled benchmark fallback |
| NASA POWER | Live | Adapter and endpoint exist; prior docs report live values | **PARTIALLY VERIFIED** (endpoint inventory confirmed; live payload not re-inspected in depth) |

### 7.2 Mandi observation (live call)

```json
{
  "status": "SUCCESS",
  "source": "AGMARKNET (Ministry of Agriculture & Farmers Welfare, Govt. of India)",
  "records": [{
    "state": "Tamil Nadu",
    "district": "Thanjavur",
    "market": "Kumbakonam Mandi",
    "commodity": "Paddy (Dhan)",
    "modal_price_per_quintal": 2203.0,
    "arrival_date": "2026-11-15",
    "is_live": false,
    "data_status": "HISTORICAL_BENCHMARK_REFERENCE",
    "status_note": "Live mandi feed requires DATA_GOV_IN_API_KEY..."
  }]
}
```

**VERIFIED:** the fallback is honestly labelled. Live AGMARKNET remains **BLOCKED** on `DATA_GOV_IN_API_KEY`.

### 7.3 Satellite data authenticity — critical finding

Three separate code paths undermine the "no synthetic data" claim:

1. **Hardcoded reflectance in the live STAC path** — `backend/adapters/copernicus_adapter.py` (lines ~134–141):
   ```python
   # Band reflectance sample calculations
   red = 0.082
   nir = 0.512
   swir = 0.168
   ndvi = round((nir - red) / (nir + red), 3)   # always ≈ 0.723
   ndmi = round((nir - swir) / (nir + swir), 3) # always ≈ 0.506
   ```
   The response is labelled `"status": "LIVE_SATELLITE_FOUND"`, `"cloud_mask_applied": True`, with a real scene ID and date. The NDVI/NDMI numbers are **constants, not computed from downloaded pixels**. **VERIFIED by code inspection.**

2. **Cache ignores `field_id`** — `backend/services/raster_processing_service.py` (lines 76–89):
   ```python
   @classmethod
   def get_verified_raster_results(cls, field_id: int = 1):
       if os.path.exists(cls.CACHE_FILE):
           with open(cls.CACHE_FILE, ...) as f:
               return json.load(f)   # returns Field 1 data regardless of field_id
       return cls.process_field_raster(field_id=field_id)
   ```
   `real_raster_results.json` is tracked in Git and describes **Field ID 1** ("North Sector Alpha", scene `S2C_MSIL2A_20261011T045721…`, NDVI 0.3272, 33%). Because the file always exists, **every field** receives Field 1's cached statistics. **VERIFIED by code inspection and `git ls-files`.**

3. **Multi-source service promotes the cache to "Copernicus verified"** — `backend/services/multi_source_satellite_service.py` (lines 45–68) loads the same cache first, sets `cloud_cover_pct` to `0.0` and provenance to ESA Copernicus, then the selection matrix (line 125) prefers it whenever cloud cover ≤ 10%. Since the cached value is 0%, it wins for every field. **VERIFIED by code inspection.**

**Impact:** `/api/v1/satellite/multi-source/{field_id}` and the fallback path of `/api/v1/satellite/health/{field_id}` can return **Field 1's static 2026-10-11 NDVI (33%) for any field**, presented as a live, cloud-masked Copernicus observation. This is the most serious correctness/provenance defect found.

**Related bug:** `/api/v1/satellite/health/{field_id}` does `ndvi = scene.get("crop_health_index", 0.72)`; when the adapter returns `UNAVAILABLE`, the key exists with value `None`, so `interpret_ndvi(None)` compares `None >= 0.75` and raises `TypeError` → HTTP 500. **VERIFIED by code inspection; not exercised live.**

### 7.4 Weather fallback behavior

- `OpenMeteoAdapter.get_forecast` returns `LIVE_SUCCESS` on a 200, otherwise `CACHED_PREVIOUS_OBSERVATION` with `is_live=false`, `is_cached=true`, and an `is_stale` flag after 24 h. **VERIFIED by code inspection.**
- If no live data and no cache exist, it reports unavailable rather than fabricating values. **PARTIALLY VERIFIED.**
- `/api/v1/weather/current` defaults to Chennai coordinates (13.0827, 80.2707) when no coordinates/field are supplied. **VERIFIED.** This is a reasonable default but must be labelled as such in the UI.

---

## 8. FCM push and notification scheduler

### 8.1 Observed backend status

`GET /api/v1/notifications/fcm/status`:

```json
{
  "firebase_admin_sdk_installed": true,
  "is_simulation_mode": true,
  "credentials_configured": false,
  "active_credential_source": "NONE_SIMULATION",
  "http_v1_endpoint": "https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
}
```

`GET /api/v1/notifications/scheduler/status`:

```json
{
  "scheduler_operational": true,
  "cloud_scheduler_operational": false,
  "engine": "InProcessAsyncTimerDaemon",
  "timezone": "Asia/Kolkata",
  "daily_run_target": "06:00 IST",
  "next_daily_run_at": "2026-11-28 06:00:00 IST",
  "deployment_status": "LOCAL_DEVELOPMENT_STANDALONE",
  "cloud_deployment_status": "PENDING_PRODUCTION_INFRASTRUCTURE",
  "fcm_delivery_mode": "SIMULATION_MODE"
}
```

**VERIFIED:** Firebase Admin SDK `6.9.0` is installed; no credentials are configured; the scheduler is an in-process daemon, not a cloud cron.

### 8.2 FCM pipeline status

| Stage | Status | Note |
|---|---|---|
| 1. Device token generation | **VERIFIED** (client code + prior evidence) | `FirebaseMessaging.getInstance().token` in `MainActivity` and `Screen7Activity`. |
| 2. Backend token registration | **VERIFIED** | `POST /api/v1/notifications/devices/register`; `registered_devices` has 3 rows. |
| 3. Notification decision engine | **VERIFIED** | `/notifications/evaluate` + 7 rules; tests pass. |
| 4. Delivery record persistence | **VERIFIED** | `notification_deliveries` has 58 rows. |
| 5. Firebase HTTP v1 remote push | **BLOCKED** | No service-account key. |
| 6. Receipt on a real phone | **BLOCKED** | No physical device; requires Google Play Services. |
| 7. Cloud cron scheduler | **BLOCKED** | In-process daemon only. |

**Contradiction:** `KNOWN_ISSUES.md` labels NOT-01 "RESOLVED & OPERATIONAL", which is true only for the simulation/daemon subset. `INTEGRATION_STATUS.md` is more accurate ("SIMULATION & DAEMON"). Treat the latter as authoritative.

### 8.3 Scheduler observations

- The daemon targets 06:00 IST and reports a heartbeat and next run. **VERIFIED.**
- `last_run_at` was reported as `2026-11-27T18:00:00+05:30` while the current IST time was ~12:29 — i.e. a **future timestamp**. This indicates `last_run_at` is being populated with a scheduled window rather than the actual completion time. **VERIFIED inconsistency.**
- `execution_history_count` was `0` and `recent_executions` was empty even though `last_run_at` was set. **VERIFIED inconsistency.**
- `POST /api/v1/notifications/scheduler/trigger` is **unauthenticated** and evaluates all active users. A direct call did not return 401/403; the client timed out after 10 s, indicating long-running global work was accepted. **VERIFIED** that the endpoint has no auth dependency (code); **PARTIALLY VERIFIED** that it executes the global pass.
- The advisory lock uses `pg_try_advisory_lock` with a constant ID — correct for multi-worker exclusion on one database. **VERIFIED.**
- Quiet hours are enforced in IST. **PARTIALLY VERIFIED** (code + tests; not observed live at 06:00).

---

## 9. Security posture and findings

### 9.1 Verified findings

| # | Finding | Evidence | Severity | Status |
|---|---|---|---|---|
| S-01 | **Unauthenticated global scheduler trigger.** `POST /api/v1/notifications/scheduler/trigger` has no `Depends(get_current_user_strict)` and accepts `force=true`. Any caller can trigger evaluation/FCM work for all users. | `backend/main.py` lines 1527–1536; live call not rejected | High | **VERIFIED** |
| S-02 | **Unauthenticated operational status endpoints.** `/notifications/scheduler/status` and `/notifications/fcm/status` expose infrastructure/credential-mode details without auth. | `backend/main.py` lines 1510–1525 | Medium | **VERIFIED** |
| S-03 | **CORS wildcard with credentials.** `allow_origins=["*"]` + `allow_credentials=True`. Browsers reject this combination, and it signals an unsafe default. | `backend/main.py` lines 63–69 | Medium | **VERIFIED** |
| S-04 | **Hardcoded JWT fallback secret.** `SECRET_KEY = os.getenv("SECRET_KEY", "geopulse_agricultural_intelligence_secret_key_2026")`. If `SECRET_KEY` is unset, tokens are signed with a public constant. | `backend/services/auth_service.py` line 17 | Critical (if env missing) | **VERIFIED** |
| S-05 | **Hardcoded token policy.** `ALGORITHM = "HS256"` and `ACCESS_TOKEN_EXPIRE_SECONDS = 7 days` ignore environment configuration. | `backend/services/auth_service.py` lines 18–19 | Low–Medium | **VERIFIED** |
| S-06 | **Spoofable client IP in rate limiter.** `X-Forwarded-For` is trusted unconditionally, so an attacker can rotate the header to bypass login/registration/forgot-password throttling. | `backend/services/rate_limiter.py` lines 18–25 | Medium | **VERIFIED** |
| S-07 | **Cleartext exceptions in the release network config.** `src/main/res/xml/network_security_config.xml` permits cleartext for `10.0.2.2`, `172.23.176.200`, `127.0.0.1`, `localhost`. | File content | High (release) | **VERIFIED** |
| S-08 | **Release default points at loopback.** `ApiClient.baseUrl` defaults to `DEFAULT_DEV_LOOPBACK = "http://127.0.0.1:8000/"`; `DEFAULT_PRODUCTION_URL` exists but is not the default. | `ApiClient.kt` lines 10–16 | High (release) | **VERIFIED** |
| S-09 | **Forgot-password can falsely report delivery.** If `SMTP_HOST` and `SMTP_USER` are set, the endpoint returns `email_sent: true` even though **no email-sending code exists** anywhere in the backend. | `backend/main.py` lines 176–197; no SMTP client found | Medium (truthfulness) | **VERIFIED** |
| S-10 | **Unauthenticated field weather by ID.** `/api/v1/weather/current` makes auth optional; with `field_id` and no user, it skips the ownership check and returns the field name and field-derived weather. | `backend/main.py` lines 646–690 | Medium (info disclosure) | **VERIFIED** by code |
| S-11 | **Auto-DDL at startup.** `create_all` plus raw `ALTER TABLE` with `except: pass` bypasses Alembic and hides schema failures. | `backend/main.py` lines 44–52 | Low–Medium | **VERIFIED** |
| S-12 | **Tracked `google-services.json`.** Environment-specific Firebase config is versioned. | `git ls-files` | Low | **VERIFIED** |
| S-13 | **SQLite fallback when `DATABASE_URL` unset.** Silent switch to a local file DB. | `backend/database.py` lines 20–22 | Medium (ops) | **VERIFIED** |

### 9.2 What is genuinely good

- PBKDF2-HMAC-SHA256 with 16-byte random salt and 600,000 iterations, with automatic rehash on login. **VERIFIED.**
- `allowBackup="false"` in the manifest. **VERIFIED.**
- Field ownership checks exist on most field-scoped endpoints (anti-IDOR), and dedicated regression tests pass. **VERIFIED** by tests; exceptions noted in S-10.
- Password hashes are never logged. **PARTIALLY VERIFIED** (spot check of `main.py`).
- No raw SQL string interpolation with user input was found; the only `text(f"...")` usages interpolate a constant advisory-lock ID. **VERIFIED.**

### 9.3 Documentation contradiction — SEC-02

`KNOWN_ISSUES.md` states SEC-02 is **RESOLVED** because `src/main` "strictly enforces HTTPS" and loopbacks were moved to `src/debug`. In reality:

- `app/src/debug/res/xml/network_security_config.xml` **does exist** (good).
- But `app/src/main/res/xml/network_security_config.xml` **also still whitelists** `10.0.2.2`, `172.23.176.200`, `127.0.0.1`, and `localhost` for cleartext.

**Status: VERIFIED CONTRADICTION.** SEC-02 is not fully resolved.

---

## 10. Test evidence — executed vs. cached

### 10.1 Backend (executed this inspection)

All backend suites were run with the project virtualenv against the local PostgreSQL instance.

| Suite | Result | Notes |
|---|---|---|
| `test_scientific_rigor.py`, `test_notification_audit.py`, `test_weather_accuracy_audit.py`, `test_fcm_notifications.py`, `test_production_delivery_closure.py` | **67/67 passed** (`Ran 67 tests … OK`) | Includes 7 tests from the **untracked** `test_production_delivery_closure.py`. Committed baseline alone would be 60. |
| `test_final_release_security.py`, `test_field_security_regression.py` | **11/11 passed** | Security/ownership regression. |
| `test_api.py` | **24/24 domain checks passed** | Endpoint-level checks. |
| `test_multi_user_isolation.py` | **all checks passed** | Cross-tenant isolation. |
| `test_empty_and_multi_field_state.py` | **all 5 phases passed** | Empty/multi-field UI/API state. |
| `test_bhoonidhi_auth.py` | **not executed** | **NOT VERIFIED** in this inspection. |

**PowerShell note:** the shell reported exit code 1 for one combined run because `cryptography` emitted a 32-bit/64-bit warning on stderr; unittest itself reported `OK`. This is an environment warning, not a test failure.

**Do not sum these into a single "grand total"** as if they were disjoint coverage: several suites exercise the same endpoints from different angles. Report them per suite.

**Side effect:** these tests inserted users/fields/notifications into the live dev database (counts in §6.2 reflect the post-test state).

### 10.2 Android unit tests (executed this inspection)

Command: `gradlew testDebugUnitTest --rerun-tasks`

- **BUILD SUCCESSFUL**
- **25/25 tasks executed** (not cached/UP-TO-DATE)
- **28/28 tests passed**

| Test class | Tests |
|---|---:|
| `DraggableBottomDockGestureTest` | 9 |
| `ExampleUnitTest` | 1 |
| `LocalizationUnitTest` | 5 |
| `NavigationAndGeospatialUnitTest` | 7 |
| `SecurityAndFieldIntegrityTest` | 6 |
| **Total** | **28** |

**VERIFIED.** Earlier runs were `UP-TO-DATE`; the `--rerun-tasks` run is the evidence that counts.

### 10.3 What was NOT executed

| Item | Status |
|---|---|
| `connectedAndroidTest` / instrumented tests | **NOT VERIFIED** — only `ExampleInstrumentedTest.kt` exists; not run. |
| `assembleRelease` on current `HEAD` | **NOT VERIFIED** — the on-disk APK predates `HEAD`. |
| Physical-device test matrix | **NOT VERIFIED / CONTRADICTED** — no physical device attached. |
| Live FCM receipt on a device | **BLOCKED** — no credentials, no physical device. |
| Cloud scheduler execution | **BLOCKED** — not deployed. |
| Production HTTPS/TLS, backups, secret rotation | **BLOCKED / NOT VERIFIED** — no production environment. |
| Full offline-mode UX | **NOT VERIFIED** — no Room cache; only empty-state fallbacks found. |

---

## 11. Documentation consistency audit

Prior handover docs were treated as **claims**, not facts. Findings:

| Document | Claim | Reality | Verdict |
|---|---|---|---|
| `TESTING_STATUS.md` | "Physical Hardware Acceptance Test … IFP ARM64 (API 26) & Droidlogic ohm (API 30) … 10/10 PASS" | `adb devices` shows only `emulator-5554`. The authoritative integrity report says "No physical phone was connected or claimed." | **CONTRADICTED** |
| `docs/geopulse_rc1_physical_device_acceptance_report.md` | "ACCEPTANCE PASS (RC-1 VERIFIED ON PHYSICAL HARDWARE)", device `172.23.48.239:5555`, user `murugesan_physical@geopulse.com` | No such device is attached now; no re-runnable evidence. Later integrity report explicitly disclaims physical hardware. | **NOT VERIFIED / CONTRADICTED** |
| `docs/geopulse_final_release_integrity_verification_report.md` | "All dynamic testing was performed on `emulator-5554`… No physical phone was connected or claimed"; FCM stages 5–7 pending | Consistent with current environment. | **VERIFIED** (and authoritative) |
| `KNOWN_ISSUES.md` SEC-02 | Loopbacks moved to `src/debug`; `src/main` strictly HTTPS | `src/main` still whitelists 4 cleartext hosts. | **FALSE / CONTRADICTED** |
| `KNOWN_ISSUES.md` NOT-01 | FCM "RESOLVED & OPERATIONAL" | Simulation mode only; no credentials. | **OVERSTATED** |
| `KNOWN_ISSUES.md` SEC-04 | Forgot-password "never fabricates delivery" | Returns `email_sent: true` when SMTP env vars exist, with no sending code. | **PARTIALLY FALSE** |
| `INTEGRATION_STATUS.md` | Sentinel-1 SAR "NOT IMPLEMENTED"; AGMARKNET "PARTIALLY VERIFIED"; FCM "SIMULATION & DAEMON" | Matches code and live responses. | **VERIFIED / accurate** |
| `PROJECT_MASTER_CONTEXT.md` | Claims ingestion of "EOS-04 SAR" and SAR-based soil moisture | No SAR processing pipeline; only catalog entries and labels. | **OVERSTATED** |
| `PROJECT_MASTER_CONTEXT.md` | "No hardcoded mock responses or synthetic fallback values masquerading as real telemetry" | Copernicus adapter uses hardcoded reflectance constants and labels them live. | **FALSE for satellite path** |
| `project-context/RC1_BASELINE_RECORD.md` | Referenced as a baseline record | File does not exist. | **MISSING** |

**Bottom line:** `INTEGRATION_STATUS.md` and `docs/geopulse_final_release_integrity_verification_report.md` are the most reliable documents. `TESTING_STATUS.md`, `KNOWN_ISSUES.md`, and the physical-device acceptance report contain claims that are contradicted by direct evidence.

---

## 12. Known limitations and blocked items

| Limitation | Impact | Status |
|---|---|---|
| No public cloud deployment | App cannot reach a production API; default is loopback/LAN. | **BLOCKED** |
| No production HTTPS/TLS | Release traffic would be cleartext to dev hosts. | **BLOCKED** |
| No Firebase service-account key | Remote push cannot be sent; simulation only. | **BLOCKED** |
| No cloud scheduler / worker | Notifications depend on a single in-process daemon; no HA. | **BLOCKED** |
| No SMTP configuration and no email code | Password reset cannot deliver email. | **BLOCKED** |
| No physical-device acceptance for current build | Real-device behavior, battery, OEM skins, Play Services untested. | **NOT VERIFIED** |
| Sentinel-1 SAR processing absent | All-weather radar claims are unsupported. | **NOT IMPLEMENTED** |
| AGMARKNET live feed blocked | Only benchmark fallback; `is_live: false`. | **BLOCKED** (API key) |
| Limited offline persistence | No domain database; offline = empty/placeholder states. | **VERIFIED limitation** |
| Production DB backups/restore not verified | `backend/backups/` contains only `test_restore_verify.db` (SQLite, dated 2026-11-19). | **NOT VERIFIED** |
| Secrets management not verified | `.env` + `keystore.properties` on disk; no vault/rotation process. | **NOT VERIFIED** |
| 32-bit Python virtualenv | `cryptography` warns it is significantly slower; risk for production. | **VERIFIED** environment issue |

---

## 13. Consolidated bug and inconsistency list

Ordered by severity.

### High

1. **Satellite NDVI is hardcoded** in the live STAC path (`copernicus_adapter.py` lines 134–141). Real scene metadata is paired with constant NDVI/NDMI values labelled `LIVE_SATELLITE_FOUND`. **VERIFIED.**
2. **Cached raster ignores `field_id`** (`raster_processing_service.py` lines 76–89), so every field can receive Field 1's statistics. **VERIFIED.**
3. **Multi-source service promotes the cache to "Copernicus verified" with 0% cloud**, guaranteeing it wins selection (`multi_source_satellite_service.py` lines 45–68, 125). **VERIFIED.**
4. **Unauthenticated global scheduler trigger** (S-01). **VERIFIED.**
5. **Hardcoded JWT fallback secret** (S-04). **VERIFIED.**
6. **Release network config still permits cleartext to dev hosts** (S-07) and defaults to loopback (S-08). **VERIFIED.**
7. **Release APK does not include `HEAD`** (§3.2). **VERIFIED.**

### Medium

8. **`/satellite/health/{field_id}` 500s when the scene is unavailable** because `interpret_ndvi(None)` compares `None`. **VERIFIED by code.**
9. **Forgot-password falsely reports `email_sent: true`** when SMTP env vars are set, with no sender implementation (S-09). **VERIFIED.**
10. **Rate limiter trusts `X-Forwarded-For`** (S-06). **VERIFIED.**
11. **Unauthenticated field weather by ID** (S-10). **VERIFIED.**
12. **CORS wildcard + credentials** (S-03). **VERIFIED.**
13. **`last_run_at` is a future/scheduled timestamp**, and execution history is empty (scheduler). **VERIFIED.**
14. **`notification_events.created_at` mixes scheduled and actual timestamps.** **VERIFIED.**
15. **Tests mutate the development database.** **VERIFIED.**

### Low / hygiene

16. Startup `create_all` + raw `ALTER TABLE` with bare `except: pass` (S-11). **VERIFIED.**
17. SQLite fallback when `DATABASE_URL` is unset (S-13). **VERIFIED.**
18. Tracked `google-services.json` (S-12). **VERIFIED.**
19. `RC1_BASELINE_RECORD.md` referenced but missing. **VERIFIED.**
20. 32-bit Python virtualenv. **VERIFIED.**
21. `JAVA_HOME` not set in the shell; `apksigner` needs manual configuration. **VERIFIED.**

---

## 14. Uncommitted work (preserved, not altered)

| File | State | Assessment |
|---|---|---|
| `backend/main.py` | Modified | Adds/updates FCM status endpoint and scheduler wiring; contains S-01/S-02 and the forgot-password issue. |
| `backend/services/fcm_service.py` | Modified | Simulation/live credential detection. |
| `backend/services/notification_scheduler.py` | Modified | IST quiet hours, advisory lock, status reporting. |
| `backend/test_production_delivery_closure.py` | Untracked | 7 tests, all passing; part of the 67-test run. |

**VERIFIED.** These were not committed, reverted, or edited during this inspection. Any future commit should separate the test file from the production-code changes so the diff is reviewable.

---

## 15. Prioritized next-step plan

### P0 — Correctness and truthfulness (do first)

1. **Remove or gate the hardcoded satellite values.** Either download and process the actual COG bands, or return `UNAVAILABLE` / `METADATA_ONLY` and never label constant NDVI as live. Update the UI to distinguish metadata from measured indices.
2. **Make the raster cache field-aware.** Key `real_raster_results.json` by `field_id`, or refuse to serve it for a different field. Add a test that requests two different fields and asserts different scene/field identity.
3. **Stop the multi-source service from assigning 0% cloud and ESA provenance to cached data.** Use the cache's real field ID and scene date, and label it `CACHED`.
4. **Fix `/satellite/health/{field_id}` for `None`** — return a 503/`UNAVAILABLE` payload instead of crashing.
5. **Reconcile documentation with reality:** correct `TESTING_STATUS.md` physical-device claims, `KNOWN_ISSUES.md` SEC-02/NOT-01/SEC-04, and `PROJECT_MASTER_CONTEXT.md` SAR wording. Mark the physical-device acceptance report as unverified unless re-run.

### P1 — Security hardening

6. Add authentication + role checks to `POST /notifications/scheduler/trigger` and the status endpoints; or bind them to an internal admin key and document it.
7. Remove the hardcoded `SECRET_KEY` fallback: fail startup if `SECRET_KEY` is missing in non-dev environments; make `ALGORITHM`/expiry configurable.
8. Fix `X-Forwarded-For` handling: only trust it behind a configured proxy allowlist.
9. Make `src/main` network config HTTPS-only; keep loopbacks exclusively in `src/debug`.
10. Make the release build default to `DEFAULT_PRODUCTION_URL` (or fail fast if unset), not loopback.
11. Remove or implement the email sender; never return `email_sent: true` without a send attempt and result.
12. Add ownership enforcement to `/weather/current` when `field_id` is supplied, even for anonymous callers (or require auth for `field_id`).

### P2 — Release engineering

13. Rebuild `assembleRelease` from `HEAD` after the fixes, re-run `apksigner`, record the new SHA-256, and state clearly which commit it corresponds to.
14. Install the **release** APK on the emulator (or a physical device) and re-run the acceptance gates against that artifact, not a debug build.
15. Add a CI check that the APK checksum and commit SHA are recorded together.

### P3 — Infrastructure (blocked externally)

16. Provision a Firebase service account, enable FCM HTTP v1, and verify stages 5–7 on a real device.
17. Deploy the backend behind HTTPS with a managed database, backups, and secret storage; replace the in-process scheduler with a durable cloud cron/worker.
18. Configure SMTP and a real password-reset flow, or remove the reset promise from the UI.
19. Obtain `DATA_GOV_IN_API_KEY` for live AGMARKNET, or keep the benchmark fallback clearly labelled.

### P4 — Quality

20. Isolate backend tests to a disposable database (or transactional rollback) so the dev DB is not mutated.
21. Add instrumented/UI tests for the 32-activity navigation graph and offline states.
22. Fix `notification_events.created_at` semantics (separate `scheduled_for` from `created_at`).
23. Fix scheduler status fields (`last_run_at`, execution history) so they reflect actual completions.
24. Add a test that asserts no hardcoded reflectance constants exist in live satellite paths.

---

## 16. Inspection method and reproducibility notes

- Git facts were read with `git status`, `git log`, `git cat-file -p`, `git rev-parse`, and `git ls-files`.
- APK hashes were computed on the preserved and current artifacts; signatures were read with Android SDK `apksigner` (build-tools 36.0.0) after setting `JAVA_HOME` to Android Studio's JBR.
- Backend tests were executed with `backend\venv\Scripts\python.exe -m unittest …`.
- Android tests were executed with `gradlew testDebugUnitTest --rerun-tasks`.
- Live DB counts and Alembic version were read via SQLAlchemy against the configured PostgreSQL.
- Runtime API observations came from `http://127.0.0.1:8000`.
- Device state came from `adb devices -l` and `adb shell dumpsys package com.geopulse.app`.

**No files other than this report were created or modified.** The frozen tag, preserved APK, branch, and uncommitted work remain untouched.

---

*End of report.*
