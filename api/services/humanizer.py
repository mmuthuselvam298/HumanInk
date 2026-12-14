"""Pure-Python text humanizer with optional Gemini LLM rewriting."""

from __future__ import annotations

import os
import re
from typing import Any

import httpx

from api.services.detector import analyze_text, split_sentences

VALID_TONES = {"natural", "conversational", "academic", "executive", "storyteller"}
VALID_INTENSITIES = {"light", "balanced", "deep"}

# Ordered phrase replacements (regex pattern -> replacement)
WORDY_TO_DIRECT: list[tuple[str, str]] = [
    (r"\bin today's fast-paced world,?\s*", "These days, "),
    (r"\bin today's digital age,?\s*", "Right now, "),
    (r"\bin an era where\b", "at a time when"),
    (r"\bit is important to note that\b", "worth keeping in mind:"),
    (r"\bit is worth noting that\b", "notably,"),
    (r"\bit's worth noting that\b", "notably,"),
    (r"\bit is worth mentioning that\b", "also,"),
    (r"\bdue to the fact that\b", "because"),
    (r"\bin order to\b", "to"),
    (r"\bat this point in time\b", "right now"),
    (r"\ba significant number of\b", "many"),
    (r"\bthe vast majority of\b", "most"),
    (r"\bis capable of\b", "can"),
    (r"\bhas the ability to\b", "can"),
    (r"\bthe implementation of\b", "implementing"),
    (r"\bthe utilization of\b", "using"),
    (r"\bthe optimization of\b", "optimizing"),
    (r"\bthe facilitation of\b", "helping"),
    (r"\bthe enhancement of\b", "improving"),
    (r"\bdelve into\b", "explore"),
    (r"\bdelving into\b", "exploring"),
    (r"\bdelves into\b", "explores"),
    (r"\bnavigate the complexities of\b", "work through"),
    (r"\bunlock the potential of\b", "get more out of"),
    (r"\bharness the power of\b", "use"),
    (r"\bplays a crucial role in\b", "matters a lot for"),
    (r"\bplays a pivotal role in\b", "is central to"),
    (r"\bunderscore the importance of\b", "show why we need"),
    (r"\bunderscores the\b", "highlights the"),
    (r"\bserves as a testament to\b", "shows"),
    (r"\btestament to\b", "proof of"),
    (r"\brich tapestry of\b", "mix of"),
    (r"\btapestry of\b", "blend of"),
    (r"\bseamless integration\b", "smooth fit"),
    (r"\bfoster innovation\b", "spark new ideas"),
    (r"\bfoster a sense of\b", "build"),
    (r"\bever-evolving\b", "fast-changing"),
    (r"\bparadigm shift\b", "major shift"),
    (r"\bgame-changer\b", "turning point"),
    (r"\bmultifaceted\b", "layered"),
    (r"\bcomprehensive\b", "thorough"),
    (r"\bmeticulously\b", "carefully"),
    (r"\bparamount\b", "essential"),
    (r"\butilize\b", "use"),
    (r"\butilizes\b", "uses"),
    (r"\butilizing\b", "using"),
    (r"\bleverage\b", "use"),
    (r"\bleverages\b", "uses"),
    (r"\bleveraging\b", "using"),
    (r"\belevate\b", "improve"),
    (r"\brobust\b", "solid"),
    (r"\bintricate\b", "detailed"),
    (r"\bserves as a\b", "works as a"),
]

TRANSITION_REPLACEMENTS: dict[str, list[tuple[str, str]]] = {
    "academic": [
        (r"^Furthermore,\s*", "Beyond that, "),
        (r"^Moreover,\s*", "In addition, "),
        (r"^Additionally,\s*", "Along the same lines, "),
        (r"^Consequently,\s*", "As a result, "),
        (r"^In conclusion,\s*", "Taken together, "),
        (r"^To summarize,\s*", "In short, "),
    ],
    "executive": [
        (r"^Furthermore,\s*", "On top of that, "),
        (r"^Moreover,\s*", "Just as important, "),
        (r"^Additionally,\s*", "Also, "),
        (r"^Consequently,\s*", "As a result, "),
        (r"^In conclusion,\s*", "The bottom line: "),
        (r"^To summarize,\s*", "In short, "),
    ],
    "default": [
        (r"^Furthermore,\s*", "On top of that, "),
        (r"^Moreover,\s*", "Plus, "),
        (r"^Additionally,\s*", "Also, "),
        (r"^Consequently,\s*", "So, "),
        (r"^Nevertheless,\s*", "Still, "),
        (r"^In conclusion,\s*", "At the end of the day, "),
        (r"^To summarize,\s*", "All told, "),
        (r"^All in all,\s*", "Overall, "),
    ],
}

