# GeoPulse Android — Real-World UI, Map, Agricultural Data & Layout Defect Report

- **Branch:** `fix/android-map-data-layout-bugs`
- **Preserved Release Baseline:** Tag `v1.0.0-rc1` (`2f54e627bf4de272bebd04ec730a6aa32cc2a4ae`) and release APK `app/build/outputs/apk/release/app-release.apk` (`SHA256: 0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850`) untouched.
- **Baselines Inspected:** User screenshots `69518.jpg`–`69526.jpg` (`attachments.zip`) + live `emulator-5554` (`Pixel_10_Pro`) verification against isolated local QA backend (`127.0.0.1:8000`).

---

## 1. Defects Identified & Root Causes

| ID | Priority | Screenshot Ref | Defect Summary | Verified Root Cause |
|---|---|---|---|---|
| **MAP-01** | P1 | `69522`, `69525`, `69526` | Bowtie / intersecting triangles & distorted polygons on MapLibre | `GeospatialMath.parseWktToLatLngList` stripped all `(` / `)` globally (merging interior holes into outer rings); `InteractiveSatelliteFarmMap` ignored `GeoJson.geometry`; `Screen7Activity` allowed saving self-intersecting drawn corners and used a fake `0.006° x 0.008°` rectangle when `boundary` was absent; MapLibre `PolygonOptions` earcut triangulated bowtie polygons into skewed triangles; rapid tap listeners could add duplicate consecutive corners. |
| **MAP-02** | P1 | `69522`, `69526` | Off-center centroid pins, style reload overlay race, rough tap selection | `GeospatialMath.getCentroid` averaged closed vertices (double-counting the closing point) instead of area-weighted Shoelace centroid on distinct open corners; `InteractiveSatelliteFarmMap` lacked `appliedBasemap` guard causing concurrent `setStyle` races; map selection used a `0.01°` / `0.007°` centroid bounding square instead of exact point-in-polygon hit testing; `focusField` centered behind the bottom telemetry overlay. |
| **MAP-03** | P1 | `69522` | Clipped Fullscreen button & overlapping map top overlays | Six floating right-side buttons (`top = 56.dp`) extended into the bottom telemetry card (`CropFree` button clipped behind bottom card); Top-Start parcel selector and Top-End basemap pill lacked shared `Row` weights. |
| **DATA-01** | P1 | `69523`, `69518`, `69522` | `0.0 ha` / `0.0 Acres` shown alongside `8,464 L` / `52.9 mm` & adequacy mismatch | `%.1f` formatting rounded small valid plots (`0.016 ha` / `0.04 ac`) down to `0.0 ha`, making valid `8,464 L` (`0.016 ha × 52.9 mm × 10,000`) look erroneous; `noWaterNeeded` checked only `NO` / `WAIT` (missing `ADEQUATE`, `SUFFICIENT`, `OPTIMAL`, `HOLD`, `DRAIN`, `RESTRICTED`, `INSPECT`); zero/invalid area lacked a UI volume-suppression guard. |
| **DATA-02** | P1 | `69522`, `69524`, `69525`, `69526` | Contradictory satellite % / NDVI (`46%` vs `0.724` + `"No recent observation"`), home vs map mismatches, untranslated English text | `VegetationHealthModule` (`Screen11`) used an interactive `Slider` allowing manual dragging (`46%`) independent of `measuredNdvi` (`0.724`), and rendered English `laymanAdvice` or dates even when `isTa = true` or `UNAVAILABLE`; `InteractiveSatelliteFarmMap` and `PremiumHomeScreen` queried independent endpoints concurrently (`getFieldsGeoJson` DB cache vs live `getSatelliteHealth` / `getSatelliteMoisture`) without shared state synchronization; `SoilMoistureModule` fell back to `34.0%` (`DEFICIT`) when telemetry was null; offline soil fallback (`id == 0, fallbackLevel >= 5`) displayed `52%` under an `"Open-Meteo NWP"` label. |
| **DATA-03** | P1 | `Screen7Activity` Tabs 1 & 2 | Hardcoded dummy agronomy strings (`48%`, `15.0 mm / 150,000 L`, `DKC 9108`, `Rain arriving Friday 12 mm`) | `FullGisMapTab` and `FullAdvisoryTab` contained static fallback texts for irrigation depletion, seed variety/sowing window, and Friday rain alerts instead of field-scoped backend data. |
| **LAY-01** | P1 | `69523`, `69524` | Header clipped under Android status bar & mid-word split (`பரிந்துரைக்கப்பட் ட ஆழம்`) | `GeoTopBar` used Material 3 `TopAppBar` (fixed `64.dp` height), clipping multi-line Tamil titles/subtitles vertically under `targetSdk = 37` edge-to-edge display; wide irrigation badge squeezed title/caption columns. |
| **LAY-02** | P1 | `69518`, `69520`, `69521`, `69523`, `69524` | Vertical letter-by-letter badges (`L i v e ...`, `I n 2 D a y s`), `MetricChip` ellipsis truncation, `"அமைப்புக"` bottom dock clip | `FieldFeatureRow`, `UpcomingActivity`, `TodaysAdviceSection`, and `UpcomingTaskOrWarningSection` lacked `Modifier.weight(1f)` on titles and `maxLines = 1, softWrap = false` on badge pills; `MetricChip` truncated 1-line Tamil labels (`மண் ஈரப்ப...`, `பயிர் வளர்ச்...`); `DraggableBottomDock` (`11.sp`) clipped `"அமைப்புகள்"` at tab 4 on standard and `360dp` phones. |

