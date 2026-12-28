"""Turns files into page-by-page text."""

from docquorum.ingestion.pdf import (
    IMAGE_TYPES,
    Document,
    DocumentError,
    Page,
    read_document,
    read_document_bytes,
)

__all__ = [
    "IMAGE_TYPES",
    "Document",
    "DocumentError",
    "Page",
    "read_document",
    "read_document_bytes",
]
