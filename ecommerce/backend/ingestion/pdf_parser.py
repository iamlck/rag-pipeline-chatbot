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


def parse_document(strategy: str, document: str) -> list[dict]:
    path = _resolve(document)
    if strategy == "pymupdf":
        page_texts = _extract_pymupdf_pages(path)
    elif strategy == "pdfplumber":
        page_texts = _extract_pdfplumber_pages(path)
    elif strategy == "layout_aware":
        page_texts = _extract_layout_aware_pages(path)
    else:
        raise ValueError(f"Unknown strategy: {strategy}")
    return [{"page": i + 1, "text": text} for i, text in enumerate(page_texts)]


def parse_first_page(strategy: str, document: str) -> str:
    return parse_document(strategy, document)[0]["text"]


def _extract_pymupdf_pages(path: Path) -> list[str]:
    with fitz.open(path) as doc:
        return [page.get_text() for page in doc]


def _extract_pdfplumber_pages(path: Path) -> list[str]:
    with pdfplumber.open(path) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]


def _extract_layout_aware_pages(path: Path) -> list[str]:
    # pdfplumber's layout mode preserves column/spacing positions instead
    # of plain reading-order text.
    with pdfplumber.open(path) as pdf:
        return [page.extract_text(layout=True) or "" for page in pdf.pages]
