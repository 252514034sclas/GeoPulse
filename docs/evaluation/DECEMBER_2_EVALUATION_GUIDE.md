# GeoPulse — December 2 Evaluation Demonstration Guide

**Demonstration Date:** December 2, 2026  
**Demonstration Target:** Evaluator Viva & Live System Demonstration  

---

## 1. Demonstration Setup & Pre-Flight Checklist

Before launching the demonstration:
1. **Start PostgreSQL 18:**
   ```powershell
   & "C:\Users\SCAD LAB\pgsql\bin\postgres.exe" -D "C:\Users\SCAD LAB\pgsql\data" -p 5432
   ```
2. **Start FastAPI Backend Server:**
   ```powershell
   cd "C:\Users\SCAD LAB\AndroidStudioProjects\GeoPulse\backend"
   .\venv\Scripts\Activate.ps1
   python -m uvicorn main:app --host 0.0.0.0 --port 8000
   ```
3. **If Testing on Physical Phone via USB Cable:**
   ```powershell
   & "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" reverse tcp:8000 tcp:8000
   ```
4. **If Testing on Physical Phone via Wi-Fi LAN:**
   - Ensure PC and phone are on the same Wi-Fi.
   - Open GeoPulse on phone -> Profile/Settings -> Server URL -> Tap **Set Host IP** (`http://172.23.176.200:8000/`) -> Tap **Test Connection**.

---

## 2. Notification Subsystem Status for Demonstration

During evaluation, understand the exact verified status of the notification engine:

> [!NOTE]
> **Firebase Cloud Messaging Status:** The backend operates in local `SIMULATION_MODE`. Dummy or placeholder configurations in `app/google-services.json` are **NOT** represented as production-ready. Genuine FCM HTTP v1 delivery is fully wired in `fcm_service.py` and activates automatically when credentials (`FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY`) are provided in the environment. Live evaluation demonstrates both system status bar alerts and in-app advisory delivery via the Alert Center (Screen 10).

| Capability | Correct Status | Demonstration Context |
|---|---|---|
| **Weather decision generation** | **Implemented & Tested** | 7 agronomic rules generate field-specific warnings answering: What to do, When to do it, Why to do it, and Consequence of ignoring. |
| **Tamil and English advisories** | **Implemented & Tested** | Rendered in Screen 10 Alert Center and system notifications in both languages. |
| **Android notification channels** | **Implemented & Tested** | 5 exact channels configured: `geopulse_critical` (IMPORTANCE_HIGH), `geopulse_weather` (IMPORTANCE_HIGH), `geopulse_irrigation` (IMPORTANCE_DEFAULT), `geopulse_crop_health` (IMPORTANCE_DEFAULT), and `geopulse_agronomy` (IMPORTANCE_DEFAULT). |
| **Android 13+ permission & routing** | **Implemented & Tested** | `POST_NOTIFICATIONS` runtime check in `MainActivity` and `Screen7Activity`. Single-top intent routing via `onNewIntent` and `FLAG_ACTIVITY_SINGLE_TOP` prevents duplicate activities. |
| **PostgreSQL notification persistence** | **Implemented & Tested** | Advisories persisted to `notification_events` and `notification_deliveries`. |
| **Multi-worker advisory locking** | **Implemented & Tested** | `pg_try_advisory_lock(88291044)` prevents concurrent worker duplicate runs. |
| **Scheduler restart recovery** | **Implemented & Tested** | Recovers last daily run date from database on restart. |
| **Quiet-hours emergency bypass** | **Implemented & Tested** | Critical/High weather warnings bypass quiet hours. |
| **FCM HTTP v1 configuration** | **Implemented & Tested in Simulation** | Environment loading verified; runs in simulation mode; multicast delivery supported. |
| **Stale token auto-deactivation** | **Implemented & Tested** | When FCM returns unregistered or entity-not-found errors, the device token is deactivated (`is_active = False`) in PostgreSQL. |
| **Multi-device delivery per farmer** | **Implemented & Tested** | Farmers can register multiple devices (phones, tablets); notification evaluations automatically dispatch to all active registered devices. |
| **Live remote FCM delivery** | **Pending production credentials and cloud deployment** | Remote Google push is NOT active without Google Cloud credentials; advisories delivered in-app and simulated in backend logs. |
| **In-process scheduler** | **Implemented & Tested** | Operates as local asyncio daemon (06:00 IST in `Asia/Kolkata`). |
| **External cloud scheduler** | **Not deployed** | Cloud cron (AWS EventBridge/Cloud Scheduler) not deployed in this environment. |
| **Emulator notification UI** | **Verified** | Tested on `emulator-5554` with in-app display and status bar notifications. |
| **Physical fleet delivery** | **Pending** | Tested on single phone via ADB bridge; multi-device fleet acceptance pending live production rollout. |

