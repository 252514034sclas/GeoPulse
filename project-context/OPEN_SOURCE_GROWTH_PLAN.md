# GeoPulse — Open-Source Growth, Licensing & Launch Strategy

## 1. GitHub Metadata Recommendations (Do Not Apply Without Owner Approval)

### Short Repository Description (148 chars)
> Bilingual precision agriculture platform (Kotlin Compose + MapLibre Android app & Python FastAPI) with FAO-56 hydrology, weather & satellite telemetry.

### Tagline
> Honest geospatial & agronomic intelligence for smallholder farmers — open-source, SQLite-ready, and science-grounded.

### One-Paragraph Introduction
GeoPulse is a precision agriculture and climate-smart field telemetry platform pairing a Jetpack Compose + MapLibre Native Android client with a Python FastAPI backend. It combines keyless Open-Meteo weather forecasts, psychrometric spray-window safety checks, FAO-56 root-zone water balance modeling, and dual-source ESA Sentinel-2 / ISRO Bhoonidhi STAC ingestion while enforcing a strict zero-fabrication contract whenever satellite passes or upstream feeds are unavailable. Contributors can run the full offline suite on local SQLite without paid cloud keys.

### Curated GitHub Topics (15 Relevant Tags)
`android`, `kotlin`, `jetpack-compose`, `fastapi`, `python`, `precision-agriculture`, `smart-farming`, `geospatial`, `gis`, `satellite-imagery`, `remote-sensing`, `sentinel-2`, `ndvi`, `weather-data`, `open-source`

### Social Preview Image Concept (1280 x 640 px)
- **Visual Layout:** Split horizontal card on a deep forest-green canvas (`#133A23`):
  - **Left (55%):** Clean typographic stack with the GeoPulse leaf emblem (`ic_launcher`), bold title **GeoPulse**, subtitle *"Open-Source Precision Agriculture · Android + FastAPI"*, and 3 crisp technical pills: `FAO-56 Hydrology` · `Sentinel-2 & MapLibre GIS` · `EN / TA Bilingual`.
  - **Right (45%):** Angled composite frame showing `01_dashboard_home.png` (satellite parcel card + telemetry) alongside `02_gis_satellite_map.png`.
  - **Tone:** Crisp engineering + field science, no inflated metrics or marketing claims.

---

## 2. Licensing Audit & Recommendation (Decision Pending Owner Authorization)

### Current Legal Status
- GitHub reports `"license": null`, and **no `LICENSE` file exists** in the repository.
- Under default copyright law, without a valid `LICENSE` file, third-party users and contributors do **not** have legal permission to copy, modify, or redistribute the project.

### Dependency & Data Attribution Audit
- **Android Dependencies:** Permissive licenses throughout (`Apache-2.0` for AndroidX/Compose, Kotlin, Retrofit, OkHttp, Gson, Firebase Android SDK; `BSD-2-Clause` for MapLibre Android SDK). Zero GPL dependencies.
- **Backend Python Dependencies:** Permissive stack (`MIT`/`BSD`/`Apache-2.0`/`HPND` for FastAPI, Uvicorn, Pydantic, SQLAlchemy, httpx, Shapely, NumPy, tifffile, pyproj, Pillow, PyJWT, firebase-admin, requests) plus `psycopg2-binary` (`LGPL-3.0` with OpenSSL exception — compatible with permissive open-source repositories as a dynamic dependency).
- **Third-Party Data / Map Attribution Implications (Critical for Downstream Users):**
  - **Open-Meteo API:** Free tier data requires attribution under **CC BY 4.0**, and commercial deployments require an Open-Meteo commercial plan. Code license (Apache-2.0/MIT) covers GeoPulse source code, **not** third-party meteorological data rights.
  - **MapLibre / Esri World Imagery / OpenStreetMap:** Map tiles carry their own attribution/usage terms visible in the basemap (`© MapLibre | © Esri World Imagery | © OpenStreetMap contributors`).
  - **ISRO NRSC Bhoonidhi & ESA Copernicus Sentinel-2:** Data usage depends on respective agency open-data/user portal terms.

### Owner Recommendation
1. **Primary Recommendation: `Apache-2.0` + `NOTICE` file**
   - Grants clear copyright **and explicit patent rights** (valuable for institutional, university, and startup collaborators), requires preserving attribution notices, and pairs naturally with a `NOTICE` file documenting Open-Meteo CC BY 4.0, ESA Copernicus, and MapLibre/OSM attributions.
2. **Alternative: `MIT`**
   - Shorter and widely familiar for student projects, though lacks an explicit patent grant/retaliation clause; still requires clarifying external data-provider terms separately in `README.md`/`NOTICE`.
3. **Action Needed From Owner:** Confirm whether you authorize `Apache-2.0` (recommended) or `MIT` as repository owner before creating the root `LICENSE` file and `NOTICE` file.

---

## 3. Sustainable 30-Day Open-Source Launch Plan

