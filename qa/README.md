# GeoPulse — QA, Security & Performance Testing Guide

This directory houses the end-to-end automated quality assurance, security scanning, load benchmarking, and test-case management artifacts across both repositories:

- **Android + FastAPI Backend + ML:** `https://github.com/252514034sclas/GeoPulse`
- **Web Frontend (`web/`):** `https://github.com/252514034sclas/GeoPulse-Web`

---

## 1. Prerequisites & Environment Variables

- **Python:** `3.11+` (`backend\.venv-ml\Scripts\python.exe` on Windows, or install `backend/requirements.txt` + `backend/requirements-qa.txt`).
- **Node.js / npm:** `22.x` (`cd web && npm ci` for Web; `cd qa/appium && npm install` for Appium server).
- **Android SDK & JDK 17:** Android Studio JBR (`JAVA_HOME`) + Android Emulator AVD + `adb`.
- **Browser:** Google Chrome (Selenium WebDriver Manager resolves matching ChromeDriver automatically).
- **k6 Load Runner:** `k6` CLI (`winget install GrafanaLabs.k6` on Windows or `grafana/setup-k6-action@v1` in CI).
- **Secrets Policy:** Never commit credentials, Firebase Admin service account JSONs, release keystores, or signing keys. Always pass ephemeral local keys (`$env:SECRET_KEY`) for tests and use GitHub Secrets (`GEOPULSE_TEST_SECRET_KEY`, `BACKEND_REPO_TOKEN`, `FIREBASE_SERVICE_ACCOUNT_KEY`) in CI.

---

## 2. Backend API Testing (Pytest + Legacy Regression Suite)

All backend Pytest tests use an isolated ephemeral SQLite database (`conftest.py`) and never pollute `backend/geopulse.db` or live PostgreSQL.

```powershell
# Install QA packages once
.\backend\.venv-ml\Scripts\pip.exe install -r backend\requirements-qa.txt

# Execute Pytest API suite (JUnit XML + HTML report)
.\backend\.venv-ml\Scripts\pytest.exe backend\tests_pytest `
  --junitxml=qa\reports\pytest_api_junit.xml `
  --html=qa\reports\pytest_api_report.html `
  --self-contained-html -v

# Execute existing backend unit & contract regression modules
Push-Location backend
$env:SECRET_KEY = "geopulse-local-unit-verify-ephemeral"
..\backend\.venv-ml\Scripts\python.exe -m unittest `
  test_data_integrity_security.py test_unified_ai_intelligence.py `
  test_production_delivery_closure.py test_fcm_notifications.py `
  test_fcm_real_integration.py test_satellite_p0_fixes.py `
  test_scientific_rigor.py test_weather_accuracy_audit.py `
  test_open_meteo_no_fabrication.py test_provider_health_honesty.py `
  test_notification_audit.py test_final_release_security.py `
  test_field_security_regression.py test_land_validation.py `
  ml\tests\test_ml_suite.py
Pop-Location
```

---

## 3. Staging Servers (For Selenium, Appium & k6)

Start an isolated temporary SQLite staging server (leaving `backend/geopulse.db` untouched):

```powershell
# Terminal 1: Staged FastAPI bound cleanly on 0.0.0.0:8000 (required for emulator adb reverse + localhost)
$stageDb = "$env:TEMP\geopulse_qa_stage.db"
Remove-Item $stageDb -Force -ErrorAction SilentlyContinue
$env:DATABASE_URL = "sqlite:///$($stageDb.Replace('\','/'))"
$env:SECRET_KEY = "geopulse-local-qa-stage-ephemeral-signing-key-2026"
$env:PYTHONPATH = "$PWD\backend"
.\backend\.venv-ml\Scripts\uvicorn.exe main:app --app-dir backend --host 0.0.0.0 --port 8000 --log-level warning

# Terminal 2 (for Web E2E / Web k6): Vite dev server proxying /api -> 127.0.0.1:8000
Push-Location web
npm run dev -- --host 127.0.0.1 --port 5173 --strictPort
Pop-Location
```

---

## 4. Web Testing (Vitest + Selenium)

```powershell
# Unit & TypeScript & Production Build
Push-Location web
npm run typecheck
npx vitest run --reporter=default --reporter=junit --outputFile=qa/reports/vitest_web_junit.xml
npm run build
Pop-Location

