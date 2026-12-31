# Invoice & Expense Processing Bot

Reads PDF invoices, validates them, converts totals to a base currency, stores them
in PostgreSQL, routes each file and writes a daily Excel report. UiPath can
orchestrate it (see [uipath/BUILD.md](uipath/BUILD.md)).

## Setup
Needs Python 3.11+ and Docker Desktop (running).

    python -m venv .venv
    .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
    pip install -r requirements.txt
    docker compose up -d --wait

The database listens on localhost:5433 and the schema is loaded on first start.
To use your own PostgreSQL, run `sql/schema.sql` on it and set `DATABASE_URL`.

## Run
    python scripts/make_samples.py  # four sample invoices in data/incoming
    python src/pipeline.py          # process everything in data/incoming
    python src/report.py            # data/reports/report_<today>.xlsx
    pytest

On an empty database the samples give one processed invoice and three exceptions
(duplicate, wrong total, missing vendor). `docker compose down -v` erases the database.

## Settings (environment variables)
| Name | Default | Purpose |
| --- | --- | --- |
| DATABASE_URL | local Docker database | PostgreSQL connection |
| BASE_CURRENCY | USD | currency for converted totals |
| IMAP_HOST, IMAP_USER, IMAP_PASSWORD | none | email intake |
| IMAP_FOLDER | INBOX | mail folder to read |

## Email intake
`python src/email_intake.py` saves PDF attachments from unread mail into
`data/incoming` and marks those messages read. Use an app password and a mailbox
meant for invoices: every PDF sent to it gets processed.

## Scanned invoices (OCR)
Install [Tesseract](https://github.com/tesseract-ocr/tesseract) and add it to PATH,
then `pip install -r requirements-ocr.txt`. OCR runs only when a PDF has no text.
It can misread characters; such invoices go to exceptions for manual checking.

## Outcomes
| Result | File goes to | `--file` exit code |
| --- | --- | --- |
| processed | data/processed | 0 |
| business exception | data/exceptions | 3 |
| system error | stays in data/incoming | 1 |

## Layout
    src/        pipeline, parser, database, report, email intake
    sql/        database schema
    scripts/    sample invoice generator
    tests/      tests (pipeline tests need the database)
    uipath/     UiPath build guide
    docs/       Process Design Document
    data/       incoming, processed, exceptions, reports

## Invoice format
The parser expects the labelled layout in scripts/make_samples.py. Add patterns for other layouts.
