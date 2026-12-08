# GeoPulse — Critical Security Remediation Report (Phase 1 Complete)

**Feature Branch:** `fix/p0-fcm-auth-security`  
**Audit Date:** 2026-12-07  
**Baseline:** [QA_FCM_PASSWORD_RESET_MASTER_REPORT.md](./QA_FCM_PASSWORD_RESET_MASTER_REPORT.md) & [QA_AUTH_NOTIFICATION_SECURITY_REPORT.md](./QA_AUTH_NOTIFICATION_SECURITY_REPORT.md)  
**Preserved Release Baseline:**
- Frozen tag `v1.0.0-rc1`: `2f54e627bf4de272bebd04ec730a6aa32cc2a4ae` (unchanged)
- Release APK (`app/build/outputs/apk/release/app-release.apk`) SHA-256: `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` (unchanged)

---

## Executive Phase Status

| Phase | Scope | Status | Notes |
| :--- | :--- | :--- | :--- |
| **Phase 1 (P0 Security Fixes)** | Android Notification Isolation (1A), Logged-Out Push Protection (1B), Single-Use Hashed Reset Tokens & Strong Password Policy (1C), Session Revocation via `token_version` (1D), Forgot-Password Account Enumeration Protection (1E) | **COMPLETE — READY FOR REVIEW** | Implemented and regression-tested across Backend (`PostgreSQL 18`), Android (`JUnit`), and Web (`Vitest`). |
| **Phase 2 (FCM Reliability)** | Malformed token cleanup & `notification_events.confidence` migration/PostgreSQL check & background Tamil behavior | **PENDING REVIEW** | Awaiting user review of Phase 1 before execution. |
| **Phase 3 (Password Reset UI)** | Web `/reset-password` route, Android deep link & reset screen, SMTP status verification | **PENDING REVIEW** | Awaiting user review of Phase 1 before execution. |

---

## Phase 1 Defect Register & Fixes

| Defect ID | Severity | Root Cause Fixed | Files Changed | Regression Test Evidence |
| :--- | :---: | :--- | :--- | :--- |
| **AND-FCM-11** | `P0` | Process-global `NotificationRepository.liveNotifications` & unscoped `read_notification_ids` allowed Farmer A alerts to leak after logout/login into Farmer B; `Screen10Activity` Sign Out skipped `unregisterDeviceWithBackend` and `UserSession.clearSession`. | [NotificationRepository.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/notifications/NotificationRepository.kt), [UserSession.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/network/UserSession.kt), [Screen10Activity.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/Screen10Activity.kt), [Screen7Activity.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/Screen7Activity.kt) | `SecurityAndFieldIntegrityTest.testPhase1NotificationIsolationAcrossAccountSwitchAndLogout` (`PASS`); `UserSession.saveSession()` purges prior account caches & binds `activeUserId`; `readIdsKeyForUser(id)` isolates SharedPreferences per farmer. |
| **AND-FCM-14** | `P0` | Incoming FCM pushes displayed private field notifications when logged out or targeted at a previous account. | [GeoPulseFirebaseMessagingService.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/notifications/GeoPulseFirebaseMessagingService.kt), [notification_scheduler.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/notification_scheduler.py) | `SecurityAndFieldIntegrityTest.testPhase1LoggedOutAndCrossUserPushBlockedBeforeDisplay` (`PASS`): `shouldAcceptIncomingPush()` blocks unauthenticated and mismatched `user_id`/`target_user_id` pushes before persistence or tray display. |
| **WEB-PWD-09 / AND-PWD-09** | `P0` | Password reset accepted reusable stateless JWTs, lacked token hashing/invalidation, accepted weak passwords (`"password"`), and failed to reject replayed/concurrent submissions. | [models.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/models.py), [auth_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/auth_service.py), [main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py), [email_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/email_service.py) | `TestPhase1SecurityRemediation.test_01_single_use_hashed_reset_token_and_replay_blocked`, `test_02_expired_invalid_and_superseded_tokens_rejected`, `test_03_concurrent_reset_token_reuse_allows_only_one_winner`, `test_06_weak_passwords_rejected_consistently` (`PASS` on PostgreSQL 18). |
| **WEB-PWD-15 / SESS-01** | `P0` | Changing password did not revoke existing active Bearer JWTs; email lookup needed case normalization (`func.lower`). | [models.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/models.py), [auth_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/auth_service.py), [main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py) | `TestPhase1SecurityRemediation.test_04_session_revoked_and_new_login_works_after_password_reset` (`PASS` on PostgreSQL 18): pre-reset JWT returns `HTTP 401`, old password rejected `401`, new login returns `200` and accesses `/auth/me`. |
| **WEB-PWD-02 / ENUM-01** | `P0` | `POST /api/v1/auth/forgot-password` returned `status="SUCCESS", email_sent=true` for registered accounts vs `REQUEST_ACCEPTED, email_sent=false` for unknown accounts when SMTP was active. | [main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py) | `TestPhase1SecurityRemediation.test_05_account_enumeration_and_smtp_unavailable_indistinguishable` + `TestFinalReleaseSecurity.test_forgot_password_transparent_status` (`PASS`). |

