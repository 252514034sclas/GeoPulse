# GeoPulse — Security & Privacy QA Report (Baseline)

> **Scope:** Authentication, Authorization / IDOR, Input Validation, Rate Limiting, Secrets & Artifact Hygiene, Mobile Network Security  
> **Tested Against:** Isolated QA FastAPI (`127.0.0.1:8002`, DB `geopulse_qa_test`), Android `app-debug.apk`, Repository Workspace & Git History Check

---

## 1. Security Control Verification Matrix

| ID | Test Case | Expected Behavior | Observed Baseline Outcome | Status |
|---|---|---|---|---|
| **SEC-01** | Unauthenticated `GET /api/v1/fields` | Reject `401 Unauthorized` | Returned `HTTP 401` (`Not authenticated` / `Could not validate credentials`). | **PASS** |
| **SEC-02** | Expired HMAC-SHA256 JWT (`exp` `-900s`) | Reject `401 Unauthorized` | Returned `HTTP 401` (`{"detail":"Could not validate credentials"}`). | **PASS** |
| **SEC-03** | Tampered / malformed JWT signature | Reject `401 Unauthorized` | Returned `HTTP 401`. | **PASS** |
| **SEC-04** | Cross-user IDOR (`Farmer B` reading/updating/deleting `Farmer A`'s Field `id=1`) | Deny (`403` or `404`) | Denied (`HTTP 403` / ownership check enforced across field endpoints, observations, tasks, alerts). | **PASS** |
| **SEC-05** | SQL Injection attempt in query/login/search (`' OR '1'='1`, `"; DROP TABLE users;--`) | Parameterized SQLAlchemy queries prevent injection | Handled safely (`401`/`422`/`200` empty), DB schema & rows intact. | **PASS** |
| **SEC-06** | Weak password (`"123"`) & password policy (`POST /api/v1/auth/register`) | Enforce minimum length / validation (`>= 8` chars) | Rejected with `HTTP 422 Unprocessable Entity`. | **PASS** |
| **SEC-07** | Login brute-force rate limit (`12` rapid calls to `/api/v1/auth/login`) | Trigger HTTP `429` | Calls `1–10`: `200`; calls `11–12`: **`HTTP 429 Too Many Requests`** (`InMemoryRateLimiter`), and Web UI rendered countdown banner. | **PASS** |
| **SEC-08** | Forgot-password enumeration & honest delivery (`/api/v1/auth/forgot-password`) | Non-enumerating / no fabricated `"Email sent!"` without SMTP | Returned `HTTP 200` with `email_sent: false`, `status: "DELIVERY_UNAVAILABLE"` (no SMTP configured). | **PASS** |
| **SEC-09** | PostgreSQL connection outage fail-fast (`database.py` invalid port `59999`) | Fail-fast `RuntimeError`; **never** fall back silently to SQLite | Process exited `1` with `RuntimeError: PostgreSQL connection failed. Strict enforcement active - zero fallback to SQLite allowed.` | **PASS** |
| **SEC-10** | CORS Origin Allowlist (`CORS_ALLOWED_ORIGINS` env) | Disallow wildcard `*` + credentials | Only configured origins allowed (`http://127.0.0.1:5175`, `http://localhost:5175`); untrusted origins blocked. | **PASS** |
| **SEC-11** | Release vs Debug Mobile Cleartext Enforcement (`ApiClient.kt:17,44`) | Release APK requires `https://` and fails explicit `http://` config; Debug allows loopback/LAN | Verified in `ApiClient.kt` + unit tests (`SecurityAndFieldIntegrityTest`). | **PASS** |
| **SEC-12** | FCM Device Token Validation (`POST /api/v1/notifications/devices/register`) | Reject malformed/short fake tokens (`"short"`) | Baseline accepted `200 OK` (`DEF-013`). **Post-fix:** Rejected with `HTTP 422 Unprocessable Entity` (`>=20` chars & no whitespace enforced). | **FIXED -> PASS** |

---

## 2. Secrets, Credentials & Repository Hygiene Audit

| Check | Outcome | Details |
|---|---|---|
| **Secrets in Tracked Files** | **PASS** | No hardcoded NASA, Copernicus, Bhoonidhi, Firebase service-account JSON, SMTP passwords, or signing keystores committed to tracked Git history (`backend/.env` and Firebase JSON ignored). |
| **Startup Placeholder Secret Guard** | **PASS** | `auth_service.py` rejects empty, `<16`-char, or placeholder `SECRET_KEY` values on startup (`test_data_integrity_security.py` verified). |
| **Frozen Release Artifact Integrity** | **PASS** | `v1.0.0-rc1` remains untouched at `2f54e627bf4de272bebd04ec730a6aa32cc2a4ae` and `app/build/outputs/apk/release/app-release.apk` SHA-256 `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` preserved unmodified. |
| **Temporary QA File Leakage Risk** | **INFO** | Note: running `backend.yml` unittest locally without explicit scratch DB URL could write SQLite; all QA runs kept inside `<ArtifactDir>/scratch/` and dedicated PostgreSQL `geopulse_qa_test`, keeping working tree clean of temp DBs. |

---

## 3. Security Remediation Priorities
1. **Fix `DEF-013` (FCM token validation):** Reject whitespace-containing or `< 20`-character `fcm_token` payloads on `POST /api/v1/notifications/devices/register` (`HTTP 422`).
2. **Harden `InMemoryRateLimiter` note (Informational):** Currently keyed per client IP in memory; behind multi-worker reverse proxies or NATted rural mobile towers, document X-Forwarded-For / Redis upgrade path in production deployment notes.
