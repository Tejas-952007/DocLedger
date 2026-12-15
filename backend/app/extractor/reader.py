"""Unified text and table reader for PDF, DOCX, MD, and camera/document images."""

from pathlib import Path
from typing import List, Tuple
import pymupdf
from docx import Document
from .ocr import run_ocr_on_bytes

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}


def _read_docx(file_path: Path) -> str:
    doc = Document(str(file_path))
    parts = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text and c.text.strip()]
            if len(cells) >= 2:
                parts.append(f"{cells[0]}: {' | '.join(cells[1:])}")
            elif cells:
                parts.append(cells[0])
    return "\n".join(parts)


def _read_pdf(file_path: Path) -> Tuple[str, str]:
    doc = pymupdf.open(str(file_path))
    digital_pages: List[str] = []
    extracted_links: List[str] = []

    for page in doc:
        text = page.get_text("text") or ""
        if text.strip():
            digital_pages.append(text.strip())
        for link in page.get_links():
            uri = link.get("uri")
            if uri and not uri.startswith("mailto:") and uri not in extracted_links:
                extracted_links.append(uri)

    combined_digital = "\n".join(digital_pages).strip()
    if len(combined_digital) >= 60:
        if extracted_links:
            combined_digital += "\n" + "\n".join(extracted_links)
        return combined_digital, "pdf_digital"

    # Scanned / image-only PDF: render pages at 220 DPI and run RapidOCR
    ocr_pages = []
    for page in doc:
        pix = page.get_pixmap(dpi=220)
        ocr_text = run_ocr_on_bytes(pix.tobytes("png"))
        if ocr_text.strip():
            ocr_pages.append(ocr_text.strip())

    return "\n".join(ocr_pages).strip(), "pdf_ocr"


def extract_text_from_file(file_path: Path) -> Tuple[str, str]:
    """Extract text from .pdf, .docx, .md, or image files.

    Returns (extracted_text, extraction_method).
    """
    ext = file_path.suffix.lower()

    if ext in {".md", ".txt"}:
        return file_path.read_text(encoding="utf-8", errors="ignore").strip(), "markdown_text"

    if ext == ".docx":
        return _read_docx(file_path), "docx_parser"

    if ext == ".pdf":
        return _read_pdf(file_path)

    if ext in IMAGE_EXTS:
        return run_ocr_on_bytes(file_path.read_bytes()), "image_ocr"

    raise ValueError(f"Unsupported file type: {ext}")
