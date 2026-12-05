# GeoPulse — Final Evaluation Readiness Report

Date: 2026-12-03
Branch: `fix/zero-open-defect-eval` (`c679628b8c38cd400978bf20b2734b3bcf206610`, local-only; `origin/main` is at `f20131a24a72a7f96f00a3fbb48f596a2e716f97`)

---

## 1. Debug Evaluation APK & Preserved Frozen Release Baseline

| Artifact | Value |
|---|---|
| Debug APK Path | `app/build/outputs/apk/debug/app-debug.apk` |
| Debug APK Size | `81,356,852` bytes |
| Debug APK SHA-256 | `06B2DD428D7F5455357F1E443ADBE510D9B16A866ED5DC20ED522592A9CC7A07` |
| Gradle Result | `./gradlew.bat testDebugUnitTest lintDebug assembleDebug --no-daemon` — `BUILD SUCCESSFUL in 18s` |
| Unit Tests | `34/34` passed (`0` failures, `0` skipped) across 6 suites; `lintDebug` `0` errors (`216` warnings, `218` total items) |
| Frozen RC-1 APK | `app/build/outputs/apk/release/app-release.apk` — SHA-256 `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` (untouched) |
| Frozen RC-1 Tag | `v1.0.0-rc1` -> commit `2083d56afe126cc6d5182013f7c388b1cd5599ac` (untouched) |

---

## 2. Backend Verification Summary

- `backend/venv/Scripts/python.exe -m compileall -q backend/` -> exit `0`
- **Isolated Empty-SQLite CI Simulation (`.github/workflows/backend.yml` 12-module suite)**:
  `test_data_integrity_security.py`, `test_production_delivery_closure.py`, `test_fcm_notifications.py` (via `TestClient(app)`), `test_fcm_real_integration.py`, `test_satellite_p0_fixes.py`, `test_scientific_rigor.py`, `test_weather_accuracy_audit.py`, `test_open_meteo_no_fabrication.py`, `test_provider_health_honesty.py`, `test_notification_audit.py`, `test_final_release_security.py`, `test_field_security_regression.py` -> **`125` tests ran in `67.730s` -> `OK (skipped=1)`** (1 expected SQLite skip for `test_concurrent_worker_duplicate_prevention`, which requires PostgreSQL advisory locks).
- **Full 16 `unittest` Suites against Live Local PostgreSQL 18 / `.env`** (above 12 modules plus `test_empty_and_multi_field_state.py`, `test_multi_user_isolation.py`, `test_complete_satellite_pipeline.py`, `test_agricultural_prediction_engine.py`): **`162/162` passed in `18.474s` (`0` failures, `0` skipped)**.
- **`test_api.py` (Live Backend Endpoint Suite)**: **`24/24` domain test suites passed (100% PASS)**.

---

## 3. PostgreSQL Credential Rotation, JWT & Public Repo Hardening

- **PostgreSQL 18 (`geopulse_db` / `geopulse_admin`)**: Enforced `scram-sha-256` authentication for `geopulse_admin` ahead of loopback `trust` rules in `pg_hba.conf` (`pg_reload_conf()` applied), rotated the `geopulse_admin` password to a freshly generated 43-character random secret in git-ignored `backend/.env`, confirmed the previously exposed development password now fails authentication (`OperationalError: password authentication failed`), and verified `alembic current` -> `ac4eec925d5a (head)`.
- **JWT Signing Key & `origin/main` Reconciliation**: Rotated `backend/.env` `SECRET_KEY` to a 64-character cryptographically random secret; updated `backend/services/auth_service.py` to reject known development placeholder secrets with `RuntimeError`; integrated `origin/main`'s zero-fabrication `AgmarknetAdapter` and `/api/v1/mandi/prices` honesty updates alongside `backend/test_data_integrity_security.py`.
- **Source & Doc Sanitization**: Removed hardcoded PostgreSQL loopback credentials from `compare_sqlite_postgres_field_level.py`, `migrate_sqlite_to_postgres.py`, `setup_postgres_db.py`, `test_postgres_advanced_integrity.py`, `INTEGRATION_STATUS.md`, `TASK_LOG.md`, `GITHUB_PROFESSIONAL_AUDIT.md`, `backend/.env.example`, and `docs/setup/BACKEND_SETUP.md`.
- **Workflow Hardening**: Reconciled `.github/workflows/backend.yml` (`actions/checkout@v5`, `actions/setup-python@v6`, `fix/**`, all 12 CI-safe modules) and `.github/workflows/release-publish.yml` (`TAG_INPUT` env handling, `main`-lineage tag check, least-privilege `contents: read` with `contents: write` scoped only to `publish-release`).

---

## 4. Firebase Cloud Messaging & Secondary Screen Honesty

- **Android Firebase SDK**: BoM `33.12.0`, Google Services plugin `4.6.0`, `app/google-services.json` (`com-geopulse-app-1b5ef` / `com.geopulse.app`).
- **Backend Admin SDK**: Live via external `FIREBASE_CREDENTIALS` pointing outside the repo (`is_simulation_mode: false`, `credentials_configured: true`, `project_id: com-geopulse-app-1b5ef`).
- **Secondary Screens & GeoJSON**: Removed hardcoded stub data from Screen 16 (`YieldEstimatorModule`), Screen 19 (`FieldOperationModule`), Screen 25 (`OrganicSoilModule`), Screen 26 (`AgronomistChatModule`), Screen 30 (`DataPrivacyDeletionModule`), and `ForgotPasswordActivity`; GeoJSON export preserves polygons, emits `"geometry": null` when absent via `.serializeNulls()`, and shares via `FileProvider`.

---

## 5. Remaining Limitations & Public History Caveat

1. Historical Git commits on published branches (`main`, `v1.0.0-rc1`) still contain the previously exposed development PostgreSQL password (`geopulse_admin` local dev credential has been rotated cleanly; Git history was intentionally NOT rewritten per release preservation constraints).
2. Live FCM device push was verified on `emulator-5554` (`sdk_gphone16k_x86_64`); physical device `CPH2707` is attached over wireless ADB (`adb-4bcf335c-7xjq1u._adb-tls-connect._tcp`) but was not used for an end-to-end physical FCM delivery pass in this run.
3. External API keys for AGMARKNET (`DATA_GOV_IN_API_KEY`) and SMTP email remain unconfigured by design (`UNAVAILABLE` / `DELIVERY_UNAVAILABLE` disclosed honestly), and ISRO EOS-04 radar soil moisture remains `NOT_IMPLEMENTED`.
