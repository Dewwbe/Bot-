"""Create synthetic PDF invoices in data/incoming (needs reportlab)."""
from pathlib import Path

from reportlab.pdfgen import canvas

OUT = Path(__file__).resolve().parents[1] / "data" / "incoming"

GOOD = """Invoice No: INV-001
Vendor: Acme Supplies
Date: 2026-12-01
Currency: EUR
Paper A4 | 10 | 4.50 | 45.00
Toner | 2 | 60.00 | 120.00
Tax: 16.50
Total: 181.50"""

SAMPLES = {
    "valid.pdf": GOOD,
    "valid_resent.pdf": GOOD,  # duplicate of valid.pdf
    "wrong_total.pdf": GOOD.replace("INV-001", "INV-002").replace("Total: 181.50", "Total: 200.00"),
    "missing_vendor.pdf": GOOD.replace("INV-001", "INV-003").replace("Vendor: Acme Supplies\n", ""),
}

OUT.mkdir(parents=True, exist_ok=True)
for name, text in SAMPLES.items():
    pdf = canvas.Canvas(str(OUT / name))
    for i, line in enumerate(text.splitlines()):
        pdf.drawString(60, 780 - i * 20, line)
    pdf.save()
print(f"wrote {len(SAMPLES)} files to {OUT}")