---

## 3. Recommended Live Demonstration Flow

### Stage 1: Farmer Authentication & Welcome
1. Launch GeoPulse.
2. Select language: **Tamil (தமிழ்)** or **English**.
3. Sign in using the pre-seeded demo farmer:
   - **Email:** `farmer_97aa1a0a@geopulse.com`
   - **Password:** `SecurePass123!`
4. Verify Welcome card displays: *"Welcome, Murugan Palanisamy 👋"*.

### Stage 2: Main Dashboard & Farm Condition Cards
1. Show summary cards:
   - **Crop Health:** Sentinel-2 NDVI `0.33` (Stressed) / Health status.
   - **Soil Water:** `72%` (Moist) / FAO-56 irrigation requirement.
   - **Weather:** `28°C` / Spray safe evaluation.
   - **Farm Alerts:** Direct link to active advisories.

### Stage 3: Interactive GIS Satellite Map & Fullscreen Mode
1. Tap **Fields** tab (or Map view on Home).
2. Demonstrate MapLibre raster satellite imagery (Esri World Imagery + Sentinel-2 tile overlay).
3. Tap the **Fullscreen Map** icon in the map tool rail.
4. Verify map expands edge-to-edge with zero recreation, preserving field polygon boundary.
5. Demonstrate pan, pinch-to-zoom, and tap Back button to return to docked layout.

### Stage 4: Weather & Spray Safety Window (Screen 14)
1. Tap Weather card.
2. Highlight microclimate parameters: Wind speed, wind gusts, temperature, relative humidity, UV index.
3. Show **Spray Window Verdict**: Clearly explains whether foliar application is safe today or must be postponed due to wind drift or rain.

### Stage 5: In-App Alert Center (Screen 10) & Bilingual Localization
1. Tap notification bell icon in top bar.
2. Show 4 active agricultural advisories.
3. Demonstrate genuine Tamil translations:
   - *"மருந்து தெளிக்க சாதகமற்ற வானிலை: Cauvery Samba Paddy Plot"* (Unfavorable weather for spraying).
   - *"மழை முன்னறிவிப்பு: Kongu Cotton Parcel-ல் நீர்ப்பாசனத்தை ஒத்திவைக்கவும்"* (Rain forecast: postpone irrigation).

---

## 4. Anticipated Viva & Evaluation Questions

### Q1: How does GeoPulse calculate crop water requirements?
> **Answer:** GeoPulse uses the FAO-56 single-crop coefficient methodology. Reference evapotranspiration ($ET_0$) is computed using the Penman-Monteith equation fed by Open-Meteo radiation, temperature, and wind data. Field crop coefficients ($K_c$) are applied based on phenological stage to track root-zone soil water depletion against Readily Available Water ($RAW$).

### Q2: Why does the system run in simulation mode for remote push?
> **Answer:** For open-source evaluation and local demonstration, the backend runs in secure local simulation mode without embedding private Google Cloud service account keys in the repository. In-app advisories are delivered via REST polling (`GET /api/v1/notifications`). In production cloud deployment, setting the `FIREBASE_CREDENTIALS_JSON` environment variable enables HTTP v1 push without code changes.

### Q3: How are multi-worker race conditions prevented during daily evaluations?
> **Answer:** The backend uses PostgreSQL session-level distributed advisory locks (`SELECT pg_try_advisory_lock(88291044)`). When multiple server workers or container instances run, only one acquires the lock. Others receive `status: "skipped"` with zero duplicate notifications.
