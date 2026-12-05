# Support & Getting Help

Thank you for exploring **GeoPulse**! Here is where to find answers when setting up the project, running tests, or preparing your first contribution.

*(Note: GitHub Discussions is currently disabled on this repository, and there is no external Slack/Discord server. GitHub Issues is our primary support channel.)*

---

## 1. Documentation First

Most setup and architecture questions are already answered in the repository:
- **Quick Start & Overview:** [README.md](README.md)
- **Contributor Onboarding:** [CONTRIBUTING.md](CONTRIBUTING.md)
- **Android Build Setup (SDK 37 / Java 17+):** [docs/setup/ANDROID_SETUP.md](docs/setup/ANDROID_SETUP.md)
- **Backend Setup (SQLite / PostgreSQL 18):** [docs/setup/BACKEND_SETUP.md](docs/setup/BACKEND_SETUP.md)
- **Environment Variables & Optional Keys:** [docs/setup/ENVIRONMENT_CONFIGURATION.md](docs/setup/ENVIRONMENT_CONFIGURATION.md)
- **Known Limitations:** [project-context/KNOWN_ISSUES.md](project-context/KNOWN_ISSUES.md)

---

## 2. Common Contributor Friction & Quick Fixes

- **Backend refuses to start with `SECRET_KEY is not configured` or placeholder error:**
  Generate a random key in `backend/`:
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```
  and paste it into `SECRET_KEY=` inside `backend/.env`.
- **No PostgreSQL / Bhoonidhi / AGMARKNET / Firebase keys?**
  Keep `DATABASE_URL=sqlite:///./geopulse.db` in `backend/.env`. Open-Meteo weather and Copernicus Sentinel-2 STAC queries work without accounts, and backend push defaults cleanly to `SIMULATION_MODE`.
- **`JAVA_HOME is not set` on Windows Gradle runs:**
  Point `JAVA_HOME` to Android Studio's JetBrains Runtime:
  ```powershell
  $env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
  ```

---

## 3. Opening an Issue

If you still need help:
1. Search [existing issues](https://github.com/252514034sclas/GeoPulse/issues) to avoid duplicates.
2. Use the appropriate [issue template](.github/ISSUE_TEMPLATE/config.yml) and include your OS, Python/JDK versions, command run, and error output.
3. **Never paste real `.env` values, passwords, JWTs, or Firebase keys** into issue comments.