CONTRACTION_MAP: list[tuple[str, str]] = [
    (r"\bdo not\b", "don't"),
    (r"\bdoes not\b", "doesn't"),
    (r"\bdid not\b", "didn't"),
    (r"\bcannot\b", "can't"),
    (r"\bcan not\b", "can't"),
    (r"\bcould not\b", "couldn't"),
    (r"\bwould not\b", "wouldn't"),
    (r"\bshould not\b", "shouldn't"),
    (r"\bwill not\b", "won't"),
    (r"\bis not\b", "isn't"),
    (r"\bare not\b", "aren't"),
    (r"\bwas not\b", "wasn't"),
    (r"\bwere not\b", "weren't"),
    (r"\bhave not\b", "haven't"),
    (r"\bhas not\b", "hasn't"),
    (r"\bhad not\b", "hadn't"),
    (r"\bit is\b", "it's"),
    (r"\bthat is\b", "that's"),
    (r"\bthere is\b", "there's"),
    (r"\bwe are\b", "we're"),
    (r"\bthey are\b", "they're"),
    (r"\byou are\b", "you're"),
    (r"\bwe have\b", "we've"),
    (r"\bthey have\b", "they've"),
]


def _preserve_case_sub(pattern: str, repl: str, text: str) -> str:
    """Regex substitute while preserving initial capitalization of the match."""
    def _replace(match: re.Match[str]) -> str:
        matched = match.group(0)
        if matched and matched[0].isupper() and repl and repl[0].islower():
            return repl[0].upper() + repl[1:]
        return repl

    return re.sub(pattern, _replace, text, flags=re.IGNORECASE)


def _apply_contractions(text: str) -> str:
    result = text
    for pattern, repl in CONTRACTION_MAP:
        result = _preserve_case_sub(pattern, repl, result)
    return result


def _vary_sentence_rhythm(sentences: list[str], intensity: str, tone: str) -> list[str]:
    """Break up overly uniform compound sentences to increase natural burstiness."""
    if intensity == "light":
        return sentences

    output: list[str] = []
    for idx, sent in enumerate(sentences):
        words = sent.split()
        # Split long uniform ", and " or ", which " clauses into two punchier sentences
        if len(words) >= 22 and ", and " in sent:
            left, right = sent.split(", and ", 1)
            if len(left.split()) >= 8 and len(right.split()) >= 7:
                right_clean = right.strip()
                if right_clean and right_clean[0].islower():
                    right_clean = right_clean[0].upper() + right_clean[1:]
                output.append(left.strip() + ".")
                prefix = "And " if tone in {"conversational", "storyteller"} and idx % 2 == 0 else ""
                if prefix and right_clean[0].isupper():
                    right_clean = right_clean[0].lower() + right_clean[1:]
                output.append(f"{prefix}{right_clean}")
                continue

        # In deep mode, convert ", which " non-restrictive clauses into an em-dash aside occasionally
        if intensity == "deep" and len(words) >= 20 and ", which " in sent and idx % 2 == 1:
            parts = sent.split(", which ", 1)
            if len(parts[0].split()) >= 6 and len(parts[1].split()) >= 6:
                output.append(f"{parts[0].strip()} — which {parts[1].strip()}")
                continue

        output.append(sent)
    return output


def _humanize_local(text: str, tone: str, intensity: str) -> tuple[str, list[str]]:
    """Run deterministic multi-pass humanization in pure Python."""
    changes: list[str] = []
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text.strip()) if p.strip()]
    rewritten_paragraphs: list[str] = []

    transitions = TRANSITION_REPLACEMENTS.get(tone, TRANSITION_REPLACEMENTS["default"])
    cliche_hits = 0
    contraction_hits = 0

    for para in paragraphs:
        sentences = split_sentences(para)
        processed_sentences: list[str] = []

        for sent in sentences:
            updated = sent

            # Pass 1: Replace AI clichés & wordy constructions
            for pattern, repl in WORDY_TO_DIRECT:
                new_val = _preserve_case_sub(pattern, repl, updated)
                if new_val != updated:
                    cliche_hits += 1
                    updated = new_val

            # Pass 2: Smooth formulaic transition starters
            for pattern, repl in transitions:
                new_val = re.sub(pattern, repl, updated, flags=re.IGNORECASE)
                if new_val != updated:
                    cliche_hits += 1
                    updated = new_val

            # Pass 3: Soften "not only X, but also Y"
            updated = re.sub(
                r"\bnot only\s+(.+?),\s+but also\s+(.+)",
                r"\1 — and \2",
                updated,
                flags=re.IGNORECASE,
            )

            # Pass 4: Natural contractions (skip for strict academic + light)
            if not (tone == "academic" and intensity == "light"):
                contracted = _apply_contractions(updated)
                if contracted != updated:
                    contraction_hits += 1
                    updated = contracted

            # Clean up spacing around punctuation
            updated = re.sub(r"\s{2,}", " ", updated).strip()
            updated = re.sub(r"\s+([,.!?;:])", r"\1", updated)
            if updated and updated[0].islower():
                updated = updated[0].upper() + updated[1:]

            processed_sentences.append(updated)

        # Pass 5: Sentence rhythm & burstiness variation
        varied = _vary_sentence_rhythm(processed_sentences, intensity=intensity, tone=tone)
        if len(varied) != len(processed_sentences):
            changes.append("Varied sentence lengths to increase natural burstiness")

        rewritten_paragraphs.append(" ".join(varied))

    if cliche_hits > 0:
        changes.append(f"Replaced {cliche_hits} robotic phrase(s) with direct wording")
    if contraction_hits > 0:
        changes.append("Introduced natural contractions for smoother cadence")
    if not changes:
        changes.append(f"Refined flow and phrasing in a {tone} voice")

    return "\n\n".join(rewritten_paragraphs), changes


