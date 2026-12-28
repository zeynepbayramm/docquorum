"""Splits documents into passages small enough to search and to quote."""

from pydantic import BaseModel

from docquorum.ingestion import Document


class Chunk(BaseModel):
    document_id: str
    document_name: str
    page: int
    position: int
    text: str


def split(document: Document, size: int = 900, overlap: int = 150) -> list[Chunk]:
    """Cut each page into passages of about `size` characters.

    A passage never crosses a page, so its page reference is always exact. Neighbours
    overlap, so a sentence cut at a border is still whole in one of them.
    """
    chunks: list[Chunk] = []
    for page in document.pages:
        start = 0
        while start < len(page.text):
            end = _good_end(page.text, start, start + size)
            text = page.text[start:end].strip()
            if text:
                chunks.append(
                    Chunk(
                        document_id=document.id,
                        document_name=document.name,
                        page=page.number,
                        position=len(chunks),
                        text=text,
                    )
                )
            if end >= len(page.text):
                break
            start = _word_start(page.text, max(end - overlap, start + 1), end)
    return chunks


def _good_end(text: str, start: int, end: int) -> int:
    """Prefer to stop after a sentence or line, then after a word."""
    if end >= len(text):
        return len(text)
    middle = start + (end - start) // 2
    for separators in ((". ", "? ", "! ", ".\n"), ("\n",), (" ",)):
        cut = max(text.rfind(separator, middle, end) for separator in separators)
        if cut != -1:
            return cut + 1
    return end


def _word_start(text: str, start: int, limit: int) -> int:
    while start < limit and not text[start - 1].isspace():
        start += 1
    return start
