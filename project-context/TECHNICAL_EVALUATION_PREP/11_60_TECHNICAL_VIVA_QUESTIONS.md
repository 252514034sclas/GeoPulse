# 11 — 60 Technical Evaluation Viva Questions & Answers

> **How to use this guide:** Each of the 12 evaluation domains contains **5 high-probability questions (60 total)** structured with a 20–30 second spoken answer, technical depth, exact GeoPulse file/symbol reference, likely follow-up, and mistake to avoid.

---

## Domain 1 — Project Overview (Q1–Q5)

### Q1. What problem does GeoPulse solve that existing farm apps miss?
- **20s Answer:** Existing apps either show raw weather numbers without field-specific water volume, invent fake satellite readings during cloudy monsoons, or blindly accept buildings as farmland. GeoPulse solves all three by combining field-scale FAO-56 physics, honest multi-tier fallbacks with explicit provenance tags, and mandatory building detection across Android and Web.
- **Technical Depth:** Centralizes `LandValidationService` (OSM + WorldCover + Sentinel-2), `UnifiedIntelligenceService` (`InformationType` taxonomy + confidence capping), and FAO-56 water/spray/NPK calculations inside a shared FastAPI backend.
- **Ref:** `backend/services/unified_intelligence_service.py`, `backend/services/land_validation_service.py`.
- **Follow-up:** Why target both Android and Web?
- **Mistake to avoid:** Saying "we solved farmer yield with AI prediction"; clarify we provide calibrated benchmark scenario ranges (`ICAR/TNAU`), not guaranteed yields.

### Q2. Who are the primary users and what does the day-to-day workflow look like?
- **20s Answer:** Smallholder farmers and farm managers, especially in South India/Tamil Nadu (`EN` & `தமிழ்` UI). They mark their field polygon once, check whether soil needs water or if wind/rain blocks spraying today, view clear-sky satellite crop vigor, check mandi price guidance, and log soil/field checks directly on mobile or browser.
- **Technical Depth:** Zero-field accounts start with guided inline onboarding; active farms center around `DashboardPage.tsx` (Web) and `Screen7Activity` (`PremiumHomeScreen` on Android).
- **Ref:** `web/src/pages/DashboardPage.tsx`, `app/src/main/java/com/geopulse/app/ui/premium/PremiumComponents.kt`.
- **Follow-up:** How does a farmer with zero technical literacy understand `NDVI` or `ETc`?
- **Mistake to avoid:** Showing developer jargon like "FastAPI", "PostgreSQL", or raw enum strings in farmer UI—we explicitly stripped technical jargon from farmer screens.

### Q3. Why build bilingual English & Tamil support from day one?
- **20s Answer:** Agronomic advice fails if farmers cannot read chemical drift warnings or irrigation timing in their working language. Both Web (`AuthContext.t`) and Android (`GeoLanguageManager` + backend `title_en/title_ta`, `verdict/verdict_ta`, `farmer_message/farmer_message_ta`) localize weather, spray hazards, land rejection warnings, and push notifications natively.
- **Technical Depth:** Notification events store both `title_en`/`title_ta` and `message_en`/`message_ta` in `NotificationEventModel`; `evaluate_spray_safety` and `LandValidationService` emit dual-language strings cleanly.
- **Ref:** `backend/models.py`, `app/src/main/java/com/geopulse/app/util/GeoLanguageManager.kt`, `web/src/context/AuthContext.tsx`.
- **Follow-up:** Are 100% of Android secondary screens localized?
- **Mistake to avoid:** Saying yes blindly—honestly admit a few secondary Compose modules (`PestAdvisoryModule`, `FarmBudgetModule`, etc.) remain English-only while core dashboard/weather/land validation/alerts are bilingual.

### Q4. How does GeoPulse operate without paid API keys?
- **20s Answer:** Core workflows rely entirely on open-access scientific infrastructure: Open-Meteo NWP (`CC-BY 4.0`), NASA POWER solar climatology, Microsoft Planetary Computer STAC for Copernicus Sentinel-2 and ESA WorldCover 10m, MapLibre GL + Esri/OSM basemaps, and PostgreSQL/SQLite. Paid/credentialed services (FCM, AGMARKNET, Bhoonidhi ZIP orders, SMTP) degrade gracefully with explicit status notices.
- **Technical Depth:** `ProviderHealthMonitor` separates `NOT_CONFIGURED` from `HEALTHY`; `AgmarknetAdapter` and `email_service.py` check key presence before calling upstreams.
- **Ref:** `backend/services/provider_registry.py`, `backend/services/provider_health_monitor.py`.
- **Follow-up:** What happens if Esri tiles or Overpass rate-limit?
- **Mistake to avoid:** Claiming `AGMARKNET`, `IMD`, or `Bhoonidhi LISS-III` downloads run live without keys/accounts.

### Q5. What is the single biggest differentiator in your architecture?
- **20s Answer:** **No fabricated data and no client duplication.** Every satellite check, land validation, irrigation volume, and weather metric originates from one backend scientific pipeline that explicitly separates direct measurements from model estimates and blocks built-up parcels before farm logic ever runs.
- **Technical Depth:** Backed by the 8-state `InformationType` enum (`MEASURED`, `OBSERVED`, `PROVIDER_FORECAST`, `MODEL_ESTIMATED`, `AI_INFERRED`, `HISTORICAL`, `USER_REPORTED`, `UNKNOWN`) and `_enforce_parcel_validation`.
- **Ref:** `backend/services/unified_intelligence_service.py:43-51`, `backend/main.py:457-497`.
- **Follow-up:** Can a farmer bypass validation via raw HTTP POST?
- **Mistake to avoid:** Forgetting `POST /api/v1/fields` and `PUT /api/v1/fields/{id}` also enforce `_enforce_parcel_validation`.

---

## Domain 2 — Architecture (Q6–Q10)

### Q6. Why did you choose FastAPI instead of Django or Node/Express?
- **20s Answer:** FastAPI gives async I/O performance (`async` background scheduler + concurrency) inside Python, which natively runs our scientific stack—`shapely`, `numpy`, `tifffile`, `pyproj`—without spawning separate Node-to-Python microservices. Plus Pydantic schemas enforce strict input/output typing automatically.
- **Technical Depth:** FastAPI dependency injection (`Depends(get_db)`, `Depends(get_current_user_strict)`) ensures clean auth/session lifecycle across all 80 routes cleanly.
- **Ref:** `backend/main.py`, `backend/requirements.txt`.
- **Follow-up:** How would you scale FastAPI across multiple worker processes?
- **Mistake to avoid:** Saying "Python asyncio makes CPU-bound raster math faster"—CPU raster math uses synchronous `numpy`/`tifffile` inside threads/workers; asyncio helps concurrent network I/O and the scheduler heartbeat.

### Q7. How do Android and Web share the backend cleanly?
- **20s Answer:** Neither Kotlin nor React contains agricultural formulas, thresholds, or building detection logic. Android (Retrofit 2) and Web (Axios + TanStack Query) both authenticate with the exact same `/api/v1/auth/*` JWT endpoints and consume the exact same `/api/v1/fields/*`, `/intelligence/*`, and `/satellite/*` JSON contracts.
- **Technical Depth:** Client responsibilities are strictly UI rendering, MapLibre basemap display, JWT persistence, and localized unit formatting; the backend is the single source of truth.
- **Ref:** `app/src/main/java/com/geopulse/app/network/GeoPulseApiService.kt`, `web/src/api/client.ts`.
- **Follow-up:** Could one client display stale data while another updates a field?
- **Mistake to avoid:** Claiming Android and Web sync real-time over WebSockets—both use pull/refetch HTTP REST (plus FCM push on Android).

### Q8. Explain the lifecycle of background jobs in GeoPulse.
- **20s Answer:** On FastAPI startup, `notification_scheduler.start()` spawns an `asyncio` loop checking every 30s (`Asia/Kolkata` IST) to run the daily `06:00 IST` evaluation across all farmers and active fields, protected by a PostgreSQL advisory lock so duplicate workers don't double-send alerts.
- **Technical Depth:** Tracks `_last_daily_run_date` and inspects the latest `NotificationEventModel` timestamp in PostgreSQL on server restart so crashes don't re-spam farmers the same morning.
- **Ref:** `backend/services/notification_scheduler.py:381-607`.
- **Follow-up:** What if notifications fire during sleeping hours?
- **Mistake to avoid:** Saying we use Celery + Redis—GeoPulse intentionally uses a lightweight in-process `asyncio` scheduler + PostgreSQL advisory locks (`pg_try_advisory_lock`).

