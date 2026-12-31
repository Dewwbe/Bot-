"""Process invoices: read, validate, convert, store and route each PDF.

    python src/pipeline.py                 every PDF in data/incoming
    python src/pipeline.py --file X.pdf    one PDF (for a UiPath transaction)

Exit code 0 = done, 3 = business exception (--file only), anything else = system error.
(Not 2: Python itself uses 2 for a wrong script path or argument.)
A file that hits a system error stays where it is so it can be retried.
"""
import argparse
import json
import os
import shutil
import sys
import urllib.error
import uuid
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import db
from fx_rate import get_rate
from parse_invoice import parse
from pdf_text import UnreadableInvoice, extract_text

DATA = Path(__file__).resolve().parents[1] / "data"


def free_path(folder, name):
    """A path in folder that does not overwrite an existing file."""
    target = folder / name
    number = 1
    while target.exists():
        target = folder / f"{Path(name).stem}_{number}{Path(name).suffix}"
        number += 1
    return target


def move(path, folder):
    folder.mkdir(parents=True, exist_ok=True)
    shutil.move(path, free_path(folder, path.name))


def convert(data, base_currency):
    try:
        fx = get_rate(data["currency"], base_currency, data["invoice_date"])
    except urllib.error.HTTPError as error:
        if error.code in (400, 404, 422):
            raise UnreadableInvoice(
                f"no exchange rate for {data['currency']} on {data['invoice_date']}"
            ) from error
        raise
    rate = Decimal(str(fx["rate"]))
    converted = (Decimal(data["total"]) * rate).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return {**data, "fx_rate": rate, "fx_rate_date": fx["rate_date"], "converted_total": converted}


def process_file(conn, path, run_id, data_dir=DATA, base_currency="USD"):
    """Return 'processed' or 'exception'. System errors are raised."""
    try:
        data = parse(extract_text(path))
        if data["errors"]:
            raise UnreadableInvoice("; ".join(data["errors"]))
        data = convert(data, base_currency)
    except UnreadableInvoice as error:
        return reject(conn, path, run_id, data_dir, str(error))

    with conn.transaction():
        inserted = db.insert_invoice(conn, data, path.name)
    if not inserted:
        source, total = db.existing_source(conn, data)
        # Same file name and total with the file still waiting means an earlier run
        # stored it but stopped before moving it.
        already_moved = (data_dir / "processed" / path.name).exists()
        if source != path.name or total != Decimal(data["total"]) or already_moved:
            message = f"duplicate of {data['invoice_number']} from {data['vendor_name']}"
            return reject(conn, path, run_id, data_dir, message)

    move(path, data_dir / "processed")
    db.log(conn, run_id, path.name, "process", "processed")
    return "processed"


def reject(conn, path, run_id, data_dir, message):
    move(path, data_dir / "exceptions")
    db.log(conn, run_id, path.name, "process", "exception", message)
    print(f"{path.name}: {message}", file=sys.stderr)
    return "exception"


def run(conn, files, run_id, data_dir=DATA, base_currency="USD"):
    counts = {"processed": 0, "exception": 0, "error": 0}
    for path in files:
        try:
            counts[process_file(conn, path, run_id, data_dir, base_currency)] += 1
        except Exception as error:  # keep going; the file is left for a retry
            counts["error"] += 1
            print(f"{path.name}: system error: {error}", file=sys.stderr)
            if not conn.closed:
                db.log(conn, run_id, path.name, "process", "error", str(error))
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()

    if args.file:
        if not args.file.is_file():
            print(f"file not found: {args.file}", file=sys.stderr)
            return 1
        files = [args.file]
    else:
        files = sorted(p for p in (DATA / "incoming").iterdir() if p.suffix.lower() == ".pdf")

    run_id = uuid.uuid4().hex
    with db.connect() as conn:
        counts = run(conn, files, run_id, base_currency=os.environ.get("BASE_CURRENCY", "USD"))
    print(json.dumps({"run_id": run_id, **counts}))
    if counts["error"]:
        return 1
    return 3 if args.file and counts["exception"] else 0


if __name__ == "__main__":
    sys.exit(main())
