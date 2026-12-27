"""Local PDF text extraction & image OCR adapter with strict file validation.

- Validates magic bytes (PDF, PNG, JPEG) and configurable file size limit (default 5 MB).
- Uses pypdfium2 for embedded PDF text extraction (no external APIs).
- Detects Tesseract availability honestly; if absent, returns status='ocr_unavailable'
  rather than pretending OCR succeeded.
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

DEFAULT_MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB
DEFAULT_MAX_PDF_PAGES = 20
DEFAULT_PREVIEW_CHARS = 1200

ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
}


def get_max_upload_bytes() -> int:
    raw = os.getenv("MAX_UPLOAD_BYTES")
    if raw and raw.isdigit() and int(raw) > 0:
        return int(raw)
    return DEFAULT_MAX_UPLOAD_BYTES


def get_upload_dir() -> Path:
    configured = os.getenv("UPLOAD_DIR")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[1] / "uploads"


def sanitize_filename(filename: str | None) -> str:
    """Strip directories and unsafe characters from user-supplied filenames."""
    base = Path(filename or "upload").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("._")
    return (cleaned or "upload")[:120]


def detect_file_kind(data: bytes) -> Literal["pdf", "png", "jpeg"] | None:
    """Validate file signature (magic bytes) rather than trusting Content-Type alone."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    return None


def is_tesseract_available() -> bool:
    return shutil.which("tesseract") is not None


@dataclass(frozen=True)
class ExtractionResult:
    status: Literal["processed", "empty", "ocr_unavailable", "failed"]
    text: str
    error_message: str | None = None


def extract_text_from_file(path: Path, kind: Literal["pdf", "png", "jpeg"]) -> ExtractionResult:
    """Extract text locally from a validated PDF or image file."""
    if kind == "pdf":
        return _extract_pdf_text(path)
    return _extract_image_ocr(path)


def _extract_pdf_text(path: Path) -> ExtractionResult:
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return ExtractionResult(
            status="failed",
            text="",
            error_message="Local PDF extraction library (pypdfium2) is not installed.",
        )

    doc = None
    try:
        doc = pdfium.PdfDocument(str(path))
        page_count = min(len(doc), DEFAULT_MAX_PDF_PAGES)
        chunks: list[str] = []
        for idx in range(page_count):
            page = doc[idx]
            tp = page.get_textpage()
            try:
                page_text = tp.get_text_range() or ""
            finally:
                tp.close()
            if page_text.strip():
                chunks.append(page_text.strip())
        combined = "\n\n".join(chunks).strip()
        if not combined:
            if not is_tesseract_available():
                return ExtractionResult(
                    status="ocr_unavailable",
                    text="",
                    error_message=(
                        "PDF contains no embedded text (likely scanned). "
                        "Local OCR (Tesseract) is not installed in this environment; "
                        "please enter the details manually."
                    ),
                )
            return ExtractionResult(
                status="empty",
                text="",
                error_message="PDF contains no extractable text.",
            )
        return ExtractionResult(status="processed", text=combined)
    except Exception:
        return ExtractionResult(
            status="failed",
            text="",
            error_message="Unable to read PDF file (it may be corrupted or encrypted).",
        )
    finally:
        if doc is not None:
            doc.close()


def _extract_image_ocr(path: Path) -> ExtractionResult:
    # Validate the image can be opened safely with Pillow first.
    try:
        from PIL import Image

        with Image.open(path) as img:
            img.verify()
    except Exception:
        return ExtractionResult(
            status="failed",
            text="",
            error_message="Unable to read image file (it may be corrupted or malformed).",
        )

    if not is_tesseract_available():
        return ExtractionResult(
            status="ocr_unavailable",
            text="",
            error_message=(
                "Image OCR is unavailable because Tesseract is not installed in this environment. "
                "Please enter the details manually."
            ),
        )

    try:
        import pytesseract
        from PIL import Image

        with Image.open(path) as img:
            text = pytesseract.image_to_string(img, lang="eng+hin", timeout=20).strip()
        if not text:
            return ExtractionResult(
                status="empty",
                text="",
                error_message="OCR completed but found no readable text in the image.",
            )
        return ExtractionResult(status="processed", text=text)
    except ImportError:
        return ExtractionResult(
            status="ocr_unavailable",
            text="",
            error_message="pytesseract Python wrapper is not installed. Please enter details manually.",
        )
    except Exception:
        return ExtractionResult(
            status="failed",
            text="",
            error_message="OCR processing failed or timed out.",
        )
