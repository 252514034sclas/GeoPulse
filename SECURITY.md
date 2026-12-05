# Security Policy

## Reporting a Vulnerability

**Do not open public GitHub Issues for security vulnerabilities, exposed credentials, authentication bypasses, or privacy leaks.**

To report a security issue confidentially:
1. Check whether **GitHub Private Vulnerability Reporting** is enabled under the repository's **Security** tab (`https://github.com/252514034sclas/GeoPulse/security`).
2. If private advisories are not enabled, contact the repository owner directly via GitHub (`https://github.com/252514034sclas`) with:
   - Affected component (`app/`, `backend/`, workflows, or release packaging)
   - Reproduction steps or proof-of-concept
   - Potential security/farmer-privacy impact

Please allow maintainers reasonable time to acknowledge and triage your report before public disclosure.

---

## Security Architecture & Guardrails

- **Startup Secret Enforcement:** The FastAPI backend (`backend/services/auth_service.py`) validates `SECRET_KEY` on startup and raises `RuntimeError` if blank or matching known development placeholders.
- **Password Hashing:** User credentials use PBKDF2-HMAC-SHA256 with `600,000` iterations and automatic upgrade for legacy hashes.
- **Zero-Secrets Policy:** `backend/.env`, `*.env.local`, service-account JSONs, and Android release keystores (`*.jks`, `keystore.properties`) must never be committed. Contributors should rely strictly on environment variables.
- **Multi-Tenant Isolation:** Field boundaries, satellite caches, and notifications are isolated per authenticated user via foreign keys and authorization checks (`401`/`403`).

---

## Historical Repository Notice

Earlier development commits in the public Git history (including frozen tag `v1.0.0-rc1` and early commits on `main`) contained a local development PostgreSQL password in test scripts and documentation. That password has been removed from current source scripts/documentation, `scram-sha-256` authentication is enforced locally, and the local credential has been rotated. Deployers should always generate fresh unique database credentials and `SECRET_KEY` values rather than copying any values from Git history.
