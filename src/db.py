"""PostgreSQL access. Set DATABASE_URL to override the docker-compose default."""
import os

import psycopg

DEFAULT_URL = "postgresql://postgres:postgres@localhost:5433/invoices"


def connect():
    url = os.environ.get("DATABASE_URL", DEFAULT_URL)
    return psycopg.connect(url, autocommit=True, connect_timeout=10)


def insert_invoice(conn, data, source_file):
    """Insert a valid invoice and its lines. Return False if it already exists.

    Call inside conn.transaction() so the header and lines commit together.
    """
    row = conn.execute(
        """INSERT INTO invoices (invoice_number, vendor_name, invoice_date, currency,
               total, converted_total, fx_rate, fx_rate_date, status, source_file)
           VALUES (%(invoice_number)s, %(vendor_name)s, %(invoice_date)s, %(currency)s,
               %(total)s, %(converted_total)s, %(fx_rate)s, %(fx_rate_date)s, 'processed', %(source_file)s)
           ON CONFLICT (vendor_name, invoice_number) DO NOTHING
           RETURNING id""",
        {**data, "source_file": source_file},
    ).fetchone()
    if row is None:
        return False
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO invoice_lines (invoice_id, description, quantity, unit_price, amount)
               VALUES (%s, %s, %s, %s, %s)""",
            [(row[0], l["description"], l["quantity"], l["unit_price"], l["amount"]) for l in data["lines"]],
        )
    return True


def existing_source(conn, data):
    row = conn.execute(
        "SELECT source_file, total FROM invoices WHERE vendor_name = %s AND invoice_number = %s",
        (data["vendor_name"], data["invoice_number"]),
    ).fetchone()
    return row


def log(conn, run_id, file_name, step, outcome, message=None):
    conn.execute(
        "INSERT INTO run_log (run_id, file_name, step, outcome, message) VALUES (%s, %s, %s, %s, %s)",
        (run_id, file_name, step, outcome, message),
    )
