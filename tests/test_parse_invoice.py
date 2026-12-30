import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from parse_invoice import parse  # noqa: E402

GOOD = """Invoice No: INV-001
Vendor: Acme Supplies
Date: 2026-12-01
Currency: EUR
Paper A4 | 10 | 4.50 | 45.00
Toner | 2 | 60.00 | 120.00
Tax: 16.50
Total: 181.50
"""


def test_valid_invoice():
    result = parse(GOOD)
    assert result["status"] == "valid"
    assert result["invoice_number"] == "INV-001"
    assert len(result["lines"]) == 2


def test_wrong_total():
    result = parse(GOOD.replace("181.50", "200.00"))
    assert result["status"] == "exception"
    assert "total mismatch" in result["errors"][0]


def test_missing_vendor():
    result = parse(GOOD.replace("Vendor: Acme Supplies\n", ""))
    assert "missing field: vendor_name" in result["errors"]


def test_wrong_line_amount():
    result = parse(GOOD.replace("| 45.00", "| 46.00"))
    assert any(e.startswith("line 1") for e in result["errors"])


def test_empty_text():
    assert parse("")["status"] == "exception"
