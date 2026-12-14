"""Pure-Python stylometric AI content detection engine with optional Gemini boost."""

from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from typing import Any

import httpx

# Classic LLM phrases & transitions weighted by how strongly they signal synthetic prose
AI_CLICHES: dict[str, float] = {
    "delve into": 18.0,
    "delving into": 18.0,
    "rich tapestry": 20.0,
    "tapestry of": 16.0,
    "testament to": 15.0,
    "in today's fast-paced world": 22.0,
    "in today's digital age": 20.0,
    "in an era where": 16.0,
    "it is important to note": 16.0,
    "it's worth noting": 13.0,
    "it is worth mentioning": 14.0,
    "plays a crucial role": 16.0,
    "pivotal role": 15.0,
    "multifaceted": 15.0,
    "underscore the importance": 16.0,
    "underscores the": 12.0,
    "navigate the complexities": 18.0,
    "seamless integration": 15.0,
    "foster innovation": 15.0,
    "foster a sense of": 14.0,
    "unlock the potential": 16.0,
    "harness the power": 16.0,
    "landscape of": 11.0,
    "ever-evolving": 15.0,
    "game-changer": 12.0,
    "paradigm shift": 14.0,
    "in conclusion": 12.0,
    "to summarize": 11.0,
    "all in all": 10.0,
    "on the other hand": 8.0,
    "furthermore": 10.0,
    "moreover": 11.0,
    "additionally": 9.0,
    "consequently": 9.0,
    "nevertheless": 8.0,
    "comprehensive": 9.0,
    "streamline": 9.0,
    "leverage": 9.0,
    "elevate": 9.0,
    "robust": 8.0,
    "meticulously": 14.0,
    "intricate": 10.0,
    "serves as a": 11.0,
    "not only": 7.0,
    "but also": 7.0,
    "paramount": 13.0,
    "catalyst for": 14.0,
    "beacon of": 15.0,
    "double-edged sword": 13.0,
    "is ready!": 16.0,
    "let me know if": 16.0,
    "feel free to": 14.0,
    "happy to help": 16.0,
    "quick-reference": 14.0,
    "prompt-ready": 15.0,
    "it includes a": 12.0,
    "followed by all": 12.0,
}

FORMAL_TRANSITION_STARTERS = (
    "furthermore,",
    "moreover,",
    "additionally,",
    "consequently,",
    "in addition,",
    "in conclusion,",
    "ultimately,",
    "essentially,",
    "interestingly,",
    "notably,",
    "importantly,",
    "overall,",
    "however,",
    "therefore,",
    "thus,",
)

NOMINALIZATION_PATTERN = re.compile(
    r"\b(the\s+(?:implementation|utilization|optimization|facilitation|integration|transformation|establishment|enhancement)\s+of)\b",
    re.IGNORECASE,
)

CONTRACTION_PATTERN = re.compile(
    r"\b(?:i'm|you're|we're|they're|it's|that's|there's|here's|what's|who's|"
    r"don't|doesn't|didn't|won't|wouldn't|can't|couldn't|shouldn't|isn't|aren't|"
    r"wasn't|weren't|haven't|hasn't|hadn't|i've|you've|we've|they've|i'll|you'll|"
    r"we'll|they'll|i'd|you'd|we'd|they'd|let's)\b",
    re.IGNORECASE,
)

ABBREVIATION_RE = re.compile(
    r"\b(Mr|Mrs|Ms|Dr|Prof|Sr|Jr|St|vs|etc|e\.g|i\.e|Fig|No|Vol|Inc|Ltd|U\.S|U\.K)\.",
    re.IGNORECASE,
)
SENTENCE_SPLIT_RE = re.compile(
    r"(?<!\d)(?<=[.!?])\s*(?=[A-Z\"'“‘(\[])"
)


