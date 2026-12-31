"""Pipeline tests. They need PostgreSQL (docker compose up -d) and are skipped without it.

Each test uses its own temporary schema, so real data is left alone.
"""
import sys
import urllib.error
import uuid
from datetime import date
from decimal import Decimal
from email.message import EmailMessage
from pathlib import Path

import pytest
from openpyxl import load_workbook
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import db  # noqa: E402
import email_intake  # noqa: E402
import pipeline  # noqa: E402
import report  # noqa: E402

GOOD = """Invoice No: INV-001
Vendor: Acme Supplies
Date: 2026-12-01
Currency: EUR
Paper A4 | 10 | 4.50 | 45.00
Toner | 2 | 60.00 | 120.00
Tax: 16.50
Total: 181.50"""


@pytest.fixture
def conn():
    try:
        connection = db.connect()
    except db.psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running")
    schema = f"test_{uuid.uuid4().hex}"
    connection.execute(f"CREATE SCHEMA {schema}")
    connection.execute(f"SET search_path TO {schema}")
    connection.execute((ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
    yield connection
    connection.execute(f"DROP SCHEMA {schema} CASCADE")
    connection.close()


@pytest.fixture(autouse=True)
def fixed_rate(monkeypatch):
    monkeypatch.setattr(pipeline, "get_rate", lambda *a: {"rate": 1.1, "rate_date": "2026-12-01"})


def make_pdf(data_dir, name, text=GOOD):
    path = data_dir / "incoming" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(path))
    for i, line in enumerate(text.splitlines()):
        pdf.drawString(60, 780 - i * 20, line)
    pdf.save()
    return path


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_valid_invoice_is_stored_and_moved(conn, tmp_path):
    path = make_pdf(tmp_path, "a.pdf")
    assert pipeline.process_file(conn, path, "r", tmp_path) == "processed"
    assert (tmp_path / "processed" / "a.pdf").exists() and not path.exists()
    assert conn.execute("SELECT converted_total FROM invoices").fetchone()[0] == Decimal("199.65")
    assert count(conn, "invoice_lines") == 2


@pytest.mark.parametrize("second_name", ["b.pdf", "a.pdf"])
def test_duplicate_is_rejected(conn, tmp_path, second_name):
    pipeline.process_file(conn, make_pdf(tmp_path, "a.pdf"), "r", tmp_path)
    path = make_pdf(tmp_path, second_name)
    assert pipeline.process_file(conn, path, "r", tmp_path) == "exception"
    assert (tmp_path / "exceptions" / second_name).exists()
    assert count(conn, "invoices") == 1


def test_rerun_after_interrupted_move_is_not_a_duplicate(conn, tmp_path, monkeypatch):
    path = make_pdf(tmp_path, "a.pdf")

    def fail(*args):
        raise OSError("file is locked")

    with monkeypatch.context() as patch:
        patch.setattr(pipeline, "move", fail)
        assert pipeline.run(conn, [path], "r1", tmp_path)["error"] == 1
    assert pipeline.run(conn, [path], "r2", tmp_path)["processed"] == 1
    assert count(conn, "invoices") == 1


def test_invalid_and_damaged_files_go_to_exceptions(conn, tmp_path):
    wrong = make_pdf(tmp_path, "wrong.pdf", GOOD.replace("Total: 181.50", "Total: 200.00"))
    bad_date = make_pdf(tmp_path, "date.pdf", GOOD.replace("2026-12-01", "2026-13-45"))
    damaged = tmp_path / "incoming" / "damaged.pdf"
    damaged.write_bytes(b"not a pdf")
    counts = pipeline.run(conn, [wrong, bad_date, damaged], "r", tmp_path)
    assert counts == {"processed": 0, "exception": 3, "error": 0}
    assert count(conn, "invoices") == 0


def test_rate_service_down_leaves_file_for_retry(conn, tmp_path, monkeypatch):
    def down(*args):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(pipeline, "get_rate", down)
    path = make_pdf(tmp_path, "a.pdf")
    assert pipeline.run(conn, [path], "r", tmp_path)["error"] == 1
    assert path.exists() and count(conn, "invoices") == 0


def test_report(conn, tmp_path):
    formula = GOOD.replace("Acme Supplies", "=1+1/Ltd")
    pipeline.run(conn, [make_pdf(tmp_path, "a.pdf", formula), make_pdf(tmp_path, "b.pdf", "junk")], "r", tmp_path)
    book = load_workbook(report.build(conn, date.today(), "USD", tmp_path / "reports"))
    assert book.sheetnames == ["Summary", "=1+1 Ltd", "Exceptions"]
    assert book["Summary"]["A2"].data_type == "s"
    assert book["Summary"]["C2"].value == 199.65
    assert book["Exceptions"]["A2"].value == "b.pdf"


def test_sheet_names_are_valid_and_unique():
    used = set()
    first, second = report.sheet_name("A" * 40, used), report.sheet_name("a" * 40, used)
    assert len(first) == len(second) == 31 and first.lower() != second.lower()


def test_email_attachments_are_saved_safely(tmp_path):
    message = EmailMessage()
    message.set_content("see attached")
    for name in ("..\\..\\evil.pdf", "../inv.pdf", "notes.txt"):
        message.add_attachment(b"%PDF", maintype="application", subtype="pdf", filename=name)
    saved = email_intake.save_attachments(message.as_bytes(), tmp_path)
    assert [p.name for p in saved] == ["evil.pdf", "inv.pdf"]
    assert all(p.parent == tmp_path for p in saved)
