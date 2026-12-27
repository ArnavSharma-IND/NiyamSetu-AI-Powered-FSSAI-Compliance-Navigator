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
DEFAULT_OCR_TIMEOUT_SECONDS = 15


def get_ocr_timeout_seconds() -> int:
    raw = os.getenv("OCR_TIMEOUT_SECONDS")
    if raw and raw.isdigit() and int(raw) > 0:
        return int(raw)
    return DEFAULT_OCR_TIMEOUT_SECONDS


def get_tesseract_capabilities() -> dict[str, object]:
    """Report real local Tesseract availability and installed languages."""
    available = is_tesseract_available()
    langs: list[str] = []
    if available:
        import subprocess

        try:
            proc = subprocess.run(
                ["tesseract", "--list-langs"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            langs = [
                line.strip()
                for line in proc.stdout.splitlines()
                if line.strip() and not line.lower().startswith("list of")
            ]
        except Exception:
            langs = []
    return {
        "tesseract_available": available,
        "languages": langs,
        "supports_eng": "eng" in langs,
        "supports_hin": "hin" in langs,
    }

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
            return _extract_scanned_pdf_ocr(doc, page_count)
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


NON_RECOGNITION_TESSDATA = {"osd"}


def select_ocr_language(caps: dict[str, object]) -> str | None:
    """Choose only actually installed Tesseract text-recognition language packs.

    Excludes non-recognition packs such as 'osd' (orientation & script detection).
    Never assumes 'eng' or any other language is installed.
    """
    raw_langs = caps.get("languages")
    if not isinstance(raw_langs, list) or not raw_langs:
        return None
    langs = [
        str(lang).strip()
        for lang in raw_langs
        if str(lang).strip() and str(lang).strip().lower() not in NON_RECOGNITION_TESSDATA
    ]
    if not langs:
        return None
    if "eng" in langs and "hin" in langs:
        return "eng+hin"
    if "eng" in langs:
        return "eng"
    if "hin" in langs:
        return "hin"
    return langs[0]


def _extract_scanned_pdf_ocr(doc: object, page_count: int) -> ExtractionResult:
    """Safely fall back to local Tesseract OCR for scanned PDFs when available."""
    caps = get_tesseract_capabilities()
    if not caps["tesseract_available"]:
        return ExtractionResult(
            status="ocr_unavailable",
            text="",
            error_message=(
                "PDF contains no embedded text (likely scanned). "
                "Local OCR (Tesseract) is not installed in this environment; "
                "please enter the details manually."
            ),
        )
    lang = select_ocr_language(caps)
    if lang is None:
        return ExtractionResult(
            status="ocr_unavailable",
            text="",
            error_message=(
                "Tesseract is installed, but no language data packs are available. "
                "Please install language data (e.g. eng/hin) or enter details manually."
            ),
        )
    try:
        import pytesseract
    except ImportError:
        return ExtractionResult(
            status="ocr_unavailable",
            text="",
            error_message=(
                "PDF contains no embedded text and pytesseract is not installed; "
                "please enter the details manually."
            ),
        )

    timeout = get_ocr_timeout_seconds()
    ocr_chunks: list[str] = []
    try:
        for idx in range(min(page_count, DEFAULT_MAX_PDF_PAGES)):
            page = doc[idx]  # type: ignore[index]
            bitmap = page.render(scale=2.0)
            pil_img = bitmap.to_pil()
            page_text = pytesseract.image_to_string(pil_img, lang=lang, timeout=timeout).strip()
            if page_text:
                ocr_chunks.append(f"[Page {idx + 1}]\n{page_text}")
    except Exception:
        return ExtractionResult(
            status="failed",
            text="",
            error_message="Scanned PDF OCR failed or timed out.",
        )

    combined = "\n\n".join(ocr_chunks).strip()
    if not combined:
        return ExtractionResult(
            status="empty",
            text="",
            error_message="Scanned PDF OCR completed but found no readable text.",
        )
    return ExtractionResult(status="processed", text=combined)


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

    lang = select_ocr_language(get_tesseract_capabilities())
    if lang is None:
        return ExtractionResult(
            status="ocr_unavailable",
            text="",
            error_message=(
                "Tesseract is installed, but no language data packs are available. "
                "Please install language data (e.g. eng/hin) or enter details manually."
            ),
        )

    try:
        import pytesseract
        from PIL import Image

        with Image.open(path) as img:
            text = pytesseract.image_to_string(img, lang=lang, timeout=get_ocr_timeout_seconds()).strip()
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
