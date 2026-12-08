# 12 — 10-Minute Live Technical Demonstration Script

> **Golden Rule Before You Start:** Check that PostgreSQL (`:5432`), Uvicorn (`http://127.0.0.1:8000/health`), and Vite (`http://127.0.0.1:5173`) are all running! Open two browser tabs side-by-side (`127.0.0.1:5173` for GeoPulse Web + `127.0.0.1:8000/docs` for FastAPI OpenAPI), plus keep your Android emulator/screenshots (`docs/screenshots/`) ready.

---

## Minute-by-Minute Demonstration Timeline

### 0:00 – 0:45 | 1. Project Introduction & Problem Framing
- **Show:** Login screen (`http://127.0.0.1:5173/login`) — clean, farmer-first, zero technical jargon.
- **Explain:** *"GeoPulse is a bilingual English/Tamil smart farm platform across Android, Web, and FastAPI/PostgreSQL. Unlike generic apps that invent fake satellite metrics during cloudy monsoons or let someone register an apartment building as a paddy field, GeoPulse combines shared agricultural land detection with physics-based FAO-56 agronomy and honest data provenance."*
- **Expected Question:** *"Do Android and Web duplicate calculations?"* -> Answer: *"Zero duplication; both call the same FastAPI server and PostgreSQL DB."*

### 0:45 – 1:45 | 2. Architecture Walkthrough
- **Show:** Architecture Mermaid diagram (from `02_SYSTEM_ARCHITECTURE.md`) or open `http://127.0.0.1:8000/docs` briefly.
- **Explain:** *"React/TypeScript (`web/`) and Kotlin/Compose (`app/`) talk over JWT-authenticated REST endpoints to FastAPI (`backend/main.py`, 80 routes). FastAPI orchestrates PostgreSQL 18, `LandValidationService` (Overpass + WorldCover + Sentinel-2), `UnifiedIntelligenceService`, FAO-56/NRCS/Stull hydrology & spray math, and `06:00 IST` FCM push notifications."*
- **Expected Question:** *"Why PostgreSQL instead of SQLite?"* -> Answer: *"Concurrent multi-user safety + PostgreSQL advisory locks (`pg_try_advisory_lock`) preventing duplicate morning notifications."*

### 1:45 – 2:30 | 3. Fresh Farmer Registration & Zero-Field Onboarding
- **Click:** On `/login` click **"Create Farm Account"** -> register a fresh farmer (`demo_viva_<time>@geopulse.test`, name `Karthik Farmer`, farm `Cauvery Viva Farm`).
- **Show:** Redirect to `/dashboard` showing **Step 2 of 2: Add your first field** cleanly with `0` fake seeded fields.
- **Explain:** *"Passwords hash with PBKDF2-HMAC-SHA256 at 600,000 iterations, and new accounts strictly start with zero dummy fields."*

### 2:30 – 3:15 | 4. Built-Up Parcel Rejection (Urban Apartment Test!)
- **Click:** Navigate to **`/fields`** (My Fields) -> Click **"Add New Field"**.
- **Enter:** Name: `"Chennai Urban Apartment"`, Coordinates: Latitude **`13.0400`**, Longitude **`80.2335`** -> Click **"Create Plot at Location"** -> Click **"Check Land Type First"**.
- **Show:** Wait ~3–6s for live satellite layers -> Red **`LandValidationCard`** renders: **`"⚠️ This doesn't appear to be agricultural land."`** (`Result: BUILT_UP · Reliability: HIGH`), `Built-up Surface: 82–93%`, `Cropland: 0%`, NDVI ~`0.20`, exact satellite date (`ESA WorldCover 10m + Sentinel-2 L2A`), and disabled/blocked registration (`HTTP 422` if submitted!).
- **Explain:** *"GeoPulse refuses to let non-agricultural buildings enter the system or receive urea/water advice. Notice too it honestly reports if Overpass timed out rather than pretending all sources answered."*
- **Expected Question:** *"What if a real farm has a small pump house or shed?"* -> Explain `< 120 m²` / `< 220 m²` minor-shed threshold keeping `< 5%` farm structures `AGRICULTURAL`.

### 3:15 – 4:45 | 5. Agricultural Field Drawing, Map Modes & Valid Approval
- **Click:** Click **"Clear & Select Another Field"**. Show **`Satellite View`** -> **`Hybrid`** (point out roads + village labels like *Kurungalur*) -> **`Road Map`** -> back to **`Hybrid`**. Toggle **`Marking Corners`** vs **`Pan & Zoom Only`**!
- **Enter:** Name `"Cauvery Paddy Plot"`, Latitude **`10.8155`**, Longitude **`79.1645`** -> Click **"Create Plot at Location"** -> Click **"Check Land Type First"** -> shows **`Verified Agricultural Land`** (`AGRICULTURAL`, high cropland %, green NDVI). Click **"Calculate Size & Save Field"** -> Parcel saves (~2.9 acres) and draws as a green GeoJSON polygon on the Hybrid map!
- **Expected Question:** *"What happens if I draw half farmland and half apartment?"* -> Explain **`MIXED`** outcome asking farmer to redraw only the crop portion.

