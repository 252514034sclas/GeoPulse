# Contributing to GeoPulse

Thank you for your interest in contributing to **GeoPulse**! 🌾🚜

GeoPulse is an open-source, AI-powered precision agriculture and climate-smart farming platform engineered to assist smallholder and commercial farmers in South India. Our mission is to make advanced satellite telemetry, numerical weather forecasting, FAO-56 hydrological water balance modeling, and bilingual farming advisories accessible, intuitive, and actionable.

We welcome contributions from developers, researchers, designers, technical writers, and students of all experience levels around the world. **First-time contributors are warmly welcomed!**

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [How Can I Contribute?](#how-can-i-contribute)
- [Finding an Issue](#finding-an-issue)
- [Development Environment Setup](#development-environment-setup)
  - [Prerequisites](#prerequisites)
  - [Forking and Cloning](#forking-and-cloning)
  - [Backend Setup](#backend-setup)
  - [Android Setup](#android-setup)
- [Coding Guidelines & Standards](#coding-guidelines--standards)
  - [Kotlin & Jetpack Compose Guidelines](#kotlin--jetpack-compose-guidelines)
  - [Python & FastAPI Guidelines](#python--fastapi-guidelines)
  - [Documentation Guidelines](#documentation-guidelines)
- [Running Automated Tests](#running-automated-tests)
- [Submitting a Pull Request](#submitting-a-pull-request)
- [Security & Secrets Policy](#security--secrets-policy)

---

## Code of Conduct

We are committed to providing a friendly, safe, and welcoming environment for everyone, regardless of background, identity, or experience level.

- **Be respectful and collaborative:** Treat all community members with kindness and empathy.
- **Give constructive feedback:** Focus on code, documentation, and architecture improvements.
- **Support newcomers:** Help new contributors learn and feel comfortable asking questions.

---

## How Can I Contribute?

You don't need to be an expert in satellite remote sensing or mobile development to help! You can contribute in many ways:

1. **Documentation:** Fix typos, improve setup guides, clarify complex scientific explanations, or translate guides.
2. **Android UI & UX:** Improve Jetpack Compose components, fix layout issues on different screen sizes, or enhance accessibility.
3. **Backend & APIs:** Optimize FastAPI endpoints, improve data validation with Pydantic, or add unit tests.
4. **Precision Agriculture Models:** Improve FAO-56 water balance equations, Growing Degree Day (GDD) phenological models, or spray drift risk algorithms.
5. **Localization:** Improve or expand Tamil (தமிழ்) and English translations in `GeoLanguageManager.kt`.
6. **Bug Reports & Feature Suggestions:** File detailed issues if you discover an error or have an idea to help farmers.

---

## Finding an Issue

- Browse open issues on our [GitHub Issues](https://github.com/252514034sclas/GeoPulse/issues) page.
- Look for issues tagged **`good first issue`** — these are scoped specifically to be accessible for beginners.
- Issues labeled **`help wanted`** or **`documentation`** are also great starting points.
- If you want to work on an issue, leave a comment stating you would like to work on it so others know it is active.

---

## Development Environment Setup

### Prerequisites

Ensure you have the following installed on your machine:
- **Git:** Version 2.30+
- **Python:** Version 3.11+ with `pip` and `venv`
- **JDK:** Java 17 (OpenJDK 17 or Android Studio bundled runtime)
- **Android Studio:** Ladybug (2024.2+) or Koala with Android SDK Platform 35

### Forking and Cloning

1. Fork the GeoPulse repository on GitHub by clicking the **Fork** button.
2. Clone your forked repository to your local machine:
   ```bash
   git clone https://github.com/<your-username>/GeoPulse.git
   cd GeoPulse
   ```
3. Create a descriptive branch for your work:
   ```bash
   git checkout -b feature/your-feature-name
   # or
   git checkout -b fix/issue-description
   # or
   git checkout -b docs/what-you-improved
   ```

---

### Backend Setup (Python FastAPI)

1. Navigate to the `backend/` directory:
   ```bash
   cd backend
   ```
2. Create and activate a virtual environment:
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy the environment template:
   - **Windows:** `copy .env.example .env`
   - **macOS / Linux:** `cp .env.example .env`
5. Start the server:
   ```bash
   python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```
6. Check health at [http://localhost:8000/health](http://localhost:8000/health) or explore the interactive API documentation at [http://localhost:8000/docs](http://localhost:8000/docs).

> [!TIP]
> The backend defaults to local **SQLite** (`sqlite:///./geopulse.db`), so you do **not** need to install PostgreSQL to start contributing!

---

### Android Setup (Kotlin & Compose)

1. Launch **Android Studio**.
2. Select **Open** and choose the root `GeoPulse/` folder.
3. Ensure the **Gradle JDK** is set to **JDK 17** in **Settings -> Build, Execution, Deployment -> Build Tools -> Gradle**.
4. Wait for Gradle sync to complete.
5. Run the application on an Android Emulator or connected physical phone (`Shift + F10`).
6. If testing with a physical phone over USB, enable ADB reverse port forwarding:
   ```bash
   adb reverse tcp:8000 tcp:8000
   ```

---

## Coding Guidelines & Standards

### Kotlin & Jetpack Compose Guidelines

- Follow the official [Kotlin Coding Conventions](https://kotlinlang.org/docs/coding-conventions.html) and [Android Compose Guidelines](https://developer.android.com/develop/ui/compose/architecture).
- Use descriptive naming for Composables (e.g. `FarmWeatherCard`, `SatelliteIndexGraph`).
- Avoid hardcoded user-facing strings; use `GeoLanguageManager` for bilingual English and Tamil localization.
- Ensure all screens handle edge cases gracefully (loading state, empty parcel state, network timeout).

### Python & FastAPI Guidelines

- Adhere to [PEP 8](https://peps.python.org/pep-0008/) style standards.
- Use explicit type hints on all functions and route handlers.
- Validate request inputs and response payloads using Pydantic models in `schemas.py`.
- Keep database queries inside appropriate service layers or repository helpers; use dependency injection (`Depends(get_db)`).
- **Anti-Fabrication Rule:** Never invent or fabricate satellite vegetation indices (NDVI/NDMI) or soil moisture measurements when external sensors are unavailable. Always return honest status flags (`UNAVAILABLE` / `NOT_COMPUTED`) and transparent caveats.

### Documentation Guidelines

- Keep instructions clear, concise, and beginner-friendly.
- Use relative Markdown links for internal files (e.g. `[Backend Setup](docs/setup/BACKEND_SETUP.md)`).
- Provide cross-platform commands (Windows, macOS, Linux) whenever terminal instructions are given.
- Never include hardcoded local machine paths (e.g. `C:\Users\username\...`).

---

## Running Automated Tests

Before submitting your pull request, verify that all existing and new tests pass locally.

### 1. Running Backend Tests (Python)

From the `backend/` directory with your virtual environment activated:

```bash
# Run Bhoonidhi satellite integration tests
python -m unittest test_bhoonidhi_integration.py -v

# Run notification and weather decision tests
python -m unittest test_weather_accuracy_audit.py test_notification_audit.py test_production_delivery_closure.py -v

# Run satellite pipeline and agricultural prediction engine tests
python -m unittest test_complete_satellite_pipeline.py test_agricultural_prediction_engine.py -v
```

### 2. Running Android Unit Tests (Kotlin)

From the project root directory:

- **Windows:**
  ```powershell
  .\gradlew.bat testDebugUnitTest
  ```
- **macOS / Linux:**
  ```bash
  ./gradlew testDebugUnitTest
  ```

---

## Submitting a Pull Request

Once your changes are ready and tested:

1. **Commit your changes** with a clear, concise commit message following the Conventional Commits format:
   ```bash
   git add .
   git commit -m "docs: improve getting started guide for first-time contributors"
   ```
   *Common prefixes: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`.*

2. **Push your branch to your GitHub fork:**
   ```bash
   git push origin <your-branch-name>
   ```

3. **Open a Pull Request:**
   - Go to the [GeoPulse GitHub repository](https://github.com/252514034sclas/GeoPulse).
   - Click the green **Compare & pull request** button next to your pushed branch.
   - Fill out the PR template:
     - Clearly explain what problem your PR solves.
     - Reference any associated issue (e.g. `Closes #42` or `Fixes #15`).
     - List the verification steps you performed locally.
   - Submit your pull request for review!

4. **Code Review:**
   - A maintainer will review your pull request, provide feedback, or approve it.
   - If changes are requested, make the updates locally, commit them, and push to the same branch — your PR will update automatically.

---

## Security & Secrets Policy

> [!CAUTION]
> **Zero Secrets Policy:** Never commit private credentials, passwords, service account keys, or API tokens to Git.
> - Do not commit `backend/.env` or any `.env.*` file containing real values.
> - Do not commit Android keystore files (`*.jks`, `*.keystore`) or real production Firebase credentials.
> - The repository's `.gitignore` is pre-configured to exclude sensitive files. If you accidentally commit a credential, notify the maintainers immediately.

---

## Questions or Need Help?

If you have any questions or get stuck at any step, don't hesitate to:
- Open a GitHub Discussion.
- Leave a comment on your pull request or issue asking for guidance.

We appreciate your contributions to open-source agriculture technology! Happy coding! 🌾🌱
