# Process Design Document

## 1. Purpose and scope
Automate the intake, validation and recording of supplier invoices received as PDF.
In scope: email or folder intake, data extraction, checks, currency conversion,
duplicate detection, storage, file routing and a daily report.
Out of scope: approval, payment and free-form invoice layouts.

## 2. Current manual process (steps, volume, time per invoice)
Typical steps: open the invoice, check the arithmetic, check for a duplicate, look up
the exchange rate, key the data in, file the PDF.

Volume per month: _to be measured_. Minutes per invoice: _to be measured_.

## 3. Automated process (diagram and steps)

    email / folder -> data/incoming -> read PDF (OCR if scanned) -> validate
        -> exchange rate -> duplicate check + store -> data/processed
    any failed check -> data/exceptions + run_log
    end of run -> Excel report

## 4. Inputs and outputs
| Input | Output |
| --- | --- |
| PDF invoices | rows in `invoices` and `invoice_lines` |
| exchange rates (api.frankfurter.app) | `run_log` entries |
| | files moved to processed or exceptions |
| | Excel report: summary, sheet per vendor, exceptions |

## 5. Business and system exceptions
Business (no retry, needs a person): missing field, invalid date, no line items,
line or total mismatch, duplicate vendor and invoice number, unreadable PDF,
no exchange rate for that currency.

System (file stays in incoming, retry): database or rate service unavailable,
file locked, any unexpected error.

## 6. Credentials and security
Database and mailbox credentials come from environment variables or an Orchestrator
asset, never from the repository. The Docker database password is for local use only
and the port is bound to localhost. Attachment names are sanitised, and supplier text
is written to Excel as text so it cannot run as a formula.

## 7. Test cases and results
Automated in `tests/`, last run 2026-12-31: all passed.

| Case | Expected |
| --- | --- |
| valid invoice | stored, moved to processed |
| same invoice again (same or new file name) | exception |
| wrong total or line amount, missing vendor, bad date, damaged file | exception |
| rate service down | error, file kept for retry |
| file move fails after storing | rerun completes without a second record |
| report | correct totals, valid sheet names, no formulas from input |
| email attachment with a path in its name | saved inside data/incoming only |

Not covered by automated tests: a live mailbox, OCR (checked once by hand) and UiPath.
