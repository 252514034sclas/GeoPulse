# GeoPulse — Manual Configuration & Production Deployment Guide

**Document Version:** 1.0.0  
**Target Deadline:** December 2, 2026 Evaluation  
**Audience:** System Administrator, Deployment Engineer & Farm Operations  

---

## 1. Overview & Security Principle

GeoPulse has been engineered to run fully offline, in local simulation, and with graceful degradation using open scientific APIs (such as Open-Meteo NWP and Microsoft Planetary Computer open STAC) without requiring private developer credentials.

For production cloud deployment, real remote push notifications, and live ISRO/Copernicus raster ordering, the following manual external actions must be completed by an authorized administrator.

> [!CAUTION]
> **Never commit private API keys, passwords, or service-account JSON files to Git.**  
> Store all secrets in local environment variables or cloud secret managers (e.g. AWS Secrets Manager, GCP Secret Manager).

---

## 2. External Services Requiring Manual Configuration

### A. ISRO / NRSC Bhoonidhi Access
1. **Portal Registration:**
   - Register an account at the [Bhoonidhi NRSC Portal](https://bhoonidhi.nrsc.gov.in).
   - Complete organization verification (government, educational, or commercial precision agriculture).
2. **API Credentials:**
   - Obtain user credentials authorized for the Bhoonidhi STAC API gateway (`https://bhoonidhi-api.nrsc.gov.in`).
   - Configure in `backend/.env` (do not commit to version control):
     ```bash
     BHOONIDHI_USER_ID="<your_bhoonidhi_user_id>"
     BHOONIDHI_PASSWORD="<your_bhoonidhi_password>"
     BHOONIDHI_TIMEOUT_SECONDS=30
     BHOONIDHI_MAX_RETRIES=3
     ```
3. **Data Access Notes:**
   - Products marked `Online=Y` are downloadable programmatically.
   - Products marked `Online=N` require Browse & Order cart clearance through the official NRSC web portal.

### B. Copernicus Data Space Ecosystem (CDSE)
1. **Portal Registration:**
   - Register at the [Copernicus Data Space Ecosystem](https://dataspace.copernicus.eu).
2. **OAuth2 Client Setup:**
   - Navigate to user profile settings $\to$ Security $\to$ OAuth2 Clients.
   - Create a client and obtain Client ID and Client Secret.
   - Configure in `backend/.env`:
     ```bash
     COPERNICUS_CDSE_CLIENT_ID="<your_cdse_client_id>"
     COPERNICUS_CDSE_CLIENT_SECRET="<your_cdse_client_secret>"
     ```
3. **Fallback Open Gateway:**
   - If CDSE credentials are not set, GeoPulse automatically utilizes Microsoft Planetary Computer free STAC discovery (`https://planetarycomputer.microsoft.com/api/stac/v1`).

### C. Firebase Cloud Messaging (FCM) & Google Service Account
1. **Firebase Console:**
   - Open [Firebase Console](https://console.firebase.google.com).
   - Create or select the `GeoPulse` project.
   - Enable Cloud Messaging (FCM HTTP v1 API).
2. **Service Account Key Generation:**
   - Project Settings $\to$ Service Accounts $\to$ Generate New Private Key.
   - Download the JSON file to a secure local path (e.g. `C:\Users\SCAD LAB\.gemini\firebase-service-account.json`).
   - Configure environment path:
     ```bash
     FIREBASE_SERVICE_ACCOUNT_KEY="C:\path\to\firebase-service-account.json"
     ```
3. **Simulation Mode Verification:**
   - When this path is unset, GeoPulse operates in `SIMULATION_MODE`, persisting events and logging mock message IDs for full offline evaluation. Real internet transmission occurs only when this key is configured.

### D. Secure Production Deployment Secrets
1. **JWT Secret Rotation:**
   - Generate a cryptographically secure 256-bit secret key:
     ```bash
     python -c "import secrets; print(secrets.token_urlsafe(32))"
     ```
   - Set in production environment:
     ```bash
     SECRET_KEY="<generated_secure_secret>"
     ```
2. **Admin & Internal Tokens:**
   - Operational scheduler triggers and Bhoonidhi auth diagnostics require internal tokens:
     ```bash
     ADMIN_API_TOKEN="<random_admin_token>"
     INTERNAL_API_TOKEN="<random_internal_token>"
     ```

### E. Public HTTPS Hosting for Physical Android Integration
1. **Domain & SSL/TLS:**
   - Point your domain (e.g. `api.geopulse.com`) to your server IP.
   - Install a valid TLS certificate via Let's Encrypt / Certbot.
2. **Reverse Proxy:**
   - Configure Nginx or Caddy to proxy traffic to Uvicorn (`http://127.0.0.1:8000`).
3. **Android Client Configuration:**
   - In the GeoPulse Android app Settings screen, update the Backend Server URL to your public HTTPS address (e.g. `https://api.geopulse.com/`). The app automatically persists this URL in `SharedPreferences`.

### F. Physical Device Verification (ADB Bridge)
1. **Developer Options:**
   - Enable Developer Options and USB Debugging on your physical Android test phone.
2. **Installation:**
   - Connect phone via USB:
     ```bash
     adb devices
     adb install -r "app/build/outputs/apk/release/app-release.apk"
     ```
3. **Verification Checklist:**
   - [ ] Login and field selection.
   - [ ] Field-specific weather card rendering.
   - [ ] Agricultural intelligence status and data classification badges (`OBSERVED`, `DERIVED`, `ESTIMATED`).
   - [ ] Tamil / English language toggle.
   - [ ] Alert Center notification receipt.