### Week 1 — Foundation, Remediation & Presentation
- Merge local security/hardening/CI/community branch (`fix/zero-open-defect-eval`) cleanly to `main` after review.
- Apply owner-approved `LICENSE` + `NOTICE` files.
- Set GitHub repository description, topics, and social preview banner.
- Publish first clean tagged release on GitHub Releases (once signing secrets are configured) so installers match documented links.

### Week 2 — Issue Launch & Technical Walkthrough
- Open the 8–12 verified `good first issue` and `help wanted` issues from `docs/community/GOOD_FIRST_ISSUES.md` cleanly using issue templates.
- Publish a concise "Architecture & 10-Minute SQLite Setup Walkthrough" post or gist linked from `CONTRIBUTING.md`.
- Respond promptly (within 24–48h) to any initial questions or fork feedback.

### Week 3 — Targeted Developer & Domain Community Outreach
- Share honest technical posts (architecture + real open issues, no inflated adoption claims) with relevant communities:
  - Android / Kotlin: `r/androiddev`, Kotlin Slack `#android` / community showcase
  - Python / FastAPI & Geospatial: `r/Python`, `r/gis`, OSGeo/FOSS4G community spaces
  - Open-Source AgriTech: farmOS / openTEAM / AgStack engineering discussions or Open-Source Climate/Agri newsletters
  - University Developer Clubs: Indian & international GDG/university open-source clubs (focusing on real student-accessible Python/Kotlin/GIS issues)

### Week 4 — Contributor Engagement, Triage & Follow-Up Release
- Review first incoming PRs kindly, highlight contributors in `CHANGELOG.md`, and cut a maintenance tag (`v1.1.0` or next milestone) documenting real improvements.
- Refine onboarding docs based directly on friction reported by first-time contributors.

---

## 4. Ready-to-Use Announcement Drafts (Fact-Checked, Non-Spammy)

### A. GitHub Release / Discussion Post Draft
> **GeoPulse Open-Source Contributor Onboarding & Evaluation Release**
>
> We have updated GeoPulse—a precision agriculture project combining a Kotlin + Jetpack Compose + MapLibre Native Android app with a Python FastAPI backend—to make local onboarding and open contributions straightforward.
>
> **What works out of the box (no paid keys required):**
> - Zero-setup local SQLite backend startup + OpenAPI Swagger UI (`/docs`)
> - Keyless Open-Meteo NWP weather forecasts & psychrometric spray-window modeling
> - ESA Sentinel-2 STAC metadata & COG raster windowing (`shapely`, `tifffile`, `pyproj`)
> - FAO-56 root-zone soil water balance & Growing Degree Day (GDD) engine
> - 125 offline backend CI tests and 34 Android JVM unit tests
>
> Note that optional integrations (`ISRO Bhoonidhi`, `DATA_GOV_IN_API_KEY` mandi rates, `FIREBASE_CREDENTIALS`, SMTP) remain optional and degrade honestly (`NOT_CONFIGURED` / `UNAVAILABLE` / `SIMULATION_MODE`).
>
> **Looking to contribute?** Check out `CONTRIBUTING.md` and our starter issues across Kotlin/Compose accessibility, Pydantic v2 modernization, GDD crop stage coverage, and GIS/raster edge cases.

### B. LinkedIn Post Draft
> Sharing an engineering milestone on **GeoPulse**, a bilingual (English/Tamil) precision agriculture platform built with Kotlin, Jetpack Compose, MapLibre Native, and Python FastAPI.
>
> One design principle we care deeply about is **scientific honesty in field tools**: when cloud cover blocks optical satellite imagery or external mandi/soil feeds aren't configured, the app surfaces `UNAVAILABLE` or clearly labeled FAO-56 physical model estimates rather than filling charts with synthetic defaults.
>
> We just overhauled the onboarding docs so developers can clone the repo, run the FastAPI backend on local SQLite, build the Android app, and run automated offline tests without external cloud accounts.
>
> If you're interested in mobile GIS, remote sensing (Sentinel-2 / Bhoonidhi STAC), Python FastAPI, or smallholder agritech, we'd welcome feedback and starter contributions on GitHub: https://github.com/252514034sclas/GeoPulse

### C. Developer Community Draft (Android / Python / GIS)
> **[Showcase / Looking for Contributors] GeoPulse — Open-Source Precision Agriculture (Kotlin Compose + MapLibre + FastAPI)**
>
> Hi everyone! I'm working on GeoPulse, a mobile + backend geospatial agriculture project focused on transparent field telemetry (MapLibre parcel polygons, GeoJSON export, Open-Meteo spray-window checks, FAO-56 irrigation balance, and Sentinel-2/Bhoonidhi STAC raster windowing).
>
> We've recently scoped ~12 self-contained starter tasks (FastAPI Pydantic v2 `model_dump` & `lifespan` cleanup, timezone-aware `datetime`, adding crop GDD stage thresholds, Jetpack Compose TalkBack accessibility, and edge-case GeoTIFF clipping tests) that run completely offline against SQLite without external API accounts.
>
> Repo: https://github.com/252514034sclas/GeoPulse
> Any architecture feedback, GIS review, or PRs on the starter backlog are hugely appreciated!
