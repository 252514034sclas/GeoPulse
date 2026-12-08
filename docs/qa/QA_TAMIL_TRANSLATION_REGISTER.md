# GeoPulse — Complete Tamil Translation Consistency & Defect Register

> **Generated From Audited Working Tree:** `19` Web files (`78` `t()` calls vs **`209` hardcoded English candidates**) and `53` Android Kotlin files (**`109` hardcoded English candidates**), plus Backend API/DB/Screen-mapping defects.

---

## 1. High-Priority Structural, API, Layout & Mismatch Defects

| Defect ID | Severity | Layer / Location | Defect Description |
|---|---|---|---|
| `TAM-001` | **P0 (Blocker)** | `backend/models.py:255` & `agricultural_decision_engine.py:179` | `POST /api/v1/notifications/evaluate` crashes with PostgreSQL `HTTP 500` (`StringDataRightTruncation`) writing 40-char `'Moderate (Weather & Soil Model Estimate)'` into `VARCHAR(32)`. |
| `TAM-002` | **P1 (Critical)** | `backend/services/unified_intelligence_service.py:1796-1814` | AI `agronomist-ask` (`language='ta'`) rejects valid Tamil Q7, Q9, Q10 (`வயலில்`, `மண்ணில் ஈரப்பதம்`, `உரப் பரிந்துரை`) under `scope_guard`, and embeds **100% English body paragraphs** in `answer_ta` for Q1–Q6, Q8, Q11–Q12. |
| `TAM-003` | **P1 (Critical)** | Android `LoginActivity` -> `Screen7Activity` | Selecting Tamil on Welcome/Login is overwritten after logging into an account with `preferred_language='en'`, dumping user onto English Home (`qa_ta_home_tab.png`). |
| `TAM-004` | **P1 (Critical)** | Android `Screen7Activity` (`வரைபடம்` Tab) | Entire Fields/Map tab renders **100% English** (`Agricultural Fields & Land Parcels`, `Verified Parcel`, `Trace Boundary`) in Tamil mode (`qa_tam_15_fields_top.png`). |
| `TAM-005` | **P1 (High)** | Android `Screen20Activity` (`qa_tam_09`) | Fertilizer screen (`பிரித்து உரமிடுதல்`) binds wrong subtitle (`screen11Subtitle` about Sentinel-2 optical imagery) instead of `screen20Subtitle`. |
| `TAM-006` | **P1 (High)** | Android `Activity` & `NotificationsSheet` (`qa_tam_10`, `qa_tam2_activity_scroll`) | Pill badges crush into vertical 1–2 glyph columns (`அ/னை/த்/து/ம்...`, `தி/ட்/ட/மி/டப்...`). |
| `TAM-007` | **P1 (High)** | Android `WelcomeActivity` (`qa_ta_welcome_switched`) | Top-right `English` toggle wraps vertically letter-by-letter (`E/n/g/l/i/s/h`) when Tamil promo pill widens. |
| `TAM-008` | **P1 (High)** | Android Home (`qa_tam_06`, `08`) & `font_scale=1.35` | Weather warning truncates at `"29°C · தெளிக்க ..."`; `"பண்ணை நிலைமை"` collides with subtitle; `"1 அறிவிப்புகள்"` plural grammar bug; `"அமைப்புகள்"` clips to `"அமைப்புக"` at `1.35x`. |
| `TAM-009` | **P1 (High)** | Android `Screen28Activity`, `Screen29Activity`, `Screen15` | `Screen28` Alert Center & `Screen15` Pest Guide stay English; `Screen29` says `"அமைப்பு அமைப்புகள்"` and displays English Harvest tips (`qa_tam_04`, `qa_tam_05`). |
| `TAM-010` | **P1 (High)** | Web `AuthPages.tsx`, `InfoBadge.tsx`, `RecommendationCard.tsx`, `DashboardPage.tsx` | Login/Register/Forgot have zero Tamil toggle/copy + `320px/390px` horizontal overflow; provenance badges & recommendation card headers 100% English; `DashboardPage` `unifiedQuery` omits `?lang=`. |
| `TAM-011` | **P2 (Medium)** | `GeoStrings.kt:191-201` & `Layout.tsx:237` | `getCropName()` omits `Banana (வாழை)`, `Wheat`, `Soybean`; Web header & Android Home map overlay print raw `'Paddy (Rice)'` & `'0.5 ha'`. |
| `TAM-012` | **P2 (Medium)** | Backend `/fertilizer/calculate`, `/knowledge/crop-advisory`, `/sowing-recommendation` | All 3 agronomy APIs return English JSON by default (`fertilizer_calculator.py` has internal Tamil split-schedules unexposed on default Web POST). |

