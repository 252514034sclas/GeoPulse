# GeoPulse — API Reference & Integration Guide

**API Version:** 2.0.0  
**Protocol:** REST over HTTP/1.1 or HTTP/2 (Cleartext permitted on LAN / HTTPS enforced on production domain)  
**Base URLs:**
- Local Development Bridge: `http://127.0.0.1:8000/`
- Host Machine Wi-Fi LAN: `http://172.23.176.200:8000/`
- Production Domain: `https://api.geopulse.app/`

---

## 1. Authentication & Security

All private endpoints require an `Authorization` header containing a valid JSON Web Token (JWT):
```http
Authorization: Bearer <ACCESS_TOKEN>
```
Tokens are generated via `POST /api/v1/auth/login` or `POST /api/v1/auth/register` and expire according to `ACCESS_TOKEN_EXPIRE_SECONDS` (default: 86,400 seconds / 24 hours).

---

## 2. Core Endpoints Summary

### 2.1 System & Provider Health

#### `GET /health`
- **Access:** Public
- **Description:** System health check endpoint.
- **Response `200 OK`:**
  ```json
  {
    "status": "healthy",
    "version": "2.0.0",
    "timestamp": "2026-11-30T08:26:29.607947"
  }
  ```

#### `GET /api/v1/providers/health`
- **Access:** Public
- **Description:** Real-time connectivity and response latency check across external Earth observation, weather, and commodity providers.
- **Response `200 OK`:**
  ```json
  [
    {"provider_name": "Open-Meteo NWP", "status": "OPERATIONAL", "latency_ms": 655},
    {"provider_name": "ESA Copernicus Sentinel-2", "status": "OPERATIONAL", "latency_ms": 210},
    {"provider_name": "ISRO / NRSC Bhoonidhi", "status": "DEGRADED", "latency_ms": 12000},
    {"provider_name": "Agmarknet Mandi", "status": "OPERATIONAL", "latency_ms": 25}
  ]
  ```

---

### 2.2 Authentication & User Profile

#### `POST /api/v1/auth/register`
- **Access:** Public
- **Request Body:**
  ```json
  {
    "email": "farmer@example.com",
    "password": "SecurePassword2026!",
    "full_name": "Murugan Palanisamy",
    "phone": "+91 94431 23456",
    "farm_name": "Cauvery Delta Agri",
    "total_area_ha": 2.5,
    "preferred_language": "ta"
  }
  ```
- **Response `200 OK`:** Returns signed `access_token` and created user profile.

#### `POST /api/v1/auth/login`
- **Access:** Public
- **Request Body:**
  ```json
  {
    "email": "farmer_97aa1a0a@geopulse.com",
    "password": "SecurePass123!"
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "access_token": "eyJhbGciOiAiSFMyNTYi...",
    "token_type": "bearer",
    "user": {
      "id": 1,
      "email": "farmer_97aa1a0a@geopulse.com",
      "full_name": "Murugan Palanisamy",
      "phone": "+91 94431 23456",
      "farm_name": "Cauvery Delta Agri"
    }
  }
  ```

#### `GET /api/v1/auth/me`
- **Access:** Bearer Token
- **Response `200 OK`:** Returns profile of the authenticated farmer.

---

### 2.3 Field Management & GIS

#### `GET /api/v1/fields`
- **Access:** Bearer Token
- **Description:** List all agricultural parcels owned by the authenticated farmer.
- **Response `200 OK`:**
  ```json
  [
    {
      "id": 1,
      "user_id": 1,
      "name": "Cauvery Samba Paddy Plot",
      "crop_type": "Paddy (Basmati)",
      "soil_type": "Clayey Alluvial",
      "area_acres": 143.31,
      "latitude": 10.787,
      "longitude": 79.137,
      "boundary_coordinates": "[[79.135, 10.785], [79.139, 10.785], [79.139, 10.789], [79.135, 10.789], [79.135, 10.785]]",
      "created_at": "2026-10-15T09:30:00Z"
    }
  ]
  ```

#### `POST /api/v1/fields`
- **Access:** Bearer Token
- **Description:** Register a new field boundary. Enforces multi-user ownership and bounding box calculation.

---

### 2.4 Weather & Microclimate Intelligence

#### `GET /api/v1/weather?field_id=1`
- **Access:** Bearer Token
- **Description:** Current field microclimate parameters queried using field centroid coordinates from Open-Meteo.
- **Response `200 OK`:**
  ```json
  {
    "id": 1,
    "location": "Thanjavur, Tamil Nadu",
    "temperature_c": 29.7,
    "apparent_temperature_c": 33.2,
    "humidity_percent": 74,
    "wind_speed_kmh": 13.0,
    "wind_gusts_kmh": 27.0,
    "precipitation_mm": 0.0,
    "rain_probability_pct": 15,
    "uv_index": 7.5,
    "weather_code": 1,
    "condition_text": "Mainly Clear"
  }
  ```