### Q9. How does reverse proxying work in development vs production for Web?
- **20s Answer:** Locally, Vite dev server (`:5173`) proxies `/api` and `/health` requests transparently to Uvicorn (`:8000`). In production, `web/nginx.conf` serves static compiled `dist/` files, sets security headers, caches hashed JS/CSS for 1 year, proxies `/api/` and `/health` to FastAPI, and falls back unknown routes to `/index.html` for React Router.
- **Technical Depth:** Prevents browser preflight CORS issues when deployed on the same origin; explicit origins remain configurable via `CORS_ALLOWED_ORIGINS`.
- **Ref:** `web/vite.config.ts`, `web/nginx.conf`, `backend/main.py:86-100`.
- **Follow-up:** Have you deployed this with Docker?
- **Mistake to avoid:** Claiming `Dockerfile` or `docker-compose.yml` exists—state honestly that `web/nginx.conf` exists cleanly while Dockerfiles are not yet authored.

### Q10. Why store WKT strings in PostgreSQL and convert to GeoJSON on demand instead of PostGIS?
- **20s Answer:** Keeping geometry as standard WKT `Text` + computing Shapely projections (`latlon_to_utm`, geodesic area, `wkt_to_geojson`) in Python avoids mandatory PostGIS OS-extension installation on Windows developer machines and keeps CI SQLite-compatible, while remaining lossless and trivially migratable to PostGIS `GEOMETRY(Polygon, 4326)` later.
- **Technical Depth:** `GeospatialEngine.parse_polygon` accepts both WKT and GeoJSON inputs, `get_fields_geojson` converts WKT -> GeoJSON via `shapely.geometry.mapping` (explicitly emitting `"geometry": null` when absent).
- **Ref:** `backend/services/geospatial_engine.py`, `backend/main.py:127-143, 612-663`.
- **Follow-up:** What happens when scaling spatial queries to 1,000,000+ fields?
- **Mistake to avoid:** Pretending Python loop `poly.contains(point)` scales to millions of rows—acknowledge PostGIS `GIST` indexing is the natural scale upgrade.

---

## Domain 3 — Android Development (Q11–Q15)

### Q11. Walk through Android navigation and why `Screen7Activity` is central.
- **20s Answer:** App launches through `MainActivity` (deep-link sanitizer) -> `SplashActivity` -> Auth/Onboarding -> `Screen7Activity`. `Screen7Activity` hosts a 4-tab Jetpack Compose `HorizontalPager` (`Home`, `GIS Map`, `Advisory`, `Settings/Profile`) with a custom gesture `DraggableBottomDock`, while deep details launch `Screen11Activity`..`Screen30Activity`.
- **Technical Depth:** All 20 detail screens delegate cleanly to shared domain composables inside `GeoDetailScreenContent(...)` (`GeoComponents.kt`), avoiding massive boilerplate across 20 separate layouts.
- **Ref:** `app/src/main/java/com/geopulse/app/MainActivity.kt`, `Screen7Activity.kt`, `GeoComponents.kt`.
- **Follow-up:** Do all 31 Manifest activities have active navigation entry points?
- **Mistake to avoid:** Hiding dead/legacy screens—state candidly that `Screen8`, `Screen9`, and `Screen23` currently have no in-app UI callers (`Screen8`/`9` duplicate `Screen7` tabs), though all remain registered cleanly.

### Q12. How does Android prevent network calls from crashing the UI offline?
- **20s Answer:** Every Retrofit call executes inside `GeoPulseRepository` on `Dispatchers.IO` wrapped cleanly in `try/catch`. Offline failures never crash or silently invent valid fields—for example, `validateLandPolygon` returns `status = "UNAVAILABLE"` with `canRegister = false`, and `getSatelliteHealth` returns `ndviValue = null`.
- **Technical Depth:** `createValidatedDrawnField` returns a Kotlin sealed class `FieldCreateOutcome` (`Success`, `ValidationRejected`, `Error`), explicitly parsing FastAPI HTTP `422` validation JSON so built-up rejections surface the exact server reason.
- **Ref:** `app/src/main/java/com/geopulse/app/network/GeoPulseRepository.kt`, `NetworkModels.kt`.
- **Follow-up:** Notice any subtle offline fallback quirk in `GeoPulseRepository`?
- **Mistake to avoid:** Overlooking `getSatelliteMoisture`'s `52.0` (`MODEL_ESTIMATED` / `VERY_LOW`) offline default—acknowledge it honestly alongside `getIrrigationRecommendation`'s `INSPECT_SOIL_FIRST`.

### Q13. How does `UserSession` manage authentication and multi-field switching?
- **20s Answer:** `UserSession` stores the JWT, user metadata, `selected_field_id`, and `owned_field_ids` in private `SharedPreferences`. When `ApiClient` makes a request, an OkHttp interceptor automatically injects the `Bearer` header, and `resolveSelectedField()` validates that `selected_field_id` still belongs to the signed-in farmer.
- **Technical Depth:** On `Screen7Activity` logout, the app unregisters the device FCM token first (`unregisterDeviceWithBackend`) before clearing local preferences (`clearSession`) and returning to `LoginActivity`.
- **Ref:** `app/src/main/java/com/geopulse/app/network/UserSession.kt`, `ApiClient.kt`.
- **Follow-up:** How is the JWT stored at rest on Android? Is it hardware-encrypted?
- **Mistake to avoid:** Claiming `EncryptedSharedPreferences`—be honest: it uses `Context.MODE_PRIVATE` `SharedPreferences` (OS app-sandbox protected, `allowBackup="false"`), and migrating to Jetpack Security `EncryptedSharedPreferences` is a straightforward hardening step.

### Q14. How do deep links from push notifications stay secure against intent spoofing?
- **20s Answer:** Only `MainActivity` is `exported="true"` in `AndroidManifest.xml`; `Screen7..30` are non-exported. When a notification intent arrives, `MainActivity` validates `TARGET_SCREEN` against a strict 27-entry `ALLOWED_DESTINATIONS` allowlist, requires active login for protected screens, verifies `FIELD_ID` ownership, and runs `sanitizeIntentExtras` to strip injected `token`/`auth_token`/`password` extras.
- **Technical Depth:** Verified by dedicated JVM unit tests in `SecurityAndFieldIntegrityTest.kt`.
- **Ref:** `app/src/main/java/com/geopulse/app/MainActivity.kt`, `SecurityAndFieldIntegrityTest.kt`.
- **Follow-up:** What if `NotificationPreferences` or an alert links to `Screen10`?
- **Mistake to avoid:** Overlooking that `Screen10Activity`'s logout dialog lacks `clearSession()`, whereas `Screen7Activity` implements full cleanup.

### Q15. How did you embed MapLibre Native cleanly inside Jetpack Compose?
- **20s Answer:** Using Compose `AndroidView` wrapping MapLibre `MapView` with `LifecycleEventObserver` forwarding `onStart`/`onResume`/`onPause`/`onStop`/`onDestroy`, configuring 5 selectable tile styles (`MapConfig.kt`), disabling horizontal `HorizontalPager` swipe on Tab 1 so map dragging doesn't switch tabs unintentionally.
- **Technical Depth:** Stores polygon vertex clicks into Compose `mutableStateListOf<LatLng>`, converts to WKT via `GeospatialMath.latLngListToWkt`, and renders GeoJSON sources/layers seamlessly.
- **Ref:** `InteractiveSatelliteFarmMap.kt`, `MapLibreGisMap.kt`, `MapConfig.kt`.
- **Follow-up:** Why disable horizontal pager swiping on the map tab?
- **Mistake to avoid:** Forgetting that touch-panning a GIS map conflicts directly with `HorizontalPager` swipe gestures unless `userScrollEnabled = false` on the map tab!

---

## Domain 4 — Web Development (Q16–Q20)

