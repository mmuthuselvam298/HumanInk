/**
 * UI rendering helpers: SVG gauge, sentence highlighter, word diff, and toasts.
 */

const GAUGE_RADIUS = 56;
const GAUGE_ARC_LENGTH = Math.PI * GAUGE_RADIUS;

function getGaugeColor(verdictCode) {
  if (verdictCode === "ai") return "#ff4d6d";
  if (verdictCode === "mixed") return "#ffe600";
  return "#2ee59d";
}

export function renderGauge(container, aiPercentage, verdictCode) {
  const clamped = Math.max(0, Math.min(100, Number(aiPercentage) || 0));
  const offset = GAUGE_ARC_LENGTH * (1 - clamped / 100);
  const strokeColor = getGaugeColor(verdictCode);

  container.innerHTML = `
    <svg class="gauge-svg" viewBox="0 0 148 92" aria-hidden="true">
      <path
        class="gauge-track"
        d="M 18 74 A 56 56 0 0 1 130 74"
        fill="none"
        stroke-width="12"
        stroke-linecap="square"
      />
      <path
        class="gauge-arc-fill"
        d="M 18 74 A 56 56 0 0 1 130 74"
        fill="none"
        stroke="${strokeColor}"
        stroke-width="12"
        stroke-linecap="square"
        stroke-dasharray="${GAUGE_ARC_LENGTH.toFixed(2)}"
        stroke-dashoffset="${GAUGE_ARC_LENGTH.toFixed(2)}"
      />
      <text x="74" y="64" text-anchor="middle" class="gauge-pct">${Math.round(clamped)}%</text>
      <text x="74" y="81" text-anchor="middle" class="gauge-sub">AI Probability</text>
    </svg>
  `;

  // Trigger CSS transition on next frame
  const arc = container.querySelector(".gauge-arc-fill");
  if (arc) {
    requestAnimationFrame(() => {
      arc.style.strokeDashoffset = offset.toFixed(2);
    });
  }
}

export function renderSentenceHeatmap(container, sentences, onSelectSentence) {
  container.innerHTML = "";

  sentences.forEach((sent, idx) => {
    const span = document.createElement("span");
    span.className = `sentence-span ${sent.label}`;
    span.textContent = sent.text;
    span.title = `${sent.ai_score}% AI — Click for details`;
    span.dataset.index = String(idx);

    span.addEventListener("click", () => {
      container.querySelectorAll(".sentence-span.selected").forEach((el) => {
        el.classList.remove("selected");
      });
      span.classList.add("selected");
      onSelectSentence(sent);
    });

    container.appendChild(span);
  });
}

export function renderSentenceInspector(elements, sentence) {
  const { box, badge, score, quote, reasons } = elements;
  box.classList.remove("hidden");

  const labelMap = {
    ai: "Likely AI",
    mixed: "Mixed Signal",
    human: "Likely Human",
  };

  badge.className = `inspector-badge ${sentence.label}`;
  badge.textContent = labelMap[sentence.label] || "Analyzed";
  score.textContent = `${sentence.ai_score}% AI · ${sentence.word_count} words`;
  quote.textContent = `"${sentence.text}"`;

  reasons.innerHTML = "";
  (sentence.reasons || []).forEach((reason) => {
    const li = document.createElement("li");
    li.textContent = reason;
    reasons.appendChild(li);
  });
}

/**
 * Compute a lightweight word-level LCS diff between original and humanized text.
 */
export function renderWordDiff(container, originalText, rewrittenText) {
  const origTokens = originalText.trim().split(/\s+/);
  const newTokens = rewrittenText.trim().split(/\s+/);

  // Guard against huge texts slowing down LCS
  if (origTokens.length * newTokens.length > 180000) {
    container.textContent = rewrittenText;
    return;
  }

  const m = origTokens.length;
  const n = newTokens.length;
  const dp = Array.from({ length: m + 1 }, () => new Uint16Array(n + 1));

  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      if (origTokens[i] === newTokens[j]) {
        dp[i][j] = dp[i + 1][j + 1] + 1;
      } else {
        dp[i][j] = dp[i + 1][j] >= dp[i][j + 1] ? dp[i + 1][j] : dp[i][j + 1];
      }
    }
  }

  const frag = document.createDocumentFragment();
  let i = 0;
  let j = 0;

  while (i < m && j < n) {
    if (origTokens[i] === newTokens[j]) {
      frag.appendChild(document.createTextNode(newTokens[j] + " "));
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      const del = document.createElement("span");
      del.className = "diff-removed";
      del.textContent = origTokens[i];
      frag.appendChild(del);
      frag.appendChild(document.createTextNode(" "));
      i++;
    } else {
      const ins = document.createElement("span");
      ins.className = "diff-added";
      ins.textContent = newTokens[j];
      frag.appendChild(ins);
      frag.appendChild(document.createTextNode(" "));
      j++;
    }
  }

  while (i < m) {
    const del = document.createElement("span");
    del.className = "diff-removed";
    del.textContent = origTokens[i];
    frag.appendChild(del);
    frag.appendChild(document.createTextNode(" "));
    i++;
  }

  while (j < n) {
    const ins = document.createElement("span");
    ins.className = "diff-added";
    ins.textContent = newTokens[j];
    frag.appendChild(ins);
    frag.appendChild(document.createTextNode(" "));
    j++;
  }

  container.innerHTML = "";
  container.appendChild(frag);
}

export function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  if (!container) return;

  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.textContent = message;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transition = "opacity 0.2s ease";
    setTimeout(() => toast.remove(), 220);
  }, 3200);
}