### 4:45 – 5:45 | 6. Farmer-First Dashboard & Urgent Warnings
- **Click:** Navigate to **`Home` (`/dashboard`)**.
- **Show:** Top farm hero card, **Urgent Warnings Banner** (if spray risk/alerts exist), 4 condition cards with plain reliability pills (`Calculated estimate`, `Weather forecast`, `Not available yet`), Mandi highlights, Pending tasks.
- **Click:** Toggle **`தமிழ்` (Tamil)** -> UI labels update live -> switch back to `EN`.
- **Explain:** *"No software jargon—first card shows watering need, spray safety, crop health, and unread alerts cleanly."*

### 5:45 – 6:45 | 7. Weather, Spray Window & FAO-56 Irrigation
- **Click:** Navigate to **`Weather`** (`/weather`): show hourly strip, 7-day cards, Safe Spraying Window (wind/gusts/rain/temp), and Seed Sowing Variety guide.
- **Click:** Navigate to **`Advice` -> `Irrigation`** (`/irrigation`): switch method (`Drip` vs `Flood`), point out exact Litres & mm calculation + **"Report What You See on the Field"** (log a quick `30%` soil moisture note and show `USER_REPORTED` badge update!).
- **Expected Question:** *"Where did Open-Meteo `soil_moisture` get converted to %?"* -> Explain linear scaling between soil $\theta_{\text{wp}}$ and $\theta_{\text{fc}}$ (`IrrigationEngine.SOIL_HYDRAULIC_PROPERTIES`) + FAO-56 Eq. 89 depletion!

### 6:45 – 7:30 | 8. Crop Health (Satellite) & Honest Null/Benchmark Handling
- **Click:** **`Advice` -> `Satellite`** (`/satellite`).
- **Show:** Latest Sentinel-2 status (honest `"Waiting for clear sky"` / `null` if no pass stored yet, never fake green), Recharts time-series + non-hover summary pills, ICAR Yield Scenario Range, and Copernicus vs Bhoonidhi candidate comparison.
- **Explain:** *"Notice Bhoonidhi search hits without downloaded rasters stay strictly `METADATA_ONLY` (`ndvi: null`); we never treat catalog discovery as pixel measurement."*

### 7:30 – 8:15 | 9. Mobile-First Responsive Proof (`320px` / `390px`)
- **Action:** Press `F12` -> Toggle Device Toolbar -> Select `iPhone SE (375)` or `320 × 640`!
- **Show:** Clean stacked header with full-width field switcher row (`0` overlap), `Home | My Fields | Advice | Weather | Alerts` bottom bar, zero horizontal scrollbar, and navigate briefly to **`Nutrition & Market`** showing stacked mobile mandi cards instead of a horizontal-scrolling desktop table!

### 8:15 – 9:15 | 10. Backend Security, Database Audit & Android Parity
- **Show:** Open `http://127.0.0.1:8000/docs` OR run one quick terminal query showing PostgreSQL `fields` & `field_validations` rows (NEVER print `.env`!). Optionally point to `app-release.apk` / Android screenshots (`docs/screenshots/01`–`06`).
- **Explain:** *"Both Web and Android enforce the exact same anti-IDOR ownership check (`403` across accounts), PBKDF2 600k hashing, `HS256` JWT validation, and immutable `field_validations` audit trail in PostgreSQL."*

### 9:15 – 10:00 | 11. Honest Limitations & Conclusion
- **Explain:** Reiterate calmly: *"To summarize candidly: real Sentinel-2, WorldCover, Overpass, Open-Meteo, FAO-56 hydrology, land validation, Web responsive UI, and 144 backend CI + live DB tests are verified working today; while 10m pixels have small-shed limits, ISRO EOS-04 SAR soil moisture inversion is future work, Web background push awaits VAPID service workers, and post-validation Android UI needs live physical device verification alongside our `v1.0.0-rc1` APK baseline."*

---

## Emergency Backup Plan (If Anything Breaks Live!)

| Live Failure Scenario | Immediate Recovery Action | What to Explain Confidently |
| :--- | :--- | :--- |
| **Internet / Satellite STAC (`WorldCover`/`Sentinel-2`) Drops** | Switch cleanly to **Agronomy / Irrigation / Unified Dashboard** — show **`UNAVAILABLE`** card on `/fields` (`Retry Land Check` button, zero fake pass!) and show **Tier 4 Monthly Climatology / Tier 5 Soil Heuristic** degradation on Dashboard/Irrigation! | *"This proves our zero-dead-end AND zero-fabrication guarantees live: validation refuses fake farm registration (`UNAVAILABLE`) while active farms degrade cleanly to `VERY_LOW` climatology!"* |
| **Overpass API Times Out** | Completely normal! WorldCover 10m + Sentinel-2 L2A classify the parcel accurately while `LandValidationCard` prints `Unavailable: OpenStreetMap Overpass`. | Point directly to that disclosure line as live evidence of multi-source resilience and provenance transparency. |
| **Firebase / FCM Credentials Unconfigured** | Trigger **"Check My Fields Now"** on Web `/notifications` and show alerts appearing immediately inside the PostgreSQL **`NotificationEventModel` Inbox** (even while FCM logs simulation mode). | *"Push is a transport optimization; all 7 agronomic rule evaluations persist transactionally to `notification_events` so farmers never lose alerts."* |
| **Uvicorn / Vite Accidentally Stopped** | Have backup PowerShell commands ready (`uvicorn main:app --port 8000` + `npm run dev --port 5173`) OR show captured high-res screenshots in browser artifact folder / `docs/screenshots/` and run `unittest test_land_validation.py` locally (`16s`). | Never panic—stay calm, show architecture + live code + unit tests. |
