"""Text humanization route."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.services.humanizer import humanize_text

router = APIRouter(tags=["humanize"])


class HumanizeRequest(BaseModel):
    text: str = Field(..., min_length=20, max_length=25000)
    tone: str = Field(default="natural")
    intensity: str = Field(default="balanced")
    use_ai: bool = Field(default=True)


@router.post("/humanize")
async def humanize_ai_text(payload: HumanizeRequest) -> dict:
    """Rewrite AI-generated text into natural, human-sounding prose."""
    return await humanize_text(
        text=payload.text,
        tone=payload.tone,
        intensity=payload.intensity,
        use_ai=payload.use_ai,
    )
