# GeoPulse — Independent Tamil Language & Farmer Usability QA Report

> **Audit Date:** 2026-12-05 | **Auditor Role:** Independent Tamil Localization QA Engineer & Tamil-Speaking Farmer Usability Verifier  
> **Scope Audited:** Android App (`app/` — Kotlin/Compose + `values-ta/strings.xml` + `GeoStrings.kt`), Farmer Web App (`web/src/` — React + TypeScript + `AuthContext.tsx`), and Shared Backend APIs/AI (`backend/` — FastAPI + PostgreSQL 18)  
> **Live Test Environment:** Dedicated QA PostgreSQL `geopulse_qa_test` (`:5432`), isolated QA FastAPI (`127.0.0.1:8002`), isolated QA Vite (`127.0.0.1:5175`), Android Emulator `Pixel_10_Pro` (`emulator-5554`, `1280×2856`, `adb reverse tcp:8000 tcp:8002`), headless Chromium (`320×640`, `390×844` @ `1x` scale), `Vitest` (`web/`).  
> **Release Integrity Preserved:** Zero production app files edited; frozen tag `v1.0.0-rc1` and release APK untouched.

---

## 1. Executive Summary & Tamil Readiness Verdict

- **Overall Tamil Farmer Readiness Decision:** **FAIL / NOT READY FOR TAMIL ROLLOUT**
- While pre-authentication Welcome/Login screens, basic Home/Weather headings, and notification `title_ta` / `message_ta` templates show good foundational Tamil intent, **neither the Android nor the Web experience delivers an end-to-end Tamil journey that an ordinary monolingual Tamil farmer can use independently**.
- **Top Critical Findings (Summary):**
  1. **Critical (`P0` / DB Crash):** Live `POST /api/v1/notifications/evaluate?bypass_quiet_hours=true` crashes with **`HTTP 500 Internal Server Error`** (`psycopg2.errors.StringDataRightTruncation: value too long for type character varying(32)`) because [agricultural_decision_engine.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/agricultural_decision_engine.py#L179) writes the 40-character string `"Moderate (Weather & Soil Model Estimate)"` into [models.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/models.py#L255) `confidence = Column(String(32))`. SQLite tests never catch `VARCHAR(32)` overflow, blocking bilingual Tamil notification generation in PostgreSQL.
  2. **Critical (`P1` / AI Q&A Language & Routing Failure):** All **12 real Tamil farmer questions** sent to `POST /api/v1/intelligence/agronomist-ask` (`language="ta"`) **FAILED**:
     - **Questions Q7, Q9, Q10** (real Tamil queries about weekly farm tasks, soil moisture `"மண்ணில் ஈரப்பதம்"`, and fertilizer without soil test `"மண் பரிசோதனை இல்லாமல் உரப் பரிந்துரை"`) were wrongly **rejected as off-topic trivia (`domain="scope_guard"`)** due to missing inflected/sandhi Tamil tokens in [unified_intelligence_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/unified_intelligence_service.py#L1796-L1814).
     - **All remaining 9 answered questions (Q1–Q6, Q8, Q11–Q12)** returned Tamil section headers (`செயல்: / காரணம்: / நேரம்:`), **while embedding 100% English body sentences**.
  3. **High (`P1` / Half-Translated Android & Web UIs):**
     - Static scan recorded **`209` untranslated English strings across `15` Web files** and **`109` untranslated English strings across `4` Android files** (see [QA_TAMIL_TRANSLATION_REGISTER.md](./QA_TAMIL_TRANSLATION_REGISTER.md)).
     - On live Android (`Pixel_10_Pro`), the entire **`வரைபடம்` (Fields) tab** (`Screen7Activity`), **`Active Alerts & Warnings` (`Screen28Activity`)**, **`Pest & Disease` (`Screen15`)**, **`Sowing Calendar` (`Screen18`)**, **`Harvest Storage`**, **`Settings` (`Screen29Activity` even showing English Harvest cards + wrong subtitle)**, and **Profile cards** remain largely English even after selecting `தமிழ் (Tamil)`.
     - On Web (`web/src/`), `AuthPages.tsx` (`/login`, `/register`, `/forgot-password`), `InfoBadge.tsx`, `RecommendationCard.tsx`, and most labels in `LandValidationCard.tsx`, `AdvisoryPage.tsx`, `IrrigationSoilPage.tsx`, `NutritionMarketPage.tsx`, `WeatherPage.tsx`, and `DashboardPage.tsx` do not call `t(...)` at all.
  4. **High (`P1` / Language Persistence Overwritten on Login + `font_scale` Clipping):**
     - Selecting **Tamil** on Android `WelcomeActivity` / `LoginActivity` and logging into an existing account reverts the entire authenticated `Screen7Activity` dashboard back to **English** (`qa_ta_home_tab.png`). Switching Tamil inside Profile (`Screen7Activity.kt:1897`) *does* persist across app restarts (`qa_tam2_persist_relaunch.png`).
     - Multiple severe Tamil layout/wrapping defects occur on mobile (`WelcomeActivity` `"English"` toggle wraps vertically `E/n/g/l/i/s/h`; Notifications sheet `"அனைத்தும் படித்தவை"` wraps 1 char per line vertically; Activity upcoming pills `"திட்டமிடப்பட்டது"` / `"வாராந்திர பணி"` / `"ஆலோசனை"` crush into vertical single-syllable towers; Home Weather card truncates `"29°C · தெளிக்க ..."` hiding the actionable `"வேண்டாம்"` warning; at `font_scale = 1.35`, bottom tab `"அமைப்புகள்"` clips to `"அமைப்புக"`).
  5. **High (`P1` / Wrong Screen Subtitle & Contradictory Activity Card):**
     - On Android `Screen20Activity` (`பிரித்து உரமிடுதல் & ஊட்டச்சத்து திட்டம்`), the screen subtitle renders `screen11Subtitle` (`"சென்டினல்-2 செயற்கைக்கோள் 10மீ பலவண்ண பயிர் ஆய்வு"` — Sentinel-2 optical crop health) instead of `screen20Subtitle` (`qa_tam_09_screen20_fertilizer.png`).
     - On Android `Activity` tab (`பணிகள்`), a fallback/scheduled card tells the farmer `"காலை வேர் மண்டல பாசனம் திட்டமிடவும் — பாசனம் பரிந்துரைக்கப்படுகிறது"` ("Schedule morning irrigation") even while Home & Soil screens state root-zone moisture is `73%` (`போதுமானது` / No pumping needed).

---

## 2. Language Switching & Persistence Audit (Requirement 1)

| Step | Scenario Tested | Platform | Status | Observed Evidence |
|---|---|---|---|---|
| 1–2 | Open in English -> Switch to Tamil pre-auth | Android | **FAIL (Layout)** | Switched to Tamil on `WelcomeActivity` (`qa_ta_welcome_switched.png`), but `"English"` pill wrapped letter-by-letter vertically and bold heading diacritics touched vertically. |
| 2b | Open Web `/login`, switch to Tamil pre-auth | Web | **FAIL** | `AuthPages.tsx` has **zero Tamil language switcher** and zero `t()` translations (`qa_web_login_320_1x.png`, `qa_web_login_390_1x.png`). |
| 2c | Sign into existing farmer account after choosing Tamil pre-auth | Android | **FAIL** | Logged in on Tamil `LoginActivity`, yet `Screen7Activity` loaded completely in **English** (`qa_ta_home_tab.png`) because server `preferred_language="en"` or session sync overrode pre-login selection. |
| 3 | Navigate all main tabs & secondary screens in Tamil | Android | **FAIL** | `Home` & `Weather (Screen14)` partial/good Tamil; `Fields (வரைபடம்)` 100% English (`qa_tam_15_fields_top.png`); `Notifications`, `Screen20`, `Screen28`, `Screen29` mixed English/broken layout. |
| 4–5 | Force-stop & reopen app after switching to Tamil in Profile | Android | **PASS** | `am force-stop com.geopulse.app` + cold start `.MainActivity` restored **Tamil** UI cleanly (`qa_tam2_persist_relaunch.png`). |
| 6–7 | Switch back from Tamil to English in Profile | Android | **PASS** | Cleanly restored English (`qa_tam2_back_en_home.png`) with zero leftover Tamil text and preserved `Samba Delta Farm` / `Normal Paddy Plot`. |
| 8–9 | Switch language while viewing field / advisory (Web state code audit) | Web | **PARTIAL / FAIL** | [AuthContext.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/context/AuthContext.tsx#L108-L167) persists `geopulse_web_lang` in `localStorage` and [AdvisoryPage.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/pages/AdvisoryPage.tsx#L86-L90) includes `language` in `queryKey` & `?lang=`. However, [DashboardPage.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/pages/DashboardPage.tsx#L51-L59), `IrrigationSoilPage.tsx`, `WeatherPage.tsx`, and `NutritionMarketPage.tsx` omit `lang` from queries, AND `refreshProfile()` overwrites client English with `preferred_language === "ta"` on reload unless the farmer manually clicks Save in Settings. |
| 10 | Error & loading states during language switch | Android / Web | **PARTIAL** | Android `LoginActivity` localizes invalid credentials in Tamil (`"தவறான மின்னஞ்சல் அல்லது கடவுச்சொல். சரிபார்க்கவும்."`, `qa_ta_login_err.png`), and shows `"இணைக்கிறது..."` (`Syncing...`) on Home. Raw FastAPI error JSON `{"detail":"Invalid email or password"}` and `QueryErrorCard` titles on Web remain English. |

---

## 3. Screen-by-Screen Tamil QA Matrix (Requirement 2)

| # | Screen / Area | Android Status | Web Status | Specific Failures & Observations |
|---|---|---|---|---|
| 1 | Login & Registration | **PARTIAL (`PASS` copy, `FAIL` Welcome pill)** | **FAIL** | Android auth forms translated (`qa_ta_login.png`), inline validation Tamil works (`qa_ta_home_logged_in.png`). Web `AuthPages.tsx` 100% English + 320px/390px right-edge overflow (`qa_web_login_320_1x.png`). |
| 2 | Onboarding | **PASS (minor heading lineHeight)** | N/A | Android Slide 1 (`படி 1 / 3`) cleanly in Tamil (`qa_ta_onb1.png`). |
| 3 | Home Dashboard | **FAIL** | **FAIL** | Android map overlay card, `"Normal Paddy Plot · Paddy (Rice)"`, `(Optimal)`, `"1 அறிவிப்புகள்"` plural bug, truncated Weather warning `"29°C · தெளிக்க ..."`, `"பணிகளைத் திற >"` clipping (`qa_tam_06`..`08`). Web `DashboardPage.tsx` leaves unified intel query without `?lang=`, plus 20 hardcoded strings. |
| 4 | My Fields | **FAIL** | **FAIL** | Android `வரைபடம்` tab (`qa_tam_15_fields_top.png`) is **100% English** (`Agricultural Fields & Land Parcels`, `Verified Parcel`, `Tap 'Trace Boundary'...`). Web `FieldsPage.tsx` has 24 hardcoded strings. |
| 5 | Field Registration | **FAIL (code & map UI)** | **FAIL** | Web quick-start/draw labels, crop dropdowns (`Paddy (Rice)`..`Wheat`), soil dropdowns (`Loam`..`Red Loamy`), and `Undo`/`Clear` on Android map are English. |
| 6 | Map & Land Validation | **PARTIAL** | **PARTIAL** | Backend `/fields/validate-land` returns natural `farmer_message_ta` and `recommended_action_ta` (`MIXED`, `UNCERTAIN`, `AGRICULTURAL` **PASS**). However, `LandValidationCard.tsx` keeps `title`, `Result`, `Cropland`, `Built-up Surface`, `Buildings Found`, `Greenness (NDVI)`, and buttons in English; Android `GeoComponents` basemap labels are English. |
| 7 | Crop Advice / AI Q&A | **FAIL** | **FAIL** | All 12 Tamil farmer questions fail (either English body in `answer_ta` or `scope_guard` false refusal); Web `RecommendationCard.tsx` headers are 100% English. |
| 8 | Irrigation Recommendations | **PARTIAL** | **PARTIAL** | Backend `/irrigation` returns natural `irrigation_recommendation_ta` & `action_explanation_ta`, yet `field_verification_steps`, `paddy_water_practice`, `caveats`, and `assumptions` are English-only; Web `AdvisoryPage.tsx` & `IrrigationSoilPage.tsx` keep card labels in English. |
| 9 | Soil & Water (`Screen12`) | **FAIL** | **FAIL** | Android `Screen12` mixes false English subtitle (`"Satellite-estimated moisture..."`), `MODEL_ESTIMATED (MODERATE)`, truncated `"போதுமா..."`, and English action buttons (`View Safe Watering Schedule`, `qa_tam_12_screen12_soil.png`). |
| 10 | Crop Health (`Screen11`) | **FAIL** | **FAIL** | Android `Screen11` shows `"பசுமை குறியீடு (NDVI)"`, truncated `"கிடைக்கவி..."`, English `"Metadata Only"`, English yellow notice & English `உழவர் பரிந்துரை` body (`qa_tam_11_screen11_crophealth.png`). |
| 11 | Fertilizer (`Screen20`) | **FAIL** | **FAIL** | Android `Screen20` displays wrong `screen11Subtitle` (`சென்டினல்-2...`) + English action buttons (`Check Field Moisture Status`) (`qa_tam_09_screen20_fertilizer.png`). Backend `fertilizer_calculator.py` contains Tamil split-schedule text internally, yet API `/fertilizer/calculate` returned English schedule and Web `NutritionMarketPage.tsx` doesn't pass language. |
| 12 | Pest & Disease (`Screen15`) | **FAIL** | **FAIL** | Android `GeoComponents.kt:2040+` hardcoded English (`Pest & Disease Advisory Guide`); `/knowledge/crop-advisory` 100% English; AI Q5 missed Tamil `"குருத்துப்பூச்சி"` Yellow Stem Borer specifics. |
| 13 | Weather (`Screen14`) | **PARTIAL (`PASS` body)** | **FAIL** | Android `Screen14` has strong Tamil body (`qa_tam2_screen14_weather.png`, `verdict_ta`, `recommended_hours_ta`, `cautions_ta`), marred by English top subtitle, `"0.5 ha"`, `"18 km/h"`. Web `WeatherPage.tsx` keeps KPI cards & Spray window UI in English. |
| 14 | Market Prices (`Screen27`) | **FAIL** | **FAIL** | `GeoStrings.kt` calls it `"அக்மார்க்நெட் மண்டி விலை நிலவரம்"`; Web `NutritionMarketPage.tsx` table (`Crop`, `Market`, `Price (Rs/q)`, `Change`) & category dropdowns 100% English. |
| 15 | Notifications (`Screen28` / Bell) | **FAIL** | **FAIL** | Live Postgres `evaluate` crashes with **500** (`VARCHAR(32)` overflow). Android notification sheet crushes `"அனைத்தும் படித்தவை"` vertically & shows English card body (`qa_tam_10_notif_sheet.png`). Android `Screen28` 95% English (`qa_tam_05_screen28_alerts.png`). |
| 16 | Farm Tasks (`Activity`) | **FAIL** | **FAIL** | Android Activity tab crushes all 3 status badges vertically (`qa_tam2_activity_scroll.png`), shows `"Upcoming Agricultural Activities (3)"` in English, and shows contradictory `"காலை வேர் மண்டல பாசனம் திட்டமிடவும்"`. Web `AdvisoryPage.tsx` task dropdowns (`Irrigation`, `Fertilizer`, `Pest Check`, `Weeding`, `Harvest`) are English. |
| 17 | Profile & Settings (`Screen29`) | **FAIL** | **FAIL** | Android Profile card headers, `Units & Regional Display`, `Acres/Hectares/Cents`, `Quiet Hours`, `Theme`, `Account Security` are English (`qa_tam_02`, `qa_tam_03`). `Screen29` says `"அமைப்பு அமைப்புகள்"` & renders English Harvest tips (`qa_tam_04_screen29_settings.png`). Web `SettingsPage` only translates `<h1>`. |
| 18 | Offline & Stale Notices | **NOT LIVE-SIMULATED (Code FAIL)** | **FAIL (Code)** | Web `StaleNotice` (`InfoBadge.tsx:123-147`) and `Offline` / `"Older information:"` are hardcoded English (`BLOCKED` from live Chromium offline toggle due to browser quota). Android `Settings -> Screen29` offline label says `"ஆஃப்லைன் வரைபட சேமிப்பு"` (Tanglish). |

---

## 4. All 12 Real Tamil Farmer Questions — Live API Audit (`agronomist-ask`)

All 12 questions were submitted live on `http://127.0.0.1:8002/api/v1/intelligence/agronomist-ask` with `language="ta"` (`scratch/qa_tamil_api_results.json`):

| # | Tamil Farmer Question | Routed `domain` | Actual API Response (`answer` excerpt) | Verdict & Defect |
|---|---|---|---|---|
| **Q1** | இன்று நெற்பயிருக்கு தண்ணீர் பாய்ச்ச வேண்டுமா? | `irrigation` | `செயல்: No pumping needed if shallow water or wet mud remains.\nகாரணம்: Lowland paddy needs 2–3 cm shallow standing water...` | **FAIL** — Tamil section labels, **100% English advice body**. |
| **Q2** | நேற்று அதிகமாக மழை பெய்தது. இப்போது என்ன செய்ய வேண்டும்? | `drainage_rain` | `செயல்: Pause irrigation and inspect field bunds & drainage channels...\nகாரணம்: Recent or forecast rain (0.0 mm expected) alongside 86.0% makes pumping unnecessary.` | **FAIL** — English body + misleading `(0.0 mm expected)` when farmer reported heavy rain yesterday. |
| **Q3** | நெற்பயிரின் இலைகள் மஞ்சள் நிறமாக மாறுகின்றன. காரணம் என்ன? | `crop_diagnosis` | `செயல்: Check topsoil moisture, leaf pattern & root health before adding urea...\nகாரணம்: Yellowing leaves in Paddy (Rice) most commonly come from...` | **FAIL** — Correct agronomic diagnosis in concept, **100% English body**. |
| **Q4** | நெற்பயிருக்கு எப்போது உரம் போட வேண்டும்? | `fertilizer` | `செயல்: Follow provisional split schedule: 8.8 kg Urea, 5.6 kg DAP, 3.2 kg MOP (max 45 kg urea/acre/pass).` | **FAIL** — **100% English body**. |
| **Q5** | குருத்துப்பூச்சி தாக்குதலை எப்படிக் கட்டுப்படுத்துவது? | `pest_ipm` | `செயல்: Integrated Pest Control for Paddy (Rice): scout threshold first.\nகாரணம்: Scout 20 plants... pheromone traps and neem (NSKE 5%) first...` | **FAIL** — English body **AND** missed `"குருத்துப்பூச்சி"` (Yellow Stem Borer): returned generic IPM fallback instead of dead-heart / egg-mass removal & *Trichogramma japonicum*. |
| **Q6** | ஒரு ஏக்கருக்கு எவ்வளவு விதை தேவை? | `seed_sowing` | `செயல்: Planting guide for Paddy / Rice: BPT 5204 (Samba Mahsuri).\nகாரணம்: Spacing: 20 cm (row) x 15 cm (hill)... (Total Seed Quantity = Recommended Seed Rate...)` | **FAIL** — English body, plus answered plot total alongside unlocalized formula even when asked *"ஒரு ஏக்கருக்கு"* ("per acre"). |
| **Q7** | இந்த வாரம் வயலில் என்ன வேலை செய்ய வேண்டும்? | **`scope_guard`** | `"நான் Small Paddy Plot (Paddy (Rice)) வயலுக்கான ஜியோபல்ஸ் விவசாய உதவியாளர். விவசாயம் சாராத பொது கேள்விகளுக்கு பதிலளிக்க இயலாது..."` | **CRITICAL FAIL** — Valid weekly farm task question wrongly **refused as non-agricultural** because `வயலில்` failed to trigger task/advisory intent (`unified_intelligence_service.py`). |
| **Q8** | என் பயிர் சரியாக வளரவில்லை. என்ன செய்யலாம்? | `irrigation` | Treated poor growth query as `irrigation` (`No pumping needed...`) in English! | **FAIL** — Misrouted crop vigor problem to `"Do not pump"` in English instead of growth/nutrient/root check. |
| **Q9** | மண்ணில் ஈரப்பதம் இருக்கிறதா? | **`scope_guard`** | `"விவசாயம் சாராத பொது கேள்விகளுக்கு பதிலளிக்க இயலாது..."` | **CRITICAL FAIL** — Direct Tamil soil-moisture question refused as off-topic because `"ஈரப்பதம்"` & `"மண்ணில்"` are absent from `has_water` / `farm_context_words` (`unified_intelligence_service.py:1796,1814`). |
| **Q10** | மண் பரிசோதனை இல்லாமல் உரப் பரிந்துரை கொடுக்க முடியுமா? | **`scope_guard`** | `"விவசாயம் சாராத பொது கேள்விகளுக்கு பதிலளிக்க இயலாது..."` | **CRITICAL FAIL** — Direct Tamil Soil-Health-Card/fertilizer question refused because Tamil sandhi `"உரப் பரிந்துரை"` missed exact substring `"உரம்"` and `"மண்"` wasn't in `farm_context_words`! |
| **Q11** | வாழை மற்றும் நிலக்கடலைப் பயிர்களுக்கு என்ன வித்தியாசமான பராமரிப்பு தேவை? | `irrigation` | Answered only generic single-field Banana `NO IRRIGATION NEEDED` in English! | **FAIL** — Ignored crop comparison (`Banana vs Groundnut`) and answered in English; `"வாழை"` does not appear anywhere in localized UI catalogs (`0` codebase hits). |
| **Q12** | மழை வர வாய்ப்பு இருந்தால் பாசனத்தைத் தள்ளிப் போடலாமா? | `drainage_rain` | `Recent or forecast rain (0.0 mm expected) alongside 86.0% makes pumping unnecessary` (English). | **FAIL** — English body and confusing `"0.0 mm expected"` instead of explaining conditional rain-forecast postponement rules in Tamil. |

---

## 5. Agronomy Accuracy, Provenance, Numbers, Units & Dates

- **Agronomy Logic (Scientific Core = Strong, Tamil Surfacing = Incomplete):**
  - **Paddy irrigation (`/irrigation` & FAO-56):** Backend correctly uses `paddy_water_practice` shallow standing water `2–3 cm` / AWD caveat, `effective_root_depth_m = 0.5`, `kc = 1.15`, and provides `irrigation_recommendation_ta` & `action_explanation_ta`. However, critical provenance qualifiers (`field_verification_steps`, `rain_forecast_disclaimer`, `paddy_water_practice.practice_note`) remain English-only.
  - **Groundnut & Banana NPK & Sowing:** Groundnut 2.5 ac (`30.0 kg Urea, 87.5 kg DAP, 62.5 kg MOP` -> reduced Urea for legume N-fixation) and Banana G9/Poovan sowing guidance are agronomically sound (`qa_tamil_api_results.json`), but `/sowing-recommendation`, `/knowledge/crop-advisory`, and default `/fertilizer/calculate` HTTP responses return English-only JSON (`fertilizer_calculator.py` has internal Tamil stages at lines `111-125` that aren't exposed when Web calls `/fertilizer/calculate` without `language`).
- **Numbers, Units & Dates Localization Audit:**
  - **Android `GeoLanguageManager.kt`:** Formats units like `கி.மீ/மணி`, `செ.மீ`, `லிட்டர்`, `ஏக்கர்` in helper methods, yet live screenshots prove **mixed English units** remain across Tamil screens: `"0.5 ha (1.2 ac)"` on Home (`qa_tam_06`), `"0.5 ha · நெல்"` on `Screen11/12/14/20` even when Farmer preference is `Acres`, `"18 km/h"` on `Screen14`, and `"0 mm"` on `Screen14`!
  - **Dates:** Shown raw as ISO `2026-11-30` (`Screen11`) and `2026-12-05` (`Screen12`) rather than localized farmer-friendly Tamil date format (`05 டிச 2026` / `இன்று`).
  - **Web Units:** Hardcoded `ac`, `acres`, `km/h`, `mm`, `Rs/q`, `INR`, `kg`, `kg/acre`, `kg/ha`, and ISO `timestamp.slice(0, 16).replace("T", " ")` in `Layout.tsx`, `WeatherPage.tsx`, `NutritionMarketPage.tsx`, `InfoBadge.tsx`.

---

## 6. Tamil Typography, Layout & Accessibility (`320px–1920px` + Android `font_scale=1.35`)

- **Android Live Typography & Overflow Defects (Confirmed via `Pixel_10_Pro` Screenshots):**
  1. `WelcomeActivity` (`qa_ta_welcome_switched.png`): Right toggle `"English"` collapses horizontally into vertical 1-letter lines (`E/n/g/l/i/s/h`); bold `"ஜியோபல்ஸ்-க்கு வரவேற்கிறோம்"` diacritics collide vertically across lines.
  2. `Notifications Modal` (`qa_tam_10_notif_sheet.png`): `"அனைத்தும் படித்தவை"` (`Mark all read`) collapses vertically 1 character per line; `"தெளிப்பு"` pill clips off right edge.
  3. `Activity` Tab (`qa_tam2_activity_scroll.png`): All 3 upcoming activity status chips (`"திட்டமிடப்பட்டது"`, `"வாராந்திர பணி"`, `"ஆலோசனை"`) crush vertically into narrow 1–2 glyph columns (`தி/ட்/ட/மி/டப்/பட்/ட/து`).
  4. `Home` Tab (`qa_tam_06`, `08`): `"பண்ணை நிலைமை"` collides with `"நேரடி செயற்கைக்கோள் & வானிலை"`; Weather tile `"29°C · தெளிக்க ..."` hides critical safety verb (`வேண்டாம்`); `"பணிகளைத் திற >"` wraps & clips `>`.
  5. `Screen11` & `Screen12` (`qa_tam_11`, `12`): Stat tiles truncate `"கிடைக்கவி..."` and `"போதுமா..."`; depth pills wrap asymmetrically.
  6. **Elder Farmer Accessibility (`font_scale = 1.35`, `qa_tam2_font135_home.png`, `qa_tam2_font135_activity.png`):** Bottom navigation label `"அமைப்புகள்"` truncates to `"அமைப்புக"`; bottom active pill clips top of leaf icon; `"செயற்கைக்கோள்"` breaks mid-word (`செயற்கைக்கோ / ள்`); Activity task `"ஒத்திவைக்கவும்"` breaks `-வும்` onto a 4th orphan line.
- **Web Responsive & Typography Audit:**
  - **Reproduced Live (`chrome.exe --headless=new --force-device-scale-factor=1`):** Both `320×640` (`qa_web_login_320_1x.png`) and `390×844` (`qa_web_login_390_1x.png`) clip `/login` hero heading & copy off the right viewport edge due to missing `min-w-0` / `grid-cols-1` on `AuthPages.tsx:39`.
  - **Static Audit Note (`AuthPages.tsx`, `Layout.tsx`):** `Layout.tsx:318` bottom nav uses `text-[11px]` for 5 Tamil labels (`முகப்பு`, `வயல்கள்`, `ஆலோசனை`, `வானிலை`, `எச்சரிக்கை`).
  - **Chromium Interactive Status (`BLOCKED`):** Full interactive authenticated 7-width Web visual pass (`320, 360, 390, 430, 768, 1280, 1920`) is **`BLOCKED`** because the `browser` subagent hit `429 RESOURCE_EXHAUSTED` quota limit on `flash`. Live React `Vitest` suite passed (`18/18` in `GeoPulseWeb.test.tsx`).

---

## 7. Independent 10-Step Tamil Farmer Usability Walkthrough

Walking through GeoPulse strictly as a rural Tamil-speaking paddy/groundnut farmer with no English literacy:
1. **Opens app / website:** Sees Tamil welcome on Android (`E/n/g/l/i/s/h` strangely broken vertically); sees pure English `/login` on Web with text cut off at phone edge. **Verdict: Confusing.**
2. **Logs into existing account:** Picks Tamil pre-login, enters password (`QaTestPassword!2026`), yet Home Dashboard flips right back into English! Must hunt in English `"Profile"` -> `"Language / மொழி"` to re-enable Tamil. **Verdict: Frustrating.**
3. **Reads Home summary:** Understands `"வணக்கம்"` and `"மண் ஈரப்பதம்: 73% · போதுமானது"`, yet cannot read `"Normal Paddy Plot"`, `"Paddy (Rice) · 0.5 ha"`, or `"Spray Window Warning"`; worse, `"29°C · தெளிக்க ..."` hides whether spraying is safe or unsafe! **Verdict: Unsafe.**
4. **Opens Map / My Fields (`வரைபடம்`):** Entire screen flips into 100% English (`Agricultural Fields & Land Parcels`, `Trace Boundary`, `Verified Parcel`). **Verdict: Unusable without English.**
5. **Checks Crop Health (`Screen11`) & Soil (`Screen12`):** Top headers use technical terms (`பசுமை குறியீடு (NDVI)`, `சென்டினல்-2 10மீ ஆப்டிகல் பட்டைகள்`, `Open-Meteo NWP`, `MODEL_ESTIMATED`), `Metadata Only` & advice paragraphs switch back to English, and KPI badges cut off mid-word (`கிடைக்கவி...`, `போதுமா...`). **Verdict: Incomprehensible.**
6. **Checks Fertilizer (`Screen20`):** Screen displays satellite crop-health subtitle by mistake, shows `"0.5 ha"`, and shows English buttons (`Check Field Moisture Status`). **Verdict: Mismatched.**
7. **Checks Weather (`Screen14`):** Clear, actionable Tamil (`"இன்றைய நிலை: தெளிக்க பரிந்துரைக்கப்படவில்லை"`, `"காற்று & காற்றுவீச்சு"`, `"அடுத்த 24 மணிநேரம்"`). Best farmer screen, minor mixed `"km/h"`/`"0.5 ha"`. **Verdict: Good.**
8. **Checks Tasks (`பணிகள்`) & Notifications:** Tasks show vertically shredded glyph towers (`தி/ட்/ட/மி...`) and contradict Home by saying `"பாசனம் பரிந்துரைக்கப்படுகிறது"` despite 73% moisture. Notifications crash with HTTP 500 on evaluate or render English cards under vertically broken `"அனைத்தும் படித்தவை"`. **Verdict: Broken.**
9. **Asks 12 real Tamil questions:** Three valid questions (`வயலில் என்ன வேலை`, `மண்ணில் ஈரப்பதம்`, `உரப் பரிந்துரை`) are scolded as "off-topic trivia"; the other 9 reply in English paragraphs. **Verdict: Broken.**
10. **Adjusts phone font larger (`1.35x`):** `"அமைப்புகள்"` cuts off on bottom tab and `"செயற்கைக்கோள்"` / `"ஒத்திவைக்கவும்"` split unnaturally mid-word. **Verdict: Needs typography polish.**

---

## 8. Prioritized Remediation Roadmap (No Code Modified During Audit)

1. **`P0` Fix Live PostgreSQL `VARCHAR(32)` Crash (`backend/models.py:255` & `agricultural_decision_engine.py:179`):** Increase `notification_events.confidence` column length (`String(80)`) via safe migration + add Postgres-compatible max-length unit test.
2. **`P1` Fix Tamil AI Q&A Intent & Body Translation (`backend/services/unified_intelligence_service.py`):**
   - Expand `farm_context_words` & intent tokens for Tamil inflections/sandhi (`மண்`, `மண்ணில்`, `ஈரப்பதம்`, `வயலில்`, `உரப்`, `குருத்துப்பூச்சி`, `தண்டுத் துளைப்பான்`, `வாழை`, `வேலை`, `பணி`).
   - Add genuine natural Tamil synthesis for all `answer_ta` action/reason/timing bodies across all 8 domains instead of English strings under Tamil labels.
3. **`P1` Wire Remaining Backend & Frontend Localization Gaps (`209` Web + `109` Android items):**
   - Translate `AuthPages.tsx`, `InfoBadge.tsx`, `RecommendationCard.tsx`, `LandValidationCard.tsx`, `Layout.tsx` (active field crop/area units), and remaining page copy on Web; pass `?lang=${language}` on all React Query endpoints (`/dashboard` unified, `/irrigation`, `/spray-window`, `/sowing-recommendation`, `/fertilizer/calculate`, `/knowledge/crop-advisory`).
   - Localize Android `வரைபடம்` (Fields tab), `Screen28`, `Screen29` Harvest card, `GeoComponents.kt` (`Screen15/18/21/22/23/24`), and fix `Screen20` wrong `screen11Subtitle` reference.
   - Preserve pre-login Tamil preference across login instead of silently overwriting with `"en"` unless user explicitly changes Profile language.
4. **`P1` Fix Android Tamil Layout Wrapping & Truncation Defects:** Add `Modifier.weight(1f)` + `maxLines` / stack badge pills vertically on `Activity`, `NotificationsSheet` (`அனைத்தும் படித்தவை`), `WelcomeActivity` language toggle (`English`), Home `"பண்ணை நிலைமை"` header, Home condition tiles, and bottom nav labels at `font_scale >= 1.3`. Fix `AuthPages.tsx` mobile `320px/390px` horizontal clipping with `grid-cols-1 min-w-0`.
5. **`P2` Re-run Authenticated Chromium 7-Width Tamil Visual Verification:** Once `browser` subagent Flash quota resets (or alternate model approved), execute live `320–1920px` authenticated Web screenshot verification across all pages in Tamil.

---

## 9. Related QA Deliverables
- [QA_TAMIL_TRANSLATION_REGISTER.md](./QA_TAMIL_TRANSLATION_REGISTER.md) — Exhaustive register of all 318+ untranslated UI strings (`209` Web + `109` Android) + Backend/Layout defects
- [QA_TAMIL_AGRICULTURAL_TERMINOLOGY.md](./QA_TAMIL_AGRICULTURAL_TERMINOLOGY.md) — 15+ core agricultural term audit, Tanglish jargon critique & TNAU-aligned Tamil lexicon
- [QA_TAMIL_SCREENSHOT_EVIDENCE.md](./QA_TAMIL_SCREENSHOT_EVIDENCE.md) — Visual screenshot evidence ledger (`28` PNGs + live API & inventory logs + explicit `BLOCKED` note)