def split_sentences(text: str) -> list[str]:
    """Split text into clean sentences while preserving abbreviations and decimals."""
    paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    sentences: list[str] = []
    dot_token = "\u0000"
    for para in paragraphs:
        protected = ABBREVIATION_RE.sub(lambda m: m.group(1) + dot_token, para)
        parts = SENTENCE_SPLIT_RE.split(protected)
        for part in parts:
            restored = part.replace(dot_token, ".")
            cleaned = re.sub(r"\s+", " ", restored).strip()
            if cleaned:
                sentences.append(cleaned)
    return sentences


def _tokenize(text: str) -> list[str]:
    return re.findall(r"\b[a-zA-Z0-9]+(?:['’-][a-zA-Z0-9]+)*\b", text.lower())


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def _moving_ttr(tokens: list[str], window: int = 50) -> float:
    """Compute moving-average Type-Token Ratio to stay length-independent."""
    if not tokens:
        return 0.0
    if len(tokens) <= window:
        return len(set(tokens)) / len(tokens)
    ratios = []
    for i in range(0, len(tokens) - window + 1, max(1, window // 5)):
        chunk = tokens[i : i + window]
        ratios.append(len(set(chunk)) / window)
    return sum(ratios) / len(ratios)


def _shannon_entropy(tokens: list[str]) -> float:
    if not tokens:
        return 0.0
    counts = Counter(tokens)
    total = len(tokens)
    entropy = 0.0
    for count in counts.values():
        p = count / total
        entropy -= p * math.log2(p)
    return entropy


def _score_sentence(
    sentence: str,
    avg_len: float,
    len_cv: float,
    doc_contraction_rate: float,
) -> dict[str, Any]:
    """Score an individual sentence and produce human-readable stylometric reasons."""
    lower = sentence.lower()
    words = _tokenize(sentence)
    word_count = len(words)

    score = 26.0  # neutral baseline
    reasons: list[str] = []
    matched_markers: list[str] = []

    # 1. Check AI clichés & overused transitions
    cliche_boost = 0.0
    for phrase, weight in AI_CLICHES.items():
        if re.search(rf"\b{re.escape(phrase)}\b", lower):
            matched_markers.append(phrase)
            cliche_boost += weight

    if matched_markers:
        score += min(44.0, cliche_boost)
        sample = ", ".join(f"'{m}'" for m in matched_markers[:3])
        reasons.append(f"Uses common AI phrasing ({sample})")

    # 2. Formal transition starter
    if lower.startswith(FORMAL_TRANSITION_STARTERS):
        score += 12.0
        starter = lower.split(",")[0]
        reasons.append(f"Opens with a formulaic transition ('{starter}')")

    # 3. Nominalization / bureaucratic phrasing
    if NOMINALIZATION_PATTERN.search(sentence):
        score += 12.0
        reasons.append("Contains heavy nominalized phrasing typical of LLM prose")

    # 4. Balanced dual-clause AI symmetry ("not only X, but also Y" / "while X, Y")
    if ("not only" in lower and "but also" in lower) or (
        lower.startswith("while ") and "," in sentence and word_count >= 16
    ):
        score += 11.0
        reasons.append("Exhibits symmetrical, balanced clause framing")

    # 5. Sentence length & uniformity
    if 15 <= word_count <= 28 and len_cv < 0.36:
        score += 10.0
        reasons.append(f"Uniform {word_count}-word cadence matching low-burstiness text")
    elif word_count <= 7:
        score -= 10.0
        reasons.append("Short, punchy sentence adds natural human rhythm")
    elif word_count >= 35 and (";" in sentence or "—" in sentence or "(" in sentence):
        score -= 8.0

    # 6. Contractions & personal voice
    has_contraction = bool(CONTRACTION_PATTERN.search(sentence))
    if has_contraction:
        score -= 14.0
        reasons.append("Uses natural contractions")
    elif word_count >= 14 and doc_contraction_rate < 0.01:
        score += 6.0

    # 7. Personal pronouns / lived voice
    if re.search(r"\b(i|my|me|we|our|honestly|actually|weirdly|kinda|sorta)\b", lower):
        score -= 9.0

    # 8. Expressive punctuation
    if "?" in sentence or "!" in sentence or "—" in sentence or "..." in sentence:
        score -= 7.0

    # 9. Repetitive word-length uniformity in long sentences
    if word_count >= 12:
        unique_ratio = len(set(words)) / word_count
        if unique_ratio < 0.68:
            score += 8.0
            reasons.append("Repetitive local vocabulary")

    final_score = round(_clamp(score, 4.0, 98.0), 1)

    if final_score >= 65:
        label = "ai"
    elif final_score >= 38:
        label = "mixed"
    else:
        label = "human"

    if not reasons:
        if label == "ai":
            reasons.append("Smooth, predictable syntax with low stylistic variance")
        elif label == "mixed":
            reasons.append("Mix of structured phrasing and natural cadence")
        else:
            reasons.append("Natural phrasing and organic sentence rhythm")

    return {
        "text": sentence,
        "word_count": word_count,
        "ai_score": final_score,
        "label": label,
        "reasons": reasons[:3],
        "matched_markers": matched_markers[:4],
    }


async def _gemini_detect_boost(text: str) -> dict[str, Any] | None:
    """Optionally query Gemini for a semantic AI-likelihood assessment."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    )

    prompt = (
        "You are an expert forensic linguist and AI-content detector (like GPTZero / Originality.ai). "
        "Analyze the following text carefully. Look for LLM assistant patterns (e.g. 'is ready!', "
        "'let me know if you want', 'it includes a...', 'followed by...'), overly tidy structure, "
        "uniform phrasing, and synthetic polish, as well as genuine human imperfections, personal voice, "
        "and natural rhythm. Estimate the probability (0 to 100) that this text was written or generated by an AI. "
        "Respond ONLY with valid JSON: "
        '{"ai_probability": <number 0-100>, "summary": "<one concise sentence explaining why>"}.\n\n'
        f"TEXT:\n{text[:6000]}"
    )

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                endpoint,
                params={"key": api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            raw_text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            parsed = json.loads(raw_text)
            prob = float(parsed.get("ai_probability", 50.0))
            return {
                "ai_probability": _clamp(prob),
                "summary": str(parsed.get("summary", "")).strip(),
                "model": model,
            }
    except Exception:
        return None


async def analyze_text(text: str, use_ai_boost: bool = True) -> dict[str, Any]:
    """Run stylometric AI detection on input text and return full analysis."""
    cleaned = text.strip()
    sentences = split_sentences(cleaned)
    if not sentences:
        sentences = [cleaned]

    tokens = _tokenize(cleaned)
    word_count = len(tokens)
    char_count = len(cleaned)

    sentence_lengths = [len(_tokenize(s)) for s in sentences]
    avg_sent_len = sum(sentence_lengths) / max(1, len(sentence_lengths))

    if len(sentence_lengths) > 1 and avg_sent_len > 0:
        variance = sum((l - avg_sent_len) ** 2 for l in sentence_lengths) / len(sentence_lengths)
        std_dev = math.sqrt(variance)
        len_cv = std_dev / avg_sent_len
    else:
        std_dev = 0.0
        len_cv = 0.28  # neutral fallback for single-sentence input

    # Metrics
    mttr = _moving_ttr(tokens, window=50)
    entropy = _shannon_entropy(tokens)
    contraction_count = len(CONTRACTION_PATTERN.findall(cleaned))
    contraction_rate = contraction_count / max(1, word_count)

    # Burstiness score (0-100 where higher = more human-like variance)
    burstiness_human = _clamp((len_cv / 0.65) * 100.0)

    # Score each sentence
    sentence_results = [
        _score_sentence(s, avg_sent_len, len_cv, contraction_rate)
        for s in sentences
    ]

    # Weighted average of sentence scores (weighted by word count)
    total_sent_words = sum(max(1, s["word_count"]) for s in sentence_results)
    weighted_sent_ai = (
        sum(s["ai_score"] * max(1, s["word_count"]) for s in sentence_results)
        / max(1, total_sent_words)
    )

    # Document-level adjustments
    doc_adjustment = 0.0
    if len(sentences) >= 3:
        if len_cv < 0.25:
            doc_adjustment += 10.0
        elif len_cv > 0.50:
            doc_adjustment -= 10.0

    if contraction_rate >= 0.02:
        doc_adjustment -= 7.0
    elif word_count >= 80 and contraction_rate == 0:
        doc_adjustment += 6.0

    if mttr < 0.64 and word_count >= 60:
        doc_adjustment += 6.0
    elif mttr > 0.80 and word_count >= 60:
        doc_adjustment -= 5.0

    local_ai_pct = _clamp(weighted_sent_ai + doc_adjustment, 2.0, 98.0)

    # Optional Gemini boost
    gemini_result = await _gemini_detect_boost(cleaned) if use_ai_boost else None
    if gemini_result is not None:
        final_ai_pct = round(
            _clamp(0.22 * local_ai_pct + 0.78 * gemini_result["ai_probability"], 2.0, 98.0),
            1,
        )
        engine_mode = f"Hybrid (Stylometry + {gemini_result['model']})"
    else:
        final_ai_pct = round(local_ai_pct, 1)
        engine_mode = "Local Stylometric Engine"

    human_pct = round(100.0 - final_ai_pct, 1)

    if final_ai_pct >= 72:
        verdict = "Likely AI-Generated"
        verdict_code = "ai"
    elif final_ai_pct >= 45:
        verdict = "Mixed / AI-Assisted"
        verdict_code = "mixed"
    elif final_ai_pct >= 22:
        verdict = "Mostly Human"
        verdict_code = "mostly_human"
    else:
        verdict = "Likely Human-Written"
        verdict_code = "human"

    # Build top insights
    insights: list[str] = []
    if gemini_result and gemini_result.get("summary"):
        insights.append(gemini_result["summary"])

    ai_sentence_count = sum(1 for s in sentence_results if s["label"] == "ai")
    if len_cv < 0.30 and len(sentences) >= 3:
        insights.append(
            f"Low burstiness (variance {len_cv:.2f}): sentence lengths cluster tightly around {avg_sent_len:.0f} words."
        )
    elif len_cv >= 0.48 and len(sentences) >= 3:
        insights.append(
            f"High burstiness (variance {len_cv:.2f}): natural mix of short and long sentences."
        )

    all_markers = Counter(
        m for s in sentence_results for m in s["matched_markers"]
    )
    if all_markers:
        top_markers = ", ".join(f"'{k}'" for k, _ in all_markers.most_common(4))
        insights.append(f"Detected signature AI phrases: {top_markers}.")

    if contraction_count == 0 and word_count >= 50:
        insights.append("Zero contractions found — formal, uniform tone throughout.")
    elif contraction_count > 0:
        insights.append(f"Contains {contraction_count} natural contraction(s), adding conversational warmth.")

    # Reading time (~220 wpm)
    reading_minutes = max(1, round(word_count / 220)) if word_count >= 110 else 1

    return {
        "ai_percentage": final_ai_pct,
        "human_percentage": human_pct,
        "verdict": verdict,
        "verdict_code": verdict_code,
        "engine": engine_mode,
        "insights": insights[:4],
        "stats": {
            "word_count": word_count,
            "char_count": char_count,
            "sentence_count": len(sentences),
            "ai_sentence_count": ai_sentence_count,
            "avg_sentence_length": round(avg_sent_len, 1),
            "burstiness_score": round(burstiness_human, 1),
            "lexical_diversity": round(mttr * 100, 1),
            "entropy": round(entropy, 2),
            "reading_time_min": reading_minutes,
        },
        "sentences": sentence_results,
    }
