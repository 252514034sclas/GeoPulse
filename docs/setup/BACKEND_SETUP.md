# GeoPulse — Backend Setup & Installation Guide

**Platform:** Python 3.11+ / FastAPI / SQLAlchemy / PostgreSQL 18.7  
**Operating System:** Windows / Linux / macOS  

---

## 1. Prerequisites

1. **Python:** Python 3.11.x (installed in `backend\venv` or system).
2. **PostgreSQL Server:** PostgreSQL 18.x with PostGIS spatial extension.
3. **Database Client:** `psql` or pgAdmin 4.

---

## 2. Virtual Environment Setup (Windows PowerShell)

1. Open PowerShell and navigate to the backend directory:
   ```powershell
   cd "C:\Users\SCAD LAB\AndroidStudioProjects\GeoPulse\backend"
   ```
2. Activate the existing virtual environment:
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
   *(If script execution is disabled: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`)*

3. Verify dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

---

## 3. Database Initialization & Schema

1. Ensure the PostgreSQL 18 server daemon is active:
   ```powershell
   & "C:\Users\SCAD LAB\pgsql\bin\postgres.exe" -D "C:\Users\SCAD LAB\pgsql\data" -p 5432
   ```
2. Verify database connection in `.env`:
   ```env
   DATABASE_URL=postgresql://geopulse_admin:<YOUR_PASSWORD>@127.0.0.1:5432/geopulse_db
   ```
3. Run migrations via Alembic:
   ```powershell
   alembic upgrade head
   ```

---

## 4. Starting the FastAPI Backend Server

Run Uvicorn binding to `0.0.0.0` on port `8000`:
```powershell
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```
Server status:
- Interactive OpenAPI Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`
- Scheduler Status: `http://localhost:8000/api/v1/notifications/scheduler/status`

---

## 5. Running Backend Automated Tests

Run the full unit and regression test suite:
```powershell
python -m unittest test_production_delivery_closure.py test_weather_accuracy_audit.py test_notification_audit.py test_fcm_notifications.py
```
Expected output: **55 tests passed in ~4.5 seconds**.
