"""Write the daily Excel report: summary, one sheet per vendor, exceptions.

    python src/report.py              today
    python src/report.py 2026-12-31   another day
"""
import os
import re
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

import db

REPORTS = Path(__file__).resolve().parents[1] / "data" / "reports"


def sheet_name(vendor, used):
    """Excel names: 31 characters, no []:*?/\\, unique ignoring case."""
    base = re.sub(r"[\[\]:*?/\\]", " ", vendor).strip(" '")[:31] or "Vendor"
    name, number = base, 2
    while name.lower() in used:
        suffix = f" ({number})"
        name, number = base[: 31 - len(suffix)] + suffix, number + 1
    used.add(name.lower())
    return name


def add_table(sheet, headers, rows):
    for values in [headers, *rows]:
        sheet.append(list(values))
        for cell in sheet[sheet.max_row]:
            # Text comes from supplier PDFs, so never let Excel run it as a formula.
            if isinstance(cell.value, str):
                cell.data_type = "s"
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for column in sheet.columns:
        width = max(len(str(c.value or "")) for c in column)
        sheet.column_dimensions[column[0].column_letter].width = min(width + 3, 80)


def build(conn, day, base_currency, folder=REPORTS):
    start = datetime.combine(day, time.min).astimezone()
    end = datetime.combine(day + timedelta(days=1), time.min).astimezone()
    invoices = conn.execute(
        """SELECT vendor_name, invoice_number, invoice_date, currency, total,
                  fx_rate, converted_total, source_file
           FROM invoices WHERE created_at >= %s AND created_at < %s
           ORDER BY vendor_name, invoice_date, invoice_number""",
        (start, end),
    ).fetchall()
    problems = conn.execute(
        """SELECT file_name, outcome, message FROM run_log
           WHERE outcome IN ('exception', 'error') AND logged_at >= %s AND logged_at < %s
           ORDER BY logged_at""",
        (start, end),
    ).fetchall()

    vendors = {}
    for row in invoices:
        vendors.setdefault(row[0], []).append(row[1:])

    book = Workbook()
    summary = book.active
    summary.title = "Summary"
    add_table(
        summary,
        ["Vendor", "Invoices", f"Total ({base_currency})"],
        [(v, len(rows), sum(r[5] for r in rows)) for v, rows in vendors.items()],
    )
    used = {"summary", "exceptions"}
    for vendor, rows in vendors.items():
        add_table(
            book.create_sheet(sheet_name(vendor, used)),
            ["Invoice", "Date", "Currency", "Total", "Rate", f"Total ({base_currency})", "File"],
            rows,
        )
    add_table(book.create_sheet("Exceptions"), ["File", "Type", "Reason"], problems)

    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"report_{day.isoformat()}.xlsx"
    book.save(path)
    return path


if __name__ == "__main__":
    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    with db.connect() as conn:
        print(build(conn, day, os.environ.get("BASE_CURRENCY", "USD")))