---

## 2. Web Hardcoded Untranslated Strings (209 Items Across 15 Files)

### `web\src\components\FieldMapLibre.tsx` (5 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L333 | `Zoom in map` | Missing `t(en, ta)` call |
| L341 | `Zoom out map` | Missing `t(en, ta)` call |
| L349 | `Recenter map on field` | Missing `t(en, ta)` call |
| L354 | `Center` | Missing `t(en, ta)` call |
| L378 | `Interactive field satellite map` | Missing `t(en, ta)` call |

### `web\src\components\InfoBadge.tsx` (1 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L145 | `Older information:` | Missing `t(en, ta)` call |

### `web\src\components\LandValidationCard.tsx` (5 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L71 | `Cropland` | Missing `t(en, ta)` call |
| L75 | `Built-up Surface` | Missing `t(en, ta)` call |
| L79 | `Buildings Found` | Missing `t(en, ta)` call |
| L88 | `Greenness (NDVI)` | Missing `t(en, ta)` call |
| L107 | `Next step:` | Missing `t(en, ta)` call |

### `web\src\components\Layout.tsx` (10 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L38 | `Crop advice sections` | Missing `t(en, ta)` call |
| L105 | `GeoPulse` | Missing `t(en, ta)` call |
| L110 | `Main navigation` | Missing `t(en, ta)` call |
| L165 | `Close navigation menu` | Missing `t(en, ta)` call |
| L225 | `Open menu` | Missing `t(en, ta)` call |
| L246 | `Active field` | Missing `t(en, ta)` call |
| L263 | `Switch English / Tamil` | Missing `t(en, ta)` call |
| L271 | `Toggle dark theme` | Missing `t(en, ta)` call |
| L282 | `Active field mobile` | Missing `t(en, ta)` call |
| L303 | `Mobile quick navigation` | Missing `t(en, ta)` call |

### `web\src\components\RecommendationCard.tsx` (8 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L53 | `When to do it:` | Missing `t(en, ta)` call |
| L57 | `How much to use:` | Missing `t(en, ta)` call |
| L63 | `Why this helps:` | Missing `t(en, ta)` call |
| L67 | `Expected result:` | Missing `t(en, ta)` call |
| L73 | `If delayed or risky conditions:` | Missing `t(en, ta)` call |
| L78 | `Improve accuracy by adding:` | Missing `t(en, ta)` call |
| L90 | `Sources:` | Missing `t(en, ta)` call |
| L95 | `Assumptions:` | Missing `t(en, ta)` call |

### `web\src\context\AuthContext.tsx` (2 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L25 | `Promise` | Non-UI TypeScript keyword (`Promise`) |
| L26 | `Promise` | Non-UI TypeScript keyword (`Promise`) |

