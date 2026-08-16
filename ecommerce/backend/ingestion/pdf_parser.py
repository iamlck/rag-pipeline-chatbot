import os
from pathlib import Path

import fitz  # PyMuPDF
import pdfplumber

DATA_DIR = Path(os.environ.get("DATA_DIR", "/app/data"))


def _resolve(document: str) -> Path:
    path = DATA_DIR / document
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {document}")
    return path


def parse_first_page(strategy: str, document: str) -> str:
    path = _resolve(document)
    if strategy == "pymupdf":
        return _parse_pymupdf(path)
    if strategy == "pdfplumber":
        return _parse_pdfplumber(path)
    if strategy == "layout_aware":
        return _parse_layout_aware(path)
    raise ValueError(f"Unknown strategy: {strategy}")


def _parse_pymupdf(path: Path) -> str:
    with fitz.open(path) as doc:
        return doc[0].get_text()


def _parse_pdfplumber(path: Path) -> str:
    with pdfplumber.open(path) as pdf:
        return pdf.pages[0].extract_text() or ""


def _parse_layout_aware(path: Path) -> str:
    # pdfplumber's layout mode preserves column/spacing positions instead
    # of plain reading-order text.
    with pdfplumber.open(path) as pdf:
        return pdf.pages[0].extract_text(layout=True) or ""
