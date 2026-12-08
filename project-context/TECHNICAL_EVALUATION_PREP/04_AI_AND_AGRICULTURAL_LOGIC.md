# 04 — AI & Scientific Agricultural Logic

---

## 1. Crucial Honesty Point: What Is AI vs Deterministic Agronomic Science?

**[VERIFIED — Inspect Before Speaking!]**
GeoPulse does **NOT** call an external Generative LLM API (no OpenAI GPT, no Anthropic Claude, no Gemini generative text endpoint) anywhere in the backend. Calling an LLM to invent irrigation litres, urea kg, or NDVI values would be **scientifically dangerous** because LLMs hallucinate plausible-sounding numbers without solving water-balance equations or honoring soil hydraulic constants.

Instead, what GeoPulse calls **"AI-First Unified Agricultural Intelligence"** ([`UnifiedIntelligenceService`](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/unified_intelligence_service.py)) is:
1. **Deterministic Physical & Agronomic Modeling** (FAO-56 evapotranspiration, USDA NRCS rainfall infiltration, Stull psychrometric $\Delta T$, Magnus-Tetens VPD, GDD thermal time, ICAR/TNAU N-P-K stoichiometry).
2. **Evidence-Weighted Multi-Tier Fallback Reasoning**: Automatically cascades across **5 Soil Moisture Tiers**, **4 Weather Tiers**, **3 Fertilizer Tiers**, and **4 Market Tiers** whenever sensors, satellites, or weather feeds drop offline—while strictly calibrating and **capping confidence** (`_cap_confidence`) at each degradation step.
3. **Rule-Based Multilingual Natural-Language Decision Synthesis (`_synthesize_ai_response`)**: Matches farmer English/Tamil questions (`"water"/"தண்ணீர்"`, `"spray"/"தெளி"`, `"fert"/"உரம்"`, `"price"/"விலை"`, `"yield"/"மகசூல்"`) cleanly to the exact physics-computed recommendation, citing exact sources, assumptions, risks, and missing data.

---

## 2. The 8 Epistemic `InformationType` Classifications (`unified_intelligence_service.py:43-51`)

Every variable rendered in Android and Web carries one explicit provenance classification—never hiding guesses behind "Measured":

| `InformationType` | Meaning in GeoPulse | Real Example in Code |
| :--- | :--- | :--- |
| **`MEASURED`** | Direct physical instrument / lab measurement provided for the parcel | Logged `soil_sensor` probe (`Tier 1` moisture) or uploaded Soil Health Card N-P-K lab values (`resolve_fertilizer`) |
| **`OBSERVED`** | Direct remote-sensing satellite pixel computation or verified live market arrival | Cloud-masked Sentinel-2 pixel NDVI/NDMI inside polygon (`veg_var`), live AGMARKNET arrival quote |
| **`PROVIDER_FORECAST`** | Numerical Weather Prediction model output from meteorological service | Live Open-Meteo ECMWF/ICON forecast (`resolve_weather` Tier 1) |
| **`MODEL_ESTIMATED`** | Calculated using validated physical/agronomic equations | FAO-56 Root-Zone Water Balance (`resolve_irrigation`), Open-Meteo volumetric water -> % AWC (`resolve_soil_moisture` Tier 3), yield benchmark model |
| **`AI_INFERRED`** | Multi-signal cross-domain synthesis or indirect canopy proxy | Agronomist Q&A synthesis (`_synthesize_ai_response`), Sentinel-2 NDMI canopy hydration mapped to soil proxy (`resolve_soil_moisture` Tier 4) |
| **`HISTORICAL`** | Cached prior observation, ERA5 archive, or monthly climatology normal | Cached NWP `< 48h`, `<= 7d` `SoilMoistureModel`, regional monthly climatology normal (`_REGIONAL_CLIMATOLOGY_BY_MONTH`), MSP/APMC historical bands |
| **`USER_REPORTED`** | Farmer manual observation submitted via Observations form | Farmer tapping `"Soil Feels Dry"` (`soil_moisture` obs) or reporting local mandi rate (`market_price` obs) |
| **`UNKNOWN`** | Genuine gap — sensor, clear-sky imagery, or verified parcel suitability unavailable | Cloudy monsoon period with zero verified satellite scenes (`ndvi_value: null`) or blocked `BUILT_UP` parcel |

---

## 3. Feature-by-Feature Scientific Formulas & Fallback Behavior

