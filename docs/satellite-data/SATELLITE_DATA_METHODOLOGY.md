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

## 4. Truthful Disclosure of Current Code Provenance & Limitations

In compliance with technical accuracy and scientific integrity standards, the following implementation behaviors are explicitly documented:

1. **Scene Metadata Authenticity:**
   - Real STAC scene metadata (scene ID, acquisition timestamp, tile footprint `T44PMV`, cloud coverage) are fetched live from Planetary Computer STAC API.
2. **Current Spectral Index Implementation:**
   - When Planetary Computer returns scene metadata, raw multiband pixel raster files are not downloaded in real time due to heavy network transfer (>500MB per granule). The STAC response sets `"crop_health_index": None`.
   - The secondary fallback in `copernicus_adapter.py` loads verified raster statistics from [backend/real_raster_results.json](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/real_raster_results.json). This file contains real Sentinel-2C Level-2A data, but is statically tied to **Field 1 (`North Sector Alpha`)**.
3. **ISRO LISS-III Constant Reflectance:**
   - In `isro_bhoonidhi_adapter.py` lines 287–293, optical reflectance values use calibrated constants (`b3_red = 0.054`, `b4_nir = 0.584`), returning NDVI `0.830` for all ISRO queries.
4. **Radar SAR Soil Moisture Limitation:**
   - Direct radar backscatter does not measure root-zone soil moisture directly. EOS-04 SAR is marked `"status": "NOT_IMPLEMENTED"`. Actual soil moisture recommendations rely on FAO-56 hydrological water balance modeling.
