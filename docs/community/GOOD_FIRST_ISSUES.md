# Starter Tasks & Contributor Backlog (`good first issue` / `help wanted`)

Every task below is verified against the current codebase, runs cleanly with local SQLite and offline test suites, and requires **zero external API keys or private credentials**. Maintainers can promote each item directly into GitHub Issues using the labels shown.

---

### Task 1: Replace Pydantic v2 `.dict()` and FastAPI `@app.on_event` Deprecations
- **Labels:** `good first issue`, `backend`, `python`
- **Problem:** FastAPI and Pydantic v2 emit deprecation warnings on every backend startup and preference-update call (`update_data.dict(exclude_unset=True)` and `@app.on_event("startup"/"shutdown")`).
- **Why it matters:** Keeps test output clean and prevents breaking changes in future FastAPI/Pydantic major upgrades.
- **Expected result:** `main.py` uses a FastAPI `lifespan` context manager and `model_dump(exclude_unset=True)` with zero behavioral regressions.
- **Suggested files:** `backend/main.py` (`startup_event`, `shutdown_event`, `update_notification_preferences`)
- **Acceptance criteria:** Zero Pydantic `.dict()` / FastAPI `on_event` deprecation warnings during test execution; startup secret check (`validate_secret_configuration()`) and scheduler lifecycle remain identical.
- **How to test:** Run `cd backend && python -W default -m unittest test_fcm_notifications.py test_final_release_security.py`.
- **Estimated difficulty:** Easy (`good first issue`: Yes — great first Python PR).

---

### Task 2: Modernize `datetime.utcnow()` to Timezone-Aware `datetime.now(timezone.utc)`
- **Labels:** `good first issue`, `backend`, `python`
- **Problem:** Multiple backend files call deprecated `datetime.utcnow()` (scheduled for removal in future Python releases), mixing naive UTC timestamps with timezone-aware timestamps.
- **Why it matters:** Prevents Python 3.12+ deprecation noise and eliminates subtle timezone comparison bugs in scheduler/freshness calculations.
- **Expected result:** Consistent UTC helper (preserving serialized ISO formatting where API schemas expect it) across backend routers and services.
- **Suggested files:** `backend/main.py`, `backend/models.py`, `backend/services/provider_health_monitor.py`, `backend/services/provider_registry.py`
- **Acceptance criteria:** No new naive/aware `TypeError` comparisons; all offline backend tests pass.
- **How to test:** Run the 12-module CI offline suite in `backend/`.
- **Estimated difficulty:** Easy (`good first issue`: Yes).

---

### Task 3: Add Missing GDD Phenology Thresholds (`sugarcane`, `soybean`, `tomato`, `potato`, `onion`)
- **Labels:** `good first issue`, `agronomy`, `backend`
- **Problem:** `CROP_BASE_TEMPERATURES` in `agricultural_prediction_engine.py` and `IrrigationEngine.CROP_COEFFICIENTS` define `sugarcane`, `soybean`, `tomato`, `potato`, and `onion`, but `CROP_GDD_STAGES` omits them and silently falls back to `default` (1500 GDD), which misestimates long-duration crops like sugarcane.
- **Why it matters:** Real farmers cultivating sugarcane, pulses, or vegetables rely on accurate crop stage transitions for irrigation and harvest timing.
- **Expected result:** Literature-backed GDD stage thresholds added to `CROP_GDD_STAGES` with inline source citations and unit tests.
- **Suggested files:** `backend/services/agricultural_prediction_engine.py`, `backend/test_agricultural_prediction_engine.py`
- **Acceptance criteria:** Every crop key present in `CROP_BASE_TEMPERATURES` has an explicit entry in `CROP_GDD_STAGES`; unit test verifies each crop's progression.
- **How to test:** `cd backend && python -m unittest test_agricultural_prediction_engine.py test_scientific_rigor.py`.
- **Estimated difficulty:** Easy–Medium (`good first issue`: Yes, great for agronomy/Python contributors).

---

### Task 4: Add `lintDebug` and `fix/**` Branch Trigger to Android CI Workflow
- **Labels:** `good first issue`, `ci`, `android`
- **Problem:** `.github/workflows/android.yml` currently triggers only on `main`, `feature/**`, and `chore/**` (missing `fix/**`), uses `@v4` actions, and runs `testDebugUnitTest` without `lintDebug`.
- **Why it matters:** Keeps Android PRs consistent with `backend.yml` so broken fixes or lint errors are caught automatically.
- **Expected result:** Updated `android.yml` running `./gradlew testDebugUnitTest lintDebug --no-daemon` on `fix/**` as well as `feature/**` and `main`.
- **Suggested files:** `.github/workflows/android.yml`
- **Acceptance criteria:** Valid GitHub Actions YAML; local `./gradlew testDebugUnitTest lintDebug --no-daemon` succeeds with 0 errors.
- **How to test:** Validate locally with `./gradlew testDebugUnitTest lintDebug --no-daemon` and YAML syntax check.
- **Estimated difficulty:** Easy (`good first issue`: Yes).