### A. Irrigation Water Balance (`IrrigationEngine.calculate_irrigation` & `AgriculturalPredictionEngine`)
- **File:** [irrigation_engine.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/irrigation_engine.py), [agricultural_prediction_engine.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/agricultural_prediction_engine.py)
- **Inputs:** Crop type, dynamic growth stage (derived from `sowing_date` DAS or GDD), soil texture, `area_acres`/`ha`, $ET_0$ (Open-Meteo or regional climatology), 48h rain forecast + probability, and resolved soil moisture %.
- **Exact Physical Equations (FAO-56, Allen et al. 1998):**
  1. **Crop Demand:** $ET_c = K_c \times ET_0$ (`CROP_COEFFICIENTS` e.g. Paddy $K_c = 1.05\text{–}1.20$, root depth `0.5m`, depletion $p = 0.20$; Maize `1.0m`, $p = 0.55$).
  2. **Climate-Adjusted Depletion Fraction:** $p_{\text{adj}} = \text{clamp}(p_{\text{table}} + 0.04 \times (5.0 - ET_c),\, 0.10,\, 0.80)$.
  3. **Soil Water Limits:** $\text{TAW} = \text{AWC}_{\text{soil}} \times \text{RootDepth}$ (`SOIL_AWC`: Sand `80`, Loam `170`, Black Cotton `205` mm/m); Readily Available Water $\text{RAW} = p_{\text{adj}} \times \text{TAW}$.
  4. **Current Depletion:** $D_r = \text{TAW} \times (1 - \text{moisture\%}/100)$. Water stress triggers when $D_r > \text{RAW}$.
  5. **Probabilistic Rainfall & Infiltration (USDA NRCS Part 630):** Expected rain $E[P] = P_{48\text{h}} \times (\text{PoP}/100)$; Effective Rain $= \min(D_r,\, \max(0,\, E[P] - I_a) \times 0.80)$ where Initial Abstraction $I_a = 3.2\text{ mm}$ ($CN=80$, $I_a = 0.05 \times S$).
  6. **Net & Gross Volumes:** $\text{Net} = \max(0,\, D_r - P_{\text{eff}})$; $\text{Gross} = \text{Net} / \eta_{\text{method}}$ (`drip=0.90`, `sprinkler=0.75`, `flood=0.55`). Splits cycles automatically (`24h` interval) if $\text{Gross} > \text{max\_single\_cycle\_mm}$ (`30mm` drip, `50mm` flood). Converts via **Golden Constant**: $1\text{ mm} \times 1\text{ ha} = 10{,}000\text{ L} = 10\text{ m}^3$.
- **Missing Info / Saturation Handling:** If moisture `>= 95%`, stops irrigation immediately (`"NO IRRIGATION NEEDED — inspect drainage"`). If soil texture or area is missing, emits `provisional=True` with explicit `minimum_info_needed`.

### B. Soil Moisture Resolution (`UnifiedIntelligenceService.resolve_soil_moisture`)
- **Strict 5-Tier Fallback Hierarchy (lines 259–485):**
  - **Tier 1 (`MEASURED`, `HIGH` 0.92):** `soil_sensor` farmer observation `<= 3 days`.
  - **Tier 2A (`USER_REPORTED`, `MODERATE` 0.78):** Manual `soil_moisture` check `<= 7 days`.
  - **Tier 3 (`MODEL_ESTIMATED`, capped `<= MODERATE` 0.70):** Open-Meteo `soil_moisture_rootzone` ($\text{m}^3/\text{m}^3$) normalized linearly between soil texture $\theta_{\text{wp}}$ (`WP`) and $\theta_{\text{fc}}$ (`FC`).
  - **Tier 2B (`HISTORICAL`, `LOW` 0.52):** Persisted `SoilMoistureModel` row `<= 7 days` when Open-Meteo is offline.
  - **Tier 4 (`AI_INFERRED`, `LOW` 0.40):** Satellite `NDMI` mapped linearly (`((ndmi + 0.3)/0.8)*100`), **explicitly disclosed as leaf-canopy hydration proxy, NOT a root-zone probe**.
  - **Tier 5 (`MODEL_ESTIMATED`, `VERY_LOW` 0.28):** Soil texture + crop baseline heuristic so UI never hits a blank dead end.

