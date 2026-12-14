# 🖋️ HumanInk — AI Content Detector & Text Humanizer

[![MIT License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![Vanilla JS](https://img.shields.io/badge/Frontend-HTML5%20%7C%20CSS3%20%7C%20ES%20Modules-ff4d6d.svg)](#technology-stack)
[![Vercel Ready](https://img.shields.io/badge/Deploy-Vercel%20Serverless-000000.svg)](vercel.json)

A full-stack, serverless-ready **AI Content Detector and Text Humanizer** built with **FastAPI**, **pure Python stylometry**, and a **colorful Neo-Brutalist Vanilla JavaScript UI** featuring **Light & Dark modes**.

HumanInk inspects pasted text or uploaded documents (`.pdf`, `.docx`, `.txt`, `.md`, `.rtf`), computes an AI-vs-Human probability with sentence-level explanations, and rewrites robotic prose into natural, human-sounding writing — with **zero TypeScript, zero Node.js build steps**, and **no heavy ML dependencies** (`torch`/`transformers`/`spacy`), keeping it well under Vercel's 250 MB serverless limit.

---

## 🌟 Overview

Rather than acting as an opaque black box, HumanInk combines deterministic computational linguistics with a fast, joyful editorial studio:

- **Pure-Python Stylometric Engine:** Measures sentence-length burstiness, moving-window lexical diversity, Shannon entropy, AI cliché density, nominalizations, and contraction cadence.
- **Explainable Sentence Heatmap:** Highlights every sentence as **AI**, **Mixed**, or **Human** and explains *why* each sentence was flagged when clicked.
- **Multi-Pass Text Humanizer:** Strips robotic transitions, unpacks bureaucratic phrasing, restores natural contractions, and varies sentence rhythm across 5 distinct voices and 3 rewrite intensities.
- **Optional Gemini Boost:** Works 100% offline/locally out of the box, and seamlessly upgrades to hybrid semantic detection & LLM humanization when `GEMINI_API_KEY` is provided.

---

## 🚀 Major Features

### 🔍 AI Content Detection
- **Animated Semi-Circular Gauge:** Displays overall AI vs. Human probability and verdict (`Likely AI-Generated`, `Mixed / AI-Assisted`, `Mostly Human`, `Likely Human-Written`).
- **Stylometric Telemetry Strip:** Real-time breakdown of **Burstiness**, **Vocab Richness (Moving TTR)**, **Average Sentence Length**, and **Flagged Sentences**.
- **Interactive Sentence Inspector:** Click any highlighted sentence in the heatmap to view its exact AI score, word count, and specific linguistic triggers.

### ✨ Text Humanizer Studio
- **5 Voice & Tone Modes:** `Natural`, `Conversational`, `Academic`, `Executive`, and `Storyteller`.
- **3 Rewrite Intensities:** `Light`, `Balanced`, and `Deep`.
- **Before vs. After Score Tracking:** Automatically compares the AI probability before and after rewriting and displays the net reduction delta.
- **Word-Level Diff View:** Toggle between **Clean** output and an **LCS Word Diff** highlighting added and removed phrasing.
- **One-Click Actions:** Copy result to clipboard, download as `.txt`, or **Re-Scan in Detector** to verify the score drop.

### 📄 Document Upload & Workspace Ergonomics
- **Drag-and-Drop Extraction:** Parses `.pdf` (`pypdf`), `.docx` (`python-docx`), `.rtf` (`striprtf`), `.md`, and `.txt` files up to 10 MB.
- **Colorful Neo-Brutalism UI + Light/Dark Mode:** Thick borders, hard offset shadows, high-contrast color blocks, and a persistent Light/Dark theme toggle.
- **Local Scan History:** Slide-over drawer backed by `localStorage` storing up to 15 recent scans for instant restoration.

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Backend** | Python 3.11+, FastAPI, Uvicorn | Async REST API & local static file serving |
| **Validation** | Pydantic v2 | Request/response schema validation |
| **File Parsing** | `pypdf`, `python-docx`, `striprtf` | Pure-Python extraction for PDF, DOCX, RTF, MD, TXT |
| **Optional AI** | `httpx` + Gemini REST API | Optional hybrid semantic detection & LLM rewriting |
| **Frontend** | HTML5, CSS3, Vanilla JS (ES Modules) | Zero-build Neo-Brutalist UI with Light & Dark themes |
| **Deployment** | Vercel (`@vercel/python` + `@vercel/static`) | Serverless API + static edge delivery |

---

## 🏗️ Architecture & Design

HumanInk follows a clean separation between HTTP routing, domain services, and modular client-side ES modules:

- **API Routes (`api/routes/`):** Thin FastAPI routers (`extract.py`, `detect.py`, `humanize.py`) handling multipart uploads, Pydantic validation, and HTTP error mapping.
- **Core Services (`api/services/`):**
  - `file_parser.py`: Encoding-safe text extraction and whitespace normalization.
  - `detector.py`: Abbreviation-aware sentence splitter, stylometric feature extractor, sentence scorer, and optional Gemini blender.
  - `humanizer.py`: Deterministic multi-pass phrase/rhythm rewriter and optional Gemini prompt pipeline.
- **Frontend Modules (`public/js/`):**
  - `app.js`: Application state, theme persistence, sample loaders, and event wiring.
  - `api.js`: Fetch wrappers for `/api/*` endpoints.
  - `ui.js`: SVG gauge renderer, sentence heatmap/inspector, LCS word diff, and toasts.
  - `history.js`: `localStorage` recent scans manager.

---

## 🎯 Stylometric Detection Methodology

> **Note:** In local mode, HumanInk does not rely on heavy neural weights. It uses deterministic stylometric heuristics calibrated against common LLM writing signatures.

1. **Burstiness (Sentence Length Variance):**
   $$\text{CV} = \frac{\sigma_{\text{len}}}{\mu_{\text{len}}}, \qquad \text{Burstiness} = \min\left(100, \frac{\text{CV}}{0.65} \times 100\right)$$
   Uniform sentence lengths ($\text{CV} < 0.30$) indicate synthetic pacing; high variance indicates natural human rhythm.

2. **Moving-Window Type-Token Ratio (TTR):**
   Evaluates vocabulary richness over sliding 50-word windows so long documents are not unfairly penalized.

3. **Sentence-Level Scoring & Weighted Aggregation:**
   Each sentence starts from a neutral baseline and is adjusted for weighted AI clichés, formulaic transition starters, nominalizations, symmetrical clause framing, contractions, and expressive punctuation. Document AI percentage is the word-weighted average plus document-level burstiness, contraction-rate, and TTR adjustments.

4. **Optional Hybrid Gemini Blending:**
   When `GEMINI_API_KEY` is configured:
   $$\text{AI}_{\text{final}} = 0.55 \cdot \text{AI}_{\text{local}} + 0.45 \cdot \text{AI}_{\text{Gemini}}$$

---

## 📡 API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health check and Gemini boost availability |
| `POST` | `/api/extract` | Multipart file upload (`.pdf`, `.docx`, `.txt`, `.md`, `.rtf`) → extracted text & word count |
| `POST` | `/api/detect` | JSON `{ text, use_ai_boost }` → AI/Human %, verdict, telemetry, insights, and sentence scores |
| `POST` | `/api/humanize` | JSON `{ text, tone, intensity, use_ai }` → rewritten text, change notes, and before/after AI % |

---

## ⚙️ Installation & Running Locally

### Prerequisites
- **Python 3.11+**
- **Git**

### Setup

```bash
# Clone the repository
git clone https://github.com/mmuthuselvam298/HumanInk.git
cd HumanInk

# Create virtual environment and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Optional: enable Gemini boost
cp .env.example .env
# Add your GEMINI_API_KEY in .env if desired

# Start the FastAPI server
uvicorn api.index:app --reload --port 8000
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser (or **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)** for interactive Swagger docs).

### Deploying to Vercel
1. Import `mmuthuselvam298/HumanInk` in the Vercel dashboard.
2. *(Optional)* Add `GEMINI_API_KEY` under **Project Settings → Environment Variables**.
3. Deploy — `vercel.json` automatically routes `/api/*` to `api/index.py` and serves `public/*` as static assets.

---

## 🧪 Verification

End-to-end verification using FastAPI's `TestClient` validates:
- `/api/health` and static asset serving (`/`, `/css/styles.css`, `/js/app.js`, `/js/ui.js`)
- `/api/extract` across `.txt`, `.md`, `.rtf`, `.docx` payloads and `400` rejection for unsupported file types
- `/api/detect` differentiation between AI-generated prose and human-written prose with sentence-level reasons
- `/api/humanize` score reduction and diff generation

---

## 📁 Project Structure

```text
humanink/
├── api/
│   ├── __init__.py
│   ├── index.py              # FastAPI entry point + static mounting for local dev
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── extract.py        # POST /api/extract
│   │   ├── detect.py         # POST /api/detect
│   │   └── humanize.py       # POST /api/humanize
│   └── services/
│       ├── __init__.py
│       ├── file_parser.py    # PDF, DOCX, TXT, MD, RTF text extraction
│       ├── detector.py       # Stylometric AI detector + optional Gemini boost
│       └── humanizer.py      # Pure-Python humanizer + optional Gemini LLM rewrite
├── public/
│   ├── index.html            # Main application shell
│   ├── css/
│   │   └── styles.css        # Neo-Brutalism design system (Light & Dark modes)
│   └── js/
│       ├── app.js            # State controller, theme manager & event wiring
│       ├── api.js            # Fetch wrappers for /api/*
│       ├── ui.js             # SVG gauge, sentence heatmap, LCS word diff, toasts
│       └── history.js        # localStorage recent scans manager
├── requirements.txt
├── vercel.json
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

---

## 🔮 Future Improvements

- **Batch Document Comparison:** Upload multiple drafts and compare AI-score trajectories side by side.
- **Exportable PDF/JSON Reports:** Download formatted forensic stylometry reports for educators and editors.
- **Custom Cliché Dictionaries:** Allow users to define domain-specific banned phrases in the Humanizer Studio.

---

## 💡 Learning Outcomes

- **Serverless-First Python Architecture:** Designing an NLP/stylometry pipeline that stays fast and lightweight without heavy ML runtimes.
- **Zero-Build Modern Frontend:** Building a responsive, themeable Neo-Brutalist web app using native ES Modules, CSS custom properties, and SVG animations.
- **Explainable Heuristics:** Translating statistical text properties (burstiness, entropy, TTR) into actionable, sentence-level user feedback.

---

## 👤 Author

**Muthuselvam**
- GitHub: [@mmuthuselvam298](https://github.com/mmuthuselvam298)
- LinkedIn: [Muthuselvam M](https://www.linkedin.com/in/muthuselvam-m/)

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
