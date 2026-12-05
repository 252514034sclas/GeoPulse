# GeoPulse Public Roadmap

This roadmap outlines open engineering, agricultural science, and community priorities for GeoPulse. Priorities reflect verified codebase capabilities today and areas where open-source contributions can have immediate impact.

---

## Near-Term (Repository Readiness & Contributor Onboarding)

- **Licensing Finalization:** Establish an explicit `LICENSE` file and third-party attribution `NOTICE` (covering Open-Meteo CC BY 4.0 and map/satellite provider terms) once confirmed by the repository owner.
- **Public Issue Backlog Launch:** Publish scoped `good first issue` and `help wanted` tasks covering Android accessibility, Pydantic v2 deprecation cleanup, `datetime.utcnow()` modernization, and unit tests.
- **Android CI Parity:** Add `lintDebug` checks and `fix/**` branch triggers to `.github/workflows/android.yml` to match backend CI rigor.
- **Published GitHub Release Artifacts:** Complete signing secret setup so tagged releases publish verified `.apk` and `.sha256` assets cleanly via `release-publish.yml`.

---

## Medium-Term (Agronomic Honesty, Localization & UX)

- **Complete English/Tamil UI Localization Audit:** Eliminate residual mixed-language strings in weather/crop widgets and add structure in `GeoLanguageManager.kt` so contributors can introduce additional agricultural languages (e.g., Hindi, Telugu, Kannada, Marathi).
- **Offline Caching & Staleness Banners:** Surface clear age badges and offline cache indicators on dashboard satellite/weather cards in Jetpack Compose.
- **MapLibre Parcel Measurement Feedback:** Show live perimeter and hectare/acre feedback while drawing polygon vertices in `MapLibreGisMap.kt`.
- **Agronomic Test Expansion:** Add unit tests covering crop-stage sensitivity across `SecondaryScreenModels.kt` and expanded crop profiles (e.g., pulses, millets, sugarcane) in `agricultural_prediction_engine.py`.

---

## Long-Term (Field Validation & Infrastructure)

- **Physical Device Fleet Verification:** Expand end-to-end Firebase push and offline field sync testing across low-RAM Android devices in rural connectivity conditions.
- **EOS-04 SAR & Soil Probe Calibration:** Evaluate calibrated soil moisture ingestion once reliable ground-truth datasets and official SAR calibration workflows are available (keeping `NOT_IMPLEMENTED` until validated).
- **PostGIS Geometry Migration & Spatial Indexing:** Optional production migration from WKT polygon columns to native PostGIS `Geometry(Polygon, 4326)` columns with GIST indexes for multi-district scale.
- **External Cloud Scheduler Guide:** Document reference deployments for external cron triggers calling scheduler evaluation endpoints reliably in multi-instance hosting.
