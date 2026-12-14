# HumanInk — AI Content Detector & Text Humanizer

**HumanInk** is a lightweight, editorial-grade web application for detecting AI-generated writing with sentence-level stylometric explanations and transforming robotic prose into natural, human-sounding text.

Built with **FastAPI**, **pure Python**, and **Vanilla HTML5 / CSS3 / ES Modules** — zero TypeScript, zero Node.js build steps, and 100% Vercel serverless-compatible.

---

## Features

- **Document & Text Input**: Paste text directly or upload `.pdf`, `.docx`, `.txt`, `.md`, or `.rtf` files (drag-and-drop supported).
- **Stylometric AI Detection Engine**:
  - Measures **Burstiness** (sentence length variance), **Lexical Diversity** (type-token ratio & hapax legomena), **Perplexity Proxy** (n-gram predictability & entropy), **AI Cliché Density** (overused LLM phrases & transitions), and **Structural Uniformity** (hedging, passive/nominalized patterns, punctuation cadence).
  - Returns an overall **AI vs. Human percentage**, verdict label, readability/stats breakdown, and **sentence-level scores with human-readable explanations**.
  - Optional **Gemini API boost** (`GEMINI_API_KEY`) blends deep semantic analysis with local stylometry.
- **Text Humanizer**:
  - Supports multiple tones (**Natural**, **Conversational**, **Academic**, **Executive**, **Storyteller**) and intensity levels (**Light**, **Balanced**, **Deep**).
  - Pure-Python multi-pass rewriter (cliché removal, sentence rhythm variation, contraction naturalization, active-voice & idiomatic smoothing) with optional **Gemini LLM humanization**.
  - Side-by-side **Diff View** & **One-Click Re-Scan** to verify the humanized score drop.
- **Editorial UI & History**:
  - Crisp, warm paper-and-ink aesthetic with animated SVG gauge, color-coded sentence heatmap, interactive tooltips, and `localStorage` scan history.

---

## Local Development

```bash
cd humanink
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: copy .env.example to .env and add your GEMINI_API_KEY
cp .env.example .env

# Run the FastAPI server
uvicorn api.index:app --reload --port 8000
```

Open [http://localhost:8000](http://localhost:8000) in your browser.

---

## Deploying to Vercel

1. Push the `humanink/` directory (or set it as the Root Directory in Vercel).
2. Optionally set `GEMINI_API_KEY` in Vercel Environment Variables.
3. Deploy — `vercel.json` routes `/api/*` to `api/index.py` and serves `public/*` as static assets.

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check and Gemini availability status |
| `POST` | `/api/extract` | Extract text from `.pdf`, `.docx`, `.txt`, `.md`, `.rtf` |
| `POST` | `/api/detect` | Analyze text and return AI/Human % + sentence explanations |
| `POST` | `/api/humanize` | Rewrite AI-like text into natural human prose |
