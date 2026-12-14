"""FastAPI application entry point for HumanInk (local dev & Vercel serverless)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.routes.detect import router as detect_router
from api.routes.extract import router as extract_router
from api.routes.humanize import router as humanize_router

load_dotenv()

app = FastAPI(
    title="HumanInk API",
    description="Editorial AI Content Detector & Text Humanizer",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health_check() -> dict:
    """Return service health and optional Gemini availability."""
    gemini_enabled = bool(os.getenv("GEMINI_API_KEY", "").strip())
    return {
        "status": "ok",
        "app": "HumanInk",
        "gemini_enabled": gemini_enabled,
    }


app.include_router(extract_router, prefix="/api")
app.include_router(detect_router, prefix="/api")
app.include_router(humanize_router, prefix="/api")

# Mount static frontend for local Uvicorn development
PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"
if PUBLIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(PUBLIC_DIR), html=True), name="public")
