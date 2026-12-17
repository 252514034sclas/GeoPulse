# GeoPulse — Backend Setup & Installation Guide

**Audience:** Developers, Contributors, and Evaluators  
**Platform:** Python 3.11+ / FastAPI / SQLAlchemy / PostgreSQL 18.7 or SQLite  
**Supported Operating Systems:** Windows, macOS, Linux  

---

## 1. System Prerequisites

Before installing the GeoPulse backend, ensure the following software is installed on your computer:

| Dependency | Minimum Version | Installation Link / Command |
|---|---|---|
| **Python** | 3.11.x (or 3.12) | [python.org/downloads](https://www.python.org/downloads/) |
| **Git** | 2.30+ | [git-scm.com](https://git-scm.com/) |
| **Database** | SQLite (built-in) or PostgreSQL 18+ | SQLite is pre-installed with Python. PostgreSQL installer: [postgresql.org](https://www.postgresql.org/download/) |

> [!TIP]
> **Beginner Friendly — Zero Database Setup:** You do **not** need to install PostgreSQL to run, evaluate, or contribute to GeoPulse! GeoPulse includes full out-of-the-box support for **local SQLite** (`sqlite:///./geopulse.db`), allowing you to launch the API and run automated tests in seconds.

---

## 2. Step-by-Step Installation

### Step 1: Clone the Repository & Open Backend
Open your terminal or command prompt:
```bash
git clone https://github.com/252514034sclas/GeoPulse.git
cd GeoPulse/backend
```

### Step 2: Create & Activate Virtual Environment
A Python virtual environment ensures project dependencies do not interfere with your system packages.

- **Windows (PowerShell):**
  ```powershell
  python -m venv venv
  .\venv\Scripts\Activate.ps1
  ```
  *(If you see an execution policy error, run: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`)*

- **Windows (Command Prompt / CMD):**
  ```cmd
  python -m venv venv
  venv\Scripts\activate.bat
  ```

- **macOS & Linux (Bash or Zsh):**
  ```bash
  python3 -m venv venv
  source venv/bin/activate
  ```

*(Your terminal prompt should now display `(venv)` at the beginning).*

### Step 3: Install Required Dependencies
Upgrade `pip` and install all required packages:
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## 3. Environment Configuration (`.env`)

GeoPulse loads runtime configuration from `backend/.env`. A complete template is provided in `backend/.env.example`.

Create your local `.env` file by copying the template:
- **Windows (PowerShell / CMD):**
  ```cmd
  copy .env.example .env
  ```
- **macOS / Linux:**
  ```bash
  cp .env.example .env
  ```

### Quick Start Database Configuration

Open `backend/.env` and generate a unique JWT signing key (required at startup; blank or example keys fail fast):
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

For quick SQLite startup, set `DATABASE_URL` and paste your generated `SECRET_KEY`:
```env
DATABASE_URL=sqlite:///./geopulse.db
SECRET_KEY=<your-generated-random-secret>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_SECONDS=604800
```

> [!NOTE]
> Open-Meteo weather and Sentinel-2 STAC catalog queries work without API keys. Optional providers (`BHOONIDHI_*`, `DATA_GOV_IN_API_KEY`, `FIREBASE_CREDENTIALS*`, SMTP) gracefully report `NOT_CONFIGURED`, `UNAVAILABLE`, `SIMULATION_MODE`, or `DELIVERY_UNAVAILABLE` without crashing.

---

## 4. (Optional) Production PostgreSQL 18 Setup

If you want to run against a full PostgreSQL 18 instance with PostGIS:

### 1. Install PostgreSQL & PostGIS
- **Windows:** Download and install from [EnterpriseDB](https://www.enterprisedb.com/downloads/postgres-postgresql-downloads).
- **macOS (Homebrew):**
  ```bash
  brew install postgresql@18 postgis
  brew services start postgresql@18
  ```
- **Ubuntu / Debian:**
  ```bash
  sudo apt update
  sudo apt install postgresql postgresql-contrib postgis
  sudo systemctl start postgresql
  ```

### 2. Create the Database & User
Open `psql` as administrator:
```sql
CREATE DATABASE geopulse_db;
CREATE USER geopulse_admin WITH PASSWORD 'your_secure_password';
GRANT ALL PRIVILEGES ON DATABASE geopulse_db TO geopulse_admin;
\c geopulse_db
CREATE EXTENSION IF NOT EXISTS postgis;
```

### 3. Update `backend/.env`
```env
DATABASE_URL=postgresql://geopulse_admin:your_secure_password@localhost:5432/geopulse_db
```
> [!IMPORTANT]
> When `DATABASE_URL` starts with `postgresql://` or `postgres://`, `backend/database.py` enforces **strict fail-fast mode** and will raise a startup error rather than falling back silently to SQLite.

### 4. Run Migrations
```bash
alembic upgrade head
```

---

## 5. Starting the FastAPI Backend Server

With your virtual environment activated, launch Uvicorn:

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

The server will start listening at `http://0.0.0.0:8000`:
- **API Health Check:** [http://localhost:8000/health](http://localhost:8000/health)
- **Interactive Swagger Documentation:** [http://localhost:8000/docs](http://localhost:8000/docs)
- **Alternative ReDoc UI:** [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **Scheduler Telemetry:** [http://localhost:8000/api/v1/notifications/scheduler/status](http://localhost:8000/api/v1/notifications/scheduler/status)

Press `Ctrl + C` to stop the server.

---

## 6. Running Automated Tests

GeoPulse includes offline CI-safe suites (SQLite-compatible) as well as full integration suites (verified at **162 passing `unittest` cases across 16 suites** plus **24/24 domain checks in `test_api.py`** when run against PostgreSQL):

### CI-Safe Offline Suites (No PostgreSQL Required):
```bash
python -W default -m unittest test_data_integrity_security.py test_unified_ai_intelligence.py test_production_delivery_closure.py test_fcm_notifications.py test_fcm_real_integration.py test_satellite_p0_fixes.py test_scientific_rigor.py test_weather_accuracy_audit.py test_open_meteo_no_fabrication.py test_provider_health_honesty.py test_provider_health_timestamps.py test_raster_processing_service.py test_agricultural_prediction_engine.py test_zero_empty_intelligence.py test_notification_audit.py test_final_release_security.py test_field_security_regression.py test_land_validation.py ml/tests/test_ml_suite.py
```

### Pytest API, Security & PostgreSQL Integration:
```bash
python -m pytest tests_pytest -v
```

### Live API Domain Suite (with Uvicorn running on port 8000):
```bash
python test_api.py
```

---

## 7. Troubleshooting & Common Issues

### Issue 1: PowerShell Script Execution Error
* **Symptom:** `cannot be loaded because running scripts is disabled on this system.`
* **Fix:** Open PowerShell and run:
  ```powershell
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
  ```
  Then re-run `.\venv\Scripts\Activate.ps1`.

### Issue 2: Port 8000 Already in Use
* **Symptom:** `[Errno 10048] error while attempting to bind on address ('0.0.0.0', 8000)`
* **Fix:** Another process (e.g. an existing Uvicorn instance) is occupying port 8000. Run on a different port:
  ```bash
  python -m uvicorn main:app --host 0.0.0.0 --port 8001
  ```
  *(Remember to update the port in your mobile client settings if changed).*

### Issue 3: Missing Dependencies or C++ Build Tools
* **Symptom:** Error installing `tifffile`, `numpy`, or `shapely`.
* **Fix:** Upgrade `pip` to the latest version so pre-compiled wheels are fetched automatically:
  ```bash
  python -m pip install --upgrade pip setuptools wheel
  pip install -r requirements.txt
  ```
