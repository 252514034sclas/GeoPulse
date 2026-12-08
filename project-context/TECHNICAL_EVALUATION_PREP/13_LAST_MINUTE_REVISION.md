# 13 — Last-Minute Evaluation Revision Cheat Sheet

> **Read this 15 minutes before the viva.** Every number here is 100% verified from current code and test runs.

---

## 1. Exact Numbers to Memorize Today

- **Backend FastAPI Routes:** **80** `@app.*` endpoints (`backend/main.py`, version `2.0.0`).
- **PostgreSQL ORM Tables:** **16** SQLAlchemy models in `backend/models.py` (`4` Alembic migrations up to head `e7b3c91a4d10`).
- **Android Components:** **31** AndroidManifest Activities (`MainActivity` router + 6 auth/onboarding + `Screen7..30`), Kotlin `2.2.10`, AGP `9.4.1`, `minSdk 26`, `compileSdk/targetSdk 37`, MapLibre Native `11.11.0`, `38` Retrofit endpoints, **5** FCM channels.
- **Web Components:** **23** source files (`9` pages, `12` routes, React `19`, TypeScript `~5.7`, Vite `6.1`, MapLibre GL `5.1`, `Satellite / Hybrid / Road Map`), `web/nginx.conf`.
- **Current Verified Test Counts:**
  - **Backend CI Offline (`backend.yml`):** **14** test files, **144** unit tests (`Ran 144 tests in 16.575s - OK`) + `compileall`.
  - **Backend Live Postgres Suites:** `test_api.py` (**24/24**), `test_empty_and_multi_field_state.py` (**5/5**), `test_multi_user_isolation.py` (**100%**), `test_intelligence_endpoints_live.py` (**7/7**), `test_live_endpoints_p0_verification.py` (**20/20**, `18c` scheduler positive token skipped cleanly).
  - **Android:** **6** Kotlin test files, **37** `@Test` methods (`testDebugUnitTest` + `lintDebug` **BUILD SUCCESSFUL**).
  - **Web:** **15** Vitest tests (`15/15`), `tsc --noEmit` (`0`), `vite build` (`0`), **9-viewport responsive sweep (`320×640`..`1920×1080`) `0` horizontal overflow**.

---

## 2. Scientific Constants & Key Thresholds

| Concept | Exact Formula / Value in GeoPulse | File Reference |
| :--- | :--- | :--- |
| **Irrigation Golden Constant** | $1\text{ mm water} \times 1\text{ ha} = 10{,}000\text{ L} = 10\text{ m}^3$ (`4,046.86 L / acre`) | `irrigation_engine.py:13-14` |
| **Crop Water Balance (FAO-56)** | $ET_c = K_c \cdot ET_0$ · $\text{TAW} = \text{AWC} \cdot Z_r$ · $\text{RAW} = p_{\text{adj}} \cdot \text{TAW}$ · $D_r = \text{TAW}(1 - M\%/100)$ | `irrigation_engine.py:108-180` |
| **Effective Rain (USDA NRCS)** | $I_a = 3.2\text{ mm}$ ($CN=80$) · $P_{\text{eff}} = \min(D_r, \max(0, P_{48\text{h}}\cdot\frac{\text{PoP}}{100} - 3.2)\cdot 0.80)$ | `irrigation_engine.py:164-170` |
| **Spray Drift & $\Delta T$ (Stull 2011)** | $\Delta T = T - T_w$ (`ideal 2–8°C`); unsafe wind `>15 km/h` (`>10` herb.), gusts `>21` (`>14`), temp `>33°C` (`>30`), rain `>25%` (`>15%`) | `weather_engine.py`, `agricultural_prediction_engine.py:119-137` |
| **Fertilizer Nutrient Fractions** | **Urea:** `46% N` · **DAP:** `18% N, 46% P₂O₅` · **MOP:** `60% K₂O` | `fertilizer_calculator.py:89-91` |
| **Vegetation & Surface Indices** | $\text{NDVI}=\frac{\text{NIR}-\text{Red}}{\text{NIR}+\text{Red}}$, $\text{NDWI}=\frac{\text{NIR}-\text{SWIR}}{\text{NIR}+\text{SWIR}}$, $\text{NDBI}=\frac{\text{SWIR}-\text{NIR}}{\text{SWIR}+\text{NIR}}$ | `satellite_engine.py`, `land_validation_service.py` |
| **Cloud Masking (`SCL`)** | Masks Sentinel-2 SCL classes `(0, 1, 3, 8, 9, 10)` | `raster_processing_service.py:20` |
| **Land Validation (`BUILT_UP`)** | `major_b_cov >= 25%` OR `non_agri_osm >= 45% (crop<25)` OR `wc_built >= 45% (crop<20, NDVI<0.35)` OR corroborated (`>=15% & >=25%`) | `land_validation_service.py:670-700` |
| **Minor Farm Infrastructure Guard** | Farm tags (`shed, barn, hut...`) `< 220 m²` OR any bldg `< 120 m²` on parcel `>= 1000 m²`, total minor `< 5%`, cropland/veg dominant -> `AGRICULTURAL` | `land_validation_service.py:258-262, 832` |
| **Security & Auth** | PBKDF2-HMAC-SHA256 **600,000** iterations + 16B salt · HS256 JWT **7-day** (`604,800s`) TTL · Rate limits `10/60s` auth, `5/60s` reset | `auth_service.py`, `rate_limiter.py` |

---

## 3. Demo Coordinates Ready to Copy-Paste

- **Urban Residential Rejection (`BUILT_UP`):** Latitude `13.0400`, Longitude `80.2335` *(Chennai T-Nagar)*
- **Verified Paddy Farmland (`AGRICULTURAL`):** Latitude `10.8155`, Longitude `79.1645` *(Thanjavur Cauvery Delta)*
- **Peri-Urban Mixed Polygon (`MIXED`):** `POLYGON((79.1460 10.7950, 79.1520 10.7950, 79.1520 10.8000, 79.1460 10.8000, 79.1460 10.7950))`

---

## 4. What To Admit Confidently If Asked (Never Blag!)

1. **AI Model:** *"We do NOT run a generative LLM or custom neural network. Our AI layer is deterministic rule-weighted multi-tier decision synthesis paired with physical models and ESA's pre-computed WorldCover 10m layer—deliberately preventing hallucinated agricultural numbers."*
2. **ISRO Bhoonidhi:** *"STAC catalog search and LISS-III optical ZIP windowing (uncalibrated DN ratios, no SCL band) work cleanly, while EOS-04 SAR L2A/L2B soil moisture inversion is explicitly marked `NOT_IMPLEMENTED`."*
3. **IMD & AGMARKNET:** *"`IMD_MAUSAM` is an informational reference only; `AgmarknetAdapter` queries `data.gov.in` only when `AGMARKNET_API_KEY` is configured and drops cleanly to MSP/comparable fallback bands otherwise."*
4. **Web Gaps:** *"Background Web Push (`VAPID`/Service Worker), `Dockerfile`/`docker-compose.yml`, and a Web GitHub Actions workflow are not implemented yet."*
5. **Android Physical Device Status:** *"`v1.0.0-rc1` APK was verified on a physical phone; the newest Land Validation UI edits in `Screen7Activity` passed Kotlin unit tests (`37/37`) and `lintDebug`, but haven't been re-run on physical Android hardware yet."*
6. **Stale Markdown Docs in Repo:** *"Some legacy docs still quote `125` CI tests, `34` Android tests, `61` API routes, or `86,400s` JWT expiry—current verified code is `144` CI tests, `37` Android tests, `80` routes, and `604,800s` JWT TTL."*
