# GeoPulse — Android Setup & Build Guide

**Platform:** Android (Kotlin & Jetpack Compose)  
**Min SDK:** 26 (Android 8.0 Oreo)  
**Target SDK:** 37 (Android 16)  
**Compile SDK:** 35  
**Build Tool:** Gradle 8.9 with Android Gradle Plugin (AGP) 8.7.0  

---

## 1. Prerequisites

1. **Android Studio:** Android Studio Ladybug (2024.2.1) or Koala.
2. **Java Development Kit:** JDK 17 (Java 17) or the bundled Android Studio JetBrains Runtime (`jbr`).
3. **Android SDK Packages:**
   - Android SDK Platform 35 (and preview SDK 37)
   - Android SDK Build-Tools 35.0.0
   - Android SDK Command-line Tools
   - Android Emulator & Platform-Tools (`adb`)

---

## 2. Environment Configuration (Windows PowerShell)

Ensure `JAVA_HOME` points to your JDK 17 installation. If using Android Studio's bundled runtime on Windows:
```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
$env:Path = "$env:JAVA_HOME\bin;" + $env:Path
```

---

## 3. Building the Android Application

### 3.1 Debug APK Build
To build the debug APK for testing:
```powershell
.\gradlew.bat assembleDebug
```
Output artifact location:
`app\build\outputs\apk\debug\app-debug.apk`

### 3.2 Executing Android Unit Tests
To execute all 28 automated unit tests:
```powershell
.\gradlew.bat testDebugUnitTest
```
Test results HTML report:
`app\build\reports\tests\testDebugUnitTest\index.html`

---

## 4. Deploying to Devices & Backend Bridge

### 4.1 Running on Android Emulator
1. Launch an AVD (e.g. `Pixel_10_Pro` API 35/36).
2. The emulator connects to the backend host PC via loopback alias `10.0.2.2:8000` or via `127.0.0.1:8000` with adb reverse.
3. Install and launch:
   ```powershell
   .\gradlew.bat installDebug
   ```

### 4.2 Running on Physical Android Phone
When evaluating on a physical Android device connected via USB or Wireless Debugging:

#### Option A: ADB Reverse Port Forwarding (Recommended for USB)
Directs requests from the phone's `127.0.0.1:8000` to the development machine:
```powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" reverse tcp:8000 tcp:8000
```

#### Option B: Wi-Fi LAN Connection
1. Ensure the phone and PC are connected to the same Wi-Fi router.
2. Identify the PC's Wi-Fi IPv4 address (e.g. `172.23.176.200`).
3. Launch GeoPulse on the phone.
4. Navigate to **Profile / Settings -> Server URL**.
5. Tap **Set Host IP** (`http://172.23.176.200:8000/`) or type the address manually.
6. Tap **Test Connection** to confirm connectivity.