### Q16. Why choose React + TypeScript + TanStack Query + Vite for GeoPulse Web?
- **20s Answer:** Farmers use budget Android phones over slow rural networks. TanStack Query handles API caching, stale notices, automatic retries, and offline awareness (`onlineManager`); TypeScript enforces API schema safety; Vite splits large vendor libraries (`vendor-maplibre` `1.05 MB` JS) into lazy chunks so the Dashboard loads fast without downloading maps upfront.
- **Technical Depth:** Routes (`/dashboard`, `/fields`, `/weather`, etc.) use `React.lazy` inside `<Suspense>`; `MapLibre` CSS is imported only inside `FieldMapLibre.tsx` rather than `index.css`.
- **Ref:** `web/src/App.tsx`, `web/vite.config.ts`, `web/src/components/FieldMapLibre.tsx`.
- **Follow-up:** How do you prevent expired JWTs from leaving users stuck in broken UI?
- **Mistake to avoid:** Guessing Axios reloads the page directly—point to `apiClient`'s `401` interceptor emitting `"geopulse:unauthorized"`, caught by `AuthContext` to clear state and route to `/login`.

### Q17. Explain why Web Map `Hybrid` mode had an issue earlier and how you fixed it.
- **20s Answer:** Initially Web MapLibre only offered `Satellite` and `Road Map` (`osm`), and changing styles via `setStyle` wiped out our GeoJSON field polygon layer because `isStyleLoaded()` returns `false` while raster tiles are still streaming. We added a 3-layer `HYBRID_STYLE` (`World_Imagery` + `World_Transportation` + `World_Boundaries_and_Places`) and synced GeoJSON layers on `load`, `style.load`, and `map.getStyle()` using live React refs.
- **Technical Depth:** Tested in headless Chromium confirming HTTP `200` across all 3 tile sources and persistent green field polygons on every toggle.
- **Ref:** `web/src/components/FieldMapLibre.tsx`.
- **Follow-up:** How does map interaction work smoothly on a 320px smartphone touch screen?
- **Mistake to avoid:** Assuming pinch/drag works automatically during corner drawing—explain our dedicated `Marking Corners` vs `Pan & Zoom Only` toggle and external zoom toolbar (`FieldMapLibre.tsx`).

### Q18. How did you make GeoPulse Web mobile-first instead of just shrinking a desktop layout?
- **20s Answer:** Below `1024px`, we hide the desktop sidebar and show a safe-area-padded fixed 5-item bottom navigation bar (`Home`, `My Fields`, `Advice`, `Weather`, `Alerts`), move the active-field selector onto a full-width second header row so narrow `320px` screens never overlap buttons, replace dense tables (`NutritionMarketPage`) with mobile stacked cards, and show chart readout pills so nothing requires mouse hover.
- **Technical Depth:** Verified zero horizontal overflow (`scrollWidth <= innerWidth`) across all 9 tested viewports from `320×640` up to `1920×1080`.
- **Ref:** `web/src/components/Layout.tsx`, `web/src/pages/NutritionMarketPage.tsx`, `SatelliteYieldPage.tsx`.
- **Follow-up:** Why keep 5 items in the bottom bar when desktop has 7?
- **Mistake to avoid:** Trying to cram 7 tabs into 320px width (`45px` each!)—we kept the 5 daily tasks on bottom bar and placed `Market` & `Profile` cleanly inside the top-left drawer menu.

### Q19. Why did we strip technical terms like "FastAPI", "PostgreSQL", and "FAO-56 Psychrometrics" from the Web UI?
- **20s Answer:** Farmers ask *"Does my paddy need water today and is spraying safe?"*—not *"What database and psychrometric equations run on your server?"* Putting software stacks on the login hero or dashboard confuses non-technical farmers, delays urgent actions, and belongs strictly in developer documentation.
- **Technical Depth:** Replaced software marketing cards with direct 2-step zero-field onboarding (`DashboardPage.tsx`), urgent spray/alert banners first, plain `InfoBadge` reliability labels (`"Calculated estimate"`, `"Weather forecast"`, `"Measured"`), and plain farming actions.
- **Ref:** `web/src/pages/AuthPages.tsx`, `web/src/components/InfoBadge.tsx`, `web/src/pages/DashboardPage.tsx`.
- **Follow-up:** How do we still verify no banned developer jargon leaks into the production JS build?
- **Mistake to avoid:** Only checking manually—mention our bundle grep check across `web/dist/assets/*.js` and Vitest assertions.

### Q20. Does GeoPulse Web support closed-browser background push notifications like Android?
- **20s Answer:** **No, not yet.** Currently `NotificationsPage` integrates the Web `Notification` API for foreground desktop/browser alerts during rule checks (`POST /notifications/evaluate`), and explicitly discloses in the UI that closed-screen background push requires the Android app. Full Web Push requires a Service Worker (`sw.js`) and backend `VAPID` key storage/dispatch.
- **Technical Depth:** Preferences (`quiet_hours`, category toggles) and the full `notification_events` feed share cleanly with Android through PostgreSQL.
- **Ref:** `web/src/pages/NotificationsSettingsPages.tsx:101-176`.
- **Follow-up:** How would you implement VAPID Web Push cleanly using the existing backend?
- **Mistake to avoid:** Claiming Web already sends background push notifications via FCM.

---

## Domain 5 — Backend Engineering (Q21–Q25)

### Q21. How is request validation and error serialization structured across FastAPI?
- **20s Answer:** All JSON bodies/responses validate automatically via Pydantic v2 models (`schemas.py`, `from_attributes=True`). Explicit domain checks raise structured `HTTPException`s (`400` bad input/token, `401` unauthenticated, `403` IDOR/admin, `404` missing parcel, `422` structured land-validation rejection, `429` rate limit, `503` unavailable history).
- **Technical Depth:** On `422 LAND_<STATUS>`, FastAPI emits `{detail: {code, message, validation}}` so both Android (`Gson`) and Web (`extractLandValidation`) render rich bilingual rejection evidence rather than raw string errors.
- **Ref:** `backend/schemas.py`, `backend/main.py:489-497`.
- **Follow-up:** Does `models.Base.metadata.create_all` conflict with Alembic?
- **Mistake to avoid:** Saying Alembic is optional—explain `create_all` creates new tables from scratch while Alembic handles schema evolution (altering `fields` columns on existing live DBs).

