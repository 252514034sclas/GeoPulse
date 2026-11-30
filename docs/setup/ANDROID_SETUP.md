# GeoPulse — Android Setup & Build Guide

**Audience:** Mobile Developers, Contributors, and Evaluators  
**Platform:** Android (Kotlin & Jetpack Compose)  
**Min SDK:** 26 (Android 8.0 Oreo)  
**Target SDK:** 37 (Android 16)  
**Compile SDK:** 35  
**Build Tool:** Gradle 8.9 with Android Gradle Plugin (AGP) 8.7.0  
**Supported OS:** Windows, macOS, Linux  

---

## 1. Prerequisites & Required Tools

Ensure you have the following installed on your development workstation:

| Tool | Version / Specification | Notes |
|---|---|---|
| **Android Studio** | Ladybug (2024.2.1+) or Koala | [developer.android.com/studio](https://developer.android.com/studio) |
| **Java JDK** | JDK 17 (Java 17) | OpenJDK 17 or Android Studio's bundled JetBrains Runtime (`jbr`) |
| **Android SDK Platform** | API 35 (VanillaIceCream) | Installed via Android Studio SDK Manager |
| **Build-Tools** | 35.0.0 | Installed via SDK Manager -> SDK Tools |
| **Platform-Tools** | Latest (`adb`, `fastboot`) | Installed via SDK Manager -> SDK Tools |

---

## 2. Opening the Project in Android Studio

1. **Launch Android Studio.**
2. Select **Open** (or **File -> Open...**).
3. Navigate to and select the root directory of the cloned repository:
   ```
   GeoPulse/
   ```
   *(Important: Open the root `GeoPulse/` folder containing `settings.gradle.kts` and `app/`, not the `app/` subfolder).*
4. Allow Android Studio to download required Gradle plugins and sync dependencies.

### Configuring Gradle JDK in Android Studio

GeoPulse requires **Java 17** for Gradle builds:
1. In Android Studio, open **Settings** (`Ctrl + Alt + S` on Windows/Linux, `Cmd + ,` on macOS).
2. Navigate to **Build, Execution, Deployment -> Build Tools -> Gradle**.
3. Under **Gradle JDK**, select **Embedded JDK (JDK 17)** or any installed JDK 17.
4. Click **Apply** and **OK**.

---

## 3. Command-Line Environment Setup

If you prefer building and testing from your terminal, configure `JAVA_HOME`:

- **Windows (PowerShell):**
  ```powershell
  # Using Android Studio's bundled runtime
  $env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
  $env:Path = "$env:JAVA_HOME\bin;" + $env:Path
  ```

- **macOS:**
  ```bash
  export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
  export PATH="$JAVA_HOME/bin:$PATH"
  ```

- **Linux:**
  ```bash
  export JAVA_HOME="/usr/local/android-studio/jbr"
  export PATH="$JAVA_HOME/bin:$PATH"
  ```

---

## 4. Building the Application

### 4.1 Assemble Debug APK
Compile the application into a testable debug APK:

- **Windows:**
  ```powershell
  .\gradlew.bat assembleDebug
  ```
- **macOS / Linux:**
  ```bash
  ./gradlew assembleDebug
  ```

Output APK location:
`app/build/outputs/apk/debug/app-debug.apk`

### 4.2 Running Automated Unit Tests
GeoPulse includes 28 automated unit tests covering UI state, bilingual localization, gesture navigation, and data security:

- **Windows:**
  ```powershell
  .\gradlew.bat testDebugUnitTest
  ```
- **macOS / Linux:**
  ```bash
  ./gradlew testDebugUnitTest
  ```

HTML test report generated at:
`app/build/reports/tests/testDebugUnitTest/index.html`

---

## 5. Deploying to Devices & Connecting to Backend

To experience the live satellite telemetry, weather warnings, and farm advisories, the mobile app connects to the running FastAPI backend (`http://localhost:8000`).

### Option A: Running on Android Virtual Device (AVD Emulator)

1. In Android Studio, open the **Device Manager** and start an emulator (e.g., Pixel 10 Pro, API 35 or 36).
2. The Android Emulator automatically routes `10.0.2.2` to your computer's `localhost`.
3. Press **Run** (`Shift + F10`) in Android Studio, or run from terminal:
   - **Windows:** `.\gradlew.bat installDebug`
   - **macOS / Linux:** `./gradlew installDebug`
4. The app will communicate with `http://10.0.2.2:8000/` automatically.

---

### Option B: Running on Physical Android Phone via USB (Recommended)

1. Enable **Developer Options** and **USB Debugging** on your Android phone.
2. Connect your phone to your computer with a USB cable.
3. Forward port 8000 using ADB so the phone can access `localhost:8000`:
   ```bash
   adb reverse tcp:8000 tcp:8000
   ```
4. Install and run the app from Android Studio or via `./gradlew installDebug`.
5. The phone now communicates directly with your local backend at `http://127.0.0.1:8000/`.

---

### Option C: Running on Physical Phone via Local Wi-Fi Network

If you want to test wirelessly on your local network:
1. Ensure your phone and development computer are connected to the **same Wi-Fi network**.
2. Find your computer's local IP address:
   - **Windows:** Run `ipconfig` (look for IPv4 Address, e.g. `192.168.1.100`).
   - **macOS / Linux:** Run `ifconfig` or `ip a` (e.g. `192.168.1.100`).
3. Ensure the FastAPI backend is running with `--host 0.0.0.0`:
   ```bash
   python -m uvicorn main:app --host 0.0.0.0 --port 8000
   ```
4. Launch GeoPulse on your phone.
5. In the app, navigate to **Profile / Settings -> Server URL**.
6. Enter `http://<YOUR_IP>:8000/` and tap **Test Connection**.
7. The setting persists automatically across app restarts via `SharedPreferences`.

---

## 6. Troubleshooting Common Issues

### Issue 1: `JAVA_HOME is not set`
* **Fix:** Set `JAVA_HOME` pointing to JDK 17 as shown in Section 3, or set the Gradle JDK directly inside Android Studio under **Settings -> Build Tools -> Gradle**.

### Issue 2: `Cleartext HTTP traffic not permitted`
* **Fix:** Android 9+ blocks unencrypted HTTP by default. GeoPulse already configures `network_security_config.xml` to allow cleartext communication for local development domains (`10.0.2.2`, `127.0.0.1`, and private LAN subnets). Ensure you are building the `debug` build variant.

### Issue 3: Firebase `google-services.json`
* **Note:** The repository includes a development `app/google-services.json` template. The app builds cleanly out of the box and operates in local simulation mode. If you wish to connect your own Firebase project for push notifications, simply replace `app/google-services.json` with the file downloaded from your Firebase Console.
