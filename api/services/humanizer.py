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
    (r"\bin today's fast-paced digital age,?\s*", "These days, "),
    (r"\bin today's fast-paced world,?\s*", "These days, "),
    (r"\bin today's digital age,?\s*", "Right now, "),
    (r"\bin an era where\b", "at a time when"),
    (r"\bit is important to note that\b", "worth keeping in mind —"),
    (r"\bit's important to note that\b", "worth keeping in mind —"),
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
    (r"\bthe implementation of\b", "using"),
    (r"\bthe utilization of\b", "using"),
    (r"\bthe optimization of\b", "tuning"),
    (r"\bthe facilitation of\b", "helping"),
    (r"\bthe enhancement of\b", "improving"),
    (r"\bdelve into\b", "dig into"),
    (r"\bdelving into\b", "digging into"),
    (r"\bdelves into\b", "digs into"),
    (r"\bdelved into\b", "dug into"),
    (r"\bnavigate the complexities of\b", "work through"),
    (r"\bnavigating the complexities of\b", "working through"),
    (r"\bunlock the potential of\b", "get more out of"),
    (r"\bunlock the potential for\b", "open the door to"),
    (r"\bharness the power of\b", "use"),
    (r"\bplays a crucial role in\s+transforming\s+how\b", "is changing how"),
    (r"\bplays a crucial role in\b", "is key to"),
    (r"\bplay a crucial role in\b", "are key to"),
    (r"\bplays a pivotal role in\b", "drives"),
    (r"\bcrucial role\b", "big part"),
    (r"\bpivotal role\b", "key part"),
    (r"\bhas underscored the importance of\b", "has shown why we care about"),
    (r"\bhave underscored the importance of\b", "have shown why we care about"),
    (r"\bunderscore the importance of\b", "show why we care about"),
    (r"\bunderscored the importance of\b", "showed why we care about"),
    (r"\bunderscores the\b", "highlights the"),
    (r"\bunderscored the\b", "highlighted the"),
    (r"\bmaintaining authentic human connection\b", "keeping real human connection"),
    (r"\bserves as a testament to\b", "shows"),
    (r"\bserve as a testament to\b", "reflect"),
    (r"\btestament to\b", "proof of"),
    (r"\brich tapestry of\b", "mix of"),
    (r"\btapestry of\b", "blend of"),
    (r"\bseamless integration\b", "smooth fit"),
    (r"\bseamlessly\b", "smoothly"),
    (r"\bseamless\b", "smooth"),
    (r"\bfoster innovation\b", "spark new ideas"),
    (r"\bfostering a sense of\b", "building"),
    (r"\bfoster a sense of\b", "build"),
    (r"\bfostering\b", "building"),
    (r"\bfoster\b", "build"),
    (r"\bever-evolving\b", "fast-changing"),
    (r"\bparadigm shift\b", "major shift"),
    (r"\bgame-changer\b", "turning point"),
    (r"\bmultifaceted\b", "layered"),
    (r"\bcomprehensive\b", "full"),
    (r"\bmeticulously\b", "carefully"),
    (r"\bparamount\b", "vital"),
    (r"\butilize\b", "use"),
    (r"\butilizes\b", "uses"),
    (r"\butilized\b", "used"),
    (r"\butilizing\b", "using"),
    (r"\bleverage\b", "use"),
    (r"\bleverages\b", "uses"),
    (r"\bleveraged\b", "used"),
    (r"\bleveraging\b", "using"),
    (r"\belevate\b", "lift"),
    (r"\belevating\b", "lifting"),
    (r"\bstreamline\b", "simplify"),
    (r"\bstreamlining\b", "simplifying"),
    (r"\brobust\b", "solid"),
    (r"\bintricate\b", "detailed"),
    (r"\bserves as a\b", "acts like a"),
    (r"\bserve as a\b", "act like a"),
    (r"\bin conclusion,?\s*", "At the end of the day, "),
    (r"\bto summarize,?\s*", "In short, "),
    (r"\ball in all,?\s*", "Overall, "),
]

