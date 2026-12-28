import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas

from docquorum.ingestion import DocumentError, ocr, read_document

FONT = Path(__file__).parent.parent / "evaluation" / "fonts" / "DejaVuSans.ttf"
needs_tesseract = pytest.mark.skipif(not shutil.which("tesseract"), reason="needs Tesseract")


def write_pdf(path, pages, **options):
    canvas = Canvas(str(path), **options)
    for text in pages:
        if text:
            canvas.drawString(72, 700, text)
        canvas.showPage()
    canvas.save()
    return path


def test_pages_are_numbered_and_whitespace_is_cleaned(tmp_path):
    document = read_document(write_pdf(tmp_path / "a.pdf", ["Total:    12.50", "Second"]))

    assert document.name == "a.pdf"
    assert [(page.number, page.text) for page in document.pages] == [
        (1, "Total: 12.50"),
        (2, "Second"),
    ]
    assert document.text == "Total: 12.50\n\nSecond"


def picture(text: str) -> Image.Image:
    image = Image.new("RGB", (1700, 400), "white")
    font = ImageFont.truetype(str(FONT), 44)
    ImageDraw.Draw(image).text((80, 80), text, fill="black", font=font)
    return image


@needs_tesseract
@pytest.mark.parametrize("ending", ["png", "jpg", "pdf"])
def test_scans_and_photos_are_recognised(tmp_path, ending):
    path = tmp_path / f"scan.{ending}"
    picture("Genel Toplam: 1.250,50 TL\nSatıcı: Çınaraltı Kırtasiye").save(path)

    document = read_document(path)

    assert "1.250,50 TL" in document.text
    assert "Çınaraltı Kırtasiye" in document.text
    assert document.scanned
    assert "1.250,50" in document.clear_text


def test_unclear_words_are_kept_apart(monkeypatch):
    words = {"text": ["Toplam", "", "12,50", "TL"], "conf": [96, -1, 31, 90]}
    words |= {key: [1, 1, 1, 1] for key in ("block_num", "par_num", "line_num")}
    monkeypatch.setattr(ocr, "_setup", lambda: (("eng",), ""))
    monkeypatch.setattr(ocr.pytesseract, "image_to_data", lambda *a, **k: words)

    text, clear = ocr.recognise(Image.new("L", (100, 100)))

    assert text == "Toplam 12,50 TL"
    assert clear == f"Toplam {ocr.UNCLEAR} TL"


def test_scan_without_tesseract_explains_what_is_missing(tmp_path, monkeypatch):
    def missing():
        raise ocr.OcrUnavailable("Tesseract is not installed.")

    monkeypatch.setattr(ocr, "_setup", missing)
    path = tmp_path / "photo.png"
    picture("x").save(path)
    with pytest.raises(DocumentError, match="needs Tesseract"):
        read_document(path)


def test_empty_pdf_and_broken_image(tmp_path):
    with pytest.raises(DocumentError, match="No text"):
        read_document(write_pdf(tmp_path / "empty.pdf", [""]))
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not an image")
    with pytest.raises(DocumentError, match="not a readable image"):
        read_document(broken)


def test_password_protected_pdf(tmp_path):
    path = write_pdf(tmp_path / "locked.pdf", ["secret"], encrypt=StandardEncryption("pw"))
    with pytest.raises(DocumentError, match="password"):
        read_document(path)


def test_broken_and_missing_files(tmp_path):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"this is not a pdf")
    with pytest.raises(DocumentError, match="not a readable PDF"):
        read_document(broken)
    with pytest.raises(DocumentError, match="not found"):
        read_document(tmp_path / "missing.pdf")
