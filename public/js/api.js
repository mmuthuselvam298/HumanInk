/**
 * Fetch wrappers for HumanInk FastAPI endpoints.
 */

async function handleResponse(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? detail.map((d) => d.msg).join("; ")
      : detail || `Request failed (${response.status})`;
    throw new Error(message);
  }
  return data;
}

export async function fetchHealth() {
  const res = await fetch("/api/health");
  return handleResponse(res);
}

export async function extractFile(file) {
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch("/api/extract", {
    method: "POST",
    body: formData,
  });
  return handleResponse(res);
}

export async function detectText(text, useAiBoost = true) {
  const res = await fetch("/api/detect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, use_ai_boost: useAiBoost }),
  });
  return handleResponse(res);
}

export async function humanizeText(text, { tone = "natural", intensity = "balanced", useAi = true } = {}) {
  const res = await fetch("/api/humanize", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      text,
      tone,
      intensity,
      use_ai: useAi,
    }),
  });
  return handleResponse(res);
}
