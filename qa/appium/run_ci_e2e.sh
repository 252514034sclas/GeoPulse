#!/usr/bin/env bash
set -u

mkdir -p qa/reports
rm -f qa/reports/appium_android_junit.xml qa/reports/appium_android_report.html

export DATABASE_URL="sqlite:////tmp/geopulse_ci_appium.db"
rm -f /tmp/geopulse_ci_appium.db
export SECRET_KEY
SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export PYTHONPATH="$PWD/backend"

python -m uvicorn main:app --app-dir backend --host 0.0.0.0 --port 8000 --log-level warning >/tmp/uvicorn_appium.log 2>&1 </dev/null &
UVICORN_PID=$!

adb wait-for-device
adb shell settings put secure anr_show_background 0 || true
adb shell settings put global hidden_api_policy 1 || true
adb shell am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS || true
adb reverse tcp:8000 tcp:8000

env APPIUM_HOME="$PWD/qa/appium/.appium" "$PWD/qa/appium/node_modules/.bin/appium" --port 4723 --relaxed-security >/tmp/appium_server.log 2>&1 </dev/null &
APPIUM_PID=$!

cleanup() {
  if [ -n "${APPIUM_PID:-}" ]; then kill -TERM "$APPIUM_PID" 2>/dev/null || true; fi
  if [ -n "${UVICORN_PID:-}" ]; then kill -TERM "$UVICORN_PID" 2>/dev/null || true; fi
}
trap cleanup EXIT

for _ in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:8000/health >/dev/null && curl -fsS http://127.0.0.1:4723/status >/dev/null; then
    break
  fi
  sleep 1
done

adb reverse tcp:8000 tcp:8000 || true
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:4723/status

GEOPULSE_APK_PATH="$PWD/app/build/outputs/apk/debug/app-debug.apk" \
  timeout 300s python -m pytest qa/appium/test_android_e2e.py \
  --junitxml=qa/reports/appium_android_junit.xml \
  --html=qa/reports/appium_android_report.html \
  --self-contained-html -v
TEST_STATUS=$?

if [ -f qa/reports/appium_android_junit.xml ]; then
  echo "=== APPIUM JUNIT XML ==="
  cat qa/reports/appium_android_junit.xml
fi

if [ "$TEST_STATUS" -ne 0 ]; then
  python -c '
import xml.etree.ElementTree as ET, os
p = "qa/reports/appium_android_junit.xml"
if os.path.exists(p):
    root = ET.parse(p).getroot()
    for tc in root.iter("testcase"):
        name = tc.get("name") or "unknown"
        for err in list(tc.findall("failure")) + list(tc.findall("error")):
            head = (err.get("message") or "").replace("\n", " ")
            tail = " | ".join(line.strip() for line in (err.text or "").splitlines()[-6:] if line.strip())
            msg = f"{head} :: {tail}"[:450]
            print(f"::error::{name}: {msg}")
' || true
  echo "=== UVICORN LOG ==="
  tail -n 60 /tmp/uvicorn_appium.log || true
  echo "=== APPIUM LOG ==="
  tail -n 60 /tmp/appium_server.log || true
fi

exit "$TEST_STATUS"