---

## 2. Files Modified & Added

- [GeospatialMath.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/map/GeospatialMath.kt) — Outer-ring-only WKT parser (`extractFirstRingContent`), GeoJSON `Polygon`/`MultiPolygon` parser (`[lon, lat]` order), coordinate validation & consecutive/closing vertex sanitization (`sanitizeOpenRing`), segment self-intersection detector (`hasSelfIntersection`), ray-casting hit test (`isPointInPolygon`), area-weighted Shoelace centroid (`getCentroid`), and small-parcel precision formatting (`formatHectares`, `formatAcres`, `formatAreaPair`).
- [MapLibreGisMap.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/map/MapLibreGisMap.kt) — Style-ready overlay synchronization, sanitized polygon fill + crisp `PolylineOptions` outlines, bowtie earcut prevention (amber boundary outline + redraw warning instead of giant triangles), and `isPointInPolygon` tap selection.
- [InteractiveSatelliteFarmMap.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/map/InteractiveSatelliteFarmMap.kt) — GeoJSON geometry primary parsing, `appliedBasemap` style-reload deduplication, unified Top-Start/Top-End header `Row` (`CropFree` fullscreen moved cleanly to Top-End), asymmetric `newLatLngBounds` padding clear of bottom telemetry card, `syncedSatHealth`/`syncedSoilMoisture` consistency with `PremiumHomeScreen`, and honest date suppression when `ndviValue == null`.
- [SecondaryScreenModels.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/util/SecondaryScreenModels.kt) — Added `SecondaryScreenHelper.evaluateIrrigationUi` (adequacy checks, zero-area litre guard, small-plot precision, localized scientific notes) and `SecondaryScreenHelper.evaluateSatelliteVigorUi` (read-only percentage/NDVI/date consistency and localized Tamil fallback guidance).
- [GeoComponents.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/GeoComponents.kt) — Flexible auto-sizing `GeoTopBar` `Surface` (no 64dp `TopAppBar` clip), multi-line responsive `MetricChip` (`maxLines = 2`, scaled Tamil sizing), `DraggableBottomDock` Tamil tab sizing (`9.5.sp` / `8.5.sp` compact with `softWrap = false`), read-only `LinearProgressIndicator` in `VegetationHealthModule`, honest `Unavailable` handling in `SoilMoistureModule`, full-width `IrrigationTimingModule` header + Tamil scientific notes, and restrained emerald `glassSurface` sheen.
- [Screen7Activity.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/Screen7Activity.kt) — Drawing tap dedup (`200ms` / `< 1e-6°`), `hasSelfIntersection` warning & save guard, removal of fake fallback boundary rectangles, live `LaunchedEffect(selectedZone?.id)` hydration for Tab 1 Water/Seed cards, removal of fake Tab 2 hardcoded irrigation/DKC-9108/Friday rain cards, `FieldFeatureRow` + `Today's Tasks` + `Upcoming Activities` horizontal badge locks, and Tamil header localization.
- [Screen13Activity.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/Screen13Activity.kt) — Tamil localization for subtitle and primary forecast CTA button.
- [PremiumComponents.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/ui/premium/PremiumComponents.kt) — Live telemetry sync with `FieldMapCard` and field-switch reloading, honest offline moisture labeling, header weight/badge locks (`FarmConditionSection`, `TodaysAdviceSection`, `UpcomingTaskOrWarningSection`), and subtle emerald card gradient elevation.
- [RealWorldMapAndDataRegressionTest.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/test/java/com/geopulse/app/RealWorldMapAndDataRegressionTest.kt) — Added 7 JVM unit tests covering map geometry, GeoJSON/WKT holes, self-intersection, point-in-polygon, small-parcel formatting, irrigation guards, and satellite vigor/Tamil consistency.

