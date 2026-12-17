"""Generate GeoPulse_300_Test_Cases.xlsx with 4 workflow tabs x 300 unique cases (1,200 total)."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from qa.suites.api_cases import build_api_cases
from qa.suites.appium_cases import build_appium_cases
from qa.suites.common import COLUMNS, OUT_PATH, load_metrics
from qa.suites.selenium_cases import build_selenium_cases
from qa.suites.vulnerability_cases import build_vulnerability_cases

WORKFLOW_TABS: List[Tuple[str, str]] = [
    ("API Testing", "API"),
    ("Appium", "APP"),
    ("Selenium", "SEL"),
    ("Vulnerability", "VUL"),
]


def _style_test_sheet(ws, cases: List[Dict[str, str]]) -> None:
    """Populate and style a single 300-row workflow test sheet."""
    header_fill = PatternFill(start_color="1A3A2A", end_color="1A3A2A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    wrap_align = Alignment(vertical="top", wrap_text=True)

    ws.append(COLUMNS)
    for col_idx in range(1, len(COLUMNS) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 28

    status_fills = {
        "Pass": PatternFill(start_color="E8F5E9", end_color="E8F5E9", fill_type="solid"),
        "Fail": PatternFill(start_color="FFEBEE", end_color="FFEBEE", fill_type="solid"),
        "Skipped": PatternFill(start_color="FFF8E1", end_color="FFF8E1", fill_type="solid"),
        "Not Executed (Manual)": PatternFill(start_color="F5F5F5", end_color="F5F5F5", fill_type="solid"),
    }

    for row_idx, tc in enumerate(cases, start=2):
        row_vals = [tc[col] for col in COLUMNS]
        ws.append(row_vals)
        for col_idx, val in enumerate(row_vals, start=1):
            c = ws.cell(row=row_idx, column=col_idx)
            c.alignment = wrap_align
            c.font = Font(name="Calibri", size=10, bold=(col_idx == 1))
            if col_idx == 13 and val in status_fills:
                c.fill = status_fills[val]

    col_widths = [14, 18, 22, 24, 44, 26, 38, 26, 38, 11, 24, 20, 22, 38, 32, 12, 32]
    for i, w in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{len(cases) + 1}"


def _cross_sheet_countif(col_letter: str, criterion: str) -> str:
    """Build an Excel formula summing COUNTIF across all 4 workflow sheets."""
    parts = [
        f"COUNTIF('API Testing'!{col_letter}2:{col_letter}301, \"{criterion}\")",
        f"COUNTIF(Appium!{col_letter}2:{col_letter}301, \"{criterion}\")",
        f"COUNTIF(Selenium!{col_letter}2:{col_letter}301, \"{criterion}\")",
        f"COUNTIF(Vulnerability!{col_letter}2:{col_letter}301, \"{criterion}\")",
    ]
    return "=" + "+".join(parts)


def write_workbook(suites: Dict[str, List[Dict[str, str]]]) -> None:
    """Write 4 x 300-row workflow tabs and Execution Summary workbook."""
    wb = Workbook()
    first = True
    for sheet_name, _prefix in WORKFLOW_TABS:
        ws = wb.active if first else wb.create_sheet(title=sheet_name)
        if first:
            ws.title = sheet_name
            first = False
        _style_test_sheet(ws, suites[sheet_name])

    summary = wb.create_sheet(title="Execution Summary")
    summary.append(["GeoPulse QA Execution Summary (4 Workflows x 300 Cases = 1,200 Total)", "", "", "", "", ""])
    summary["A1"].font = Font(name="Calibri", size=14, bold=True, color="1A3A2A")
    summary.append([])

    header_fill = PatternFill(start_color="1A3A2A", end_color="1A3A2A", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    summary.append(["Workflow Tab", "Total Cases", "Passed", "Failed", "Skipped", "Not Executed (Manual)"])
    for c_idx in range(1, 7):
        cell = summary.cell(row=3, column=c_idx)
        cell.fill = header_fill
        cell.font = header_font

    sheet_refs = [
        ("API Testing", "'API Testing'"),
        ("Appium", "Appium"),
        ("Selenium", "Selenium"),
        ("Vulnerability", "Vulnerability"),
    ]
    for label, ref in sheet_refs:
        summary.append([
            label,
            f"=COUNTA({ref}!A2:A301)",
            f'=COUNTIF({ref}!M2:M301, "Pass")',
            f'=COUNTIF({ref}!M2:M301, "Fail")',
            f'=COUNTIF({ref}!M2:M301, "Skipped")',
            f'=COUNTIF({ref}!M2:M301, "Not Executed (Manual)")',
        ])

    summary.append([
        "Total Across All 4 Workflows",
        "=SUM(B4:B7)",
        "=SUM(C4:C7)",
        "=SUM(D4:D7)",
        "=SUM(E4:E7)",
        "=SUM(F4:F7)",
    ])
    for c_idx in range(1, 7):
        summary.cell(row=8, column=c_idx).font = Font(name="Calibri", size=11, bold=True)

    summary.append([])
    summary.append(["Testing Category Breakdown (Across All 1,200 Cases)", "Count / Formula", "", "", "", ""])
    summary.cell(row=10, column=1).font = Font(name="Calibri", size=11, bold=True)
    summary.cell(row=10, column=2).font = Font(name="Calibri", size=11, bold=True)

    cat_rows = [
        ("Appium Cases", _cross_sheet_countif("D", "Appium")),
        ("Selenium Cases", _cross_sheet_countif("D", "Selenium")),
        ("Vulnerability Cases", _cross_sheet_countif("D", "Vulnerability")),
        ("Pytest / API Cases", _cross_sheet_countif("D", "Pytest / API Testing")),
        (
            "Gradle / Vitest Unit & Instrumentation Cases",
            _cross_sheet_countif("D", "Gradle Unit / Instrumentation") + "+" + _cross_sheet_countif("D", "Vitest")[1:],
        ),
        ("k6 Performance & Load Cases", _cross_sheet_countif("D", "k6 Performance & Load")),
        ("Manual Compatibility Cases", _cross_sheet_countif("D", "Manual Compatibility")),
        ("Category Sum Verification", "=SUM(B11:B17)"),
    ]
    for label, formula in cat_rows:
        summary.append([label, formula, "", "", "", ""])
    summary.cell(row=18, column=1).font = Font(name="Calibri", size=11, bold=True)
    summary.cell(row=18, column=2).font = Font(name="Calibri", size=11, bold=True)

    summary.append([])
    summary.append(["Platform Breakdown (Across All 1,200 Cases)", "Count / Formula", "", "", "", ""])
    summary.cell(row=20, column=1).font = Font(name="Calibri", size=11, bold=True)
    summary.cell(row=20, column=2).font = Font(name="Calibri", size=11, bold=True)

    plat_rows = [
        ("Backend Cases", _cross_sheet_countif("B", "Backend")),
        ("Web Cases", _cross_sheet_countif("B", "Web")),
        ("Android Cases", _cross_sheet_countif("B", "Android")),
        ("Shared Cross-Platform Cases", _cross_sheet_countif("B", "Shared")),
        ("Platform Sum Verification", "=SUM(B21:B24)"),
    ]
    for label, formula in plat_rows:
        summary.append([label, formula, "", "", "", ""])
    summary.cell(row=25, column=1).font = Font(name="Calibri", size=11, bold=True)
    summary.cell(row=25, column=2).font = Font(name="Calibri", size=11, bold=True)

    widths = [48, 18, 14, 14, 14, 24]
    for i, w in enumerate(widths, start=1):
        summary.column_dimensions[get_column_letter(i)].width = w

    wb.save(OUT_PATH)


def build_all_suites() -> Dict[str, List[Dict[str, str]]]:
    """Generate and strictly validate all 4 x 300 suites (1,200 unique scenarios)."""
    metrics = load_metrics()
    suites = {
        "API Testing": build_api_cases(metrics),
        "Appium": build_appium_cases(metrics),
        "Selenium": build_selenium_cases(metrics),
        "Vulnerability": build_vulnerability_cases(metrics),
    }
    all_scenarios: List[str] = []
    for sheet_name, prefix in WORKFLOW_TABS:
        rows = suites[sheet_name]
        assert len(rows) == 300, f"{sheet_name} expected 300 cases, got {len(rows)}"
        assert rows[0]["Test Case ID"] == f"{prefix}-001" and rows[-1]["Test Case ID"] == f"{prefix}-300"
        all_scenarios.extend(r["Test Scenario"] for r in rows)
    assert len(set(all_scenarios)) == 1200, f"Duplicate scenario detected across sheets ({len(set(all_scenarios))}/1200)"
    return suites


def main() -> int:
    suites = build_all_suites()
    write_workbook(suites)

    summary_out: Dict[str, Dict[str, Dict[str, int]]] = {}
    totals: Dict[str, int] = {}
    for sheet_name, _ in WORKFLOW_TABS:
        st_counts: Dict[str, int] = {}
        cat_counts: Dict[str, int] = {}
        for c in suites[sheet_name]:
            st = c["Execution Status"]
            cat = c["Testing Category"]
            st_counts[st] = st_counts.get(st, 0) + 1
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
            totals[st] = totals.get(st, 0) + 1
        summary_out[sheet_name] = {"statuses": st_counts, "categories": cat_counts}

    print(
        json.dumps(
            {
                "workbook": str(OUT_PATH.relative_to(ROOT)),
                "workflow_sheets": len(WORKFLOW_TABS),
                "total_cases": sum(len(v) for v in suites.values()),
                "overall_statuses": totals,
                "per_workflow": summary_out,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
