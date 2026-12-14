"""Document text extraction service for PDF, DOCX, TXT, MD, and RTF files."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any

from docx import Document
from pypdf import PdfReader
from striprtf.striprtf import rtf_to_text

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".rtf"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


class FileParseError(ValueError):
    """Raised when an uploaded file cannot be parsed or is unsupported."""


def _decode_bytes(raw: bytes) -> str:
    """Decode raw bytes using UTF-8 with graceful fallbacks."""
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _normalize_whitespace(text: str) -> str:
    """Normalize line endings and collapse excessive blank lines."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_pdf(raw: bytes) -> str:
    reader = PdfReader(io.BytesIO(raw))
    pages: list[str] = []
    for page in reader.pages:
        extracted = page.extract_text() or ""
        if extracted.strip():
            pages.append(extracted.strip())
    return "\n\n".join(pages)


def _extract_docx(raw: bytes) -> str:
    doc = Document(io.BytesIO(raw))
    blocks: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            blocks.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                blocks.append(" | ".join(cells))
    return "\n\n".join(blocks)


def _extract_rtf(raw: bytes) -> str:
    decoded = _decode_bytes(raw)
    return rtf_to_text(decoded)


def _extract_markdown(raw: bytes) -> str:
    text = _decode_bytes(raw)
    # Strip fenced code markers and HTML comments while preserving prose
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[*_`~]{1,3}", "", text)
    return text


def extract_text_from_bytes(filename: str, raw: bytes) -> dict[str, Any]:
    """Extract clean text and metadata from an uploaded document."""
    if not filename:
        raise FileParseError("Filename is missing.")

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise FileParseError(f"Unsupported file type '{ext}'. Supported formats: {supported}.")

    if not raw:
        raise FileParseError("The uploaded file is empty.")

    if len(raw) > MAX_FILE_SIZE_BYTES:
        raise FileParseError("File exceeds the 10 MB size limit.")

    try:
        if ext == ".pdf":
            text = _extract_pdf(raw)
        elif ext == ".docx":
            text = _extract_docx(raw)
        elif ext == ".rtf":
            text = _extract_rtf(raw)
        elif ext == ".md":
            text = _extract_markdown(raw)
        else:
            text = _decode_bytes(raw)
    except FileParseError:
        raise
    except Exception as exc:
        raise FileParseError(f"Could not parse {ext} file: {exc}") from exc

    cleaned = _normalize_whitespace(text)
    if not cleaned:
        raise FileParseError(
            "No readable text was found in this file. If it is a scanned PDF, please paste the text directly."
        )

    words = re.findall(r"\b\w+(?:['’-]\w+)*\b", cleaned)
    return {
        "filename": Path(filename).name,
        "file_type": ext.lstrip("."),
        "text": cleaned,
        "char_count": len(cleaned),
        "word_count": len(words),
    }
