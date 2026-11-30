# GeoPulse — Local Development & Multi-User Evaluation Guide

**Audience:** Developers, Contributors, Evaluators, and Demonstrators  
**Scope:** Running the full GeoPulse platform end-to-end on any local development machine.  
**Supported OS:** Windows, macOS, Linux  

---

## 1. Quick Start Execution Order

To run the complete platform for local evaluation:

```mermaid
flowchart LR
    A["Step 1: Start Backend (FastAPI)"] --> B["Step 2: Bridge Network (ADB / LAN)"]
    B --> C["Step 3: Launch Android App"]
    C --> D["Step 4: Sign in with Demo Farmer"]
```

---

## 2. Step 1: Launch the Backend

### Fast-Track Mode (SQLite — Zero Setup Required)
If you don't have PostgreSQL installed, GeoPulse runs with local SQLite out-of-the-box.

1. Navigate to the `backend/` directory:
   ```bash
   cd GeoPulse/backend
   ```
2. Activate your virtual environment:
   - **Windows PowerShell:** `.\venv\Scripts\Activate.ps1`
   - **macOS / Linux:** `source venv/bin/activate`
3. Ensure `.env` exists (copy `.env.example .env` if needed).
4. Start the server:
   ```bash
   python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```

### Production Mode (PostgreSQL 18 + PostGIS)
If using PostgreSQL 18:
1. Ensure the PostgreSQL service is running:
   - **Windows:** Start the PostgreSQL service from Services or run `postgres.exe -D <data_dir>`.
   - **macOS:** `brew services start postgresql@18`
   - **Linux:** `sudo systemctl start postgresql`
2. Update `DATABASE_URL` in `backend/.env` with your PostgreSQL credentials:
   ```env
   DATABASE_URL=postgresql://geopulse_admin:your_password@localhost:5432/geopulse_db
   ```
3. Run Alembic migrations:
   ```bash
   alembic upgrade head
   ```
4. Start the server:
   ```bash
   python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```

---

## 3. Step 2: Configure Mobile-to-Backend Network Bridge

The Android app must reach your backend server at port `8000`:

| Setup Target | Network Bridge Command | Configured URL in App |
|---|---|---|
| **Android Emulator** | Built-in routing via `10.0.2.2` | `http://10.0.2.2:8000/` (automatic) |
| **Physical Phone via USB** | `adb reverse tcp:8000 tcp:8000` | `http://127.0.0.1:8000/` |
| **Physical Phone via Wi-Fi** | Ensure both devices share Wi-Fi network | `http://<YOUR_LAN_IP>:8000/` |

---

## 4. Step 3: Launch Android Application

1. Open `GeoPulse/` in Android Studio.
2. Select your device (emulator or USB-connected physical phone).
3. Click **Run** (`Shift + F10`) or run from terminal:
   - **Windows:** `.\gradlew.bat installDebug`
   - **macOS / Linux:** `./gradlew installDebug`

---

## 5. Step 4: Test Farmer Accounts for Demonstration

The local development database includes pre-configured demo farmers with real agricultural parcel coordinates in Tamil Nadu:

| Farmer Name | Email | Password | Farm Name / Crop / Location |
|---|---|---|---|
| **Murugan Palanisamy** | `farmer_97aa1a0a@geopulse.com` | `SecurePass123!` | Cauvery Delta Agri (Basmati Paddy, 143.3ac) · Thiruverkadu |
| **Farmer Alpha** | `farmer_alpha_583b60bd@geopulse.com` | `SecurePass123!` | Thanjavur Parcel (Paddy, 150.1ac) · Thanjavur |
| **Farmer Beta** | `farmer_beta_fc33942c@geopulse.com` | `SecurePass123!` | Tiruppur Parcel (Bt Cotton, 149.9ac) · Coimbatore |

> [!TIP]
> You can also create a new farmer account at any time using the in-app **Register** screen.

---

## 6. Verifying Health & Feature Endpoints

Test that the system is fully operational using `curl` or any browser:

```bash
# 1. General API Health & Uptime
curl http://localhost:8000/health

# 2. ISRO Bhoonidhi Satellite Provider & EOS-04 SAR Status
curl "http://localhost:8000/api/v1/adapters/isro?lat=13.0610&lon=80.2020"

# 3. Notification Advisory Scheduler Telemetry
curl http://localhost:8000/api/v1/notifications/scheduler/status

# 4. Open-Meteo Weather Integration Status
curl http://localhost:8000/api/v1/weather/status
```
