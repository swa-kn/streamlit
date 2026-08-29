"""
tools/pdf_tool.py
Document Tool — extracts clean, page-delimited text from a PDF file.
Uses PyMuPDF (fitz) as the primary backend with pypdf as a fallback.
"""
from __future__ import annotations

import io
import re


def extract_text(pdf_source: bytes | str) -> str:
    """
    Extract text from a PDF.

    Args:
        pdf_source: Either raw bytes of the PDF or a filesystem path string.

    Returns:
        Clean text string with page separators.

    Raises:
        RuntimeError: If neither backend can extract text.
    """
    # ── Try PyMuPDF first ────────────────────────────────────────────────────
    try:
        import fitz  # PyMuPDF

        if isinstance(pdf_source, bytes):
            doc = fitz.open(stream=pdf_source, filetype="pdf")
        else:
            doc = fitz.open(pdf_source)

        pages: list[str] = []
        for page_num, page in enumerate(doc, start=1):
            text = page.get_text("text")
            if text.strip():
                pages.append(f"[Page {page_num}]\n{text.strip()}")
        doc.close()

        if pages:
            return _clean("\n\n".join(pages))
    except Exception:
        pass

    # ── Fallback: pypdf ───────────────────────────────────────────────────────
    try:
        from pypdf import PdfReader

        reader = PdfReader(
            io.BytesIO(pdf_source) if isinstance(pdf_source, bytes) else pdf_source
        )
        pages = []
        for page_num, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append(f"[Page {page_num}]\n{text.strip()}")

        if pages:
            return _clean("\n\n".join(pages))
    except Exception:
        pass

    raise RuntimeError(
        "Could not extract text from PDF. "
        "Ensure pymupdf or pypdf is installed and the file is a valid PDF."
    )


def _clean(text: str) -> str:
    """Normalise whitespace while preserving paragraph breaks."""
    # Collapse runs of spaces/tabs on the same line
    text = re.sub(r"[ \t]+", " ", text)
    # Collapse more than two consecutive newlines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
