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
 * Tokenize text into words and paragraph breaks so diff preserves structure.
 */
function tokenizeForDiff(text) {
  const tokens = [];
  const paragraphs = text.trim().split(/\n{2,}/);
  paragraphs.forEach((para, pIdx) => {
    const words = para.trim().split(/\s+/).filter(Boolean);
    tokens.push(...words);
    if (pIdx < paragraphs.length - 1) {
      tokens.push("\n\n");
    }
  });
  return tokens;
}

/**
 * Compute a clean, phrase-grouped word-level LCS diff between original and rewritten text.
 */
export function renderWordDiff(container, originalText, rewrittenText) {
  const origTokens = tokenizeForDiff(originalText);
  const newTokens = tokenizeForDiff(rewrittenText);

  const legend = document.createElement("div");
  legend.className = "diff-legend";
  legend.innerHTML = `
    <span class="diff-legend-item"><span class="diff-removed">Removed</span></span>
    <span class="diff-legend-item"><span class="diff-added">Added</span></span>
  `;

  const body = document.createElement("div");
  body.className = "diff-body";

  // Fallback to sentence-level diff for very long documents (> 800 words)
  const useSentenceFallback = origTokens.length * newTokens.length > 650000;
  const left = useSentenceFallback
    ? originalText.trim().split(/(?<=[.!?])\s+/)
    : origTokens;
  const right = useSentenceFallback
    ? rewrittenText.trim().split(/(?<=[.!?])\s+/)
    : newTokens;

  const m = left.length;
  const n = right.length;
  const dp = Array.from({ length: m + 1 }, () => new Uint32Array(n + 1));

  for (let i = m - 1; i >= 0; i--) {
    for (let j = n - 1; j >= 0; j--) {
      if (left[i] === right[j]) {
        dp[i][j] = dp[i + 1][j + 1] + 1;
      } else {
        dp[i][j] = dp[i + 1][j] >= dp[i][j + 1] ? dp[i + 1][j] : dp[i][j + 1];
      }
    }
  }

  // Collect ops: { type: 'same' | 'del' | 'add', text: string }
  const ops = [];
  let i = 0;
  let j = 0;

  while (i < m && j < n) {
    if (left[i] === right[j]) {
      ops.push({ type: "same", token: right[j] });
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      ops.push({ type: "del", token: left[i] });
      i++;
    } else {
      ops.push({ type: "add", token: right[j] });
      j++;
    }
  }
  while (i < m) {
    ops.push({ type: "del", token: left[i++] });
  }
  while (j < n) {
    ops.push({ type: "add", token: right[j++] });
  }

  // Group consecutive ops of the same type (keeping 'del' before 'add' in replacements)
  const frag = document.createDocumentFragment();
  let idx = 0;
  while (idx < ops.length) {
    const current = ops[idx];
    if (current.token === "\n\n") {
      frag.appendChild(document.createTextNode("\n\n"));
      idx++;
      continue;
    }

    if (current.type === "same") {
      const sameWords = [];
      while (idx < ops.length && ops[idx].type === "same" && ops[idx].token !== "\n\n") {
        sameWords.push(ops[idx].token);
        idx++;
      }
      frag.appendChild(document.createTextNode(sameWords.join(" ") + " "));
    } else {
      // Group consecutive del and add runs cleanly: all dels first, then all adds
      const delWords = [];
      const addWords = [];
      while (
        idx < ops.length &&
        ops[idx].type !== "same" &&
        ops[idx].token !== "\n\n"
      ) {
        if (ops[idx].type === "del") {
          delWords.push(ops[idx].token);
        } else {
          addWords.push(ops[idx].token);
        }
        idx++;
      }

      if (delWords.length > 0) {
        const delSpan = document.createElement("span");
        delSpan.className = "diff-removed";
        delSpan.textContent = delWords.join(" ");
        frag.appendChild(delSpan);
        frag.appendChild(document.createTextNode(" "));
      }
      if (addWords.length > 0) {
        const addSpan = document.createElement("span");
        addSpan.className = "diff-added";
        addSpan.textContent = addWords.join(" ");
        frag.appendChild(addSpan);
        frag.appendChild(document.createTextNode(" "));
      }
    }
  }

  body.appendChild(frag);
  container.innerHTML = "";
  container.appendChild(legend);
  container.appendChild(body);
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
