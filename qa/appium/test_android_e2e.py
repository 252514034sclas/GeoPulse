"""Appium UiAutomator2 end-to-end Android test suite for GeoPulse native Kotlin/Compose app."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
import uuid
import xml.etree.ElementTree as ET

import pytest
import requests
from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support.ui import WebDriverWait

APPIUM_URL = os.getenv("APPIUM_SERVER_URL", "http://127.0.0.1:4723")
API_BASE_URL = os.getenv("GEOPULSE_API_URL", "http://127.0.0.1:8000")
ANDROID_PKG = "com.geopulse.app"
APK_PATH = os.getenv("GEOPULSE_APK_PATH", "")


def _register_and_seed_test_farmer() -> dict:
    email = f"appium_{uuid.uuid4().hex[:8]}@geopulse.test"
    password = "GeoPulseAppium2026"
    r = requests.post(
        f"{API_BASE_URL}/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Appium QA Farmer",
            "farm_name": "Appium Thanjavur Farm",
            "password": password,
            "preferred_language": "en",
        },
        timeout=15,
    )
    r.raise_for_status()
    return {"email": email, "password": password, "token": r.json()["access_token"]}


@pytest.fixture(scope="module")
def appium_session():
    creds = _register_and_seed_test_farmer()
    opts = UiAutomator2Options()
    opts.platform_name = "Android"
    opts.automation_name = "UiAutomator2"
    opts.device_name = os.getenv("ANDROID_DEVICE_NAME", "emulator-5554")
    opts.app_package = ANDROID_PKG
    opts.app_activity = f"{ANDROID_PKG}.MainActivity"
    opts.no_reset = False
    opts.auto_grant_permissions = True
    opts.new_command_timeout = 180
    opts.set_capability("appium:uiautomator2ServerInstallTimeout", 60000)
    opts.set_capability("appium:adbExecTimeout", 60000)
    opts.set_capability("appium:disableWindowAnimation", True)
    opts.set_capability("appium:enableMultiWindows", True)
    if APK_PATH and os.path.exists(APK_PATH):
        opts.app = APK_PATH
        opts.set_capability("appium:enforceAppInstall", True)

    driver = webdriver.Remote(APPIUM_URL, options=opts)
    driver.implicitly_wait(2)
    yield driver, creds
    driver.quit()


def _safe_hide_keyboard(driver: webdriver.Remote) -> None:
    try:
        if driver.is_keyboard_shown():
            driver.hide_keyboard()
            time.sleep(0.6)
    except Exception:
        pass


def _tap_text(driver: webdriver.Remote, label: str, timeout: int = 20) -> None:
    for attempt in range(3):
        el = WebDriverWait(driver, timeout).until(
            lambda d: d.find_element(AppiumBy.XPATH, f'//*[@text="{label}"]'),
            message=f"Timed out waiting for element text={label!r}",
        )
        rect = el.rect
        win = driver.get_window_size()
        if rect["x"] + rect["width"] >= win["width"] - 40:
            y = max(10, rect["y"] + rect["height"] // 2)
            driver.swipe(int(win["width"] * 0.85), y, int(win["width"] * 0.20), y, 400)
            time.sleep(0.35)
            el = WebDriverWait(driver, timeout).until(
                lambda d: d.find_element(AppiumBy.XPATH, f'//*[@text="{label}"]'),
                message=f"Timed out re-finding element text={label!r} after horizontal scroll",
            )
        try:
            el.click()
            return
        except Exception:
            if attempt == 2:
                raise
            time.sleep(0.45)


def _ui_summary(driver: webdriver.Remote) -> str:
    try:
        act = driver.current_activity
    except Exception:
        act = "unknown"
    try:
        root = ET.fromstring(driver.page_source)
        texts = [el.get("text") for el in root.iter() if el.get("text")][:20]
    except Exception:
        texts = []
    return f"activity={act}, texts={texts}"


def _on_home_screen(driver: webdriver.Remote) -> bool:
    return bool(
        driver.find_elements(AppiumBy.XPATH, '//*[contains(@text, "Appium Thanjavur Farm")]')
        or driver.find_elements(AppiumBy.XPATH, '//*[contains(@text, "Farm Condition")]')
    )


def _dismiss_overlay_if_present(driver: webdriver.Remote) -> None:
    try:
        src = driver.page_source or ""
    except Exception:
        src = ""
    if "isn't responding" in src:
        # Handle Android emulator system ANR modal (e.g. Pixel Launcher isn't responding)
        btn_order = ("Close app", "Wait") if "Pixel Launcher" in src else ("Wait",)
        for label in btn_order:
            hits = driver.find_elements(AppiumBy.XPATH, f'//*[@text="{label}"]')
            if hits:
                try:
                    hits[0].click()
                    time.sleep(0.5)
                    break
                except Exception:
                    pass
    for label in ("Not now", "No thanks", "Cancel", "Dismiss"):
        hits = driver.find_elements(AppiumBy.XPATH, f'//*[@text="{label}"]')
        if hits:
            try:
                hits[0].click()
                time.sleep(0.4)
                return
            except Exception:
                pass


def _ensure_on_login_or_home(driver: webdriver.Remote) -> None:
    _dismiss_overlay_if_present(driver)
    if _on_home_screen(driver):
        return
    if len(driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")) >= 2:
        return
    try:
        driver.activate_app(ANDROID_PKG)
        time.sleep(0.6)
    except Exception:
        pass
    _dismiss_overlay_if_present(driver)
    if _on_home_screen(driver):
        return
    if len(driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")) >= 2:
        return
    if driver.find_elements(AppiumBy.XPATH, '//*[@text="Get Started"]'):
        _tap_text(driver, "Get Started")
        _dismiss_overlay_if_present(driver)
    if driver.find_elements(AppiumBy.XPATH, '//*[@text="Skip"]'):
        _tap_text(driver, "Skip")
    elif driver.find_elements(AppiumBy.XPATH, '//*[@text="Sign In"]') and len(driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")) < 2:
        _tap_text(driver, "Sign In")


def _submit_login_form(driver: webdriver.Remote, email: str, password: str) -> None:
    _ensure_on_login_or_home(driver)
    if _on_home_screen(driver):
        return
    deadline = time.monotonic() + 25.0
    edits = []
    while time.monotonic() < deadline:
        _dismiss_overlay_if_present(driver)
        edits = driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")
        if len(edits) >= 2:
            break
        time.sleep(0.4)
    if len(edits) < 2:
        raise TimeoutException(f"Timed out waiting for 2 EditText fields on Login screen ({_ui_summary(driver)})")

    edits[0].click()
    time.sleep(0.25)
    edits[0].clear()
    time.sleep(0.15)
    edits[0].send_keys(email)
    if (edits[0].text or "").strip() != email:
        try:
            driver.press_keycode(29, 28672)
            driver.press_keycode(67)
        except Exception:
            pass
        edits[0].clear()
        time.sleep(0.15)
        edits[0].send_keys(email)

    edits[1].click()
    time.sleep(0.25)
    edits[1].clear()
    try:
        driver.press_keycode(29, 28672)
        driver.press_keycode(67)
    except Exception:
        pass
    time.sleep(0.15)
    edits[1].send_keys(password)
    _safe_hide_keyboard(driver)
    time.sleep(0.5)
    sign_ins = WebDriverWait(driver, 15).until(
        lambda d: d.find_elements(AppiumBy.XPATH, '//*[@text="Sign In"]'),
        message="Timed out waiting for Sign In button",
    )
    sign_ins[-1].click()


def _wait_text_contains(driver: webdriver.Remote, fragment: str, timeout: int = 25) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        hits = driver.find_elements(AppiumBy.XPATH, f'//*[contains(@text, "{fragment}")]')
        if hits:
            return True
        _dismiss_overlay_if_present(driver)
        time.sleep(0.4)
    raise TimeoutException(f"Timed out waiting for text containing {fragment!r} ({_ui_summary(driver)})")


def test_01_welcome_onboarding_and_invalid_login(appium_session) -> None:
    driver, creds = appium_session
    assert _wait_text_contains(driver, "Welcome to GeoPulse", timeout=25)

    # Toggle Tamil/English on Welcome (verify actual Tamil localization renders)
    _tap_text(driver, "தமிழ்")
    assert _wait_text_contains(driver, "ஜியோபல்ஸ்")
    _tap_text(driver, "English")
    assert _wait_text_contains(driver, "Welcome to GeoPulse")

    # Onboarding flow
    _tap_text(driver, "Get Started")
    assert _wait_text_contains(driver, "STEP 1 OF 3")
    _tap_text(driver, "Next")
    _tap_text(driver, "Skip")
    assert _wait_text_contains(driver, "Sign In")

    # Invalid login validation check
    _submit_login_form(driver, creds["email"], "WrongPass999")
    assert _wait_text_contains(driver, "Invalid email or password", timeout=25)
    # Must remain on LoginActivity rather than bypassing auth
    assert _wait_text_contains(driver, "Forgot Password?")


def test_02_login_and_explore_home_fields_activity_profile(appium_session) -> None:
    driver, creds = appium_session
    if not _on_home_screen(driver):
        _submit_login_form(driver, creds["email"], creds["password"])

    # Wait for Home transition; only retry login if genuinely idle on LoginActivity after 12s
    start = time.monotonic()
    deadline = start + 45.0
    retried = False
    while time.monotonic() < deadline:
        if _on_home_screen(driver):
            break
        if not retried and (time.monotonic() - start) >= 12.0:
            try:
                act = driver.current_activity or ""
            except Exception:
                act = ""
            if (
                "LoginActivity" in act
                and len(driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")) >= 2
                and len(driver.find_elements(AppiumBy.XPATH, '//*[@text="Sign In"]')) >= 2
            ):
                _submit_login_form(driver, creds["email"], creds["password"])
                retried = True
        time.sleep(0.6)

    assert _wait_text_contains(driver, "Appium Thanjavur Farm", timeout=25), f"Home farm banner missing ({_ui_summary(driver)})"
    assert _wait_text_contains(driver, "Farm Condition", timeout=35), f"Home 'Farm Condition' missing ({_ui_summary(driver)})"

    # Fields tab -> Trace Boundary drawing toolbar -> Crop Health/Soil Water/Satellite chips
    _tap_text(driver, "Fields")
    assert _wait_text_contains(driver, "My Farm Fields", timeout=25)
    _tap_text(driver, "Trace Boundary")
    assert _wait_text_contains(driver, "Verify & Save", timeout=25)

    # Activity tab
    _tap_text(driver, "Activity")
    assert _wait_text_contains(driver, "Farm Activities", timeout=25)

    # Profile tab -> scroll cleanly proportional to device screen -> switch units
    _tap_text(driver, "Profile")
    assert _wait_text_contains(driver, "Farmer Profile", timeout=25)
    win = driver.get_window_size()
    cx = win["width"] // 2
    for _ in range(5):
        hits = driver.find_elements(AppiumBy.XPATH, '//*[@text="Hectares"]')
        if hits and hits[0].rect["y"] < int(win["height"] * 0.74):
            break
        driver.swipe(cx, int(win["height"] * 0.72), cx, int(win["height"] * 0.28), 500)
        time.sleep(0.3)
    _tap_text(driver, "Hectares")
    _tap_text(driver, "Acres")

    # Confirm zero Android FATAL EXCEPTION belonging to com.geopulse.app during run
    adb = shutil.which("adb") or os.path.join(os.getenv("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe")
    if adb and os.path.exists(adb):
        out = subprocess.check_output([adb, "logcat", "-d", "-t", "200", "*:E"], text=True, errors="ignore")
        app_crash = re.search(rf"FATAL EXCEPTION:[^\n]*\n[^\n]*Process:\s+{re.escape(ANDROID_PKG)}\b", out)
        assert not app_crash, f"Detected fatal Android crash for {ANDROID_PKG}: {app_crash.group(0)}"