---

## 3. Verification Results

### Automated Gradle Suite (Executed After Final Edit)
Command: `$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'; .\gradlew.bat testDebugUnitTest assembleDebug lintDebug --no-daemon`
- **`assembleDebug`**: `BUILD SUCCESSFUL` (task completed cleanly).
- **`lintDebug`**: `BUILD SUCCESSFUL` (reports generated at `app/build/reports/lint-results-debug.html`).
- **`testDebugUnitTest`**: **46 / 46 tests passed, 0 failures, 0 errors, 0 skipped**:
  - `DraggableBottomDockGestureTest`: `9` passed
  - `ExampleUnitTest`: `1` passed
  - `LocalizationUnitTest`: `5` passed
  - `NavigationAndGeospatialUnitTest`: `8` passed
  - `RealWorldMapAndDataRegressionTest`: `7` passed
  - `SecondaryScreenDataHonestyTest`: `5` passed
  - `SecurityAndFieldIntegrityTest`: `11` passed

### Live Android Emulator Verification (`Pixel_10_Pro` / `emulator-5554`)
Executed against an isolated local FastAPI + SQLite scratch database (`shyam@geopulse.in`, `My Parcel 1` `0.04 ac` / `0.016 ha` + `East Delta L-Plot` `0.40 ac` concave L-polygon):
- Verified clean polygon & L-shape rendering over Esri World Imagery with Shoelace centroids (`04_fields_en_top.png`, `14_home_final_ta.png`).
- Verified unified map top bar (`My Parcel 1 ▾`, `Sat | + | Map`, `[⤢]`) and unobstructed right controls (`GPS`, `+`, `-`, `Compass`, `Fit`).
- Verified consistent telemetry and small-plot precision: `0.02 ha (0.04 ac)`, `68.0 mm`, `10,880 Litres` (`10,880 லிட்டர்` on `0.02 ஹெக்டேர்`), `Soil Water: 28%` (`04_fields_en_bottom.png`, `11_irrigation_ta.png`, `18_irrigation_final_ta.png`).
- Verified horizontal Activity badges with zero vertical wrapping and zero blank padding (`05_activity_en_top.png`, `05_activity_en_bottom.png`, `10_activity_ta.png`, `17_activity_final_ta.png`).
- Verified unclipped Tamil topbar (`துல்லிய நீர்ப்பாசன வழிகாட்டி`, `பயிர் நலம் & பசுமை குறியீடு (NDVI)`), consistent `NDVI அளவு இல்லை` / `கிடைக்கவில்லை` satellite display (`16_satellite_final_ta.png`), and full `"அமைப்புகள்"` bottom tab label (`07_profile_ta.png`, `14_home_final_ta.png`).
- Verified Landscape (`12_home_landscape.png`) and narrow `360dp` (`720x1600 @ 320dpi`, `13_home_360dp_ta.png`) layouts.

### Scope & Remaining Limitations
- Local `emulator-5554` verification ran against an isolated scratch SQLite backend on `127.0.0.1:8000` (with Copernicus STAC returning `UNAVAILABLE` offline/unqueried for live scenes), so live over-the-air Copernicus pixel downloads were not exercised against production PostgreSQL during the emulator run.
- Existing legacy database rows that already contain intersecting vertices on the server cannot be geometrically re-ordered without altering user boundaries; the app preserves exact edges and renders a clear `"Boundary edges cross"` amber warning so the farmer can redraw cleanly.
