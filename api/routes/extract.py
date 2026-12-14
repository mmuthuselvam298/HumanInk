"""Document upload & text extraction route."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from api.services.file_parser import FileParseError, extract_text_from_bytes

router = APIRouter(tags=["extract"])


@router.post("/extract")
async def extract_document(file: UploadFile = File(...)) -> dict:
    """Extract clean text from an uploaded PDF, DOCX, TXT, MD, or RTF file."""
    raw = await file.read()
    try:
        return extract_text_from_bytes(file.filename or "", raw)
    except FileParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
