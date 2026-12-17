"""Shared workbook schema, metric loading, and category normalization utilities."""
from __future__ import annotations

import glob
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = ROOT / "GeoPulse_300_Test_Cases.xlsx"

COLUMNS = [
    "Test Case ID",
    "Platform (Android/Web/Backend/Shared)",
    "Module",
    "Testing Category",
    "Test Scenario",
    "Preconditions",
    "Test Steps",
    "Test Data",
    "Expected Result",
    "Priority",
    "Automation Tool",
    "Automation Status",
    "Execution Status",
    "Actual Result",
    "Evidence / Report Link",
    "Defect ID",
    "Remarks",
]

ALLOWED_CATEGORIES = {
    "Appium",
    "Selenium",
    "Vulnerability",
    "Pytest / API Testing",
    "Gradle Unit / Instrumentation",
    "Vitest",
    "k6 Performance & Load",
    "Manual Compatibility",
}


def load_metrics() -> Dict[str, Any]:
    """Load real JUnit XML and JSON metrics from local/CI QA artifacts."""
    def parse_junit(pattern: str) -> Dict[str, int]:
        total = fails = skips = 0
        for p in sorted(glob.glob(str(ROOT / pattern))):
            tree = ET.parse(p).getroot()
            suites = [tree] if tree.tag == "testsuite" else tree.findall("testsuite")
            for ts in suites:
                total += int(ts.attrib.get("tests", 0))
                fails += int(ts.attrib.get("failures", 0)) + int(ts.attrib.get("errors", 0))
                skips += int(ts.attrib.get("skipped", 0))
        return {"total": total, "passed": total - fails - skips, "failed": fails, "skipped": skips}

    def read_json(rel: str) -> Dict[str, Any]:
        p = ROOT / rel
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    return {
        "pytest": parse_junit("qa/reports/pytest_api_junit.xml"),
        "android_unit": parse_junit("app/build/test-results/testDebugUnitTest/*.xml"),
        "vitest": parse_junit("web/qa/reports/vitest_web_junit.xml"),
        "selenium": parse_junit("web/qa/reports/selenium_web_junit.xml"),
        "appium": parse_junit("qa/reports/appium_android_junit.xml"),
        "security": read_json("qa/reports/security_summary.json"),
        "k6_api": read_json("qa/reports/k6_api_summary.json"),
        "k6_auth": read_json("qa/reports/k6_auth_summary.json"),
        "k6_web": read_json("web/qa/reports/k6_web_summary.json"),
    }


def classify_testing_category(
    platform: str, module: str, raw_category: str, tool: str, exec_status: str, defect_id: str = ""
) -> str:
    """Resolve explicit tool/discipline category without generic App/Web Testing wording."""
    if raw_category in ALLOWED_CATEGORIES:
        return raw_category
    if exec_status == "Not Executed (Manual)":
        return "Manual Compatibility"
    if (
        raw_category == "Security"
        or module.startswith("Vulnerability")
        or tool == "Bandit + Code Inspection"
        or (module == "Satellite Raster" and defect_id == "DEF-QA-02")
    ):
        return "Vulnerability"
    if tool in ("Appium", "Appium + ADB Logcat"):
        return "Appium"
    if tool in ("Selenium", "Selenium + k6 Web") or (platform == "Web" and module == "CI Automation"):
        return "Selenium"
    if tool in ("k6", "Python Unittest + k6"):
        return "k6 Performance & Load"
    if tool == "Vitest":
        return "Vitest"
    if tool in ("Gradle JUnit", "Gradle Build", "Android Lint", "GitHub Actions Emulator", "Git Verification", "Gradle JUnit + Pytest"):
        return "Gradle Unit / Instrumentation"
    return "Pytest / API Testing"


def make_case(
    prefix: str,
    idx: int,
    platform: str,
    module: str,
    category: str,
    scenario: str,
    pre: str,
    steps: str,
    data: str,
    expected: str,
    priority: str,
    tool: str,
    auto_status: str,
    exec_status: str,
    actual: str,
    evidence: str,
    defect_id: str = "",
    remarks: str = "",
) -> Dict[str, str]:
    """Construct and validate a single 17-column test case record."""
    resolved_cat = classify_testing_category(platform, module, category, tool, exec_status, defect_id)
    row = {
        "Test Case ID": f"{prefix}-{idx:03d}",
        "Platform (Android/Web/Backend/Shared)": platform,
        "Module": module,
        "Testing Category": resolved_cat,
        "Test Scenario": scenario,
        "Preconditions": pre,
        "Test Steps": steps,
        "Test Data": data,
        "Expected Result": expected,
        "Priority": priority,
        "Automation Tool": tool,
        "Automation Status": auto_status,
        "Execution Status": exec_status,
        "Actual Result": actual,
        "Evidence / Report Link": evidence,
        "Defect ID": defect_id or "None",
        "Remarks": remarks or "-",
    }
    for val in row.values():
        low = val.lower()
        assert "app testing" not in low and "web testing" not in low, f"Disallowed generic label in {row['Test Case ID']}: {val}"
    return row


def append_manual_case(
    target: List[Dict[str, str]],
    prefix: str,
    platform: str,
    module: str,
    category: str,
    scenario: str,
    pre: str,
    steps: str,
    data: str,
    expected: str,
    priority: str,
    tool: str,
    remarks: str = "Planned extended QA scenario; not yet executed in automated run",
) -> None:
    """Append an unexecuted manual/planned scenario cleanly without fabricating execution claims."""
    target.append(
        make_case(
            prefix=prefix,
            idx=len(target) + 1,
            platform=platform,
            module=module,
            category=category,
            scenario=scenario,
            pre=pre,
            steps=steps,
            data=data,
            expected=expected,
            priority=priority,
            tool=tool,
            auto_status="Manual",
            exec_status="Not Executed (Manual)",
            actual="Scheduled in expanded 300-case workflow matrix; awaiting dedicated execution",
            evidence="None (Manual Pending)",
            defect_id="",
            remarks=remarks,
        )
    )