# Real Chrome Selenium E2E (Desktop 1440x900 + Mobile 390x844 + Console/A11y checks)
.\backend\.venv-ml\Scripts\pytest.exe -c web\pytest.ini web\qa\selenium `
  --junitxml=web\qa\reports\selenium_web_junit.xml `
  --html=web\qa\reports\selenium_web_report.html `
  --self-contained-html -v
```

---

## 5. Android Testing (Gradle Unit/Lint/Instrumentation Compile + Appium UiAutomator2)

> **Release Artifact Safety:** Never modify frozen Git tag `v1.0.0-rc1` or release APKs during QA.

```powershell
# 1. Android Unit Tests, Instrumentation Kotlin Compilation, Debug APK Build & Lint
.\run_gradle.bat testDebugUnitTest compileDebugAndroidTestKotlin assembleDebug lintDebug --no-daemon

# 2. Boot Emulator & Set Up Local Appium Server
& "$env:LOCALAPPDATA\Android\Sdk\emulator\emulator.exe" -avd Pixel_10_Pro -no-boot-anim -no-audio -no-snapshot-save
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" wait-for-device
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" reverse tcp:8000 tcp:8000

# Terminal (Appium Server):
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
$env:ANDROID_HOME = "$env:LOCALAPPDATA\Android\Sdk"
$env:APPIUM_HOME = "$PWD\qa\appium\.appium"
.\qa\appium\node_modules\.bin\appium.cmd --port 4723 --relaxed-security

# 3. Execute Appium E2E Tests
$env:GEOPULSE_APK_PATH = "$PWD\app\build\outputs\apk\debug\app-debug.apk"
.\backend\.venv-ml\Scripts\pytest.exe qa\appium\test_android_e2e.py `
  --junitxml=qa\reports\appium_android_junit.xml `
  --html=qa\reports\appium_android_report.html `
  --self-contained-html -v
```

---

## 6. Security & Vulnerability Scanning

```powershell
# Bandit SAST + pip-audit + detect-secrets (410 tracked files across both repos) + npm audit + AndroidManifest check
.\backend\.venv-ml\Scripts\python.exe qa\security\run_security_scans.py
```

In GitHub Actions (`.github/workflows/security-scan.yml` and `web/.github/workflows/security-scan.yml`):
- **GitHub CodeQL:** `python`, `java-kotlin`, `javascript-typescript` (`github/codeql-action@v4`)
- **OWASP ZAP Baseline:** `ghcr.io/zaproxy/zaproxy:stable` (`qa/security/zap-rules.tsv`, `web/qa/zap-rules.tsv`) against staged local servers (never against live production or third-party providers)
- **MobSF Android Analysis:** `mobsfscan` static analyzer inside CI (`qa/reports/mobsf_scan_report.json`)
- **Dependency Vulnerability Scanning:** `pip-audit`, `npm audit --omit-dev`, `gradle/actions/dependency-submission@v4` (`generate-and-upload`), and `ghcr.io/aquasecurity/trivy:latest` filesystem CVE scan

---

## 7. k6 Load & Performance Testing

Load tests target **local/staging endpoints only** and deliberately isolate external APIs (hitting `/api/v1/dashboard` once in `setup()` so Open-Meteo and ISRO Bhoonidhi are never flooded).

```powershell
# Staged API Load (up to 8 VUs) & Auth Burst
& "C:\Program Files\k6\k6.exe" run --summary-export=qa\reports\k6_api_summary.json qa\k6\api_load_test.js
& "C:\Program Files\k6\k6.exe" run --summary-export=qa\reports\k6_auth_summary.json qa\k6\auth_load_test.js

# Web Asset & Health Load (up to 6 VUs)
& "C:\Program Files\k6\k6.exe" run --summary-export=web\qa\reports\k6_web_summary.json web\qa\k6\web_load_test.js
```

---

## 8. Test Case Workbook Generation (`GeoPulse_300_Test_Cases.xlsx`)

Generates **`1,200` unique scenarios across 4 workflow sheets (`300` each: `API Testing`, `Appium`, `Selenium`, `Vulnerability`)** plus an `Execution Summary` formula dashboard:

```powershell
.\backend\.venv-ml\Scripts\python.exe qa\generate_300_test_cases.py
```