### Q22. Explain `POST /api/v1/auth/forgot-password` and why it never claims an email was sent blindly.
- **20s Answer:** If `SMTP_HOST`/`SMTP_USER` aren't configured (`is_smtp_configured() == False`), it truthfully returns `status: "DELIVERY_UNAVAILABLE"` with `email_sent: false`. If configured, it issues a 60-minute `scope="password_reset"` JWT and only returns `email_sent: true` after Python `smtplib` completes without raising.
- **Technical Depth:** Prevents silent fake-success UX and also prevents email enumeration (`REQUEST_ACCEPTED` even when email isn't registered once SMTP is configured). Protected by a `5 req / 60s` IP rate limit.
- **Ref:** `backend/main.py:254-316`, `backend/services/email_service.py`.
- **Follow-up:** What happens if someone sends an access JWT to `/auth/reset-password`?
- **Mistake to avoid:** Missing `claims.get("scope") != "password_reset"`! Regular login JWTs cannot reset passwords cleanly because of the scope check.

### Q23. How does `notification_scheduler` avoid sending duplicate notifications?
- **20s Answer:** Two protections work together: first, across multiple processes, `evaluate_all_active_users` acquires a PostgreSQL session advisory lock (`pg_try_advisory_lock(SCHEDULER_LOCK_ID)`) so concurrent workers skip duplicate runs; second, per alert rule, every candidate uses a deterministic `deduplication_key` with cooldown windows before inserting into `notification_events`.
- **Technical Depth:** Also tracks `_last_daily_run_date` from PostgreSQL on restart so reboots after 06:00 IST don't repeat the same daily run.
- **Ref:** `backend/services/notification_scheduler.py:381-560`.
- **Follow-up:** What happens if `pg_try_advisory_lock` is called when running on SQLite in dev/CI?
- **Mistake to avoid:** Claiming advisory locks run on SQLite—line 381 explicitly checks `db.bind.dialect.name == "postgresql"` and uses in-memory single-worker execution on SQLite.

### Q24. Explain how `ProviderHealthMonitor` avoids lying about unconfigured or failed providers.
- **20s Answer:** It tracks live health in 4 distinct states: `HEALTHY` (verified recent data + latency ms), `DEGRADED` (previously succeeded, currently failing/cached), `DOWN` (no prior success), and `NOT_CONFIGURED` (missing credentials like `AGMARKNET_API_KEY` or `BHOONIDHI_USER_ID`, never reported as `HEALTHY`).
- **Technical Depth:** Exposed at `GET /api/v1/providers/health`, returning overall `PARTIAL_CONFIGURATION` cleanly when Open-Meteo/STAC work without optional keys.
- **Ref:** `backend/services/provider_health_monitor.py`.
- **Follow-up:** Does `ProviderHealthMonitor` log raw API keys on HTTP errors?
- **Mistake to avoid:** Saying it persists history in Postgres—`_health_cache` is an in-memory per-process telemetry cache refreshed as adapters run.

### Q25. Why were `PATCH` / `PUT` geometry updates forced through re-validation too?
- **20s Answer:** Otherwise an attacker or user could register a valid 1-acre paddy plot first (`POST /fields/draw` -> `AGRICULTURAL`) and then immediately `PUT /api/v1/fields/{id}` changing `boundary` or `latitude`/`longitude` to an apartment block in Chennai to unlock agricultural telemetry on a building.
- **Technical Depth:** `update_field` checks `geo_changed` (difference `> 1e-6` degrees or changed WKT) and calls `_enforce_parcel_validation`, returning `422` without overwriting the valid parcel if the new coordinates are non-agricultural! Metadata-only edits (`name`, `crop_type`, `sowing_date`) pass without spurious blocking.
- **Ref:** `backend/main.py:684-726`.
- **Follow-up:** What if a parcel's validation is 6 months old and a factory was built on it?
- **Mistake to avoid:** Forgetting `VALIDATION_RECHECK_DAYS = 90` inside `ensure_field_validated_for_analysis`!

---

## Domain 6 — Database (Q26–Q30)

### Q26. Why choose PostgreSQL over SQLite for GeoPulse's production database?
- **20s Answer:** SQLite uses database-wide write locks that cause concurrency contention when Web, Android, and the `06:00 IST` background scheduler write simultaneously. PostgreSQL 18 gives MVCC concurrency, connection pooling (`10 + 20 overflow`), `ON DELETE CASCADE` integrity, and native advisory locks (`pg_try_advisory_lock`). We keep SQLite only as an explicit zero-config dev/CI default when `DATABASE_URL` is unset.
- **Technical Depth:** `database.py` enforces strict fail-fast startup (`SELECT 1` -> `RuntimeError`) whenever `DATABASE_URL` specifies PostgreSQL so a crashed DB service never silently drops to an empty SQLite file.
- **Ref:** `backend/database.py:29-56`.
- **Follow-up:** Notice any subtle risk in `main.py` lines 69–78?
- **Mistake to avoid:** Overlooking `Base.metadata.create_all` alongside Alembic—if you alter columns in `models.py`, always create an Alembic migration (`alembic upgrade head`) because `create_all` won't `ALTER TABLE` existing PostgreSQL tables!

### Q27. Walk through all relationships anchored on `users` and `fields`.
- **20s Answer:** `users` owns `fields`, `advisory_tasks`, `farm_expenses`, `registered_devices`, `notification_preferences` (1-to-1), `notification_events`, `farmer_observations`, and `field_validations`. Each `field` links to `alerts`, `notification_events` (`SET NULL`), `farmer_observations` (`CASCADE`), and `field_validations` (`CASCADE`).
- **Technical Depth:** Note why `field_validations.field_id` is nullable (`nullable=True`): even when a candidate building polygon is **rejected** (`422`) and never becomes a row in `fields`, we still audit-log the validation attempt with `user_id`!
- **Ref:** `backend/models.py:308-344`.
- **Follow-up:** How do `notification_deliveries` tie devices to alerts?
- **Mistake to avoid:** Forgetting both `notification_id` (`notification_events`) and `device_id` (`registered_devices`) are FKs on `notification_deliveries`.

### Q28. How did Alembic handle adding Land Validation to an already populated database?
- **20s Answer:** Migration `e7b3c91a4d10` (revising `d4f92a11c8b2`) ran `op.add_column` for the 6 `land_validation_*` columns on `fields` cleanly nullable/server-defaulted so existing fields weren't wiped, and created the `field_validations` table + indexes inside a transactional migration.
- **Technical Depth:** `alembic/env.py` pulls `SQLALCHEMY_DATABASE_URL` from `database.py` dynamically (or `ALEMBIC_DB_URL`), avoiding committed DB credentials in `alembic.ini`.
- **Ref:** `backend/alembic/versions/e7b3c91a4d10_add_land_validation_fields.py`, `backend/alembic/env.py`.
- **Follow-up:** How are existing legacy DB rows without `land_validation_status` handled?
- **Mistake to avoid:** Assuming they stay allowed forever—`ensure_field_validated_for_analysis` audits `None`/`UNCERTAIN` lazily on first analysis access and updates the row automatically.

### Q29. How do you ensure database sessions never leak under exceptions or high traffic?
- **20s Answer:** Every FastAPI endpoint receives its session via `db: Session = Depends(get_db)` which wraps `yield db` in `try ... finally: db.close()`, and `NotificationSchedulerService` closes its temporary `SessionLocal()` explicitly in `finally`. Pool connections enable `pool_pre_ping=True` and `pool_recycle=3600` to recover cleanly after idle TCP drops.
- **Technical Depth:** Prevents half-open transactions or stale connection pool exhaustion on PostgreSQL 18.
- **Ref:** `backend/database.py:33-65`.
- **Follow-up:** What about concurrent duplicate first-time preference creation?
- **Mistake to avoid:** Missing `get_or_create_user_preferences` lines 91–99 which catch `IntegrityError` on `unique=True` `user_id`, call `db.rollback()`, and re-read safely!

### Q30. Where are FCM push delivery attempts and failures persisted?
- **20s Answer:** `NotificationEventModel` (`notification_events`) stores the farmer's bilingual alert event once (after cooldown deduplication), while `NotificationDeliveryModel` (`notification_deliveries`) logs one row per target device in `registered_devices` recording `fcm_channel_id`, `delivery_status`, and masked error info (`is_active=False` set immediately on unregistered tokens).
- **Technical Depth:** Separates semantic agronomic alert state (`is_read`, `read_at`) cleanly from transport delivery telemetry across multi-device farmers.
- **Ref:** `backend/models.py:193-290`, `backend/services/notification_scheduler.py`.
- **Follow-up:** Can a farmer have both an Android tablet and Android phone registered?
- **Mistake to avoid:** Assuming 1 token per user—`registered_devices` supports multiple active tokens per `user_id` with unique index on `fcm_token`.

---

## Domain 7 — AI & Machine Learning (Q31–Q35)

### Q31. Is GeoPulse genuinely AI-powered, and what exact role does AI play?
- **20s Answer:** GeoPulse is an **AI-first deterministic agricultural decision-support system**, NOT a generative LLM wrapper. We combine physical science models (`FAO-56`, `Stull Delta T`), heuristic/spatial multi-source classification (`LandValidationService`), confidence-calibrated multi-tier gap filling (`UnifiedIntelligenceService`), and rule-based bilingual Q&A synthesis (`_synthesize_ai_response`)—strictly zero LLM hallucination risk.
- **Technical Depth:** Every response declares an exact `InformationType` (`MEASURED`, `OBSERVED`, `MODEL_ESTIMATED`, `AI_INFERRED`, `HISTORICAL`, `USER_REPORTED`, `UNKNOWN`) alongside explicit `assumptions`, `caveats`, and `minimum_info_needed`.
- **Ref:** `backend/services/unified_intelligence_service.py`.
- **Follow-up:** Why didn't you wire Gemini/OpenAI directly to answer questions?
- **Mistake to avoid:** Claiming we run an LLM or neural network—be proudly explicit about why deterministic physics + calibrated fallback rules are safer for agricultural inputs!

### Q32. Why must an LLM NOT invent scientific quantities or measurements?
- **20s Answer:** If an LLM hallucinates *"apply 90 kg Urea"* or *"NDVI is 0.72"* during a cloudy week, a smallholder farmer loses crop yield to fertilizer burn or unnecessary chemical expense, and loses trust. Scientific quantities require deterministic conservation-of-mass formulas (`1 mm * 1 ha = 10,000 L`, Urea = `46% N`), while natural language synthesis should only format/explain verified calculations.
- **Technical Depth:** Even in GeoPulse's multi-tier fallbacks, `_cap_confidence` strictly prevents downstream recommendations from claiming `HIGH` confidence when upstream weather/moisture came from `USER_REPORTED` or `HISTORICAL` tiers.
- **Ref:** `backend/services/unified_intelligence_service.py:126-130, 1586-1686`.
- **Follow-up:** How could an LLM be safely added later without risking hallucinated numbers?
- **Mistake to avoid:** Saying "prompt engineering stops hallucinations"—correct answer: strict tool/RAG architecture where physics models compute all numeric JSON fields first and an LLM only translates/summarizes verified fields read-only.

### Q33. Explain what GeoPulse's "Zero Dead-End" intelligence philosophy means in code.
- **20s Answer:** Farmers are never stranded on a blank screen when an external provider fails, yet missing data is never disguised as real measurements. For example, if Open-Meteo is offline, weather degrades step-by-step (`NWP Live` -> `NWP Cache` -> `Farmer Obs / DB Cache <=48h` -> `NASA POWER Solar + Regional Monthly Climatology`), dropping confidence from `HIGH (0.88)` down to `LOW`/`VERY_LOW (0.30)`.
- **Technical Depth:** Same multi-tier transparency applies to soil moisture (`5` tiers), fertilizer (`3` tiers), and mandi prices (`4` tiers), always returning a `minimum_info_needed` checklist telling the farmer how to raise accuracy.
- **Ref:** `backend/services/unified_intelligence_service.py:259-990`.
- **Follow-up:** Is there ANY case where GeoPulse refuses a "zero dead-end" recommendation?
- **Mistake to avoid:** Forgetting **Land Suitability** (`BUILT_UP`, `MIXED`, `UNCERTAIN`, `UNAVAILABLE`) and `satellite NDVI` during heavy clouds (`ndvi_value: null`)! Those intentionally block/withhold fabricated crop conclusions rather than guessing.

### Q34. How do farmer field observations immediately sharpen AI recommendations?
- **20s Answer:** Farmers can log ground truth (`soil_sensor`, `soil_moisture`, `soil_test`, `weather`, `crop_stage`, `yield_record`, `market_price`) via `/fields/{id}/observations`. On the very next dashboard, irrigation, fertilizer, or Agronomist Q&A call, `UnifiedIntelligenceService` elevates the sensor (`Tier 1 MEASURED`) or manual check (`Tier 2A USER_REPORTED`) above coarse 10 km weather grid estimates (`Tier 3`).
- **Technical Depth:** Verified by `test_05_observation_submission_cascades_to_agronomist_and_enforces_idor`: logging `24.0%` dry soil immediately flips `/satellite/moisture/{id}` to `USER_REPORTED` and calibrates irrigation advice.
- **Ref:** `backend/services/unified_intelligence_service.py:277-322`, `backend/test_unified_ai_intelligence.py`.
- **Follow-up:** Can a farmer's own manual feel check claim `HIGH` sensor confidence?
- **Mistake to avoid:** Ignoring confidence caps—`USER_REPORTED` caps cleanly at `MODERATE` (`0.78`) and notes below-15cm subsoil caveats.

### Q35. Are you using any trained Machine Learning classifier in `LandValidationService`?
- **20s Answer:** No custom ML model training happens in GeoPulse; **ESA WorldCover 10m** already supplies the peer-reviewed global ML classification map (`10m` Sentinel-1/2 trained classifier by ESA), and `LandValidationService` combines it with crisp OpenStreetMap vector footprints and live Sentinel-2 spectral indices (`NDVI`, `NDBI`) using interpretable scientific decision rules.
- **Technical Depth:** Interpretable thresholds mean every rejection explains exact % buildings, % cropland, and NDVI rather than an opaque black-box probability.
- **Ref:** `backend/services/land_validation_service.py:550-920`.
- **Follow-up:** Why is rule-based evidence combination better than training a small local CNN here?
- **Mistake to avoid:** Claiming we trained a custom PyTorch/YOLO building detector—never claim unbuilt ML models!

---

## Domain 8 — Agricultural Science (Q36–Q40)

### Q36. How do you calculate exact field irrigation requirements (`L`, `m³`, `mm`)?
- **20s Answer:** Using the **FAO-56 Penman-Monteith water balance**: crop water demand $ET_c = K_c \times ET_0$; Total Available Water $\text{TAW} = \text{AWC}_{\text{soil}} \times \text{RootDepth}$; Readily Available Water $\text{RAW} = p_{\text{adj}} \times \text{TAW}$; current depletion $D_r = \text{TAW} \times (1 - \text{moisture\%}/100)$. Subtract expected USDA NRCS infiltrable rainfall, divide by irrigation method efficiency (`drip 90%`, `flood 55%`), and convert using $1\text{ mm} \times 1\text{ ha} = 10{,}000\text{ L}$.
- **Technical Depth:** Also adjusts $p_{\text{adj}} = p + 0.04(5 - ET_c)$ for evaporative demand (`FAO-56 Eq. 89`), clamps saturation at `>= 95%` (pausing irrigation to avoid root rot), and splits cycles automatically (`24h` interval) when gross depth exceeds hydraulic infiltration (`30mm` drip / `50mm` flood).
- **Ref:** `backend/services/irrigation_engine.py:107-230`.
- **Follow-up:** Why does Paddy have `depletion_fraction_p = 0.20` while Cotton has `0.65`?
- **Mistake to avoid:** Forgetting shallow roots (`0.5m`) and semi-aquatic low drought tolerance in paddy compared to deep-rooted cotton (`1.2m`).

### Q37. How does USDA NRCS Effective Rainfall prevent wasting water before rain?
- **20s Answer:** Instead of treating 100% of a weather app's forecast rain as soil water, we compute probabilistic expected rainfall $E[P] = P_{48\text{h}} \times (\text{PoP}/100)$, subtract Initial Abstraction $I_a = 3.2\text{ mm}$ (calibrated to USDA NRCS NEH Part 630, Curve Number `CN=80`), multiply remaining runoff/infiltration factor `0.80`, and cap at `Dr` (`effective_rain = min(Dr, ...)`).
- **Technical Depth:** Prevents false irrigation cancellation from 1–2 mm drizzle (lost to canopy interception/evaporation) while capturing substantial monsoon rain savings accurately.
- **Ref:** `backend/services/irrigation_engine.py:161-171`.
- **Follow-up:** Why multiply by `(PoP / 100)` instead of raw `forecast_rain_mm`?
- **Mistake to avoid:** Assuming a `20%` chance of 20 mm rain equals 20 mm guaranteed water!

### Q38. Explain Stull (2011) $\Delta T$ and why spray safety checks both wind gusts and VPD/$\Delta T$.
- **20s Answer:** Pesticide droplets only hit crop leaves effectively when evaporation and drift are controlled. **Wind `> 15 km/h` (or `> 10 km/h` herbicides)** and **gusts `> 21 km/h`** blow spray onto neighboring plots, while **$\Delta T = T - T_{\text{wet bulb}}$** (Stull 2011 equation) measures droplet evaporation speed (`ideal 2–8°C`): above `10°C` or temp `> 33°C`, droplets evaporate mid-air and cause leaf scorch; below `3 km/h` wind risks thermal inversion drift.
- **Technical Depth:** `calculate_vpd` and `calculate_delta_t` compute micrometeorology without needing atmospheric pressure sensors (`standard sea-level` approximation).
- **Ref:** `backend/services/weather_engine.py`, `backend/services/agricultural_prediction_engine.py:107-138`.
- **Follow-up:** Why is dead calm wind (`< 3 km/h`) warned as risky instead of ideal?
- **Mistake to avoid:** Saying calmest air is always best—explain atmospheric temperature inversions suspend fine droplets in dense stagnant layers that later drift unexpectedly!

### Q39. How does fertilizer calculation adapt to soil texture, crop vigor, and Soil Health Cards?
- **20s Answer:** Base N-P-K rates come from ICAR/TNAU guidelines (e.g., Soybean needs low Urea `15 kg/ac` due to N-fixation; Paddy needs `55 kg/ac`). Without a lab test, GeoPulse scales Urea by NDVI vigor (`0.90×` if lush to prevent lodging, `1.15×` if stressed) and splits Nitrogen into 3–4 passes on sandy soils to stop nitrate leaching. If the farmer submits a lab Soil Health Card (`N, P, K kg/ha`), it upgrades to `MEASURED` and calculates exact remaining Urea (`46% N`), DAP (`18% N, 46% P`), and MOP (`60% K`).
- **Technical Depth:** Never claims optical NDVI detects Phosphorus or Potassium deficiencies (`assumptions`/`caveats`).
- **Ref:** `backend/services/fertilizer_calculator.py`, `backend/services/unified_intelligence_service.py:766-911`.
- **Follow-up:** What happens if farmer requests fertilizer right before heavy rain or on bone-dry soil?
- **Mistake to avoid:** Giving single-shot bulk nitrogen doses (`capped <= 45 kg urea/acre/pass` in advisory).

### Q40. How do you model Crop Growth Stage without asking the farmer to pick a stage every week?
- **20s Answer:** Using `sowing_date`, GeoPulse tracks Days After Sowing (DAS) and Growing Degree Days ($\text{GDD} = \sum \max(0, T_{\text{avg}} - T_{\text{base}})$ where $T_{\text{base}}$ is `10°C` for Paddy/Maize, `5°C` Wheat, `15°C` Cotton). As accumulated GDD crosses `CROP_GDD_STAGES`, dynamic $K_c$ and irrigation sensitivity automatically advance cleanly! Farmers can also submit a `crop_stage` correction observation if transplanted/delayed.
- **Technical Depth:** Ensures winter cold snaps slow modeled maturity naturally compared to fixed calendar days.
- **Ref:** `backend/services/agricultural_prediction_engine.py:64-93`.
- **Follow-up:** What if `sowing_date` was omitted?
- **Mistake to avoid:** Crashing—`UnifiedIntelligenceService` falls back cleanly to seasonal calendar defaults (`provisional=True`) and lists `Sowing date` in `minimum_info_needed`.

---

## Domain 9 — Satellite Imagery & GIS (Q41–Q45)

### Q41. Explain the exact formula and physical difference between NDVI and NDWI/NDMI.
- **20s Answer:** **`NDVI` = `(NIR - Red) / (NIR + Red)`** (`B08 - B04`) measures photosynthetic chlorophyll and biomass greenness—healthy crops absorb Red light and reflect NIR. **`NDWI/NDMI` = `(NIR - SWIR) / (NIR + SWIR)`** (`B08 - B11`, 20m SWIR) measures **liquid water content inside plant leaves** because SWIR is strongly absorbed by leaf moisture.
- **Technical Depth:** We also implement **`EVI`** (`B08, B04, B02`) to handle atmospheric haze/soil background and **`NDRE`** (`B08, B05`) for dense late-stage canopies where NDVI saturates (`satellite_engine.py`).
- **Ref:** `backend/services/satellite_engine.py:4-50`, `land_validation_service.py:518-525`.
- **Follow-up:** Does Sentinel-2 NDWI measure root-zone soil water 30 cm underground?
- **Mistake to avoid:** Saying yes—explicitly state optical `SWIR/NIR` senses **canopy leaf hydration only**, which is why `resolve_soil_moisture` puts NDMI at `Tier 4 AI_INFERRED` (`confidence 0.40`), strictly below probes and water balance!

### Q42. How do you download Sentinel-2 data fast without downloading 800 MB `.SAFE` files per field?
- **20s Answer:** We query STAC (`Planetary Computer`) for Cloud-Optimized GeoTIFF (**COG**) assets, read only the TIFF byte header (`bytes=0-262143` HTTP Range request), locate the exact `TileOffsets` intersecting our parcel's UTM polygon, download just those few kilobytes of tiles, mask clouds (`SCL`), and compute pixel averages via NumPy + Shapely.
- **Technical Depth:** Also supports Copernicus Processing Baseline `04.00+` `-1000` reflectance scaling offset (`_band_to_reflectance`) and automatic multi-UTM zone conversion (`utm_zone_for_lon`).
- **Ref:** `backend/services/raster_processing_service.py`, `backend/services/land_validation_service.py:324-536`.
- **Follow-up:** What if a farmer's plot is smaller than one 10m pixel?
- **Mistake to avoid:** Returning division-by-zero empty masks—both `RasterProcessingService` and `LandValidationService` fall back cleanly to nearest centroid pixel sampling (`pixel_count = 1`) and mark micro-plots `< 300 m²` conservatively (`UNCERTAIN` if unmapped).

### Q43. How do you detect and exclude clouds, shadows, and cirrus in Sentinel-2?
- **20s Answer:** Using Sentinel-2's official 20m **Scene Classification Layer (`SCL`)**. We resample `SCL` onto the 10m grid and strictly mask out pixels matching `SENTINEL_CLOUD_SCL_CLASSES = (0, 1, 3, 8, 9, 10)`—no data, saturated/defective, cloud shadows, medium/high probability clouds, and thin cirrus—before computing NDVI, NDMI, or NDBI.
- **Technical Depth:** If `> 50%` of parcel pixels fail `SCL` checks during land validation (or `> 30%` for vegetation monitoring), the scene is rejected (`cloud_only=True`) cleanly rather than emitting cloud-corrupted values.
- **Ref:** `backend/services/raster_processing_service.py:20`, `land_validation_service.py:450-508`.
- **Follow-up:** What happens when all recent Sentinel-2 scenes are cloudy (monsoon season)?
- **Mistake to avoid:** Inventing sample NDVI—GeoPulse sets `ndvi_value = None` (`UNKNOWN`/`UNAVAILABLE`) and guides irrigation via Open-Meteo FAO-56 water balance!

### Q44. Compare ESA Copernicus vs ISRO Bhoonidhi in GeoPulse right now.
- **20s Answer:** **Copernicus Sentinel-2 L2A** is fully operational end-to-end (STAC + COG download + cloud-masked NDVI/NDMI). **ISRO Bhoonidhi** has full live STAC catalog search (`63` collections) and a real OAuth2/ZIP raster pipeline for Resourcesat `LISS-III` optical bands (computing uncalibrated `DN` ratios with no `SCL` cloud band), whereas **EOS-04 SAR soil moisture inversion is not implemented** (`METADATA_ONLY`).
- **Technical Depth:** `MultiSourceSatelliteService` strictly tags `MEASURED_FROM_DOWNLOADED_PIXELS` vs `METADATA_ONLY` vs `UNAVAILABLE` and never prefers an un-downloaded metadata hit over measured pixels.
- **Ref:** `backend/adapters/isro_bhoonidhi_adapter.py`, `bhoonidhi_raster_service.py`, `multi_source_satellite_service.py`.
- **Follow-up:** Why include ISRO Bhoonidhi if EOS-04 SAR moisture isn't finished yet?
- **Mistake to avoid:** Claiming SAR microwave soil moisture works today! Explain honestly that LISS-III regional redundancy + STAC cataloging is live while SAR backscatter inversion is scoped for future phase.

### Q45. How do you compute geodesic field acreage accurately on a spherical/ellipsoidal Earth?
- **20s Answer:** We cannot use naive Euclidean `(lon, lat)` degree areas because longitude spacing shrinks toward the poles. `GeospatialEngine.calculate_geodesic_area` uses the spherical Earth excess polygon formula (`R = 6,371,008.8 m`) to convert WGS84 boundary coordinates accurately into square meters, hectares (`10,000 m²`), and acres (`4,046.856 m²`), while `LandValidationService` projects polygons to local WGS84 **UTM** meters for exact building intersection areas.
- **Technical Depth:** Matches geodesic preview on Android (`GeospatialMath`) and Web (`calculatePolygonAreaAcres`) tightly before submitting to backend.
- **Ref:** `backend/services/geospatial_engine.py:33-65`.
- **Follow-up:** Why use UTM projection inside `LandValidationService`?
- **Mistake to avoid:** Intersecting Overpass buildings and field polygons in raw lat/lon degrees—UTM meters (`latlon_to_utm`) let `unary_union(polys).area` measure `120 m²` farm sheds accurately!

---

## Domain 10 — Building Detection & Land Suitability (Q46–Q50)

### Q46. How does GeoPulse distinguish a building from agricultural land?
- **20s Answer:** We combine three independent layers in parallel inside `LandValidationService`: (1) **OpenStreetMap Overpass** vector building footprints & non-agri landuse/parking polygons, (2) **ESA WorldCover 10m** built-up (`50`) vs cropland (`40`) pixel shares, and (3) **Sentinel-2** `NDBI` (Shortwave-IR vs NIR built-up index) paired with low `NDVI`. Predominantly built-up parcels fail with `BUILT_UP` (HTTP `422`) and our bilingual warning message.
- **Technical Depth:** Combines both vector structural geometry and multispectral pixel confirmation so unmapped rural towns are still caught by WorldCover + NDBI.
- **Ref:** `backend/services/land_validation_service.py`.
- **Follow-up:** What is `NDBI` and why doesn't GeoPulse rely on `NDBI` alone?
- **Mistake to avoid:** Relying solely on `NDBI > 0`—bare ploughed dry soil also reflects SWIR! Combining `WorldCover`, `OSM`, and `NDVI` prevents rejecting dry fallow fields!

### Q47. How do you protect real farmers who have a small farmhouse, pump house, or farm road inside their plot?
- **20s Answer:** Inside `_fetch_osm_evidence`, buildings with farm tags (`shed`, `barn`, `farm_auxiliary`, `greenhouse`, `hut`, `cowshed`, `< 220 m²`) OR any unmarked structure `< 120 m²` inside a parcel `>= 1000 m²` are placed into `minor_farm_structures` rather than `major_buildings`. As long as major building coverage is `< 5%`, `wc_built < 15%`, and cropland/vegetation dominates, the farm classifies as **`AGRICULTURAL`**!
- **Technical Depth:** Also exempts narrow field bunds, perimeter trees (`wc_tree`), and small irrigation ponds unless water covers `>= 50%`.
- **Ref:** `backend/services/land_validation_service.py:69-79, 255-266, 668, 832-847`.
- **Follow-up:** What if a parcel is 50% paddy field and 40% apartment block?
- **Mistake to avoid:** Accepting it OR falsely calling the whole plot purely urban—GeoPulse returns **`MIXED`**, blocks whole-parcel analysis, and asks the farmer to redraw solely around the crop portion.

### Q48. Explain the difference between `BUILT_UP`, `MIXED`, `UNCERTAIN`, and `UNAVAILABLE`.
- **20s Answer:**
  - `BUILT_UP`: Clear building/impervious dominance (`>= 25%` major footprints, `>= 45%` WorldCover built-up with `< 20%` cropland, or spectral corroboration).
  - `MIXED`: Substantial farmland (`>= 25%` cropland / `>= 0.30` NDVI) AND substantial buildings (`5–25%` major footprints or `15–45%` WC built-up) -> asks user to mark only the farm part.
  - `UNCERTAIN`: Cloudy scene (`> 50%`), mostly bare soil (`>= 50%`) lacking cropland history, micro-plot `< 300 m²`, or ambiguous tree-lined edge -> keeps recommendations restricted without falsely accusing farmer of drawing a house.
  - `UNAVAILABLE`: All 3 providers unreachable -> refuses fake pass, offers Retry.
- **Technical Depth:** Every outcome logs a full immutable audit row in `field_validations`.
- **Ref:** `backend/services/land_validation_service.py:618-935`.
- **Follow-up:** Does `UNCERTAIN` allow the farmer to run irrigation or fertilizer calculators?
- **Mistake to avoid:** Saying "yes, with a warning"—NO: `can_register=False`, `422` on creation, and `suitability_blocked=True` on downstream endpoints!

### Q49. What happens if satellite data is cloudy (`> 50%`) when a farmer draws a new field?
- **20s Answer:** Sentinel-2 marks `cloud_only=True` and withholds optical indices, while GeoPulse still evaluates **ESA WorldCover 10m** (static cloud-free product) and **OpenStreetMap Overpass**. If WorldCover strongly confirms cropland (`>= 30%`, `wc_built < 15%`), a real farm still registers (`MODERATE` confidence)! Only if WorldCover and OSM also lack positive farmland proof does it return `UNCERTAIN` requesting retry.
- **Technical Depth:** Prevents monsoon clouds from unnecessarily locking out valid Cauvery delta paddy farmers!
- **Ref:** `backend/services/land_validation_service.py:471, 825-905`.
- **Follow-up:** What if **all 3** (OSM, WorldCover STAC, Sentinel-2 STAC) time out at once?
- **Mistake to avoid:** Allowing creation anyway—it strictly returns **`UNAVAILABLE`** (HTTP `422`) and never fabricates suitability.

### Q50. What happens to already-saved database fields if one turns out to be built-up later?
- **20s Answer:** GeoPulse **never deletes** a farmer's saved parcel automatically. `LandValidationService.ensure_field_validated_for_analysis` audits existing fields cleanly, marks non-agricultural ones `Review Needed` (`suitability_blocked=True`), and prevents irrigation, sowing, satellite NDVI, yield, fertilizer, and Agronomist AI from generating fabricated farming advice while preserving the record so the farmer can fix boundaries or delete it.
- **Technical Depth:** Verified live in `test_land_validation.py` (`test_13`) and `test_live_endpoints_p0_verification.py` (Field `222`).
- **Ref:** `backend/services/land_validation_service.py:1075-1123`.
- **Follow-up:** Which screens surface this warning to the farmer?
- **Mistake to avoid:** Missing `DashboardPage.tsx` (urgent `Re-check Parcel on Map` banner) + `FieldsPage.tsx` (`Re-check Parcel` button).

---

## Domain 11 — Security (Q51–Q55)

### Q51. How do you prevent Farmer B from reading, editing, validating, or deleting Farmer A's field?
- **20s Answer:** Every resource endpoint enforces **server-side ownership validation** via `get_field_with_ownership(field_id, user, db)`. It checks the `FieldModel` record's `user_id` against the authenticated user ID decoded cleanly from the signed JWT (`get_current_user_strict`). Mismatches always reject with **HTTP `403 Forbidden`** (anti-IDOR), regardless of whether the request came from Android, Web, or raw `curl`.
- **Technical Depth:** Applied uniformly across `/fields/{id}`, `/validate-land`, `/irrigation`, `/sowing-recommendation`, `/satellite/*`, `/observations`, `/advisory/tasks`, `/budget/expenses`, and `/notifications*`.
- **Ref:** `backend/main.py:344-352`, `backend/test_multi_user_isolation.py`, `test_field_security_regression.py`.
- **Follow-up:** What if `field_id` doesn't exist at all vs belongs to someone else?
- **Mistake to avoid:** Confusing `404` and `403`—current `get_field_with_ownership` returns `404` when ID does not exist and `403` when owned by another user.

### Q52. Explain how passwords are stored and upgraded in GeoPulse.
- **20s Answer:** Passwords are never stored in plaintext or fast hashes like MD5/SHA256. We use **PBKDF2-HMAC-SHA256** with a unique 16-byte `os.urandom` salt per user and **600,000 iterations** (OWASP standard). Verification uses constant-time `hmac.compare_digest` to block timing attacks, and legacy 100k-iteration accounts automatically re-hash to 600k iterations on login (`password_needs_rehash`).
- **Technical Depth:** Tested explicitly in `test_final_release_security.py`.
- **Ref:** `backend/services/auth_service.py:74-122`.
- **Follow-up:** Why use stdlib `hashlib.pbkdf2_hmac` + `hmac` instead of external `passlib` / `python-jose`?
- **Mistake to avoid:** Saying "Passlib wasn't compatible"—explain zero third-party `passlib`/`crypt` dependency fragility on Python 3.11+ Windows/Linux and strict control over algorithm pinning (`HS256` only, blocking `alg=none` JWT attacks!).

### Q53. How is `SECRET_KEY` protected against accidental insecure deployment?
- **20s Answer:** At application startup (`startup_event`), `validate_secret_configuration()` asserts `SECRET_KEY` exists, is at least `16` characters long, and does not contain any known default/placeholder substrings (`_INSECURE_SECRET_DEFAULTS`, `"change_in_production"`, etc.). If invalid, FastAPI refuses to boot (`RuntimeError`), preventing silent signing with public example keys.
- **Technical Depth:** CI sets an isolated ephemeral test key strictly inside workflow env (`backend.yml`); production reads from git-ignored `backend/.env`.
- **Ref:** `backend/services/auth_service.py:18-50`.
- **Follow-up:** What about database credentials in Git history?
- **Mistake to avoid:** Pretending rotating `.env` erases old Git commits—state honestly we rotated the local PostgreSQL password, verified old credentials fail, kept secrets strictly in git-ignored `.env`, and would rewrite/squash public history or treat historical secrets as revoked if ever exposed remotely.

### Q54. How do you protect authentication endpoints from brute-force and IP-header spoofing?
- **20s Answer:** `/auth/register`, `/auth/login`, `/auth/forgot-password`, and `/auth/reset-password` use our thread-safe sliding-window `InMemoryRateLimiter` returning `HTTP 429 Too Many Requests` with `Retry-After`. Crucially, it reads the direct TCP peer IP unless that peer is listed in `TRUSTED_PROXIES`, blocking attackers from forging `X-Forwarded-For` headers to bypass limits.
- **Technical Depth:** Limits: `10/min` on login & register, `5/min` on forgot/reset password.
- **Ref:** `backend/services/rate_limiter.py`.
- **Follow-up:** What limitation does `InMemoryRateLimiter` have across 4 Gunicorn/Uvicorn workers?
- **Mistake to avoid:** Claiming shared distributed limits—state cleanly it is per-process and would move to Redis in multi-node clusters.

### Q55. What stops an attacker from triggering all-farmer push notifications via `/api/v1/notifications/scheduler/trigger`?
- **20s Answer:** Both `/notifications/scheduler/status` and `/notifications/scheduler/trigger` invoke `require_admin_or_internal(request)` which requires a matching `X-Internal-Token` or `X-Admin-Token` header checked with constant-time `hmac.compare_digest`. If `INTERNAL_API_TOKEN` and `ADMIN_API_TOKEN` are unset in environment, the endpoints default **closed** (`HTTP 403 Forbidden`).
- **Technical Depth:** Verified negatively in `test_live_endpoints_p0_verification.py` (no token -> `403`, bad token -> `403`).
- **Ref:** `backend/main.py:103-124, 2193-2222`.
- **Follow-up:** Can a normal farmer still trigger evaluation for **only their own** fields?
- **Mistake to avoid:** Confusing global trigger with `/api/v1/notifications/evaluate`, which uses `get_current_user_strict` + ownership checks cleanly for the authenticated farmer's own parcels.

---

## Domain 12 — Testing & Deployment (Q56–Q60)

### Q56. Walk through your automated test suites and distinguish mocked CI vs live integration tests.
- **20s Answer:** We maintain three complementary layers: (1) **144 offline CI tests across 14 backend modules** (plus `compileall`) that mock external HTTP/Firebase calls so GitHub Actions stays deterministic; (2) **Live PostgreSQL & Live Satellite integration suites** (`test_api.py` 24/24, `test_empty_and_multi_field_state.py`, `test_multi_user_isolation.py`, `test_intelligence_endpoints_live.py`, `test_live_endpoints_p0_verification.py`, plus live multi-parcel WorldCover/Sentinel-2 checks); and (3) **Android (`37` unit tests + `lintDebug`) & Web (`15` Vitest + `tsc` + Vite build + 9-viewport Chromium E2E)**.
- **Technical Depth:** CI workflows run automatically on PRs/pushes for Backend and Android (`backend.yml`, `android.yml`, `release-publish.yml`).
- **Ref:** `.github/workflows/backend.yml`, `backend/test_*.py`, `web/src/test/GeoPulseWeb.test.tsx`, `app/src/test/`.
- **Follow-up:** What wasn't verified on a physical device yet after the newest edits?
- **Mistake to avoid:** Overclaiming physical phone QA—state clearly `Screen7Activity`'s latest land-validation edit is JVM-tested and compiled cleanly (`lintDebug`/`testDebugUnitTest`), whereas physical-phone QA was run on `v1.0.0-rc1`.

### Q57. How does Android APK signing and CI/CD release distribution work safely without committing keystores?
- **20s Answer:** `app/build.gradle.kts` reads signing passwords/paths from `GEOPULSE_KEYSTORE_*` environment variables or git-ignored `keystore.properties`. On version tag pushes (`v*`), `.github/workflows/release-publish.yml` runs tests, decodes `KEYSTORE_BASE64` ephemerally on runner disk, builds & verifies `app-release.apk` with `apksigner verify` + SHA-256, **shreds the keystore file**, and publishes GitHub Release artifacts.
- **Technical Depth:** Frozen release tag `v1.0.0-rc1` (`2f54e62...`) and signed `app-release.apk` (`0D7C...1850`) remain preserved cleanly.
- **Ref:** `.github/workflows/release-publish.yml`, `app/build.gradle.kts:40-58`.
- **Follow-up:** Why is `optimization { enable = false }` set on release builds?
- **Mistake to avoid:** Guessing proguard rules—state `enable = false` avoids accidental stripping/obfuscation breaks on Gson/Retrofit/Compose reflection models cleanly for `rc1`.

### Q58. How do your backend unit tests stay isolated from developer Firebase or PostgreSQL credentials?
- **20s Answer:** `test_fcm_real_integration.py` and `test_fcm_notifications.py` mock Firebase Admin SDK initialization cleanly inside unit tests, never mutating live credentials or failing if `FIREBASE_CREDENTIALS` is present in `.env`. Offline CI runs under SQLite in GitHub Actions without network access, while live integration scripts run explicitly against local PostgreSQL 18.
- **Technical Depth:** Land validation tests (`test_land_validation.py`) mock `_fetch_osm_evidence`, `_fetch_worldcover_evidence`, and `_fetch_sentinel_surface_evidence` to exercise real `classify_evidence` and FastAPI routing deterministically in 16s.
- **Ref:** `backend/test_fcm_real_integration.py`, `backend/test_land_validation.py`.
- **Follow-up:** Wait—did all 14 CI tests pass even with local `.env` populated?
- **Mistake to avoid:** Saying they only run on SQLite—we ran ALL 14 modules (`144/144 OK`) directly in `backend/` with local PostgreSQL 18 + local `.env` active!

### Q59. What are the biggest technical limitations of GeoPulse right now?
- **20s Answer:** Five honest ones: (1) **10m Sentinel-2 / WorldCover resolution** misses isolated small buildings `< 100–300 m²` when OpenStreetMap lacks village footprints; (2) **Public Overpass mirrors** rate-limit/time out under burst load; (3) **ISRO EOS-04 SAR soil moisture inversion** and **live IMD HTTP adapter** are not implemented yet; (4) **Web background push (VAPID Service Worker)** and **Web GitHub Actions CI** aren't implemented yet; and (5) **Root `LICENSE` file** is still pending.
- **Technical Depth:** Adding `Android UserSession EncryptedSharedPreferences`, Redis-backed rate limiting, and `Dockerfile`/`docker-compose.yml` are also clean hardening items.
- **Ref:** `project-context/TECHNICAL_EVALUATION_PREP/10_TESTING_AND_LIMITATIONS.md`.
- **Follow-up:** What happens in UI during an Overpass timeout?
- **Mistake to avoid:** Pretending Overpass is 100% reliable—show `LandValidationCard`'s `"Unavailable: OpenStreetMap Overpass"` provenance disclosure!

### Q60. If given two more weeks, what would you improve first?
- **20s Answer:** First, **integrate Microsoft/Google Open Buildings parquet datasets** locally via spatial index/DuckDB so rural building detection no longer depends solely on public Overpass mirror latency. Second, **add `web/` tests + `lintDebug` to GitHub Actions CI** with `Dockerfile`/`docker-compose.yml`. Third, **migrate Android `UserSession` to `EncryptedSharedPreferences` and add Service Worker VAPID Web Push**.
- **Technical Depth:** Follow closely by physical Android QA of `Screen7Activity` land-validation edge cases, adding an open-source `LICENSE` (e.g. Apache-2.0 / MIT), and finishing SAR soil moisture calibration on EOS-04 scenes.
- **Ref:** Directly aligned with verified architectural gaps observed across codebase audit.
- **Follow-up:** Why add Open Buildings before training a custom model?
- **Mistake to avoid:** Proposing massive R&D when pre-validated building footprint datasets directly solve rural OSM sparsity at zero runtime inference cost!
