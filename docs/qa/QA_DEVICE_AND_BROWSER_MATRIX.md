# GeoPulse — QA Device, Emulator & Browser Verification Matrix (Baseline)

> **Baseline Commits:** Main `9ae9248e40df8c0c2b58bf6304c31ecb2880dc2f` | Web `0ebc43ec066f4c447c0154a5386845c7e6fffed9`  
> **Rule Applied:** Every cell below records strictly observed tool execution. Any untested or blocked condition is marked `NOT TESTED` or `BLOCKED` explicitly.

---

## 1. Web Browser Responsive & Basemap Matrix (Chrome / WebView via Playwright QA)

**Target:** Isolated QA Web (`http://127.0.0.1:5175`) connected to Isolated QA Backend (`http://127.0.0.1:8002`)  
**Engine:** Chromium (`webview_browser`) | **Host-Verified Origins:** `http://127.0.0.1:5175`

| Viewport (px) | Category | Pages Verified | Overflow (`scrollWidth <= innerWidth`) | Nav / Button Overlap | Status |
|---|---|---|---:|---:|---|
| **320 × 640** | Small Phone | `/notifications`, `/dashboard`, `/fields`, `/advisory`, `/nutrition-market` | `0` overflows | `0` overlaps | **PASS** |
| **360 × 800** | Compact Android | `/dashboard` (`345 <= 360`), `/fields` (`345 <= 360`), `/advisory` (`345 <= 360`) | `0` overflows | `0` overlaps | **PASS** |
| **390 × 844** | Common Smartphone (iPhone 14) | `/notifications`, `/dashboard`, `/fields`, `/advisory`, `/nutrition-market` | `0` overflows | `0` overlaps | **PASS** |
| **430 × 932** | Large Smartphone | `/dashboard` (`415 <= 430`), `/fields` (`415 <= 430`), `/advisory` (`415 <= 430`) | `0` overflows | `0` overlaps | **PASS** |
| **768 × 1024** | Tablet Portrait | `/dashboard` (`753 <= 768`), `/fields` (`768 <= 768`), `/advisory` (`753 <= 768`) | `0` overflows | `0` overlaps | **PASS** |
| **1024 × 768** | Tablet Landscape / Small Laptop | `/dashboard` (`1009 <= 1024`), `/fields` (`1009 <= 1024`), `/advisory` (`1009 <= 1024`) | `0` overflows | `0` overlaps | **PASS** |
| **1280 × 800** | Standard Laptop | Full E2E flow (`/register`, `/login`, `/forgot-password`, `/dashboard`, `/fields`, `/advisory`, `/irrigation`, `/satellite`, `/weather`, `/nutrition-market`, `/notifications`, `/settings`) | `0` overflows | `0` overlaps | **FIXED -> PASS** (`"Rain fell on plot"` & `"Spotted leaf"` both `200 OK` with `role="status"` banner & `86%` water balance update) |
| **1440 × 900** | Desktop Monitor | `/dashboard` (`1425 <= 1440`), `/fields` (`1425 <= 1440`), `/advisory` (`1425 <= 1440`) | `0` overflows | `0` overlaps | **PASS** |
| **1920 × 1080** | Full HD Desktop | `/dashboard` (`1905 <= 1920`), `/fields` (`1920 <= 1920`), `/advisory` (`1905 <= 1920`) | `0` overflows | `0` overlaps | **PASS** |

### Web Basemap & Browser Feature Checks
- **Satellite View (`Esri World_Imagery`):** `20` `HTTP 200` tile loads, `0` console errors — **PASS**
- **Hybrid (`World_Imagery` + `World_Transportation` + `World_Boundaries_and_Places`):** `14` + `15` + `16` `HTTP 200` tiles (`0` HTTP `>=400` errors; green polygon visible) — **PASS**
- **Road Map (`tile.openstreetmap.org`):** `HTTP 200` tiles, `0` console errors — **PASS**
- **Dark Mode Toggle (`<html class="dark">`) & Tamil/English Toggle:** Rendered cleanly & persisted — **PASS**
- **Browser Offline Simulation (`setOffline()`):** **NOT TESTED** in isolated Playwright sandbox (`page.evaluate` / `setOffline` unsupported by worker sandbox); Web offline behavior inspected via Vitest/code path only.
- **Standalone Firefox / Safari WebKit:** **NOT TESTED** (Chromium engine only available on host QA sandbox).

