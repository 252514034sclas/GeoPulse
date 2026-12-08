# GeoPulse — Android Forgot Password QA Report

> **Audit Date:** 2026-12-07 | **Platform:** GeoPulse Android (`ForgotPasswordActivity.kt`, `AndroidManifest.xml`) + Backend (`POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password`)  
> **Device Tested:** `Pixel_10_Pro` (`emulator-5554`) connected to QA FastAPI (`127.0.0.1:8002`)

---

## 1. Android Password Reset Verdict: **FAIL / INCOMPLETE END-TO-END**

Android's `ForgotPasswordActivity` accurately submits `POST /api/v1/auth/forgot-password`, catches network errors gracefully, and honestly displays `DELIVERY_UNAVAILABLE` without claiming an email was sent. **However, end-to-end password reset on Android fails / is incomplete because:**
1. **No SMTP Credentials Configured (`BLOCKED` email delivery):** `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` are unset on backend.
2. **No Reset-Password UI or Deep Link (`NOT IMPLEMENTED`):** Neither Android (`ForgotPasswordActivity.kt`, `AndroidManifest.xml`, `GeoPulseApiService.kt`) nor Web (`App.tsx`) has a screen to open a reset link and set a new password.
3. **Backend Token Reuse & Security Gaps (`FAIL`):** Verified live on `:8002` that reset JWTs are reusable within 60 minutes, accept weak 6-char `"password"`, do not revoke prior active sessions, and leak account existence when SMTP is configured.

---

## 2. Android Forgot Password Test Matrix (`AND-PWD-01` through `AND-PWD-13`)

| ID | Test Case | Status | Live Evidence & Observed Behavior |
|---|---|---|---|
| `AND-PWD-01` | Open Forgot Password screen | **PASS** | Navigated from `LoginActivity` -> `ForgotPasswordActivity` cleanly in Tamil (`qa_pwd_android_01_screen.png`). |
| `AND-PWD-02` | Submit registered email | **PASS (Honest Status Disclosure)** | Submitted `qa_fcm_a_1796612092@geopulse.test`; received & rendered `"Automated email recovery is currently not configured on this server..."` ([qa_pwd_android_02_submit_resp.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_pwd_android_02_submit_resp.png)). Note: backend status message displayed in English inside Tamil screen. |
| `AND-PWD-03` | Receive real reset email | **BLOCKED** | Live environment has `SMTP_HOST` / `SMTP_USER` / `SMTP_PASSWORD` unset (`smtp_configured_live=false`). Real inbox delivery could not occur without real SMTP credentials. |
| `AND-PWD-04` | Open reset link on device (App Links / Browser) | **FAIL (`NOT IMPLEMENTED`)** | `AndroidManifest.xml` defines **zero** `<data android:scheme="https">` / custom-scheme deep links; `email_service.py:55` links to `https://api.geopulse.app/reset-password?token=...`, which returns `404 {"detail":"Not Found"}` on backend and redirects to `/login` on Web. |
| `AND-PWD-05` | Complete password reset in app | **NOT IMPLEMENTED** | `ForgotPasswordActivity.kt` contains only email input; zero new-password screen or `/api/v1/auth/reset-password` client integration exists. |
| `AND-PWD-06` | Login with new password | **PASS (Backend API Verified)** | After `POST /api/v1/auth/reset-password` on backend (`StrongNew!2026`), login succeeds (`200 OK`). |
| `AND-PWD-07` | Login with old password rejected | **PASS (Backend API Verified)** | After password reset, login with `InitPass!2026` returns `401 Invalid email or password`. |
| `AND-PWD-08` | Expired reset token rejected | **PASS (Backend API Verified)** | Expired `password_reset` JWT returns `400 Invalid or expired password reset token.` |
| `AND-PWD-09` | Reused reset token rejected | **FAIL (CRITICAL SECURITY BUG)** | **Verified live on `:8002`:** Calling `/api/v1/auth/reset-password` twice with the **same token** succeeded both times (`200 PASSWORD_RESET`) and overwrote the password to `HijackAgain!2026` (`login_reused_token_hijack_password=200`). |
| `AND-PWD-10` | Network disconnect handling | **PASS** | Disabling emulator network + ADB reverse and submitting displayed localized Tamil error `"GeoPulse சர்வரைத் தொடர்பு கொள்ள முடியவில்லை. இணைப்பைச் சரிபார்த்து மீண்டும் முயற்சிக்கவும்."` ([qa_pwd_android_03_offline_err.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_pwd_android_03_offline_err.png)). |
| `AND-PWD-11` | App closed while opening reset link | **FAIL (`NOT IMPLEMENTED`)** | Cannot route into app or browser reset screen because neither Android App Links nor a `/reset-password` UI page exists. |
| `AND-PWD-12` | Reset initiated/completed from another device | **FAIL (No Session Revocation + No UI)** | Resetting password via API on another device leaves pre-reset Android bearer JWT active (`pre_reset_bearer_still_valid_status=200`). |
| `AND-PWD-13` | Password validation consistency | **FAIL (Weak 6-Char Accepted)** | Both Android (`LoginActivity.kt:234`) & Backend (`main.py:312`) enforce only `len >= 6`; backend accepted `"password"` (`200 PASSWORD_RESET`) without complexity/common-password checks. |
