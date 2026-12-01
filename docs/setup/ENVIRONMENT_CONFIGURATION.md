# GeoPulse — Environment Configuration Guide

**Audience:** Developers, Contributors, and System Administrators  
**File Location:** `backend/.env` (Never commit actual `.env` files to Git)  
**Template File:** `backend/.env.example` (Tracked in Git with safe development placeholders)  

---

## 1. Quick Start Configuration

To configure your backend for local development, copy the provided template:

- **Windows (PowerShell / CMD):**
  ```cmd
  cd GeoPulse/backend
  copy .env.example .env
  ```
- **macOS / Linux:**
  ```bash
  cd GeoPulse/backend
  cp .env.example .env
  ```

By default, `.env.example` is pre-configured with safe development defaults and **local SQLite** (`sqlite:///./geopulse.db`), meaning the API works immediately without needing third-party API accounts or database installation.

---

## 2. Complete Environment Variable Reference

### 2.1 Core Application & Security Settings

| Variable Name | Required? | Default / Example Value | Description |
|---|:---:|---|---|
| `DATABASE_URL` | **Yes** | `sqlite:///./geopulse.db` | Database connection string. Use `sqlite:///./geopulse.db` for quick start, or `postgresql://user:pass@localhost:5432/geopulse_db` for PostgreSQL. |
| `SECRET_KEY` | **Yes** | 64+ hex characters | Cryptographic secret for signing HMAC-SHA256 JWT tokens. |
| `ALGORITHM` | No | `HS256` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_SECONDS` | No | `604800` | JWT expiration duration in seconds (defaults to 7 days for mobile app convenience). |

> [!TIP]
> **Generating a Secure Secret Key:** Run this one-liner to generate a strong random secret:
> ```bash
> python -c "import secrets; print(secrets.token_hex(32))"
> ```

---

### 2.2 ISRO Bhoonidhi Satellite Provider

| Variable Name | Required? | Example Value | Description |
|---|:---:|---|---|
| `BHOONIDHI_USER_ID` | Optional | `your_bhoonidhi_username` | Registered username or email from [bhoonidhi.nrsc.gov.in](https://bhoonidhi.nrsc.gov.in/). |
| `BHOONIDHI_PASSWORD` | Optional | `your_bhoonidhi_password` | User password for NRSC Bhoonidhi token authentication. |
| `BHOONIDHI_API_BASE_URL` | No | `https://bhoonidhi-api.nrsc.gov.in` | Base URL of the official Bhoonidhi STAC and download API. |
| `BHOONIDHI_TIMEOUT_SECONDS` | No | `30.0` | HTTP request timeout in seconds. |

*Fallback Behavior:* If omitted, the Bhoonidhi adapter gracefully returns metadata from local cache or reports `NOT_CONFIGURED` without crashing the application.

---

### 2.3 Copernicus Data Space Ecosystem (ESA Sentinel-2)

| Variable Name | Required? | Example Value | Description |
|---|:---:|---|---|
| `COPERNICUS_CLIENT_ID` | Optional | `your_copernicus_client_id` | OAuth2 Client ID from [dataspace.copernicus.eu](https://dataspace.copernicus.eu/). |
| `COPERNICUS_CLIENT_SECRET` | Optional | `your_copernicus_client_secret` | OAuth2 Client Secret for automated STAC querying. |

*Fallback Behavior:* If omitted, Sentinel-2 queries fall back to Microsoft Planetary Computer STAC or cached field observations.

---

### 2.4 Weather & Climate Providers

| Variable Name | Required? | Example Value | Description |
|---|:---:|---|---|
| `WEATHER_API_KEY` | Not used | *(empty)* | **Not required and not sent.** GeoPulse calls the keyless Open-Meteo forecast and archive endpoints. Keep empty unless a custom proxy requires a key. |
| `OPEN_METEO_BASE_URL` | Optional | `https://api.open-meteo.com/v1/forecast` | Override only for a self-hosted/commercial proxy. |
| `OPEN_METEO_ARCHIVE_URL` | Optional | `https://archive-api.open-meteo.com/v1/archive` | Historical (ERA5 reanalysis) endpoint override. |
| `IMD_API_KEY` | Optional | `your_imd_api_key` | Optional key for India Meteorological Department portal. |

---

### 2.5 Agricultural Commodity Market Rates (AGMARKNET)

| Variable Name | Required? | Example Value | Description |
|---|:---:|---|---|
| `AGMARKNET_API_KEY` | Optional | `your_data_gov_in_api_key` | API key from [data.gov.in](https://www.data.gov.in/) for live APMC wholesale mandi rates. |

*Fallback Behavior:* If omitted, GeoPulse serves verified APMC mandi benchmark prices for Tamil Nadu districts (Thanjavur, Madurai, Coimbatore, Tiruchirappalli) with honest provenance labeling (`HISTORICAL_BENCHMARK_REFERENCE`).

---

### 2.6 Firebase Cloud Messaging (FCM HTTP v1)

| Variable Name | Required? | Example Value | Description |
|---|:---:|---|---|
| `FIREBASE_CREDENTIALS_JSON` | Optional | `{"type": "service_account", ...}` | Complete raw or base64-encoded Google Service Account JSON. |
| `FIREBASE_SERVICE_ACCOUNT_KEY` | Optional | `/path/to/service-account.json` | Path to a service account JSON file on disk. |

*Fallback Behavior:* If omitted or set to development placeholders, the backend runs in `SIMULATION_MODE`. Notifications are saved to PostgreSQL and displayed in the in-app Alert Center (Screen 10) without transmitting across the internet.

---

## 3. Security Rules & Best Practices

1. **Never Commit Real `.env` Files:** The root `.gitignore` strictly excludes all `.env`, `backend/.env`, and `*.env.local` files.
2. **Never Put Secrets in Code:** Always use `os.getenv("VAR_NAME")` with sensible defaults.
3. **Keep `.env.example` Sanitized:** Only commit safe placeholders (e.g. `your_bhoonidhi_username`) in `.env.example`.
4. **CI/CD & Cloud Environments:** In Docker, GitHub Actions, or cloud containers (Cloud Run, ECS), inject environment variables securely via GitHub Secrets or container environment configuration.