---

### Task 5: Jetpack Compose Screen-Reader Accessibility (`contentDescription`) Audit
- **Labels:** `good first issue`, `android`, `accessibility`
- **Problem:** Multiple `Icon(...)` composables in authentication and dashboard screens pass `contentDescription = null` on meaningful visual indicators or interactive controls.
- **Why it matters:** Farmers and agronomists using TalkBack screen readers need concise semantic labels on buttons and alerts, while purely decorative icons should remain documented as such.
- **Expected result:** Interactive or informative icons receive concise localized descriptions via `GeoLanguageManager.t(...)`, and decorative icons are clearly left intentional.
- **Suggested files:** `app/src/main/java/com/geopulse/app/LoginActivity.kt`, `CreateAccountActivity.kt`, `ForgotPasswordActivity.kt`, `Screen7Activity.kt`, `GeoComponents.kt`
- **Acceptance criteria:** Password-visibility toggles and alert icons have clear accessibility labels; `lintDebug` and unit tests pass.
- **How to test:** `./gradlew testDebugUnitTest lintDebug --no-daemon` + TalkBack check on emulator.
- **Estimated difficulty:** Easy (`good first issue`: Yes).

---

### Task 6: Clean Up Residual Mixed-Language Strings in Weather & Spray Advisories
- **Labels:** `good first issue`, `localization`, `android`
- **Problem:** Runtime UI screenshots show mixed Tamil/English strings (for example, Tamil gust text appearing in English mode and English CTA buttons remaining untranslated when Tamil mode is active on the Weather screen).
- **Why it matters:** Improves clarity for both English-speaking global testers and Tamil-speaking farmers.
- **Expected result:** Every user-facing string on Weather & Spray Advisory cards consistently follows `GeoLanguageManager.isTamil`.
- **Suggested files:** `app/src/main/java/com/geopulse/app/GeoComponents.kt`, `app/src/main/java/com/geopulse/app/util/GeoLanguageManager.kt`
- **Acceptance criteria:** English mode shows 100% English strings; Tamil mode shows clean Tamil labels for primary CTAs and weather gusts.
- **How to test:** Extend `LocalizationUnitTest.kt` and run `./gradlew testDebugUnitTest`.
- **Estimated difficulty:** Easy (`good first issue`: Yes — contributors who only speak English can fix EN-mode leaks and flag missing `ta` strings cleanly).

---

### Task 7: Expand `SecondaryScreenDataHonestyTest` for Yield, Soil Workability & Tamil Branching
- **Labels:** `good first issue`, `testing`, `kotlin`
- **Problem:** `SecondaryScreenHelper` supports both English and Tamil formatting plus edge cases like zero-area fields or missing crop stages, which are only partially covered in JVM tests.
- **Why it matters:** Guards against regressions re-introducing fabricated crop numbers or unhandled `0.0` area edge cases.
- **Expected result:** Additional JUnit test cases covering zero-area parcels, unknown crops, and both `isTamil = false` and `isTamil = true` formatting branches.
- **Suggested files:** `app/src/main/java/com/geopulse/app/util/SecondaryScreenModels.kt`, `app/src/test/java/com/geopulse/app/SecondaryScreenDataHonestyTest.kt`
- **Acceptance criteria:** All new unit tests pass on JVM without requiring Android emulator/device.
- **How to test:** `./gradlew testDebugUnitTest --no-daemon`.
- **Estimated difficulty:** Easy (`good first issue`: Yes).

---

### Task 8: Document Request/Response Examples in FastAPI Pydantic Schemas
- **Labels:** `good first issue`, `documentation`, `fastapi`
- **Problem:** Many schemas in `backend/schemas.py` lack `Field(..., description=..., examples=[...])` metadata, leaving `/docs` (Swagger UI) with generic placeholder strings.
- **Why it matters:** Clear Swagger examples drastically speed up onboarding for new frontend/mobile contributors and researchers inspecting the API.
- **Expected result:** Representative, honest examples added for field drawing, fertilizer calculator, irrigation, and provider-health schemas.
- **Suggested files:** `backend/schemas.py`, `backend/main.py`
- **Acceptance criteria:** `uvicorn main:app` renders updated `/openapi.json` without validation regressions; `test_api.py` passes.
- **How to test:** Start local Uvicorn and inspect `http://localhost:8000/docs`, then run `python -m unittest test_final_release_security.py`.
- **Estimated difficulty:** Easy (`good first issue`: Yes).

