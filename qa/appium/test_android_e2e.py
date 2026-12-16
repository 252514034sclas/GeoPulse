"""Appium UiAutomator2 end-to-end Android test suite for GeoPulse native Kotlin/Compose app."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
import uuid

import pytest
import requests
from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver.common.appiumby import AppiumBy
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
    if APK_PATH and os.path.exists(APK_PATH):
        opts.app = APK_PATH
        opts.set_capability("appium:enforceAppInstall", True)

    driver = webdriver.Remote(APPIUM_URL, options=opts)
    driver.implicitly_wait(6)
    yield driver, creds
    driver.quit()


def _safe_hide_keyboard(driver: webdriver.Remote) -> None:
    try:
        if driver.is_keyboard_shown():
            driver.hide_keyboard()
    except Exception:
        pass


def _tap_text(driver: webdriver.Remote, label: str, timeout: int = 15) -> None:
    el = WebDriverWait(driver, timeout).until(
        lambda d: d.find_element(AppiumBy.XPATH, f'//*[@text="{label}"]')
    )
    rect = el.rect
    win = driver.get_window_size()
    if rect["x"] + rect["width"] >= win["width"] - 8:
        y = max(10, rect["y"] + rect["height"] // 2)
        driver.swipe(int(win["width"] * 0.85), y, int(win["width"] * 0.20), y, 350)
        el = WebDriverWait(driver, timeout).until(
            lambda d: d.find_element(AppiumBy.XPATH, f'//*[@text="{label}"]')
        )
    el.click()


def _wait_text_contains(driver: webdriver.Remote, fragment: str, timeout: int = 15) -> bool:
    WebDriverWait(driver, timeout).until(
        lambda d: d.find_element(AppiumBy.XPATH, f'//*[contains(@text, "{fragment}")]')
    )
    return True


def test_01_welcome_onboarding_and_invalid_login(appium_session) -> None:
    driver, creds = appium_session
    assert _wait_text_contains(driver, "Welcome to GeoPulse")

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
    edits = driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")
    assert len(edits) >= 2
    edits[0].click()
    edits[0].clear()
    edits[0].send_keys(creds["email"])
    edits[1].click()
    edits[1].clear()
    edits[1].send_keys("WrongPass999")
    _safe_hide_keyboard(driver)
    sign_ins = driver.find_elements(AppiumBy.XPATH, '//*[@text="Sign In"]')
    sign_ins[-1].click()
    assert _wait_text_contains(driver, "Invalid email or password", timeout=20)
    # Must remain on LoginActivity rather than bypassing auth
    assert _wait_text_contains(driver, "Forgot Password?")


def test_02_login_and_explore_home_fields_activity_profile(appium_session) -> None:
    driver, creds = appium_session
    edits = driver.find_elements(AppiumBy.CLASS_NAME, "android.widget.EditText")
    edits[0].click()
    edits[0].clear()
    edits[0].send_keys(creds["email"])
    edits[1].click()
    edits[1].clear()
    edits[1].send_keys(creds["password"])
    _safe_hide_keyboard(driver)
    sign_ins = driver.find_elements(AppiumBy.XPATH, '//*[@text="Sign In"]')
    sign_ins[-1].click()

    assert _wait_text_contains(driver, "Farm Condition", timeout=35)
    assert _wait_text_contains(driver, "Appium Thanjavur Farm", timeout=20)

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
    for _ in range(3):
        hits = driver.find_elements(AppiumBy.XPATH, '//*[@text="Hectares"]')
        if hits and hits[0].rect["y"] < int(win["height"] * 0.84):
            break
        driver.swipe(cx, int(win["height"] * 0.72), cx, int(win["height"] * 0.28), 500)
    _tap_text(driver, "Hectares")
    _tap_text(driver, "Acres")

    # Confirm zero Android FATAL EXCEPTION belonging to com.geopulse.app during run
    adb = shutil.which("adb") or os.path.join(os.getenv("LOCALAPPDATA", ""), "Android", "Sdk", "platform-tools", "adb.exe")
    if adb and os.path.exists(adb):
        out = subprocess.check_output([adb, "logcat", "-d", "-t", "200", "*:E"], text=True, errors="ignore")
        app_crash = re.search(rf"FATAL EXCEPTION:[^\n]*\n[^\n]*Process:\s+{re.escape(ANDROID_PKG)}\b", out)
        assert not app_crash, f"Detected fatal Android crash for {ANDROID_PKG}: {app_crash.group(0)}"
