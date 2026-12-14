"""AI content detection route."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.services.detector import analyze_text

router = APIRouter(tags=["detect"])


class DetectRequest(BaseModel):
    text: str = Field(..., min_length=20, max_length=50000)
    use_ai_boost: bool = Field(default=True)


@router.post("/detect")
async def detect_ai_content(payload: DetectRequest) -> dict:
    """Analyze text and return AI vs. Human percentage and sentence-level explanations."""
    return await analyze_text(payload.text, use_ai_boost=payload.use_ai_boost)