### C. Weather & Pesticide Spray Safety (`evaluate_spray_safety`, `calculate_vpd`, `calculate_delta_t`)
- **Weather Hierarchy (`resolve_weather`, lines 488–678):** Live Open-Meteo NWP (`PROVIDER_FORECAST`) -> Cached NWP (`HISTORICAL`) -> Farmer weather log `<= 24h` (`USER_REPORTED`) / DB `WeatherModel <= 48h` -> Regional monthly South India normal `_REGIONAL_CLIMATOLOGY_BY_MONTH` + NASA POWER Solar Irradiance (`HISTORICAL` `LOW`/`VERY_LOW`).
- **Psychrometric Math:**
  - **VPD (`calculate_vpd`):** $e_s = 0.61078 \exp\frac{17.27 T}{T+237.3}$, $e_a = e_s \frac{RH}{100}$, $\text{VPD} = e_s - e_a$ (kPa).
  - **Wet-Bulb & $\Delta T$ (`calculate_delta_t`):** Uses **Stull (2011)** empirical formula ($T - T_w$). Ideal spraying: `2.0°C <= Delta T <= 8.0°C`.
  - **Safety Thresholds (`weather_engine.py`):** Blocks spraying (`is_safe_now = False`) when wind `> 10 km/h` (herbicide) or `> 15 km/h` (foliar), gusts `> 14/21 km/h`, rain prob `> 15%` (fungicide) or `> 25%`, temp `> 30/33°C` (volatilization/scorch) or `< 12°C`, and warns on thermal inversion (`< 3 km/h` wind) or rapid evaporation (`RH < 35%`).

### D. Fertilizer & N-P-K Calculator (`calculate_fertilizer_dosage` & `resolve_fertilizer`)
- **Tier 1 (`MEASURED`, `HIGH` 0.88):** When farmer logs a `soil_test` (`N`, `P`, `K` in `kg/ha`) or provides lab test parameters, adjusts base ICAR/TNAU N-P-K budget proportionally by comparing lab values against crop targets and converts elemental deficit cleanly into bag weights using standard fertilizer grades (**Urea = 46% N; DAP = 18% N, 46% $P_2O_5$; MOP = 60% $K_2O$**).
- **Tier 2/3 (Provisional `MODEL_ESTIMATED`/`HISTORICAL`, `MODERATE` 0.60–0.68):** Uses base crop rates adjusted by satellite NDVI vigor (`factor = 0.90` if Optimal/High canopy to prevent lodging, `1.00` if Moderate, `1.15` if Low/Stressed) and splits sandy soil Nitrogen into 3–4 doses to minimize leaching. Explicitly warns that optical NDVI cannot measure Phosphorus or Potassium.

### E. Crop Health (`NDVI`, `NDWI`, `EVI`, `NDRE`) & Yield Outlook
- **Satellite Indices (`satellite_engine.py`):**
  - $\text{NDVI} = \frac{\text{NIR}-\text{Red}}{\text{NIR}+\text{Red}}$, $\text{NDWI/NDMI} = \frac{\text{NIR}-\text{SWIR}}{\text{NIR}+\text{SWIR}}$, $\text{EVI} = 2.5\frac{\text{NIR}-\text{Red}}{\text{NIR}+6\text{Red}-7.5\text{Blue}+1}$.
  - Multi-scene trend analysis in `AgriculturalPredictionEngine` strictly requires **`>= 2` cloud-free scenes** before classifying `IMPROVING`, `STABLE`, or `DECLINING`; otherwise returns `INSUFFICIENT_DATA`.
- **Yield (`resolve_yield`):** Combines ICAR/TNAU regional scenario ranges (`_YIELD_BENCHMARKS_TONNES_PER_HA`, e.g., Paddy `4.0–6.4 t/ha`) scaled modestly (`±12%`) by observed NDVI if available. Explicitly reports scenario range (`MODEL_ESTIMATED` / `HISTORICAL`), **never guaranteed harvest prediction**.

### F. Crop Growth Stage (`GDD` + Seed Sowing) & Market Guidance
- **GDD Thermal Time (`agricultural_prediction_engine.py:64-93`):** Uses crop base temps ($T_{\text{base}}$: Paddy/Maize `10°C`, Wheat `5°C`, Cotton `15°C`) and stage thresholds (`CROP_GDD_STAGES`).
- **Seed Calendar (`SeedSowingEngine`):** Curated ICAR/TNAU database mapping crop + soil + season + parcel hectares to total seed weight (`kg`) and standard `25 kg` bag counts.
- **Market Guidance (`resolve_market`):** Live AGMARKNET (`OBSERVED` `0.90`) -> Farmer mandi quote `<= 14d` (`USER_REPORTED` `0.72`) -> DB `MandiPriceModel` (`HISTORICAL` `0.58`) -> Static comparable MSP/FRP reference bands `_COMPARABLE_MARKET_BANDS` (`HISTORICAL` `VERY_LOW` `0.38`, clearly noting live feed unavailable).