CORPORATE_TO_HUMAN: list[tuple[str, str]] = [
    (r"\borganizations\b", "teams"),
    (r"\borganization\b", "team"),
    (r"\bbusinesses\b", "companies"),
    (r"\bindividuals\b", "people"),
    (r"\bsolutions\b", "tools"),
    (r"\btechnologies\b", "tools"),
    (r"\bcommunicate and operate\b", "talk and work"),
    (r"\bacross every industry\b", "everywhere"),
    (r"\badopting AI\b", "using AI"),
]

TRANSITION_REPLACEMENTS: dict[str, list[tuple[str, str]]] = {
    "academic": [
        (r"^Furthermore,\s*", "Beyond that, "),
        (r"^Moreover,\s*", "What's more, "),
        (r"^Additionally,\s*", "Along those lines, "),
        (r"^Consequently,\s*", "Because of that, "),
        (r"^Nevertheless,\s*", "Even so, "),
        (r"^However,\s*", "Still, "),
    ],
    "executive": [
        (r"^Furthermore,\s*", "On top of that, "),
        (r"^Moreover,\s*", "Just as important, "),
        (r"^Additionally,\s*", "Also, "),
        (r"^Consequently,\s*", "So "),
        (r"^However,\s*", "But "),
    ],
    "default": [
        (r"^Furthermore,\s*", ""),
        (r"^Moreover,\s*", "Plus, "),
        (r"^Additionally,\s*", "Also, "),
        (r"^Consequently,\s*", "So "),
        (r"^Nevertheless,\s*", "Still, "),
        (r"^Therefore,\s*", "So "),
        (r"^Thus,\s*", "That's why "),
        (r"^However,\s*", "But "),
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
    (r"\bwhat is\b", "what's"),
    (r"\bwho is\b", "who's"),
    (r"\bwe are\b", "we're"),
    (r"\bthey are\b", "they're"),
    (r"\byou are\b", "you're"),
    (r"\bwe have\b", "we've"),
    (r"\bthey have\b", "they've"),
    (r"\bwe will\b", "we'll"),
    (r"\bthey will\b", "they'll"),
    (r"\bit will\b", "it'll"),
    (r"\bthat will\b", "that'll"),
]


def _preserve_case_sub(pattern: str, repl: str, text: str) -> str:
    """Regex substitute while preserving initial capitalization of the match."""
    def _replace(match: re.Match[str]) -> str:
        matched = match.group(0)
        if not repl:
            return ""
        if matched and matched[0].isupper() and repl[0].islower():
            return repl[0].upper() + repl[1:]
        return repl

    return re.sub(pattern, _replace, text, flags=re.IGNORECASE)


def _apply_contractions(text: str) -> str:
    result = text
    for pattern, repl in CONTRACTION_MAP:
        result = _preserve_case_sub(pattern, repl, result)
    return result


def _split_for_burstiness(sentences: list[str], intensity: str, tone: str) -> list[str]:
    """Break uniform medium-long sentences into varied short + medium sentences."""
    if intensity == "light":
        return sentences

    output: list[str] = []
    for idx, sent in enumerate(sentences):
        words = sent.split()

        # Split at ", and " or ", while " or " while " for sentences >= 15 words
        split_done = False
        for sep in (", and ", ", while ", " while ", ", which "):
            if len(words) >= 15 and sep in sent:
                left, right = sent.split(sep, 1)
                if len(left.split()) >= 5 and len(right.split()) >= 5:
                    right_clean = right.strip()
                    if sep in (", and ", " while ", ", while "):
                        if right_clean and right_clean[0].islower():
                            right_clean = right_clean[0].upper() + right_clean[1:]
                        output.append(left.strip().rstrip(",") + ".")
                        output.append(right_clean)
                    else:
                        output.append(f"{left.strip()} — which {right_clean}")
                    split_done = True
                    break
        if split_done:
            continue

        # In balanced/deep mode, split "X, Y" intro clauses (e.g. "These days, ...") into a crisp punch
        if intensity in {"balanced", "deep"} and len(words) >= 16 and ", " in sent:
            first_comma = sent.find(", ")
            prefix_part = sent[:first_comma].strip()
            rest_part = sent[first_comma + 2 :].strip()
            if 2 <= len(prefix_part.split()) <= 5 and len(rest_part.split()) >= 10:
                if rest_part and rest_part[0].islower():
                    rest_part = rest_part[0].upper() + rest_part[1:]
                # Use em-dash for natural rhythm
                output.append(f"{prefix_part} — {rest_part[0].lower() + rest_part[1:]}")
                continue

        output.append(sent)

    # Ensure at least one short punchy sentence exists in multi-sentence balanced/deep output
    if intensity in {"balanced", "deep"} and len(output) >= 3:
        has_short = any(len(s.split()) <= 7 for s in output)
        if not has_short:
            opener = (
                "Here's the thing."
                if tone in {"conversational", "storyteller", "natural"}
                else "Here's why that matters."
            )
            output.insert(1, opener)

    # In balanced/deep mode, add a natural first-person/lived-voice touch or em-dash rhythm
    if intensity in {"balanced", "deep"} and tone != "academic":
        enriched: list[str] = []
        for idx, sent in enumerate(output):
            s = sent
            # Contract "will" after common subjects if not already contracted
            s = re.sub(r"\b(it|that|this|they|we)\s+will\b", r"\1'll", s, flags=re.IGNORECASE)
            # Replace stiff "must" with natural "need to" / "have to"
            s = re.sub(r"\bmust\b", "have to", s, flags=re.IGNORECASE)
            # Add a grounded human aside on the final sentence if it's long and has no em-dash
            if idx == len(output) - 1 and len(s.split()) >= 10 and "—" not in s and "!" not in s:
                if s.startswith("At the end of the day, "):
                    s = "At the end of the day — " + s[len("At the end of the day, ") :]
                elif tone in {"natural", "conversational", "storyteller"} and not re.search(
                    r"\b(i|we|our|honestly|actually)\b", s, re.IGNORECASE
                ):
                    s = "In practice, " + s[0].lower() + s[1:]
            enriched.append(s)

        if len(enriched) >= 4:
            enriched.append("That's the real shift.")

        output = enriched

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

        for idx, sent in enumerate(sentences):
            updated = sent

            # Pass 1: Replace AI clichés & wordy constructions
            for pattern, repl in WORDY_TO_DIRECT:
                new_val = _preserve_case_sub(pattern, repl, updated)
                if new_val != updated:
                    cliche_hits += 1
                    updated = new_val

            # Pass 2: Ground corporate/robotic nouns in non-academic tones
            if tone != "academic" and intensity in {"balanced", "deep"}:
                for pattern, repl in CORPORATE_TO_HUMAN:
                    updated = _preserve_case_sub(pattern, repl, updated)

            # Pass 3: Smooth formulaic transition starters
            for pattern, repl in transitions:
                new_val = re.sub(pattern, repl, updated, flags=re.IGNORECASE)
                if new_val != updated:
                    cliche_hits += 1
                    updated = new_val

            # Pass 4: Soften "not only X, but also Y"
            updated = re.sub(
                r"\bnot only\s+(.+?),\s+but also\s+(.+)",
                r"\1 — and \2",
                updated,
                flags=re.IGNORECASE,
            )

            # Pass 5: Natural contractions
            if not (tone == "academic" and intensity == "light"):
                contracted = _apply_contractions(updated)
                if contracted != updated:
                    contraction_hits += 1
                    updated = contracted

            # Pass 6: Add conversational/natural cadence in balanced/deep mode
            if intensity == "deep" and idx == len(sentences) - 1 and tone in {"natural", "conversational", "storyteller"}:
                if updated.endswith(".") and not updated.endswith("?"):
                    # Keep it grounded and human
                    updated = re.sub(r"\bwill open the door to\b", "can lead to", updated, flags=re.IGNORECASE)

            # Clean up spacing & capitalization
            updated = re.sub(r"\s{2,}", " ", updated).strip()
            updated = re.sub(r"\s+([,.!?;:])", r"\1", updated)
            if updated and updated[0].islower():
                updated = updated[0].upper() + updated[1:]

            if updated:
                processed_sentences.append(updated)

        # Pass 7: Sentence rhythm & burstiness variation
        varied = _split_for_burstiness(processed_sentences, intensity=intensity, tone=tone)
        if len(varied) != len(processed_sentences):
            changes.append("Varied sentence lengths and added natural rhythm breaks")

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