---

### Task 9: Display Live Perimeter & Area Feedback While Tracing Polygons in `MapLibreGisMap`
- **Labels:** `help wanted`, `gis`, `android`
- **Problem:** While tapping vertices on the MapLibre GIS parcel editor, users only see the final area after saving or closing the polygon rather than live vertex-by-vertex feedback.
- **Why it matters:** Helps farmers avoid self-intersecting or unexpectedly oversized/undersized field boundaries before submitting to the backend.
- **Expected result:** Compact live badge displaying vertex count and approximate geodesic area/perimeter once $\ge 3$ points are placed.
- **Suggested files:** `app/src/main/java/com/geopulse/app/map/MapLibreGisMap.kt`, `app/src/test/java/com/geopulse/app/NavigationAndGeospatialUnitTest.kt`
- **Acceptance criteria:** Pure-Kotlin area/perimeter helper covered by JVM unit tests; map UI updates smoothly on vertex tap and undo.
- **How to test:** `./gradlew testDebugUnitTest --no-daemon` + interactive parcel draw verification on Android Emulator.
- **Estimated difficulty:** Medium (`help wanted`).

---

### Task 10: Surface Satellite/Weather Data-Freshness Age Pill on Dashboard Cards
- **Labels:** `help wanted`, `android`, `ui-ux`
- **Problem:** Dashboard condition cards display model status cleanly, but timestamp age (`Live`, `Updated X hours ago`, `Stale`) from backend freshness telemetry is not uniformly surfaced on secondary summary views.
- **Why it matters:** Farmers making spray or irrigation decisions need immediate visibility into whether weather/satellite metadata is 1 hour old or 14 days old.
- **Expected result:** Reusable Compose freshness badge component displaying timestamp age consistently across weather and soil cards.
- **Suggested files:** `app/src/main/java/com/geopulse/app/GeoComponents.kt`, `app/src/main/java/com/geopulse/app/network/NetworkModels.kt`
- **Acceptance criteria:** Displays explicit fallback text (`Timestamp unavailable`) when timestamp strings are null/malformed; unit tests verify label formatting.
- **How to test:** `./gradlew testDebugUnitTest lintDebug --no-daemon`.
- **Estimated difficulty:** Medium (`help wanted`).

---

### Task 11: Add Edge-Case Raster Windowing Tests for Tiny, Sliver & Out-of-Bounds Polygons
- **Labels:** `help wanted`, `gis`, `remote-sensing`, `python`
- **Problem:** `raster_processing_service.py` clips remote-sensing GeoTIFF/COG bands using Shapely polygons and `tifffile`/`pyproj`, which can encounter sub-pixel polygons or partial-tile overlaps in real smallholder plots.
- **Why it matters:** Smallholder fields are often under 1 acre; raster clipping must either extract valid intersecting pixels or return honest `UNAVAILABLE` states without dividing by zero.
- **Expected result:** Synthetic GeoTIFF unit tests covering sub-pixel polygons, out-of-bounds WKT coordinates, and zero/nodata-only masks.
- **Suggested files:** `backend/services/raster_processing_service.py`, `backend/test_complete_satellite_pipeline.py`
- **Acceptance criteria:** Tests run 100% offline with synthetic in-memory/temp GeoTIFF arrays using `numpy` + `tifffile`; zero crashes or fabricated indices.
- **How to test:** `cd backend && python -m unittest test_complete_satellite_pipeline.py test_satellite_p0_fixes.py`.
- **Estimated difficulty:** Medium (`help wanted`).

---

### Task 12: Document Extensible Localization Architecture (`strings.xml` / Multi-Locale Contributor Path)
- **Labels:** `good first issue`, `documentation`, `localization`
- **Problem:** Language strings are currently paired inline via `GeoLanguageManager.t(en, ta)`, making it hard for contributors speaking Hindi, Telugu, Kannada, Marathi, Spanish, or Swahili to add new agricultural regions.
- **Why it matters:** Scaling GeoPulse beyond Tamil Nadu to global smallholder communities starts with separating string catalogs cleanly or providing a documented localization architecture.
- **Expected result:** Architectural ADR/guide in `docs/architecture/` evaluating Android `values-<lang>/strings.xml` + backend i18n keys while keeping instant in-app switching working.
- **Suggested files:** `app/src/main/java/com/geopulse/app/util/GeoLanguageManager.kt`, `docs/architecture/SYSTEM_ARCHITECTURE.md`
- **Acceptance criteria:** Concrete migration plan reviewed by maintainers with zero breaking changes to existing `en`/`ta` behavior.
- **How to test:** Documentation review + markdown link verification.
- **Estimated difficulty:** Easy (`good first issue`: Yes).
