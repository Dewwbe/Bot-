"""Parse the text of a PDF invoice into JSON.

Used by pipeline.py. It can also be run on a text file:
    python src/parse_invoice.py path/to/invoice.txt

Exit code 0 = valid, 2 = business exception. Any other code = system error.
"""
import json
import re
import sys
from datetime import date
from decimal import Decimal

TOLERANCE = Decimal("0.01")
AMOUNT = r"([\d,]+\.\d{2})"

FIELDS = {
    "invoice_number": r"^Invoice\s*(?:No|Number|#)\.?\s*:\s*(\S+)",
    "vendor_name": r"^Vendor\s*:\s*(.+)$",
    "invoice_date": r"^Date\s*:\s*(\d{4}-\d{2}-\d{2})",
    "currency": r"^Currency\s*:\s*([A-Z]{3})",
    "tax": rf"^Tax\s*:\s*{AMOUNT}",
    "total": rf"^Total\s*:\s*{AMOUNT}",
}
# description | quantity | unit price | amount
LINE = re.compile(rf"^(.+?)\s*\|\s*(\d+)\s*\|\s*{AMOUNT}\s*\|\s*{AMOUNT}\s*$", re.M)


def money(value):
    return Decimal(value.replace(",", ""))


def parse(text):
    data, errors = {}, []
    for name, pattern in FIELDS.items():
        match = re.search(pattern, text, re.M | re.I)
        data[name] = match.group(1).strip() if match else None
        if not match:
            errors.append(f"missing field: {name}")

    if data["invoice_date"]:
        try:
            date.fromisoformat(data["invoice_date"])
        except ValueError:
            errors.append(f"invalid date: {data['invoice_date']}")

    data["lines"] = [
        {"description": d.strip(), "quantity": int(q), "unit_price": str(money(p)), "amount": str(money(a))}
        for d, q, p, a in LINE.findall(text)
    ]
    if not data["lines"]:
        errors.append("no line items found")

    for key in ("tax", "total"):
        if data[key] is not None:
            data[key] = str(money(data[key]))

    for i, line in enumerate(data["lines"], 1):
        if abs(line["quantity"] * Decimal(line["unit_price"]) - Decimal(line["amount"])) > TOLERANCE:
            errors.append(f"line {i}: quantity x unit price does not match amount")

    if data["lines"] and data["tax"] is not None and data["total"] is not None:
        expected = sum(Decimal(l["amount"]) for l in data["lines"]) + Decimal(data["tax"])
        if abs(expected - Decimal(data["total"])) > TOLERANCE:
            errors.append(f"total mismatch: expected {expected}, found {data['total']}")

    data["errors"] = errors
    data["status"] = "exception" if errors else "valid"
    return data


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8-sig") as handle:
        result = parse(handle.read())
    print(json.dumps(result))
    sys.exit(0 if result["status"] == "valid" else 2)
