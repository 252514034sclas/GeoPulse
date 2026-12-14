@echo off
setlocal
cd /d "%~dp0backend"

echo ==================================================
echo   GeoPulse FastAPI Backend Launcher
echo ==================================================

REM Check if PostgreSQL is listening on port 5432
netstat -ano 2>nul | findstr ":5432 " | findstr "LISTENING" >nul
if errorlevel 1 (
    echo [GeoPulse] PostgreSQL port 5432 is not listening.
    echo [GeoPulse] Using local SQLite database: backend\geopulse.db
    set "DATABASE_URL=sqlite:///geopulse.db"
) else (
    echo [GeoPulse] PostgreSQL port 5432 detected. Using .env DATABASE_URL.
)

REM Forward Android emulator/device port 8000 if adb device is online
set "ADB_EXE=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"
if exist "%ADB_EXE%" (
    "%ADB_EXE%" reverse tcp:8000 tcp:8000 >nul 2>&1 && echo [GeoPulse] ADB reverse port 8000 to 8000 configured.
)

set "UVICORN_EXE=.venv-ml\Scripts\uvicorn.exe"
if not exist "%UVICORN_EXE%" (
    set "UVICORN_EXE=venv\Scripts\uvicorn.exe"
)
if not exist "%UVICORN_EXE%" (
    echo [ERROR] Could not find uvicorn.exe in backend\.venv-ml or backend\venv.
    pause
    exit /b 1
)

echo [GeoPulse] Starting server at http://127.0.0.1:8000 ...
echo [GeoPulse] Keep this terminal window open while using the app. Press Ctrl+C to stop.
"%UVICORN_EXE%" main:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo.
    echo [ERROR] Backend exited with an error. Check the log above.
    pause
)
endlocal
