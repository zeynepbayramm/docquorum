import pytest
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas

from docquorum.ingestion import DocumentError, read_pdf


def write_pdf(path, pages, **options):
    canvas = Canvas(str(path), **options)
    for text in pages:
        if text:
            canvas.drawString(72, 700, text)
        canvas.showPage()
    canvas.save()
    return path


def test_pages_are_numbered_and_whitespace_is_cleaned(tmp_path):
    document = read_pdf(write_pdf(tmp_path / "a.pdf", ["Total:    12.50", "Second"]))

    assert document.name == "a.pdf"
    assert [(page.number, page.text) for page in document.pages] == [
        (1, "Total: 12.50"),
        (2, "Second"),
    ]
    assert document.text == "Total: 12.50\n\nSecond"


def test_pdf_without_text_mentions_scans(tmp_path):
    with pytest.raises(DocumentError, match="Scanned"):
        read_pdf(write_pdf(tmp_path / "scan.pdf", [""]))


def test_password_protected_pdf(tmp_path):
    path = write_pdf(tmp_path / "locked.pdf", ["secret"], encrypt=StandardEncryption("pw"))
    with pytest.raises(DocumentError, match="password"):
        read_pdf(path)


def test_broken_and_missing_files(tmp_path):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"this is not a pdf")
    with pytest.raises(DocumentError, match="not a readable PDF"):
        read_pdf(broken)
    with pytest.raises(DocumentError, match="not found"):
        read_pdf(tmp_path / "missing.pdf")
