"""Extract text from a PDF, using OCR for scanned pages if it is installed.

OCR needs the Tesseract program plus: pip install -r requirements-ocr.txt
"""
from pypdf import PdfReader


class UnreadableInvoice(Exception):
    """The file itself is the problem, so retrying will not help."""


def extract_text(path):
    try:
        text = "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    except OSError:
        raise
    except Exception as error:  # pypdf raises many types for damaged files
        raise UnreadableInvoice(f"cannot read PDF: {error}") from error
    return text if text.strip() else ocr(path)


def ocr(path):
    try:
        import pypdfium2
        import pytesseract

        pytesseract.get_tesseract_version()
    except (ImportError, OSError) as error:
        raise UnreadableInvoice("no text in PDF and OCR is not installed") from error

    document = pypdfium2.PdfDocument(path)
    try:
        # psm 6 treats the page as one block, which keeps table rows on one line.
        return "\n".join(
            pytesseract.image_to_string(page.render(scale=300 / 72).to_pil(), config="--psm 6")
            for page in document
        )
    finally:
        document.close()
