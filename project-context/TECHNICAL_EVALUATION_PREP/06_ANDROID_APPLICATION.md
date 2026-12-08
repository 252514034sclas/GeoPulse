# 06 — Android Application Architecture & Screen Journey

---

## 1. Build & Core Stack ([`app/build.gradle.kts`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/build.gradle.kts))

- **Application ID:** `com.geopulse.app` (`minSdk 26`, `compileSdk 37`, `targetSdk 37`)
- **Language & UI:** Kotlin `2.2.10`, AGP `9.4.1`, Jetpack Compose BOM `2026.02.01`, Material 3
- **Networking:** Retrofit `2.11.0`, `converter-gson`, OkHttp `4.12.0` (`cleartextTrafficPermitted="false"` in `network_security_config.xml`)
- **Maps:** MapLibre Native Android SDK `11.11.0`
- **Push:** Firebase BoM `33.12.0` (`firebase-analytics`, `firebase-messaging`)
- **Permissions (`AndroidManifest.xml`):** `INTERNET`, `ACCESS_NETWORK_STATE`, `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`, `POST_NOTIFICATIONS` (`allowBackup="false"`).

---

## 2. Structural Layers

1. **Entry & Safe Routing (`MainActivity.kt`):**
   - Non-UI router initializing `ThemePreferences`, `GeoLanguageManager`, `ApiClient`, `UserSession`, and FCM channels.
   - Requests Android 13+ notification permission and syncs the device FCM token (`registerDeviceWithBackend`).
   - Validates incoming push/external deep links (`TARGET_SCREEN` / `OPEN_NOTIFICATION_CENTER`) against a 27-entry `ALLOWED_DESTINATIONS` allowlist, enforces login on protected screens, verifies `FIELD_ID` ownership (`UserSession.isFieldOwned`), and strips injected auth keys (`auth_token`, `token`, `user_id`, `password`, `email`, `api_key`, `IS_LOGGED_IN`) via `sanitizeIntentExtras`.
2. **State, Localization & Session:**
   - [`UserSession.kt`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/network/UserSession.kt): Persists JWT `auth_token`, `user_id`, farmer profile, `selected_field_id`, and `owned_field_ids` in `MODE_PRIVATE` `SharedPreferences` (`"geopulse_user_session"`). *(Honest security note: uses `MODE_PRIVATE` SharedPreferences rather than `EncryptedSharedPreferences`.)*
   - [`GeoLanguageManager.kt`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/util/GeoLanguageManager.kt): Compose `mutableStateOf("en"|"ta")` backed by `"geopulse_language_prefs"`, localized unit formatters (`formatArea`, `formatVolume`, etc.), plus `GeoStrings`.
3. **Networking & Repository:**
   - [`GeoPulseApiService.kt`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/network/GeoPulseApiService.kt): Declares **38** Retrofit endpoints.
   - [`GeoPulseRepository.kt`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/network/GeoPulseRepository.kt): Wraps network calls in `withContext(Dispatchers.IO)`, parses HTTP `422` validation details cleanly into `FieldCreateOutcome.ValidationRejected` (`BUILT_UP`, `MIXED`, `UNCERTAIN`, `UNAVAILABLE`), and prevents UI crashes by returning typed unavailable/provisional objects on offline exceptions (note: `validateLandPolygon` returns `UNAVAILABLE` with `canRegister = false` offline—never fake valid!).
4. **Maps (`map/`):**
   - `MapConfig.kt` defines 5 styles (`SATELLITE`, `STREETS`, `HYBRID` [Esri imagery + `World_Boundaries_and_Places`], `DARK_GIS`, `LIGHT_GIS`) persisted to `"geopulse_map_prefs"`.
   - `InteractiveSatelliteFarmMap.kt` & `MapLibreGisMap.kt` render polygons and capture corner tap coordinates in drawing mode (`GeospatialMath.latLngListToWkt`).
5. **Firebase Notifications (`notifications/`):**
   - [`GeoPulseFirebaseMessagingService.kt`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/notifications/GeoPulseFirebaseMessagingService.kt) registers **5 OS notification channels** (`geopulse_critical`, `geopulse_weather`, `geopulse_irrigation`, `geopulse_crop_health`, `geopulse_agronomy`), renders EN/TA alerts based on `UserSession.getLanguage`, updates `NotificationRepository`, and routes notifications safely back through `MainActivity`.

---

## 3. Complete Screen-by-Screen Farmer Journey

### Auth & Onboarding Flow (`6 Activities`)
1. `SplashActivity`: 1800ms pulsing leaf splash -> `Screen7Activity` (if logged in) or `WelcomeActivity`.
2. `WelcomeActivity`: Bilingual EN/TA welcome -> `OnboardingActivity` or `LoginActivity`.
3. `OnboardingActivity`: 3-slide feature carousel -> `LoginActivity`.
4. `LoginActivity`: Email/password login calling `POST api/v1/auth/login` -> `Screen7Activity`.
5. `CreateAccountActivity` *(note: class is `CreateAccountActivity`, not `RegisterActivity`)*: Farmer signup calling `POST api/v1/auth/register` -> `Screen7Activity`.
6. `ForgotPasswordActivity`: Calls `POST api/v1/auth/forgot-password` and shows honest `emailSent` / `DELIVERY_UNAVAILABLE` status.