### `web\src\pages\AdvisoryPage.tsx` (30 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L253 | `My Fields` | Missing `t(en, ta)` call |
| L445 | `Irrigation` | Missing `t(en, ta)` call |
| L446 | `Fertilizer` | Missing `t(en, ta)` call |
| L447 | `Pest Check` | Missing `t(en, ta)` call |
| L448 | `Weeding` | Missing `t(en, ta)` call |
| L449 | `Harvest` | Missing `t(en, ta)` call |
| L454 | `What needs doing? (e.g. Check bunds)` | Missing `t(en, ta)` call |
| L461 | `Short note (optional)` | Missing `t(en, ta)` call |
| L573 | `Estimated water` | Missing `t(en, ta)` call |
| L579 | `When to check again` | Missing `t(en, ta)` call |
| L585 | `Moisture info type` | Missing `t(en, ta)` call |
| L595 | `Why advised` | Missing `t(en, ta)` call |
| L656 | `Crop Leaf Condition` | Missing `t(en, ta)` call |
| L674 | `Spraying Conditions` | Missing `t(en, ta)` call |
| L729 | `Urea (total for plot)` | Missing `t(en, ta)` call |
| L734 | `DAP (total for plot)` | Missing `t(en, ta)` call |
| L739 | `Potash / MOP (total)` | Missing `t(en, ta)` call |
| L822 | `How to spot it:` | Missing `t(en, ta)` call |
| L828 | `What to check in your field:` | Missing `t(en, ta)` call |
| L834 | `First steps (non-chemical &amp; prevention):` | Missing `t(en, ta)` call |
| L879 | `Weather Outlook` | Missing `t(en, ta)` call |
| L890 | `Market Price Guide` | Missing `t(en, ta)` call |
| L911 | `Season:` | Missing `t(en, ta)` call |
| L911 | `Duration:` | Missing `t(en, ta)` call |
| L914 | `Soil fit:` | Missing `t(en, ta)` call |
| L917 | `Water need:` | Missing `t(en, ta)` call |
| L937 | `Water &amp; Soil Method` | Missing `t(en, ta)` call |
| L945 | `Satellite, Yield &amp; Guide Sources` | Missing `t(en, ta)` call |
| L955 | `Model assumptions &amp; uncertainty:` | Missing `t(en, ta)` call |
| L960 | `Information still missing from your field:` | Missing `t(en, ta)` call |

### `web\src\pages\AuthPages.tsx` (20 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L47 | `GeoPulse` | Missing `t(en, ta)` call |
| L48 | `Smart Farm Assistant` | Missing `t(en, ta)` call |
| L62 | `Watering Checks` | Missing `t(en, ta)` call |
| L63 | `Right water amount for your crop` | Missing `t(en, ta)` call |
| L67 | `Weather &amp; Spraying` | Missing `t(en, ta)` call |
| L68 | `Rain alerts and safe spray times` | Missing `t(en, ta)` call |
| L72 | `Crop &amp; Market Guide` | Missing `t(en, ta)` call |
| L73 | `Crop health, urea/DAP, mandi rates` | Missing `t(en, ta)` call |
| L87 | `Sign in to Your Farm` | Missing `t(en, ta)` call |
| L128 | `Enter password` | Missing `t(en, ta)` call |
| L202 | `Create Your Farm Account` | Missing `t(en, ta)` call |
| L219 | `Full Name` | Missing `t(en, ta)` call |
| L230 | `Farm Name` | Missing `t(en, ta)` call |
| L243 | `Email` | Missing `t(en, ta)` call |
| L253 | `Phone (Optional)` | Missing `t(en, ta)` call |
| L265 | `Preferred Language` | Missing `t(en, ta)` call |
| L271 | `English` | Missing `t(en, ta)` call |
| L276 | `Password` | Missing `t(en, ta)` call |
| L331 | `Password Recovery` | Missing `t(en, ta)` call |
| L357 | `Registered email` | Missing `t(en, ta)` call |

