"""Run reproducible static security, dependency vulnerability, secret scan, and APK manifest hygiene checks."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parents[2]
REPORTS_DIR = ROOT / "qa" / "reports"
WEB_REPORTS_DIR = ROOT / "web" / "qa" / "reports"
PYTHON_EXE = Path(sys.executable)
VENV_BIN = PYTHON_EXE.parent


def _run(cmd: list[str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, check=False)


def run_bandit() -> Dict[str, Any]:
    out_file = REPORTS_DIR / "bandit_report.json"
    bandit_exe = VENV_BIN / ("bandit.exe" if os.name == "nt" else "bandit")
    proc = _run(
        [
            str(bandit_exe),
            "-r",
            "backend/main.py",
            "backend/models.py",
            "backend/schemas.py",
            "backend/database.py",
            "backend/services",
            "backend/adapters",
            "backend/ml",
            "-ll",
            "-f",
            "json",
            "-o",
            str(out_file),
        ]
    )
    findings = []
    if out_file.exists():
        data = json.loads(out_file.read_text(encoding="utf-8"))
        findings = data.get("results", [])
    return {"exit_code": proc.returncode, "medium_or_high_findings": len(findings), "report": str(out_file.relative_to(ROOT))}


def run_pip_audit() -> Dict[str, Any]:
    out_file = REPORTS_DIR / "pip_audit_report.json"
    exe = VENV_BIN / ("pip-audit.exe" if os.name == "nt" else "pip-audit")
    proc = _run([str(exe), "-r", "backend/requirements.txt", "-f", "json", "-o", str(out_file)])
    vuln_count = 0
    if out_file.exists():
        try:
            data = json.loads(out_file.read_text(encoding="utf-8"))
            deps = data.get("dependencies", data) if isinstance(data, dict) else data
            for dep in deps:
                vuln_count += len(dep.get("vulns", []))
        except Exception:
            vuln_count = -1
    return {"exit_code": proc.returncode, "vulnerabilities_found": vuln_count, "report": str(out_file.relative_to(ROOT))}


def run_detect_secrets() -> Dict[str, Any]:
    out_file = REPORTS_DIR / "detect_secrets_report.json"
    exe = VENV_BIN / ("detect-secrets.exe" if os.name == "nt" else "detect-secrets")
    roots = [ROOT]
    if (ROOT / "web" / ".git").exists():
        roots.append(ROOT / "web")

    all_results: Dict[str, Any] = {}
    scanned_count = 0
    for repo_root in roots:
        tracked = _run(["git", "ls-files"], cwd=repo_root).stdout.splitlines()
        rel_prefix = "" if repo_root == ROOT else "web/"
        files = [
            f
            for f in tracked
            if f
            and Path(repo_root / f).is_file()
            and not f.endswith((".joblib", ".png", ".jpg", ".apk", ".dbf", ".shp", ".shx", ".xlsx"))
            and "ML_MODEL_CARDS" not in f
        ]
        scanned_count += len(files)
        for i in range(0, len(files), 80):
            batch = files[i : i + 80]
            proc = _run([str(exe), "scan", "--all-files"] + batch, cwd=repo_root)
            if proc.stdout.strip().startswith("{"):
                parsed = json.loads(proc.stdout)
                for fname, items in parsed.get("results", {}).items():
                    key = f"{rel_prefix}{fname}"
                    all_results[key] = items

    known_benign_markers = {
        "app/google-services.json",  # Public Firebase Android client identifier/key by design (not server Admin SDK secret)
        "app/src/main/java/com/geopulse/app/map/MapConfig.kt",  # SharedPreferences key name literal "map_provider_api_key"
        "backend/alembic.ini",  # Default Alembic template placeholder URI
        "backend/alembic/env.py",  # Default Alembic placeholder guard comparison
        "backend/verify_postgres.py",  # Console usage example Postgres DSN placeholder
        "backend/ml/registry/training_summary.json",  # Artifact SHA digests (no credentials)
        "qa/generate_300_test_cases.py",  # Catalog test-case strings (dummy passwords for QA matrix)
        "qa/k6/api_load_test.js",  # Staged local load-test dummy account credential
        "qa/k6/auth_load_test.js",  # Staged local load-test dummy account credential
        "web/qa/selenium/test_web_e2e.py",  # Staged local Selenium dummy test account credentials
        ".github/workflows/backend.yml",  # Ephemeral CI test-only signing check
        ".github/workflows/appium-e2e.yml",  # Ephemeral CI STAGE_SECRET generator
        ".github/workflows/k6-load-test.yml",  # Ephemeral CI K6_SECRET generator
        ".github/workflows/security-scan.yml",  # Ephemeral CI ZAP_SECRET generator
        ".github/workflows/full-regression.yml",  # Ephemeral CI secret generator
        "web/.github/workflows/selenium-e2e.yml",  # Ephemeral CI SEL_SECRET generator
        "web/.github/workflows/k6-load-test.yml",  # Ephemeral CI K6_SECRET generator
    }
    actionable_findings: Dict[str, Any] = {}
    reviewed_benign: Dict[str, Any] = {}
    for fname, items in all_results.items():
        norm_name = fname.replace("\\", "/")
        if (
            norm_name.endswith((".example", "package-lock.json", "release-manifest.json", ".md"))
            or norm_name.startswith(("backend/alembic/versions/", "qa/reports/", "web/qa/reports/"))
        ):
            filtered_meta = [
                {"type": it.get("type"), "line": it.get("line_number")}
                for it in items
                if "sha256" not in str(it.get("type", "")).lower()
            ]
            if filtered_meta:
                reviewed_benign[norm_name] = filtered_meta
            continue
        filtered = [
            {"type": it.get("type"), "line": it.get("line_number")}
            for it in items
            if "test" not in norm_name.lower() and "sha256" not in str(it.get("type", "")).lower()
        ]
        if not filtered:
            continue
        if norm_name in known_benign_markers:
            reviewed_benign[norm_name] = filtered
        else:
            actionable_findings[norm_name] = filtered

    sanitized = {
        "files_scanned": scanned_count,
        "actionable_secret_findings_count": len(actionable_findings),
        "actionable_findings": actionable_findings,
        "reviewed_benign_false_positives_count": len(reviewed_benign),
        "reviewed_benign_false_positives": reviewed_benign,
    }
    out_file.write_text(json.dumps(sanitized, indent=2), encoding="utf-8")
    return {
        "exit_code": 0 if len(actionable_findings) == 0 else 2,
        "files_scanned": scanned_count,
        "actionable_secret_findings_count": len(actionable_findings),
        "reviewed_benign_count": len(reviewed_benign),
        "report": str(out_file.relative_to(ROOT)),
    }


def run_npm_audit() -> Dict[str, Any]:
    WEB_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    out_file = WEB_REPORTS_DIR / "npm_audit_report.json"
    npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
    proc = _run([npm_cmd, "audit", "--omit=dev", "--json"], cwd=ROOT / "web")
    vulns = {}
    if proc.stdout.strip().startswith("{"):
        parsed = json.loads(proc.stdout)
        vulns = parsed.get("metadata", {}).get("vulnerabilities", {})
        out_file.write_text(json.dumps({"metadata": parsed.get("metadata", {})}, indent=2), encoding="utf-8")
    return {"exit_code": proc.returncode, "vulnerabilities": vulns, "report": str(out_file.relative_to(ROOT))}


def run_android_manifest_security_check() -> Dict[str, Any]:
    manifest_path = ROOT / "app" / "src" / "main" / "AndroidManifest.xml"
    net_cfg_path = ROOT / "app" / "src" / "main" / "res" / "xml" / "network_security_config.xml"
    tree = ET.parse(manifest_path)
    root = tree.getroot()
    ns = {"android": "http://schemas.android.com/apk/res/android"}
    app_el = root.find("application")
    allow_backup = app_el.attrib.get(f"{{{ns['android']}}}allowBackup") if app_el is not None else None
    exported_activities = []
    for act in root.findall(".//activity"):
        name = act.attrib.get(f"{{{ns['android']}}}name", "")
        exp = act.attrib.get(f"{{{ns['android']}}}exported", "")
        if exp == "true":
            exported_activities.append(name)

    cleartext_release = None
    if net_cfg_path.exists():
        cfg_tree = ET.parse(net_cfg_path)
        base_cfg = cfg_tree.find("base-config")
        if base_cfg is not None:
            cleartext_release = base_cfg.attrib.get("cleartextTrafficPermitted")

    return {
        "allowBackup": allow_backup,
        "cleartextTrafficPermitted_release": cleartext_release,
        "exported_activities": exported_activities,
        "passed": (allow_backup == "false" and cleartext_release == "false" and exported_activities == [".MainActivity"]),
    }


def main() -> int:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = {
        "bandit_sast": run_bandit(),
        "pip_audit": run_pip_audit(),
        "detect_secrets": run_detect_secrets(),
        "npm_audit_web": run_npm_audit(),
        "android_manifest_hygiene": run_android_manifest_security_check(),
    }
    summary_path = REPORTS_DIR / "security_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
