"""PDF text extraction.

Pages stay separate so that later steps can cite the page a value came from.
"""

import hashlib
import io
import re
from pathlib import Path

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException
from pydantic import BaseModel

_SPACES = re.compile(r"[ \t\u00a0]+")


class DocumentError(ValueError):
    """The file cannot be used. The message is written for the end user."""


class Page(BaseModel):
    number: int  # starts at 1, like the page numbers people use
    text: str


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


def read_pdf(path: Path) -> Document:
    if not path.is_file():
        raise DocumentError(f"File not found: {path}")
    return read_pdf_bytes(path.read_bytes(), path.name)


def read_pdf_bytes(content: bytes, name: str) -> Document:
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            pages = [
                Page(number=number, text=_clean(page.extract_text() or ""))
                for number, page in enumerate(pdf.pages, start=1)
            ]
    except PdfminerException as error:
        if error.args and isinstance(error.args[0], PDFPasswordIncorrect):
            raise DocumentError(f"{name} is password protected.") from error
        raise DocumentError(f"{name} is not a readable PDF.") from error

    if not any(page.text for page in pages):
        raise DocumentError(f"{name} contains no text. Scanned documents are not supported yet.")
    return Document(name=name, pages=pages)


def _clean(text: str) -> str:
    lines = (_SPACES.sub(" ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)