### Main Hub: `Screen7Activity` (4-Tab `HorizontalPager` + `DraggableBottomDock`)
- **Tab 0 — `PremiumHomeScreen` (`ui/premium/PremiumComponents.kt`):**
  - Farm header + Bell (`GeoNotificationDialog`) + Avatar (Tab 3).
  - Mini Map card (`InteractiveSatelliteFarmMap`) -> Tab 1 fullscreen or `Screen17`.
  - 2×2 Condition Cards: Crop Health (`Screen11`), Soil Water (`Screen12`), Weather (`Screen14`), Alerts (`GeoNotificationDialog`).
  - Today's Advice (`Screen20` + Kisan Call Center `18001801551`) & Upcoming Tasks.
- **Tab 1 — `FullGisMapTab` (`Screen7Activity.kt` lines 530–840):**
  - Field selector chips (`UserSession.setSelectedFieldId`) & basemap/layer chips (`Crop Health`, `Soil Water`, `Satellite View`, `Trace Boundary`).
  - **Land Validation & Drawing Flow:** Farmer taps >= 3 corners -> live geodesic acres/ha badge updates -> tapping Save shows `"Checking satellite imagery and land maps to verify farmland..."`, calls `validateLandPolygon(wkt)` -> if `isAgriculturalValid` is `false`, blocks saving and displays warning/retry card; if valid, calls `createValidatedDrawnField(...)` -> syncs irrigation & sowing summaries!
  - Quick links to `Screen17`, `Screen11`, `Screen12`, `Screen13`, `Screen18`, `Screen16`.
- **Tab 2 — `FullAdvisoryTab`:** Live spray/irrigation `todayTasks` + upcoming activities + module shortcuts. *(Honest limitation: contains 3 hardcoded static cards below live tasks.)*
- **Tab 3 — `FullProfileSettingsTab`:** Profile display, EN/TA language toggle, theme toggle (`Light`/`Dark`/`System`), links to `Screen29`, `Screen28`, `Screen30`, `Screen26`, `Screen27`, `Screen22`, and Sign Out (`unregisterDeviceWithBackend` -> `UserSession.clearSession`).

### Specialized Domain Screens (`Screen11Activity`..`Screen30Activity`, rendered via `GeoComponents.kt`)
- `Screen11`: Vegetation Health (NDVI, revisit notice) | `Screen12`: Soil Moisture | `Screen13`: FAO-56 Irrigation Timing | `Screen14`: Weather, Spray Window, 24h/7d Forecasts & 7d ERA5 History | `Screen15`: Pest Scouting Advisory | `Screen16`: Yield Estimator | `Screen17`: Field Boundary Summary | `Screen18`: Crop & Sowing Calendar | `Screen19`: Field Operations Workability | `Screen20`: Fertilizer Plan (NPK) | `Screen21`: Harvest & Storage | `Screen22`: Farm Budget & Expenses | `Screen24`: Satellite Pass History | `Screen25`: Organic Soil Carbon Status | `Screen26`: AI Agronomist Chat (`askAgronomist` + Quick Dry/Moist Observation buttons) | `Screen27`: Mandi Market Prices & Guidance | `Screen28`: Notification Center | `Screen29`: App Settings, Custom Server URL & Map Basemap Config | `Screen30`: GeoJSON Export & Share via `FileProvider`.
- *(Honest codebase observation: `Screen8Activity` & `Screen9Activity` duplicate Tabs 1–2 with no in-app callers; `Screen23Activity` has no in-app caller; `Screen10Activity` duplicates Tab 3 and its logout omits `clearSession`.)*

---

## 4. Concrete Android Button-to-Backend Click Flow

1. Farmer draws field corners in **Tab 1 (`FullGisMapTab`)** and clicks **"Save"**.
2. Button handler sets `isSubmitting = true` and runs `repository.validateLandPolygon(wkt, liveArea.areaAcres)` on `Dispatchers.IO`.
3. `Retrofit` invokes `@POST("api/v1/fields/validate-land")` (`GeoPulseApiService.validateLand`) -> `OkHttp` injects JWT -> FastAPI runs Overpass + WorldCover + Sentinel-2 -> returns JSON (`BUILT_UP` or `AGRICULTURAL`).
4. If rejected (`!validation.isAgriculturalValid`), `landValidation` Compose state displays the warning banner and aborts before creation.
5. If valid, `repository.createValidatedDrawnField(...)` invokes `@POST("api/v1/fields/draw")` -> FastAPI re-validates, stores `FieldModel` + `FieldValidationRecordModel` in PostgreSQL -> returns `FieldDto` -> UI adds zone cleanly and loads `/irrigation` & `/sowing-recommendation`.
