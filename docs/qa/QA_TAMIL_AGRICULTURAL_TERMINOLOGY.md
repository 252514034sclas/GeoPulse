# GeoPulse — Tamil Agricultural Terminology & Farmer Readability Review

> **Audit Scope:** Naturalness, agronomic accuracy, dialect clarity (Tamil Nadu farmer parlance / TNAU-aligned terms), and jargon/Tanglish elimination across `app/.../GeoStrings.kt`, `values-ta/strings.xml`, `GeoComponents.kt`, `Screen7Activity.kt`, `web/src/`, and `backend/services/`.

---

## 1. Core 15+ Agricultural Terms — Current Usage & Recommended Tamil

| # | English Concept | Current Codebase Rendering (`values-ta` / `GeoStrings` / `Web` / `Backend`) | Verdict | Farmer Critique & Recommended Simple Tamil |
|---|---|---|---|---|
| 1 | **Irrigation** | Mixed: `"நீர்ப்பாசனம்"` (`GeoStrings`, Web heading, `4` codebase hits) vs `"பாசனம்"` (`GeoComponents`, notification chips, `24` hits) | **NEEDS STANDARDIZATION** | `"பாசனம்"` or `"நீர் பாய்ச்சுதல்"` is clearer and fits mobile buttons without truncation (`பாசன ஆலோசனை`, `இப்போது நீர் பாய்ச்ச வேண்டாம்`). |
| 2 | **Soil moisture** | `"மண் ஈரப்பதம்"` (`GeoStrings`, Android `Screen12`, `49` hits); Web `IrrigationSoilPage` lacks Tamil KPI label | **GOOD (UI label gaps remain)** | Natural and universally understood by Tamil farmers (`மண் ஈரப்பதம்`, `வேர் மண்டல ஈரப்பதம்`). Ensure Web KPI cards (`Current Soil Wetness`, `Soil Water Needed`) use it. |
| 3 | **Rainfall** | `"மழைப்பொழிவு"` (`Screen14` Weather, `28` `"மழை"` hits across app); Web `24h Rainfall` English | **PARTIAL (`மழை` better on compact cards)** | In short cards/warnings prefer simple `"மழை"` (`மழை வாய்ப்பு`, `24 மணி நேர மழை`) rather than formal `"மழைப்பொழிவு"`. |
| 4 | **Drainage** | `"வடிகால்"` (`agricultural_decision_engine.py`, `unified_intelligence_service.py` — `7` backend hits, `0` UI label hits) | **PARTIAL** | `"நீர் வடிகால்"` / `"வடிகால் வசதி"` is clear; must also be surfaced in Android/Web UI checklists (`வயல் வரப்பு மற்றும் நீர் வடிகாலைச் சரிபார்க்கவும்`). |
| 5 | **Fertilizer** | `"உரம்"` / `"உர மேலாண்மை"` (`22` hits) + `"உர அட்டவணை"` + `"பிரித்து உரமிடுதல்"` | **GOOD label, missing Web/Backend wiring** | Use simple `"உர அளவு"` / `"மேலுரம்"` consistently; remove unlocalized `Urea/DAP/MOP` Web labels (`யூரியா`, `டி.ஏ.பி`, `பொட்டாஷ்`). |
| 6 | **Organic manure** | `"இயற்கை உரம்"` (`2` hits in titles), `"மண்புழு உரம்"` (`3` hits), `"பசுந்தாள் உரம்"` (`1` hit in `GeoStrings.kt:135`) | **PARTIAL (Cards English)** | Very natural farmer terminology (`தொழு உரம் / இயற்கை உரம்`, `மண்புழு உரம்`, `பசுந்தாள் உரம்`), but `Screen25Activity` body remains English (`GeoComponents.kt`). |
| 7 | **Pest** | `"பூச்சி"` (`16` hits); Web quick task button & dropdown say English `"Pest Check"` | **FAIL on specifics** | Generic `"பூச்சி"` works, yet specific pests like `"குருத்துப்பூச்சி"` (Yellow Stem Borer) failed to trigger pest-specific guidance (`Q5`) and `Screen15` Pest Guide is English-only. |
| 8 | **Disease** | `"நோய்"` (`6` hits: `"பூச்சி & நோய் மேலாண்மை"`) | **FAIL (Body untranslated)** | Title good; disease symptoms, scouting steps, and prevention (`நோய் அறிகுறிகள்`) are completely English in Android `GeoComponents.kt` and Web `AdvisoryPage.tsx`. |
| 9 | **Crop growth stage** | `"பயிர் வளர்ச்சி நிலை"` (`6` hits), `"பருவம்"` (`10` hits: `முளைப்புப் பருவம்`, `தூர்கட்டும் பருவம்`, `கதிர் உருவாகும் பருவம்`, `பூக்கும் பருவம்`, `முதிர்ச்சிப் பருவம்`) | **GOOD (Stage terms accurate, hidden behind English APIs)** | Excellent TNAU-accurate Tamil stage terms in `GeoStrings.kt:174-178` & `fertilizer_calculator.py:111-125`, though not returned/shown cleanly in Web `AdvisoryPage.tsx` (`Stage:` is English). |
| 10 | **Harvest** | `"அறுவடை"` (`10` hits), `"மகசூல்"` (yield) | **PARTIAL** | Clear Tamil (`அறுவடை`, `எதிர்பார்க்கப்படும் விளைச்சல்`), yet Web `AdvisoryPage` `"Harvest"` task pill and Android `Screen29`/`Screen21` `"Harvest Preparation & Storage Tips"` remain English. |
| 11 | **Sowing** | `"விதைப்பு"` (`8` hits), `"ரகம்"` (variety) | **PARTIAL** | Natural (`விதைப்பு காலம்`, `விதை அளவு`, `ரகம்`), though Web `FieldsPage` / `WeatherPage` and Android `Screen18` calendar cards stay English. |
| 12 | **Market price / Mandi** | `"சந்தை"` (`11` hits), `"மண்டி"` (`8` hits), `"ஒழுங்குமுறை விற்பனைக்கூடம்"` (`GeoStrings.kt:141`), `"அக்மார்க்நெட்"` (`GeoStrings.kt:140`) | **NEEDS REVIEW** | Avoid opaque Tanglish `"அக்மார்க்நெட் மண்டி விலை"`! `"அரசு ஒழுங்குமுறை விற்பனைக்கூடம் / உள்ளூர் சந்தை விலை"` is immediately recognizable across rural Tamil Nadu. |
| 13 | **Paddy / Groundnut / Banana** | `நெல்` (`7` UI hits), `நிலக்கடலை` (`4` hits), **`வாழை` (`0` hits in entire codebase!)** | **FAIL (`வாழை` & other crops missing)** | [GeoStrings.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/util/GeoStrings.kt#L191-L201) `getCropName()` translates only 5 crops (`நெல்`, `பருத்தி`, `மக்காச்சோளம்`, `நிலக்கடலை`, `கரும்பு`) — missing `வாழை` (Banana), `கோதுமை` (Wheat), `சோயாபீன்` (Soybean), while Web `Layout.tsx` & Android map cards still display raw `"Paddy (Rice)"`. |
| 14 | **Field / Bund** | `"வயல்"` (`வயல் எல்லைகள்`), `"வரப்பு"` (`1` hit in backend notification only!) | **NEEDS EXPANSION** | Real delta paddy farmers check `"வரப்பு"` (field bunds) and `"தண்ணீர் தேக்கம்"` (standing water). Android Home/Soil screens under-translate `"வரப்பு"` checklists. |
| 15 | **Warning / Urgent Notice** | `"எச்சரிக்கை"` / `"அறிவிப்புகள்"` / `"கவனம்"` / `"தெளிக்க வேண்டாம்"` | **PARTIAL (Grammatical & Truncation Issues)** | Singular/plural grammar bug on Android Home (`"1 அறிவிப்புகள்"` instead of `"1 அறிவிப்பு"`). Good natural action phrasing (`"மருந்து தெளிக்க உகந்த நேரமல்ல"`), spoiled by tile truncation `"29°C · தெளிக்க ..."`. |

---

## 2. Tanglish, Technical Jargon & Machine-Translation Defects Observed

Every item below was directly observed in source files or live screenshots:

| Category | Current String Found | File / Screen | Farmer Problem | Recommended Natural Tamil Replacement |
|---|---|---|---|---|
| **Opaque Tanglish** | `ஜியோபல்ஸ் பண்ணை டாஷ்போர்டு` / `பண்ணை டாஷ்போர்டுக்கு திரும்புக` | `GeoStrings.kt:80,154`, `Screen29` (`qa_tam_04`) | Ordinary farmers do not know what `"டாஷ்போர்டு"` (Dashboard) means | `முகப்புத் திரை` / `பண்ணை முகப்புக்குத் திரும்புக` |
| **Opaque Tanglish** | `ஜிபிஎஸ் எல்லைகள்` / `ஜிபிஎஸ் மூலம் வயல் எல்லை` | `GeoStrings.kt:84,110-111` | `"ஜிபிஎஸ்"` technical | `வரைபட எல்லைகள்` / `வயல் இருப்பிட எல்லைகள்` |
| **Opaque Tanglish** | `எஃப்.ஏ.ஓ-56 மண் நீர் இருப்பு` | `GeoStrings.kt:96`, `values-ta/strings.xml` | Exposes FAO-56 formula name in farmer title (`Hiding internal formulas` mission violated) | `பயிர் நீர் இருப்பு & பாசனக் கணக்கீடு` |
| **Opaque Tanglish** | `சென்டினல்-2 செயற்கைக்கோள் 10மீ ஆப்டிகல் பட்டைகள்` | `GeoStrings.kt:93`, `Screen11` (`qa_tam_11`) | `"ஆப்டிகல் பட்டைகள்"` (literal "optical bands") + `10மீ` band jargon | `செயற்கைக்கோள் பயிர் பசுமைப் படம்` (move Sentinel-2 details inside `"எவ்வாறு கணக்கிடப்பட்டது?"`) |
| **Opaque Tanglish** | `அக்மார்க்நெட் மண்டி விலை நிலவரம்` | `GeoStrings.kt:140`, `strings.xml` | `"அக்மார்க்நெட்"` unrecognizable when spoken | `உள்ளூர் சந்தை & விற்பனைக்கூட விலை நிலவரம்` |
| **Opaque Tanglish** | `டிராக்டர் பயன்பாடு`, `ஆஃப்லைன் வரைபட சேமிப்பு` | `GeoStrings.kt:117,146` | Spoken Tamil prefers functional words for settings | `உழவு & இயந்திரப் பணிகள்`, `இணையம் இல்லா வரைபடச் சேமிப்பு` |
| **Redundant Literal Phrase** | `அமைப்பு அமைப்புகள் & ஆஃப்லைன் சேமிப்பு` | `GeoStrings.kt:146`, `Screen29` (`qa_tam_04`) | Literal translation of "System Settings" repeated `"அமைப்பு"` twice (`அமைப்பு அமைப்புகள்`) | `செயலி அமைப்புகள் & இணையமில்லா சேமிப்பு` |
| **Wrong Screen Mapping** | `Screen20Activity` (`பிரித்து உரமிடுதல்`) shows `screen11Subtitle` (`சென்டினல்-2... ஆப்டிகல் ஆய்வு`) | Android live `Screen20` (`qa_tam_09_screen20_fertilizer.png`) | Confuses farmers on the Fertilizer screen by claiming it's a satellite optical scan | Bind `GeoStrings.screen20Subtitle` (`பயிருக்கான யூரியா, டி.ஏ.பி, பொட்டாஷ் வழிகாட்டி அளவுகள்`) |
| **Raw API/Model Jargon** | `Open-Meteo NWP வேர் ஈரப்பதம்`, `MODEL_ESTIMATED (MODERATE)`, `(Optimal)`, `NDVI அளவு இல்லை`, `Metadata Only` | Android `Home` (`qa_tam_06`), `Screen11` (`qa_tam_11`), `Screen12` (`qa_tam_12`) | Exposes internal API provider names, enum codes, and English acronyms directly to farmers | Replace with `வானிலை அடிப்படையிலான மதிப்பீடு` and `பசுமை அளவு இல்லை` / `பட விவரம் மட்டும் (அளவீடு இல்லை)` |
| **Academic Tone** | `துல்லிய புவிசார் விவசாய நுண்ணறிவு` | `GeoStrings.kt:14`, `LoginActivity` (`qa_ta_login.png`) | Reads like a textbook / satellite paper; repeated twice on Login card | `உங்கள் வயலுக்கான நேரடி வேளாண் வழிகாட்டி` |
| **Contradictory Provenance** | Subtitle `"Satellite-estimated moisture levels..."` while body states `Open-Meteo NWP Root-Zone Water Balance` | `Screen12` (`qa_tam_12_screen12_soil.png`) | Misleads farmers about where soil moisture estimates come from | Fix subtitle in English & Tamil: `வானிலை மற்றும் மண் தகவலின் அடிப்படையிலான வேர் ஈரப்பத மதிப்பீடு` |

---

## 3. Codebase Empirical Term Frequency Check (Across `.ts/.tsx/.kt/.xml/.py`)

- `ஈரப்பதம்`: `49` hits | `மழை`: `28` hits | `பாசனம்`: `24` hits (`நீர்ப்பாசனம்`: `4`) | `உரம்`: `22` hits | `பூச்சி`: `16` hits
- `சந்தை`: `11` hits (`மண்டி`: `8`) | `பருவம்`: `10` hits (`வளர்ச்சி நிலை`: `6`) | `அறுவடை`: `10` hits | `விதைப்பு`: `8` hits
- `வடிகால்`: `7` hits (**backend only — `0` UI hits**) | `நெல்`: `7` hits | `நோய்`: `6` hits | `தூர்கட்டும்`: `6` hits | `கதிர்`: `5` hits
- `நிலக்கடலை`: `4` hits | `மண்புழு`: `3` hits | `இயற்கை உரம்`: `2` hits | `வரப்பு`: `1` hit (**backend only**) | **`வாழை` (Banana): `0` hits**
- Jargon/Tanglish confirmed in source: `சென்டினல்` (`6`), `ஜிபிஎஸ்` (`6`), `டாஷ்போர்டு` (`4`), `எஃப்.ஏ.ஓ` (`2`)