### `web\src\pages\DashboardPage.tsx` (20 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L121 | `Could not load today` | Missing `t(en, ta)` call |
| L149 | `Name the field and enter your village GPS or mark it on the map.` | Missing `t(en, ta)` call |
| L153 | `Select your crop, soil type, and sowing date.` | Missing `t(en, ta)` call |
| L157 | `See water needs, rain risks, crop health, and mandi prices.` | Missing `t(en, ta)` call |
| L185 | `Quick Start: Register Your First Field` | Missing `t(en, ta)` call |
| L205 | `Paddy (Rice)` | Missing `t(en, ta)` call |
| L206 | `Corn (Maize)` | Missing `t(en, ta)` call |
| L207 | `Cotton` | Missing `t(en, ta)` call |
| L208 | `Sugarcane` | Missing `t(en, ta)` call |
| L209 | `Groundnut` | Missing `t(en, ta)` call |
| L210 | `Soybean` | Missing `t(en, ta)` call |
| L211 | `Wheat` | Missing `t(en, ta)` call |
| L221 | `Loam` | Missing `t(en, ta)` call |
| L222 | `Clay Loam` | Missing `t(en, ta)` call |
| L223 | `Sandy Loam` | Missing `t(en, ta)` call |
| L224 | `Black Cotton` | Missing `t(en, ta)` call |
| L225 | `Red Loamy` | Missing `t(en, ta)` call |
| L345 | `Urgent farm warnings` | Missing `t(en, ta)` call |
| L542 | `No pending farm jobs today. Add reminders under Crop Advice.` | Missing `t(en, ta)` call |
| L563 | `No urgent field notices right now.` | Missing `t(en, ta)` call |

### `web\src\pages\FieldsPage.tsx` (24 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L253 | `Unable to load registered fields` | Missing `t(en, ta)` call |
| L303 | `Parcel Name (e.g. East Samba)` | Missing `t(en, ta)` call |
| L313 | `Paddy (Rice)` | Missing `t(en, ta)` call |
| L314 | `Corn (Maize)` | Missing `t(en, ta)` call |
| L315 | `Cotton` | Missing `t(en, ta)` call |
| L316 | `Sugarcane` | Missing `t(en, ta)` call |
| L317 | `Groundnut` | Missing `t(en, ta)` call |
| L318 | `Soybean` | Missing `t(en, ta)` call |
| L319 | `Wheat` | Missing `t(en, ta)` call |
| L326 | `Loam` | Missing `t(en, ta)` call |
| L327 | `Clay Loam` | Missing `t(en, ta)` call |
| L328 | `Sandy Loam` | Missing `t(en, ta)` call |
| L329 | `Black Cotton` | Missing `t(en, ta)` call |
| L330 | `Red Loamy` | Missing `t(en, ta)` call |
| L348 | `Manual parcel center latitude` | Missing `t(en, ta)` call |
| L357 | `Manual parcel center longitude` | Missing `t(en, ta)` call |
| L416 | `Find Which Field Matches a Location:` | Missing `t(en, ta)` call |
| L425 | `Probe latitude` | Missing `t(en, ta)` call |
| L434 | `Probe longitude` | Missing `t(en, ta)` call |
| L544 | `Edit Field Parcel` | Missing `t(en, ta)` call |
| L604 | `Active` | Missing `t(en, ta)` call |
| L605 | `Preparing` | Missing `t(en, ta)` call |
| L606 | `Harvested` | Missing `t(en, ta)` call |
| L607 | `Fallow` | Missing `t(en, ta)` call |

### `web\src\pages\IrrigationSoilPage.tsx` (21 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L96 | `Irrigation method` | Missing `t(en, ta)` call |
| L101 | `Drip Irrigation` | Missing `t(en, ta)` call |
| L102 | `Sprinkler` | Missing `t(en, ta)` call |
| L103 | `Center Pivot` | Missing `t(en, ta)` call |
| L104 | `Basin / Furrow Flood` | Missing `t(en, ta)` call |
| L110 | `Could not load soil water update` | Missing `t(en, ta)` call |
| L123 | `Soil wetness check` | Missing `t(en, ta)` call |
| L136 | `Current Soil Wetness` | Missing `t(en, ta)` call |
| L174 | `Total Water Needed` | Missing `t(en, ta)` call |
| L187 | `Water Depth &amp; Daily Use` | Missing `t(en, ta)` call |
| L196 | `Paddy target:` | Missing `t(en, ta)` call |
| L200 | `Stage:` | Missing `t(en, ta)` call |
| L217 | `Watering Action Plan` | Missing `t(en, ta)` call |
| L226 | `Report What You See on the Field` | Missing `t(en, ta)` call |
| L250 | `Local Weather / Rain Note` | Missing `t(en, ta)` call |
| L251 | `Crop Growth Stage Correction` | Missing `t(en, ta)` call |
| L252 | `Prior Harvest Yield (t/ha)` | Missing `t(en, ta)` call |
| L253 | `Local Mandi Offer (INR/q)` | Missing `t(en, ta)` call |
| L259 | `Numeric value (e.g. 32)` | Missing `t(en, ta)` call |
| L266 | `Observation note (e.g. Topsoil cracked dry)` | Missing `t(en, ta)` call |
| L282 | `Recent Field Observations` | Missing `t(en, ta)` call |

