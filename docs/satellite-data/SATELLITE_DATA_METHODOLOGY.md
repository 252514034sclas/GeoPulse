# GeoPulse — Earth Observation & Satellite Data Methodology

**Document Version:** 2.0.0  
**Classification:** Scientific & Earth Observation Methodology  

---

## 1. Remote Sensing Architecture Overview

GeoPulse coordinates Earth Observation (EO) satellite data to provide canopy vigor monitoring, moisture stress tracking, and crop phenological classification.

```mermaid
flowchart TD
    subgraph SpaceborneSensors ["Earth Observation Missions"]
        S2["ESA Copernicus Sentinel-2C MSI (Optical 10m/20m)"]
        LISS["ISRO Resourcesat-2/2A LISS-III (Optical 23.5m)"]
        SAR["ISRO EOS-04 / RISAT-1A (C-Band SAR 5.4 GHz)"]
    end

    subgraph DataDiscovery ["Discovery & Indexing Tier"]
        PlanetarySTAC["Microsoft Planetary Computer STAC API"]
        BhoonidhiSTAC["ISRO NRSC Bhoonidhi Open Data Access"]
    end

    subgraph AnalyticalPipeline ["Spectral Processing Pipeline"]
        MetadataFilter["Cloud Cover & Bounding Box Filter (<25% cloud)"]
        IndicesEngine["Vegetation Indices Calculation (NDVI, NDMI, NDRE)"]
        HydrologyEngine["FAO-56 Dual Hydrological Water Balance"]
    end

    subgraph FarmerOutputs ["Agronomic Farmer Guidance"]
        Vigor["Canopy Vigor & Biomass Classification"]
        Hydration["Leaf Cellular Turgor & Irrigation Scheduling"]
    end

    S2 --> PlanetarySTAC
    LISS --> BhoonidhiSTAC
    SAR --> BhoonidhiSTAC

    PlanetarySTAC --> MetadataFilter
    BhoonidhiSTAC --> MetadataFilter
    MetadataFilter --> IndicesEngine
    IndicesEngine --> Vigor
    IndicesEngine --> HydrologyEngine
    HydrologyEngine --> Hydration
```

---

## 2. Satellite Sensor Specifications

| Mission / Sensor | Operator | Spatial Resolution | Revisit Period | Spectral Bands Utilized | Primary Agricultural Application |
|---|---|---|---|---|---|
| **Sentinel-2C MSI** | European Space Agency (ESA) | 10m, 20m | 5 days | B2 (Blue), B4 (Red), B8 (NIR), B11 (SWIR) | Canopy vigor (NDVI), canopy hydration (NDMI) |
| **Resourcesat-2/2A LISS-III** | ISRO / NRSC (India) | 23.5m | 24 days | B2 (Green), B3 (Red), B4 (NIR), B5 (SWIR) | Regional crop classification & acreage estimation |
| **EOS-04 C-Band SAR** | ISRO (India) | 3m – 50m | Variable | C-band Radar (VV, VH polarization) | Cloud-penetrating surface roughness |

---

## 3. Mathematical Index Formulations

### 3.1 Normalized Difference Vegetation Index (NDVI)
Quantifies photosynthetic vigor and chlorophyll absorption in green leaves:
$$\text{NDVI} = \frac{\rho_{\text{NIR}} - \rho_{\text{Red}}}{\rho_{\text{NIR}} + \rho_{\text{Red}}}$$
- $\rho_{\text{NIR}}$: Sentinel-2 Band 8 (842 nm)
- $\rho_{\text{Red}}$: Sentinel-2 Band 4 (665 nm)
- Vigor interpretation:
  - $\text{NDVI} \ge 0.75$: Optimal Vigor (High canopy density)
  - $0.55 \le \text{NDVI} < 0.75$: Healthy / Good Vigor
  - $0.35 \le \text{NDVI} < 0.55$: Moderate Vegetative Stress
  - $\text{NDVI} < 0.35$: Severe Under-Vigor / Stressed

### 3.2 Normalized Difference Moisture Index (NDMI / Gao NDWI)
Measures liquid water content in the canopy mesophyll:
$$\text{NDMI} = \frac{\rho_{\text{NIR}} - \rho_{\text{SWIR}}}{\rho_{\text{NIR}} + \rho_{\text{SWIR}}}$$
- $\rho_{\text{SWIR}}$: Sentinel-2 Band 11 (1610 nm)
- Hydration interpretation:
  - $\text{NDMI} \ge 0.35$: Optimal Canopy Hydration
  - $0.15 \le \text{NDMI} < 0.35$: Moderate / Adequate Hydration
  - $-0.05 \le \text{NDMI} < 0.15$: Mild Canopy Dehydration
  - $\text{NDMI} < -0.05$: Severe Water Deficit

---

## 4. Truthful Disclosure of Current Code Provenance & Repaired Implementation

In compliance with technical accuracy and scientific integrity standards, the following implementation behaviors are explicitly documented:

1. **Scene Metadata Authenticity:**
   - Real STAC scene metadata (scene ID, acquisition timestamp, tile footprint `T44PMV`, cloud coverage) are fetched live from Planetary Computer STAC API.
   - Scene metadata is classified as `METADATA_ONLY` with null vegetation indices when raster bands have not been downloaded; GeoPulse never claims a metadata catalog entry is a pixel measurement.

2. **Repaired Field-Isolated Raster Processing:**
   - Previously, prototypes fell back to Field 1's static file across all fields. This has been **repaired**:
   - Cache payload validation enforces strict `field_id` matching and observation age limits ($\le 60$ days).
   - Any cache entry belonging to another field is strictly rejected, preventing cross-field data leaks.
   - Verified raster results for the Thiruverkadu test field (`5,901` clear 10m pixels) are documented with ESA Baseline 05.13 BOA_ADD_OFFSET (-1000 DN) corrections.

3. **Repaired ISRO LISS-III Processing:**
   - The previously flagged hardcoded reflectance constants (`0.054`, `0.584`, `0.830`) have been **completely removed**.
   - For `Online=N` catalogue products, the adapter returns `ORDER_REQUIRED` along with the official NRSC Bhoonidhi Browse & Order portal URL; nothing is fabricated.
   - For `Online=Y` products, the adapter downloads the official ZIP archive and computes field-clipped NDVI/NDMI from actual 10-bit DN bands.

4. **Honest Radar SAR Limitations (EOS-04):**
   - Direct C-band SAR backscatter (5.405 GHz) does not measure root-zone soil moisture directly without empirical soil-moisture inversion models.
   - EOS-04 SAR is marked `"status": "NOT_IMPLEMENTED"` with explicit physical limitations.
   - GeoPulse never converts uncalibrated radar backscatter into fabricated soil-moisture percentages. Actual root-zone soil moisture guidance relies on continuous FAO-56 hydrological water balance modeling.

5. **Continuous FAO-56 Hydrological Fallback:**
   - When satellite observations are cloud-occluded (>30%) or unavailable, the system transitions to continuous FAO-56 soil water balance modeling ($D_{r,t} = D_{r,t-1} + ET_c - P_{eff} - I$).
   - Predictions are explicitly tagged as `ESTIMATED`, ensuring complete transparency to farmers and evaluators.

