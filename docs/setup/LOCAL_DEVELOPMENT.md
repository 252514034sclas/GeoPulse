# GeoPulse — Local Development Workflow Guide

**Audience:** Developers, Evaluators, and Demonstrators  
**Scope:** Running the full GeoPulse platform end-to-end on a local machine.

---

## 1. Quick Start Execution Order

To run the complete platform for local evaluation:

```mermaid
flowchart LR
    A["Step 1: Start PostgreSQL 18"] --> B["Step 2: Start FastAPI Backend"]
    B --> C["Step 3: Setup Port Forwarding"]
    C --> D["Step 4: Launch Android App"]
```

### Step 1: Start PostgreSQL 18
```powershell
& "C:\Users\SCAD LAB\pgsql\bin\postgres.exe" -D "C:\Users\SCAD LAB\pgsql\data" -p 5432
```

### Step 2: Start FastAPI Backend Server
```powershell
cd "C:\Users\SCAD LAB\AndroidStudioProjects\GeoPulse\backend"
.\venv\Scripts\Activate.ps1
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

### Step 3: Configure Mobile Bridge
If testing on a physical phone over USB:
```powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" reverse tcp:8000 tcp:8000
```

### Step 4: Launch the Android App
Open Android Studio, select the target device (`emulator-5554` or physical phone), and press **Run** (`Shift + F10`).

---

## 2. Test Farmer Accounts for Demonstration

The local development PostgreSQL database includes pre-configured demo farmers:

| Farmer Name | Email | Password | Farm Name / Parcel |
|---|---|---|---|
| **Murugan Palanisamy** | `farmer_97aa1a0a@geopulse.com` | `SecurePass123!` | Cauvery Delta Agri (Basmati Paddy, 143.3ac) |
| **Farmer Alpha** | `farmer_alpha_583b60bd@geopulse.com` | `SecurePass123!` | Thanjavur Parcel (Paddy, 150.1ac) |
| **Farmer Beta** | `farmer_beta_fc33942c@geopulse.com` | `SecurePass123!` | Tiruppur Parcel (Bt Cotton, 149.9ac) |

---

## 3. Verifying Health Endpoints

Confirm system health in your browser or PowerShell:
```powershell
# API Health
curl.exe http://localhost:8000/health

# Notification Scheduler Status
curl.exe http://localhost:8000/api/v1/notifications/scheduler/status

# FCM Credentials Status
curl.exe http://localhost:8000/api/v1/notifications/fcm/status
```