### `web\src\pages\NotificationsSettingsPages.tsx` (14 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L141 | `Unable to load notifications` | Missing `t(en, ta)` call |
| L153 | `Browser Alerts:` | Missing `t(en, ta)` call |
| L251 | `No notifications in this category yet. Click &quot;Check My Fields Now&quot; to check your fields.` | Missing `t(en, ta)` call |
| L295 | `Action Needed:` | Missing `t(en, ta)` call |
| L296 | `Recommended Time:` | Missing `t(en, ta)` call |
| L297 | `Input Quantity:` | Missing `t(en, ta)` call |
| L298 | `Reason:` | Missing `t(en, ta)` call |
| L299 | `Telemetry Timestamp:` | Missing `t(en, ta)` call |
| L391 | `Account Email:` | Missing `t(en, ta)` call |
| L393 | `Full Name` | Missing `t(en, ta)` call |
| L403 | `Farm Name` | Missing `t(en, ta)` call |
| L427 | `Download My Field Map` | Missing `t(en, ta)` call |
| L441 | `Farmer Helpline (Toll-Free)` | Missing `t(en, ta)` call |
| L442 | `Speak directly with an agricultural advisor daily from 6:00 AM to 10:00 PM.` | Missing `t(en, ta)` call |

### `web\src\pages\NutritionMarketPage.tsx` (26 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L105 | `Could not load market prices or fertilizer advice` | Missing `t(en, ta)` call |
| L117 | `Market price guide` | Missing `t(en, ta)` call |
| L123 | `Local Market (Mandi) Prices` | Missing `t(en, ta)` call |
| L171 | `Crop` | Missing `t(en, ta)` call |
| L172 | `Market` | Missing `t(en, ta)` call |
| L173 | `Price (Rs/q)` | Missing `t(en, ta)` call |
| L174 | `Change` | Missing `t(en, ta)` call |
| L196 | `Fertilizer Needed for This Field` | Missing `t(en, ta)` call |
| L209 | `Soil Health Card N (kg/ha, optional)` | Missing `t(en, ta)` call |
| L217 | `Soil Health Card P (kg/ha, optional)` | Missing `t(en, ta)` call |
| L225 | `Soil Health Card K (kg/ha, optional)` | Missing `t(en, ta)` call |
| L241 | `Urea` | Missing `t(en, ta)` call |
| L251 | `MOP (Potash)` | Missing `t(en, ta)` call |
| L259 | `Fertilizer Application Guide` | Missing `t(en, ta)` call |
| L270 | `Farm Expense Book` | Missing `t(en, ta)` call |
| L274 | `Total Logged Expenses` | Missing `t(en, ta)` call |
| L278 | `Recent Entries` | Missing `t(en, ta)` call |
| L282 | `Primary Parcel` | Missing `t(en, ta)` call |
| L302 | `Fertilizer` | Missing `t(en, ta)` call |
| L303 | `Seeds` | Missing `t(en, ta)` call |
| L304 | `Pesticides` | Missing `t(en, ta)` call |
| L305 | `Labor` | Missing `t(en, ta)` call |
| L306 | `Machinery` | Missing `t(en, ta)` call |
| L307 | `Fuel` | Missing `t(en, ta)` call |
| L314 | `Amount (INR)` | Missing `t(en, ta)` call |
| L321 | `Notes (e.g. Basal DAP)` | Missing `t(en, ta)` call |