async def _gemini_humanize(text: str, tone: str, intensity: str) -> str | None:
    """Optionally use Gemini to perform a deep, meaning-preserving human rewrite."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    )

    tone_guide = {
        "natural": "clear, grounded, everyday human prose",
        "conversational": "warm, relatable, spoken-like clarity with natural contractions",
        "academic": "scholarly yet crisp and readable, avoiding inflated jargon",
        "executive": "concise, confident, direct business prose",
        "storyteller": "vivid, engaging, rhythmic prose with concrete phrasing",
    }.get(tone, "natural human prose")

    intensity_guide = {
        "light": "Make minimal edits — only fix robotic transitions and stiff phrasing.",
        "balanced": "Rewrite stiff sentences, vary sentence length, and remove AI clichés while keeping the original structure.",
        "deep": "Thoroughly recast the prose into authentic human cadence with varied sentence lengths and fresh phrasing.",
    }.get(intensity, "balanced")

    prompt = (
        "Rewrite the following text so it reads like it was written by a thoughtful human, "
        "not an AI language model.\n"
        f"- Target tone: {tone_guide}\n"
        f"- Edit intensity: {intensity_guide}\n"
        "- Rules: Preserve all facts, numbers, and core meaning. Never use AI clichés "
        "(like 'delve', 'tapestry', 'testament', 'multifaceted', 'moreover', 'furthermore', "
        "'in conclusion', 'crucial role'). Mix short and medium-long sentences naturally. "
        "Return ONLY the rewritten text, with no preamble or quotes.\n\n"
        f"TEXT:\n{text[:7000]}"
    )

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.75},
    }

    try:
        async with httpx.AsyncClient(timeout=18.0) as client:
            resp = await client.post(
                endpoint,
                params={"key": api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            rewritten = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
            )
            return rewritten if rewritten else None
    except Exception:
        return None


async def humanize_text(
    text: str,
    tone: str = "natural",
    intensity: str = "balanced",
    use_ai: bool = True,
) -> dict[str, Any]:
    """Humanize AI-generated text and return before/after metrics."""
    clean_tone = tone.lower().strip()
    if clean_tone not in VALID_TONES:
        clean_tone = "natural"

    clean_intensity = intensity.lower().strip()
    if clean_intensity not in VALID_INTENSITIES:
        clean_intensity = "balanced"

    before_analysis = await analyze_text(text, use_ai_boost=False)

    gemini_output = (
        await _gemini_humanize(text, clean_tone, clean_intensity) if use_ai else None
    )

    if gemini_output:
        humanized = gemini_output
        engine_used = f"Gemini + Stylometric Polish ({clean_tone})"
        notes = [
            f"Rewritten in {clean_tone} tone ({clean_intensity} intensity)",
            "Eliminated synthetic transitions and varied sentence rhythm",
        ]
    else:
        humanized, notes = _humanize_local(text, clean_tone, clean_intensity)
        engine_used = f"Local Stylometric Humanizer ({clean_tone})"

    after_analysis = await analyze_text(humanized, use_ai_boost=False)

    return {
        "original_text": text.strip(),
        "humanized_text": humanized,
        "tone": clean_tone,
        "intensity": clean_intensity,
        "engine": engine_used,
        "changes": notes,
        "before_ai_percentage": before_analysis["ai_percentage"],
        "after_ai_percentage": after_analysis["ai_percentage"],
        "improvement_delta": round(
            before_analysis["ai_percentage"] - after_analysis["ai_percentage"], 1
        ),
    }
