# Invoice & Expense Processing Bot

Starter repo: UiPath runs the process, Python parses, PostgreSQL stores.

## Setup
    python -m venv .venv
    .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
    pip install -r requirements.txt
    createdb invoices
    psql -d invoices -f sql/schema.sql
    python scripts/make_samples.py
    pytest

## Layout
    src/        parser and exchange-rate helper
    sql/        database schema
    scripts/    sample invoice generator
    tests/      parser tests
    uipath/     UiPath project (create it here)
    docs/       Process Design Document
    data/       incoming, processed, exceptions, reports

## UiPath build
Create a project in `uipath/` from the Robotic Enterprise Framework template.

| Step | Activity |
| --- | --- |
| List files in data/incoming | For Each File in Folder |
| PDF to text file | Read PDF Text, Write Text File |
| Parse | Start Process (capture output and exit code) running src/parse_invoice.py |
| Read JSON | Deserialize JSON |
| Exchange rate | Start Process running src/fx_rate.py |
| Duplicate check and insert | Database activities package |
| Route file | Move File |
| Daily report | Write Range Workbook |

Parser exit code 2 is a BusinessRuleException. Other non-zero codes are system exceptions.

## Not built yet
UiPath workflows, database inserts, Excel vendor sheets, Excel report, email intake, OCR.

## Invoice format
The parser expects the labelled layout in scripts/make_samples.py. Add patterns for other layouts.
