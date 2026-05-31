"""Write company records to CSV, Excel, and JSON."""

import json
import logging

import pandas as pd
from openpyxl.styles import Font, PatternFill

from config.config import CSV_PATH, EXCEL_PATH, JSON_PATH, OUTPUT_DIR, OUTPUT_FIELDS, OUTPUT_LABELS

logger = logging.getLogger(__name__)


def _style_excel(path) -> None:
    from openpyxl import load_workbook

    workbook = load_workbook(path)
    sheet = workbook.active
    sheet.freeze_panes = "A2"

    header_fill = PatternFill("solid", fgColor="1F4E79")
    header_font = Font(color="FFFFFF", bold=True)
    alt_fill = PatternFill("solid", fgColor="F7F9FC")
    hiring_fill = PatternFill("solid", fgColor="D9EAD3")
    not_hiring_fill = PatternFill("solid", fgColor="F4CCCC")
    unknown_fill = PatternFill("solid", fgColor="E7E6E6")

    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = header_font

    headers = [cell.value for cell in sheet[1]]
    status_col = headers.index("Hiring") + 1 if "Hiring" in headers else None
    for row_idx in range(2, sheet.max_row + 1):
        status = sheet.cell(row=row_idx, column=status_col).value if status_col else "Unknown"
        if status == "Hiring":
            fill = hiring_fill
        elif status == "Not Hiring":
            fill = not_hiring_fill
        else:
            fill = unknown_fill
        for cell in sheet[row_idx]:
            cell.fill = fill if status_col else alt_fill
            if row_idx % 2 == 0 and status not in {"Hiring", "Not Hiring", "Unknown"}:
                cell.fill = alt_fill

    for column in sheet.columns:
        max_len = max(len(str(cell.value or "")) for cell in column)
        sheet.column_dimensions[column[0].column_letter].width = min(max_len + 2, 50)

    workbook.save(path)


def export(companies: list[dict]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(companies)
    for field in OUTPUT_FIELDS:
        if field not in df.columns:
            df[field] = "N/A"
    df = df[OUTPUT_FIELDS]
    df = df.rename(columns=OUTPUT_LABELS)

    df.to_csv(CSV_PATH, index=False, encoding="utf-8")
    df.to_excel(EXCEL_PATH, index=False)
    _style_excel(EXCEL_PATH)

    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(df.to_dict(orient="records"), f, indent=2, ensure_ascii=False)

    logger.info("Exported %s companies to %s, %s, and %s", len(df), CSV_PATH, EXCEL_PATH, JSON_PATH)
