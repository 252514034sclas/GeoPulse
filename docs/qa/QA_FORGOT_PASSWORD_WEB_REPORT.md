# GeoPulse — Web Forgot Password QA Report

> **Audit Date:** 2026-12-07 | **Target:** `GeoPulse-Web` (`web/src/App.tsx`, `web/src/pages/AuthPages.tsx`) + Shared Backend (`backend/main.py:259-321`, `backend/services/email_service.py`)  
> **Browsers Tested:** Headless Google Chrome (`1280×800`), Headless Microsoft Edge (`1280×800`), plus Vitest (`18/18` passed in `GeoPulseWeb.test.tsx`) & Live FastAPI `:8002`.

---

## 1. Web Password Reset Verdict: **FAIL (No `/reset-password` Screen, No SMTP Configured, Reusable Token & Account Enumeration Oracle)**

Web's `ForgotPasswordPage` ([AuthPages.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/pages/AuthPages.tsx#L308-L375)) accurately discloses `DELIVERY_UNAVAILABLE` without fabricating success when SMTP is unset, **but end-to-end Web Password Reset fails completely**:
1. **`/reset-password` Route Does Not Exist (`WEB-PWD-05` FAIL):** [App.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/App.tsx#L70-L84) has `/forgot-password` and wildcard `* -> /login`. Verified live in both Chrome & Edge that `http://127.0.0.1:5175/reset-password?token=qa123` redirects back to `/login`. Backend `GET /reset-password?token=abc` returns `404 {"detail":"Not Found"}`.
2. **Real Email Delivery Unconfigured (`WEB-PWD-04` BLOCKED):** `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` are unset in `backend/.env`.
3. **Account Enumeration Response Difference (`WEB-PWD-02/03` FAIL by Code Audit):** When SMTP *is* configured ([main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py#L276-L302)), unregistered emails return `{"status": "REQUEST_ACCEPTED", "email_sent": false}` whereas registered emails return `{"status": "SUCCESS", "email_sent": true}` — directly exposing email registration state!
4. **Reset Token Is Not Single-Use (`WEB-PWD-09`, `WEB-PWD-15` FAIL):** Verified live on `:8002` that the stateless JWT reset token can be replayed multiple times (`200 PASSWORD_RESET` twice).

---

## 2. Web Forgot Password Test Matrix (`WEB-PWD-01` through `WEB-PWD-18`)

| ID | Test Case | Status | Observed Evidence |
|---|---|---|---|
| `WEB-PWD-01` | Open `/forgot-password` | **PASS** | Rendered cleanly in both Chrome ([qa_web_forgot_pwd.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_web_forgot_pwd.png)) and Edge (`Password Recovery` + `Request Recovery Status`). |
| `WEB-PWD-02` | Submit registered email | **PARTIAL / FAIL (Code Enumeration Oracle)** | Without SMTP configured: returned `200 {"status": "DELIVERY_UNAVAILABLE", "email_sent": false}` cleanly. **Bug in `main.py:299-302`:** When SMTP *is* active, returns `"status": "SUCCESS", "email_sent": true` vs `"REQUEST_ACCEPTED", "email_sent": false` for unknown emails. |
| `WEB-PWD-03` | Submit unregistered email | **PARTIAL / FAIL (Code Enumeration Oracle)** | Matches registered email when SMTP unconfigured (`DELIVERY_UNAVAILABLE`), **but diverges in `status`/`email_sent` when SMTP is configured**. |
| `WEB-PWD-04` | Receive real reset email | **BLOCKED** | No SMTP server credentials (`SMTP_HOST/USER/PASSWORD`) configured in runtime `.env`. |
| `WEB-PWD-05` | Open reset link (`/reset-password?token=...`) | **FAIL (`NOT IMPLEMENTED`)** | Confirmed in both Chrome and Edge headless `--dump-dom`: `/reset-password?token=qa123` fell through `App.tsx:83` wildcard route into `LoginPage` (`Sign in to Your Farm`). Backend `GET /reset-password` returned `404`. |
| `WEB-PWD-06` | Enter valid new password | **FAIL (No Web UI; Backend `PASS`)** | No Web UI form exists to submit `/api/v1/auth/reset-password`. Backend endpoint updated password cleanly (`200 PASSWORD_RESET`). |
| `WEB-PWD-07` | Login using new password | **PASS (Backend API Verified)** | `POST /api/v1/auth/login` with new password `StrongNew!2026` returned `200 OK`. |
| `WEB-PWD-08` | Login using old password rejected | **PASS (Backend API Verified)** | `POST /api/v1/auth/login` with old password `InitPass!2026` returned `401`. |
| `WEB-PWD-09` | Reuse reset token rejected | **FAIL (CRITICAL SECURITY BUG)** | **Verified live on `:8002`:** Second call with exact same `tok_valid_1` returned `200 PASSWORD_RESET` and changed password to `HijackAgain!2026`. |
| `WEB-PWD-10` | Expired token rejected | **PASS (Backend API Verified)** | Expired JWT returned `400 {"detail": "Invalid or expired password reset token."}`. |
| `WEB-PWD-11` | Tampered token rejected | **PASS (Backend API Verified)** | Mutated HMAC signature (`XXXX`) returned `400 {"detail": "Invalid or expired password reset token."}`. |
| `WEB-PWD-12` | Weak password validation | **FAIL** | Backend rejects `len < 6` (`"12345"` -> `400`), yet **accepted weak 6-char `"password"` (`200 PASSWORD_RESET`)**. |
| `WEB-PWD-13` | Mismatched confirmation password | **NOT IMPLEMENTED** | Neither Web nor Android renders a "New Password / Confirm Password" reset screen, and backend schema `ResetPasswordRequest` takes only `new_password`. |
| `WEB-PWD-14` | Multiple reset links token policy | **FAIL** | Issuing multiple reset tokens generates independent stateless JWTs (`create_access_token`); old unredeemed reset links are never invalidated, and 6th+ request in 60s hits `429` rate limit. |
| `WEB-PWD-15` | Open link twice | **FAIL** | Because reset JWT is stateless & never revoked on use, opening and submitting a reset link twice succeeds both times. |
| `WEB-PWD-16` | Open link in another browser | **FAIL (`NOT IMPLEMENTED` UI)** | Both Chrome and Edge redirect `/reset-password` to `/login`. |
| `WEB-PWD-17` | Uppercase letters in email | **PARTIAL (`forgot` `PASS`, `sub` `FAIL`)** | `main.py:266` normalizes `payload.email.strip().lower()` on `/forgot-password`, yet `main.py:315` queries `UserModel.email == claims["sub"]` case-sensitively (`uppercase_sub_reset -> 400`). |
| `WEB-PWD-18` | SMTP provider unavailable / failure | **PASS** | Unconfigured `.env` returned `DELIVERY_UNAVAILABLE` (`email_sent: false`); direct test of closed port `127.0.0.1:59999` on `send_password_reset_email` returned `(False, "[WinError 10061]...")` without false success. |

---

## 3. Token, Logging & Open-Redirect Verification
- **Secret/Log Leak Found (`main.py:291`):** Logs user email address on SMTP failure (`logger.error("Password reset email delivery failed for %s: %s", user.email, delivery_error)`), though reset tokens & passwords are NOT logged.
- **Reset Token Entropy:** Uses HS256-signed JWT (`create_access_token`) instead of opaque `secrets.token_urlsafe()` stored hashed in DB — allowing replay within 60-minute `exp`.
- **Open Redirect Check:** `email_service.py:55` derives reset link strictly from server env `PASSWORD_RESET_URL_BASE`, ignoring client `Host` or `Origin` headers (no open-redirect injection from request parameters).