---

## 2. Android Device & Emulator Matrix (`Pixel_10_Pro` / `emulator-5554`)

**Device:** Android Emulator `Pixel_10_Pro` (`x86_64`, API `37.2`, `1280×2856` display)  
**Build Tested:** `app/build/outputs/apk/debug/app-debug.apk` routed via `adb reverse tcp:8000 tcp:8002` to QA Backend  
**Physical Phone (`adb devices` hardware):** None connected (`NOT TESTED`)

| Scenario | Observed Android Behavior | Measured Metric / Evidence | Verdict |
|---|---|---|---|
| **Fresh Install & Cold Launch** | `am start -W -S com.geopulse.app/.MainActivity` | `LaunchState: COLD`, `SplashActivity`, `TotalTime: 1571 ms` | **PASS** |
| **Welcome & 3-Step Onboarding** | Welcome -> Get Started -> 3 steps -> Sign In | Clean navigation, zero overlap | **PASS** |
| **Authentication (Farmer B Sign-In)** | Signed in against `127.0.0.1:8002`, dashboard & fields loaded | `200 OK` on `/dashboard`, `/fields`, `/notifications` | **PASS** |
| **Notification Permission Prompt** | System prompt shown cleanly (`Allow` accepted, FCM token synced `200 OK`) | `qa_b_signedin.png` | **PASS** |
| **GPS Permission Denied** | Tapped `Don't allow`; toast/banner `"Location permission denied. Map remains focused on farm."` — no crash | `qa_android_gps_denied.png` | **PASS** |
| **Portrait Bottom Nav Inset** | Floating bottom navigation bar (`DEF-009`) | Baseline overlapped cards on all 4 screens -> **Post-fix:** `Column(HorizontalPager(weight(1f)))` separates bottom bar cleanly (`qa_postfix_home/fields/activity/profile.png`: `0` overlap) | **FIXED -> PASS** |
| **Farmer Copy & Data Consistency** | Raw `METADATA_ONLY`, `Healthy` on `No Obs.`, `1 Notices`, map card text | Baseline had all 4 defects (`DEF-010`) -> **Post-fix:** Plain `"Using weather & soil water balance"`, `"Verified Parcel"`, `"1 Notice"`, `"Soil Water: 74%"` / `"Check Condition below"` | **FIXED -> PASS** |
| **Satellite Zoom & Tile Rendering** | Esri zoom ceiling (`DEF-010`) | Baseline showed `"Map data not yet available"` until zooming out 3x -> **Post-fix:** `setMaxZoomPreference(16.5)` loads sharp green tiles immediately on Home & Fields; Fullscreen FAB clear | **FIXED -> PASS** |
| **Draw Polygon -> `Verify & Save` (Live)** | 4-vertex boundary check (`DEF-008`) | Baseline aborted at `15s` `readTimeout` -> **Post-fix:** `45s` `readTimeout` + `4.61s` concurrent Overpass cap; `:8002` logged `POST /validate-land 200 OK` cleanly | **FIXED -> PASS** |
| **Landscape Screen Rotation** | Rotated (`user_rotation 1`) without crash, rendered Home in landscape cleanly | `qa_android_landscape.png` | **PASS** |
| **Offline Network Drop (`wifi + data off`)** | Network disconnected banner (`DEF-010`) | Baseline showed zero warning -> **Post-fix:** Renders amber `"Offline mode — showing saved farm records. Reconnect to refresh live weather & satellite checks."` banner (`qa_postfix_offline.png`) | **FIXED -> PASS** |
| **FCM Real Push Delivery to Hardware** | Background push receipt on physical device | No physical GMS device / firebase console push sent live | **BLOCKED (Physical Device N/A)** |