### `web\src\pages\SatelliteYieldPage.tsx` (11 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L99 | `Satellite vegetation request failed` | Missing `t(en, ta)` call |
| L112 | `Satellite optical imagery` | Missing `t(en, ta)` call |
| L125 | `Crop Greenness Check` | Missing `t(en, ta)` call |
| L144 | `How was this greenness view checked?` | Missing `t(en, ta)` call |
| L161 | `Expected Crop Production` | Missing `t(en, ta)` call |
| L178 | `Source:` | Missing `t(en, ta)` call |
| L181 | `Caveat:` | Missing `t(en, ta)` call |
| L186 | `Needed to refine:` | Missing `t(en, ta)` call |
| L192 | `Loading scenario benchmark...` | Missing `t(en, ta)` call |
| L200 | `Crop Greenness Over Past Weeks` | Missing `t(en, ta)` call |
| L240 | `Satellite Photos Checked for Your Field` | Missing `t(en, ta)` call |

### `web\src\pages\WeatherPage.tsx` (12 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L86 | `Unable to fetch weather forecast` | Missing `t(en, ta)` call |
| L100 | `Weather forecast` | Missing `t(en, ta)` call |
| L120 | `Temperature` | Missing `t(en, ta)` call |
| L124 | `Humidity` | Missing `t(en, ta)` call |
| L128 | `Wind / Gusts` | Missing `t(en, ta)` call |
| L148 | `Best Time to Spray` | Missing `t(en, ta)` call |
| L166 | `Hourly Temperature &amp; Wind Trend` | Missing `t(en, ta)` call |
| L183 | `Orange: Wind (km/h)` | Missing `t(en, ta)` call |
| L192 | `Based on seasonal weather history right now.` | Missing `t(en, ta)` call |
| L229 | `Variety:` | Missing `t(en, ta)` call |
| L230 | `Seed Needed:` | Missing `t(en, ta)` call |
| L231 | `Window:` | Missing `t(en, ta)` call |

---

## 3. Android Hardcoded Untranslated Kotlin Strings (109 Items Across 4 Files)

### `app\src\main\java\com\geopulse\app\GeoComponents.kt` (62 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L2040 | `Pest & Disease Advisory Guide` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2044 | `General scouting and integrated pest management guidance. Not a field-specific risk measurement.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2064 | `Field scouting guidance (not a measured pest risk)` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2090 | `Source` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2092 | `Action` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2094 | `Spray check` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2467 | `Crop Sowing Calendar & Variety Guide` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2468 | `Verified regional seeds and sowing windows from ICAR/TNAU Package of Practices.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2482 | `Sowing Advisory Unavailable` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2483 | `Unable to load seed variety and rate guidance for ${activeField.cropType}. Check your network connection and retry.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2526 | `Recommended Seed Rate` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2530 | `Total Seed Required` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2551 | `Model Benchmark` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2552 | `Duration` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2553 | `Water Need` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2864 | `Harvest Preparation & Storage Tips` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2868 | `Post-harvest guidelines to prevent mold and storage grain losses.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2888 | `Grain Moisture Safety Rule` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2914 | `Safe Moisture` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2916 | `Drying Time` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2918 | `Grain Rule` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2943 | `Farm Budget & Crop Expense Tracker` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2945 | `Track seed, fertilizer, and labor costs against expected market selling price.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3002 | `Input Costs` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3003 | `Gross Returns` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3004 | `Net Profit` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3030 | `My Land Parcels & Registered Fields` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3032 | `Overview of all your registered plots and planted crop varieties.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3051 | `No Registered Fields Yet` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3052 | `Draw or trace your farm boundary on the GIS Map to begin satellite tracking.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3061 | `Draw Parcel on GIS Map` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3094 | `Total Land` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3095 | `Active Fields` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3096 | `Primary` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3153 | `Satellite Observation Record` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3157 | `Verified optical NDVI from Copernicus Sentinel-2 or ISRO Bhoonidhi. A multi-date trend requires several cloud-free passes; values are never interpolated or invented.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3177 | `No registered field. Draw a parcel boundary to retrieve satellite observations.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3203 | `Observation date: $dateText\nData type: $dataType\nProvenance: $provenance` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3215 | `This record reflects the latest available pass and is not a continuous live feed. A 30-day growth trend is shown only when multiple verified observations exist.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3569 | `Query: $lastQuestion` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3595 | `Source: ${adv.officialSource}` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3812 | `Active Alerts & Warnings` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3814 | `Real-time telemetry and agronomist guidance notices.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3821 | `Mark all read` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3878 | `Alerts` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3879 | `Unread` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3880 | `Sync Status` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3898 | `App Appearance & Theme Mode` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3902 | `Switch between Light, Dark, or System Default appearance.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L3961 | `English` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4007 | `Backend Server Address (Wi-Fi / Physical Phone)` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4009 | `Configure server URL to connect your physical phone over wireless debugging / Wi-Fi.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4019 | `Server URL` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4046 | `Test Connection` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4059 | `Set Host IP` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4114 | `GIS Map & Basemap Configuration` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4116 | `Configure MapLibre Native SDK basemap presets, custom GL style URLs, and API tokens.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4164 | `Custom Map Style URL (Optional)` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4190 | `Map Provider API Key (Optional)` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4407 | `Satellite agronomic intelligence and recommendations for your farm.` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4413 | `Status` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L4415 | `Update` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |

### `app\src\main\java\com\geopulse\app\Screen7Activity.kt` (44 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L160 | `Sign Out` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L161 | `Are you sure you want to sign out of GeoPulse?` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L176 | `Sign Out` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L181 | `Cancel` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L677 | `Undo` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L689 | `Clear` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L934 | `Data Source: ${currentZone.source}` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L943 | `Crop Health` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L944 | `Soil Moisture` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L945 | `Spray Window` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L991 | `Required Depth` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L995 | `Total Water Volume` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1033 | `Recommended Seed Rate` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1037 | `Total Seed Required` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1146 | `Vegetation` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1158 | `Redraw Parcel` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1175 | `No Farm Parcels Added Yet` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1191 | `Trace Field Boundary` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1673 | `Irrigation Schedule` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1676 | `FAO-56 Cycle` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1679 | `Next Window: Tomorrow 6:00 AM - 8:30 AM · Required Depth: 15.0 mm (150,000 Litres)` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1686 | `View Irrigation Timing Guide >` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1708 | `Sowing Schedule` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1711 | `Kharif Season` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1714 | `Target Window: June 15 - July 15 · Variety: DKC 9108 (Bio-Seed) · Seed Rate: 20 kg/ha` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1721 | `View Crop Growth Calendar >` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1738 | `Important Weather Advisory Action` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1752 | `View Weather & Spraying Forecast >` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1851 | `Verified Geospatial Intelligence Account` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1871 | `Language / மொழி` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1873 | `Settings >` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1927 | `Notification Preferences` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1929 | `Alert Center >` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1939 | `In-App Weather & Spray Alerts` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1940 | `Real-time warnings for severe weather, rain & spray windows` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1953 | `Quiet Hours (10:00 PM - 06:00 AM)` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1954 | `Non-critical agricultural advisories silenced during night` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1957 | `Active` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1973 | `Units & Regional Display` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1976 | `Land Area Unit` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L1990 | `Theme & Appearance` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2031 | `Account Security & Data` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2053 | `Farm Business & Support` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L2079 | `Sign Out of Account` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |

### `app\src\main\java\com\geopulse\app\map\InteractiveSatelliteFarmMap.kt` (2 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L404 | `Draw Field Boundary` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
| L704 | `Full GIS >` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |

### `app\src\main\java\com\geopulse\app\ui\premium\PremiumComponents.kt` (1 items)

| Line | Untranslated Source Text | Note |
|---|---|---|
| L330 | `Close` | Hardcoded Kotlin literal (missing `GeoStrings` / `GeoLanguageManager.t`) |