#### `GET /api/v1/weather/spray-window?field_id=1`
- **Access:** Bearer Token
- **Description:** Agrochemical and foliar spray safety window evaluation.
- **Response `200 OK`:**
  ```json
  {
    "is_safe_now": false,
    "verdict": "Unsafe for Spraying (Foliar Nutrient): High Wind Squalls",
    "current_wind_kmh": 13.0,
    "current_humidity_pct": 74,
    "current_rain_prob_pct": 15,
    "next_safe_window_ist": "Tomorrow 06:00 IST",
    "drift_risk_tier": "HIGH"
  }
  ```

---

### 2.5 Satellite & Earth Observation

#### `GET /api/v1/satellite/moisture/{field_id}`
- **Access:** Bearer Token
- **Description:** Normalized Difference Moisture Index (NDMI / Gao NDWI) from Sentinel-2 Band 8 (NIR) and Band 11 (SWIR).
- **Response `200 OK`:**
  ```json
  {
    "id": 1,
    "field_id": 1,
    "moisture_percentage": 34.0,
    "depth_cm": 15.0,
    "status": "Mild Water Deficit",
    "canopy_water_index": 0.076
  }
  ```

#### `GET /api/v1/satellite/history/{field_id}`
- **Access:** Bearer Token
- **Description:** Multi-temporal NDVI vegetation index trend and vigor trajectory.
- **Response `200 OK`:**
  ```json
  {
    "field_id": 1,
    "field_name": "Cauvery Samba Paddy Plot",
    "crop_type": "Paddy (Basmati)",
    "latest_ndvi": 0.327,
    "growth_trend_pct": 33.0,
    "vigor_rating": "Stressed"
  }
  ```

---

### 2.6 Irrigation & Hydrological Water Balance

#### `GET /api/v1/fields/{field_id}/irrigation`
- **Access:** Bearer Token
- **Description:** FAO-56 single-crop coefficient irrigation schedule.
- **Response `200 OK`:**
  ```json
  {
    "field_area_ha": 58.0,
    "field_area_acres": 143.31,
    "crop": "Paddy (Basmati)",
    "growth_stage": "Mid-Season (Reproductive)",
    "kc_coefficient": 1.20,
    "etc_mm_day": 5.4,
    "root_zone_depletion_pct": 68.0,
    "irrigation_recommended": true,
    "water_required_liters": 1250000,
    "advice": "Apply 25 mm depth irrigation to maintain saturation without deep percolation loss."
  }
  ```

---

### 2.7 Intelligent Push Notifications

#### `GET /api/v1/notifications`
- **Access:** Bearer Token
- **Description:** Returns active agricultural advisories for the authenticated farmer in English or Tamil.
- **Response `200 OK`:**
  ```json
  [
    {
      "id": 1,
      "title": "மருந்து தெளிக்க சாதகமற்ற வானிலை: Cauvery Samba Paddy Plot",
      "body": "Cauvery Samba Paddy Plot-ல் மருந்து தெளிக்க சாதகமற்ற வானிலை (காற்று: 13.0 கி.மீ/மணி, காற்று வீச்சு: 27.0 கி.மீ/மணி). மருந்து வீணாவதைத் தவிர்க்க இன்று தெளிப்பதைத் தவிர்க்கவும்.",
      "category": "Spraying",
      "priority": "HIGH",
      "field_id": 1,
      "is_read": false,
      "created_at": "2026-11-27T06:42:00+05:30"
    }
  ]
  ```

#### `GET /api/v1/notifications/fcm/status`
- **Access:** Public
- **Description:** Reports Firebase Admin SDK HTTP v1 credential status and delivery mode.
- **Response `200 OK`:**
  ```json
  {
    "firebase_admin_sdk_installed": true,
    "is_simulation_mode": true,
    "credentials_configured": false,
    "supported_env_vars": [
      "FIREBASE_CREDENTIALS_JSON (raw JSON or base64 encoded string)",
      "FIREBASE_SERVICE_ACCOUNT_KEY (raw JSON or base64 encoded string)",
      "FIREBASE_CREDENTIALS (file path)",
      "GOOGLE_APPLICATION_CREDENTIALS (file path)"
    ],
    "active_credential_source": "NONE_SIMULATION",
    "http_v1_endpoint": "https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
  }
  ```

---

## 3. Error Codes & Handling

| Status Code | Code / Reason | Description |
|---|---|---|
| `400 Bad Request` | `VALIDATION_ERROR` | Missing or malformed parameters. |
| `401 Unauthorized` | `INVALID_CREDENTIALS` | Invalid email/password or expired JWT token. |
| `403 Forbidden` | `ACCESS_DENIED` | Field parcel does not belong to authenticated farmer. |
| `404 Not Found` | `RESOURCE_NOT_FOUND` | Field ID or entity does not exist in database. |
| `429 Too Many Requests` | `RATE_LIMIT_EXCEEDED` | Request threshold exceeded (10 requests/minute on login). |
| `500 Internal Error` | `SERVER_ERROR` | Unhandled backend exception. |
