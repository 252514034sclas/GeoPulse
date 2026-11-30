# GeoPulse — Environment Configuration Guide

**File Location:** `backend/.env` (Never commit actual `.env` files to Git)  
**Template File:** `backend/.env.example` (Tracked in Git with placeholders)

---

## 1. Environment Variable Reference

| Variable Name | Required | Default / Example Value | Description |
|---|---|---|---|
| `DATABASE_URL` | **Yes** | `postgresql://geopulse_admin:password@localhost:5432/geopulse_db` | PostgreSQL connection string. Strict fail-fast active. |
| `SECRET_KEY` | **Yes** | `e1a7b8...` (64+ hex characters) | Cryptographic secret for signing HMAC-SHA256 JWT tokens. |
| `ALGORITHM` | No | `HS256` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_SECONDS` | No | `86400` | JWT expiration duration in seconds (24 hours). |
| `COPERNICUS_CLIENT_ID` | Optional | `your_copernicus_client_id` | ESA Copernicus Data Space Ecosystem OAuth client ID. |
| `COPERNICUS_CLIENT_SECRET` | Optional | `your_copernicus_client_secret` | ESA CDSE OAuth client secret. |
| `ISRO_BHOONIDHI_USERNAME` | Optional | `your_bhoonidhi_username` | NRSC / ISRO Bhoonidhi Open Data Access portal user. |
| `ISRO_BHOONIDHI_PASSWORD` | Optional | `your_bhoonidhi_password` | ISRO Bhoonidhi user password. |
| `AGMARKNET_API_KEY` | Optional | `your_data_gov_in_api_key` | Data.gov.in commodity market price API key. |
| `FIREBASE_CREDENTIALS_JSON` | Optional | `{"type": "service_account", ...}` | Raw or base64-encoded Google Service Account JSON for HTTP v1 FCM push. |
| `FIREBASE_CREDENTIALS` | Optional | `/path/to/service-account.json` | Fallback file path to Firebase service account JSON. |

---

## 2. Security Rules

1. **VCS Protection:** `.gitignore` excludes `.env`, `backend/.env`, and all `*.env.local` files.
2. **Cloud Deployments:** In Docker / AWS ECS / Google Cloud Run, inject `DATABASE_URL` and `FIREBASE_CREDENTIALS_JSON` via container environment variables or Secrets Manager.
3. **Simulation Mode Fallback:** If `FIREBASE_CREDENTIALS_JSON` is omitted or contains placeholder values, the backend runs safely in local simulation mode (`SIMULATION_MODE`). Dummy or placeholder Firebase configurations are **NOT** represented as production-ready; live remote push to real devices requires provisioning a genuine Google Cloud service account with Firebase Cloud Messaging API enabled.