---

## Database Schema & Migrations Added (Phase 1)

1. **`users.token_version` (`INTEGER NOT NULL DEFAULT 1`):**
   - Added on `UserModel` ([backend/models.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/models.py)).
   - Embedded as `"tv"` claim inside access tokens issued by `/api/v1/auth/register` and `/api/v1/auth/login`.
   - Checked case-insensitively inside `_resolve_active_user_from_payload()` ([backend/services/auth_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/auth_service.py)).
   - Atomically incremented during `/api/v1/auth/reset-password` to immediately revoke all active pre-reset sessions.
   - Applied idempotently on pre-existing PostgreSQL and SQLite tables via `apply_phase1_schema_migrations()` in [backend/main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py).
2. **`password_reset_tokens` Table (`PasswordResetTokenModel`):**
   - Columns verified in PostgreSQL 18 (`geopulse_qa_test`): `['id', 'user_id', 'token_hash', 'expires_at', 'used_at', 'invalidated_at', 'created_at']`.
   - Stores only SHA-256 hex digest (`hash_reset_token(token)`); enforces 30-minute TTL (`PASSWORD_RESET_TOKEN_TTL_SECONDS = 1800`), invalidates superseded unconsumed tokens per user, and uses single-statement conditional SQL `UPDATE ... WHERE used_at IS NULL AND invalidated_at IS NULL AND expires_at > :now` for concurrency-safe single-use consumption.

---

## Exact Verification Commands & Observed Results (Phase 1)

| Platform / Suite | Exact Command | Result |
| :--- | :--- | :--- |
| **PostgreSQL Schema Check (`geopulse_qa_test`)** | `.\venv\Scripts\python.exe` inspecting `users.token_version` and `password_reset_tokens` columns | `users has token_version: True`; `password_reset_tokens` all 7 columns present |
| **Phase 1 Security Suite (`PostgreSQL 18`)** | `.\venv\Scripts\python.exe -m unittest test_phase1_security_remediation.py -v` (against `geopulse_qa_test`) | **`Ran 6 tests in 5.665s — OK`** (`0` failures, `0` skipped) |
| **Release Security Suite (`PostgreSQL 18`)** | `.\venv\Scripts\python.exe -m unittest test_final_release_security.py -v` (against `geopulse_qa_test`) | **`Ran 9 tests in 3.683s — OK`** (`0` failures, `0` skipped) |
| **Full Backend Regression Sweep (`PostgreSQL 18`)** | `compileall -q .` + all 24 existing `test_*.py` suites against `geopulse_qa_test` | `compileall rc: 0`; **all `19` existing `unittest` modules (`222` tests) passed with `0` failures** (`5` standalone non-`unittest` scripts reported `Ran 0 tests` under `unittest`) |
| **Android Unit Tests & Debug Build** | `$env:JAVA_HOME = 'C:\Program Files\Android\Android Studio\jbr'; .\gradlew.bat testDebugUnitTest assembleDebug --no-daemon` | **`BUILD SUCCESSFUL in 36s`** (including new `SecurityAndFieldIntegrityTest` Phase 1 tests) |
| **Web TypeScript & Unit Tests** | `Push-Location web; npm.cmd run typecheck; npm.cmd test` | `tsc --noEmit` (`0` errors); **`19/19` Vitest tests passed (`8.95s`)** |

---

## Remaining Limitations & Scope Pending Phases 2–3

- **Android Live Emulator Re-Install:** New `UserSession`, `NotificationRepository`, `Screen10Activity`, and `GeoPulseFirebaseMessagingService` logic compiled (`assembleDebug`) and passed JVM JUnit assertions (`testDebugUnitTest`); live multi-account APK reinstall verification (`emulator-5554`) for `Screen10Activity` Sign Out will run cleanly once Phases 2–3 mobile changes are approved.
- **FCM Background Localization & Confidence Migration (Phase 2):** Deferred pending Phase 1 review.
- **Web `/reset-password` & Android Reset Screen / Deep Link (Phase 3):** Deferred pending Phase 1 review.
- **Note on Background FCM Payload when App Is Killed:** On Android, Firebase displays pushes containing a `notification` block via the OS system tray when the app process is terminated rather than waking `onMessageReceived`. Because device registration is deactivated on logout (`unregisterDeviceWithBackend`) and `data["target_user_id"]` is validated inside `onMessageReceived`, Phase 2 will finalize background localization strategy safely without weakening logged-out privacy.
