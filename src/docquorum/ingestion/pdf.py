"""Turns PDFs and photos into text.

Pages stay separate so that later steps can cite the page a value came from.
"""

import hashlib
import io
import re
from pathlib import Path

import pdfplumber
import PIL.Image
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException
from pydantic import BaseModel

from docquorum.ingestion.ocr import OcrUnavailable, recognise

IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".tif", ".tiff")
_SCAN_RESOLUTION = 200
_SPACES = re.compile(r"[ \t\u00a0]+")


class DocumentError(ValueError):
    """The file cannot be used. The message is written for the end user."""


class Page(BaseModel):
    number: int  # starts at 1, like the page numbers people use
    text: str
    # Only for recognised pages: the same text with unclear words blanked out.
    clear_text: str | None = None


class Document(BaseModel):
    name: str
    pages: list[Page]

    @property
    def id(self) -> str:
        """Depends on the content only, so a renamed copy is the same document."""
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()[:16]

    @property
    def text(self) -> str:
        return "\n\n".join(page.text for page in self.pages)

    @property
    def clear_text(self) -> str:
        """The part of the text that can be relied on. Equals `text` without scans."""
        return "\n\n".join(
            page.text if page.clear_text is None else page.clear_text for page in self.pages
        )

    @property
    def scanned(self) -> bool:
        return any(page.clear_text is not None for page in self.pages)


def read_document(path: Path) -> Document:
    if not path.is_file():
        raise DocumentError(f"File not found: {path}")
    return read_document_bytes(path.read_bytes(), path.name)


def read_document_bytes(content: bytes, name: str) -> Document:
    is_image = name.lower().endswith(IMAGE_TYPES)
    try:
        pages = _read_image(content, name) if is_image else _read_pdf(content, name)
    except OcrUnavailable as error:
        raise DocumentError(
            f"{name} is a scan or photo, and reading those needs Tesseract. {error} "
            "The README explains how to set it up."
        ) from error
    if not any(page.text for page in pages):
        raise DocumentError(f"No text could be read from {name}.")
    return Document(name=name, pages=pages)


def _read_pdf(content: bytes, name: str) -> list[Page]:
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            pages = []
            for number, page in enumerate(pdf.pages, start=1):
                text = _clean(page.extract_text() or "")
                if text or not page.images:
                    pages.append(Page(number=number, text=text))
                else:
                    image = page.to_image(resolution=_SCAN_RESOLUTION).original
                    pages.append(_recognised_page(number, image))
            return pages
    except PdfminerException as error:
        if error.args and isinstance(error.args[0], PDFPasswordIncorrect):
            raise DocumentError(f"{name} is password protected.") from error
        raise DocumentError(f"{name} is not a readable PDF.") from error


def _read_image(content: bytes, name: str) -> list[Page]:
    try:
        image = PIL.Image.open(io.BytesIO(content))
        image.load()
    except (OSError, PIL.Image.DecompressionBombError) as error:
        raise DocumentError(f"{name} is not a readable image.") from error
    return [_recognised_page(1, image)]


def _recognised_page(number: int, image: PIL.Image.Image) -> Page:
    text, clear = recognise(image)
    return Page(number=number, text=_clean(text), clear_text=_clean(clear))


def _clean(text: str) -> str:
    lines = (_SPACES.sub(" ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)
