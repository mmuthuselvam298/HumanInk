/**
 * Main HumanInk application controller (Unified Detection + Humanizer).
 */

import { extractFile, fetchHealth, humanizeText } from "./api.js";
import { clearHistory, formatRelativeTime, loadHistory, saveScan } from "./history.js";
import { renderGauge, renderWordDiff, showToast } from "./ui.js";

const SAMPLES = {
  ai: `In today's fast-paced digital age, artificial intelligence plays a crucial role in transforming how organizations communicate and operate. Moreover, the implementation of automated writing tools has underscored the importance of maintaining authentic human connection. Furthermore, it is important to note that these multifaceted technologies serve as a testament to modern innovation. Consequently, businesses must navigate the complexities of adopting AI while fostering a sense of trust. In conclusion, leveraging these comprehensive solutions will unlock the potential for seamless integration across every industry.`,
  human: `I tried baking sourdough for the first time on Sunday, and honestly, the kitchen looked like a flour bomb went off. My starter didn't bubble as much as the recipe promised—probably because our apartment stays freezing in December—so I stuck the bowl on top of the fridge for warmth. Four hours later, it finally doubled! The crust came out a little darker than I'd planned, slightly chewy on the edges, and way too good with salted butter.`,
  mixed: `Remote work has reshaped how teams collaborate across time zones, giving people back hours they used to spend stuck in traffic. However, it is important to note that distributed teams often face challenges when trying to foster innovation and maintain spontaneous communication. My own team switched to async standups last spring, and while it felt weird at first, nobody misses the 9 a.m. status calls anymore. Consequently, organizations must leverage clear documentation to ensure seamless integration across departments.`,
};

const state = {
  lastHumanized: null,
  isBusy: false,
};

const els = {
  enginePill: document.getElementById("engine-status-pill"),
  engineText: document.getElementById("engine-status-text"),
  themeToggleBtn: document.getElementById("theme-toggle-btn"),
  themeIcon: document.getElementById("theme-icon"),
  themeLabel: document.getElementById("theme-label"),

  dropzone: document.getElementById("dropzone"),
  fileInput: document.getElementById("file-input"),
  dropzoneLabel: document.getElementById("dropzone-label"),
  uploadedPill: document.getElementById("uploaded-file-pill"),

  textarea: document.getElementById("source-textarea"),
  wordCount: document.getElementById("word-count"),
  charCount: document.getElementById("char-count"),
  readTime: document.getElementById("read-time"),

  pasteBtn: document.getElementById("paste-btn"),
  clearBtn: document.getElementById("clear-btn"),
  humanizeBtn: document.getElementById("humanize-btn"),

  outputEmpty: document.getElementById("output-empty"),
  outputResults: document.getElementById("output-results"),
  gaugeContainer: document.getElementById("gauge-container"),
  humanizeBeforePct: document.getElementById("humanize-before-pct"),
  humanizeAfterPct: document.getElementById("humanize-after-pct"),
  humanizeDelta: document.getElementById("humanize-delta"),
  resultEngineLabel: document.getElementById("result-engine-label"),

  viewToggle: document.getElementById("view-toggle"),
  viewCleanBtn: document.getElementById("view-clean-btn"),
  viewDiffBtn: document.getElementById("view-diff-btn"),
  humanizeCleanBox: document.getElementById("humanize-clean-box"),
  humanizeDiffBox: document.getElementById("humanize-diff-box"),

  copyHumanizedBtn: document.getElementById("copy-humanized-btn"),
  downloadHumanizedBtn: document.getElementById("download-humanized-btn"),
  rescanHumanizedBtn: document.getElementById("rescan-humanized-btn"),

  historyToggleBtn: document.getElementById("history-toggle-btn"),
  historyCountBadge: document.getElementById("history-count-badge"),
  historyDrawer: document.getElementById("history-drawer"),
  drawerBackdrop: document.getElementById("drawer-backdrop"),
  closeHistoryBtn: document.getElementById("close-history-btn"),
  clearHistoryBtn: document.getElementById("clear-history-btn"),
  historyList: document.getElementById("history-list"),
};

/* ---------- Utilities ---------- */

function updateLiveMetrics() {
  const text = els.textarea.value.trim();
  const words = text ? text.split(/\s+/).length : 0;
  const chars = els.textarea.value.length;
  const mins = words === 0 ? 0 : Math.max(1, Math.round(words / 220));

  els.wordCount.textContent = String(words);
  els.charCount.textContent = String(chars);
  els.readTime.textContent = `${mins} min read`;
}

function setBusy(busy) {
  state.isBusy = busy;
  els.humanizeBtn.disabled = busy;
  els.rescanHumanizedBtn.disabled = busy;
  els.humanizeBtn.querySelector(".btn-label").textContent = busy
    ? "HUMANIZING…"
    : "HUMANIZE TEXT";
}

function getVerdictCode(aiPct) {
  if (aiPct >= 72) return "ai";
  if (aiPct >= 45) return "mixed";
  return "human";
}

/* ---------- Unified Humanize + Score Flow ---------- */

function renderResult(data) {
  state.lastHumanized = data;
  els.outputEmpty.classList.add("hidden");
  els.outputResults.classList.remove("hidden");
  els.viewToggle.classList.remove("hidden");

  const afterPct = data.after_ai_percentage;
  renderGauge(els.gaugeContainer, afterPct, getVerdictCode(afterPct));

  els.humanizeBeforePct.textContent = `${data.before_ai_percentage}% AI`;
  els.humanizeAfterPct.textContent = `${afterPct}% AI`;

  const delta = data.improvement_delta;
  if (delta > 0) {
    els.humanizeDelta.textContent = `-${delta}% AI SIGNAL`;
  } else if (delta < 0) {
    els.humanizeDelta.textContent = `+${Math.abs(delta)}%`;
  } else {
    els.humanizeDelta.textContent = "POLISHED";
  }

  els.resultEngineLabel.textContent = `Engine: ${data.engine}`;
  els.humanizeCleanBox.textContent = data.humanized_text;
  renderWordDiff(els.humanizeDiffBox, data.original_text, data.humanized_text);
}

async function handleHumanize() {
  const text = els.textarea.value.trim();
  if (text.length < 20) {
    showToast("Please enter at least 20 characters to humanize.", "error");
    els.textarea.focus();
    return;
  }

  setBusy(true);
  try {
    const data = await humanizeText(text, {
      tone: "natural",
      intensity: "deep",
      useAi: true,
    });
    renderResult(data);

    const updatedHistory = saveScan({
      text,
      result: {
        ai_percentage: data.before_ai_percentage,
        verdict: `${data.before_ai_percentage}% → ${data.after_ai_percentage}% AI`,
        verdict_code: getVerdictCode(data.after_ai_percentage),
        data,
      },
    });
    renderHistoryList(updatedHistory);
    showToast("Text humanized!", "success");
  } catch (err) {
    showToast(err.message || "Humanization failed.", "error");
  } finally {
    setBusy(false);
  }
}

/* ---------- File Upload ---------- */

async function handleFileUpload(file) {
  if (!file) return;
  els.dropzoneLabel.textContent = `Extracting "${file.name}"…`;

  try {
    const data = await extractFile(file);
    els.textarea.value = data.text;
    updateLiveMetrics();

    els.dropzoneLabel.innerHTML = `DROP A FILE HERE OR <strong>BROWSE</strong>`;
    els.uploadedPill.textContent = `${data.filename} · ${data.word_count}w`;
    els.uploadedPill.classList.remove("hidden");
    showToast(`Loaded ${data.filename} (${data.word_count} words)`, "success");
  } catch (err) {
    els.dropzoneLabel.innerHTML = `DROP A FILE HERE OR <strong>BROWSE</strong>`;
    showToast(err.message || "Could not extract file text.", "error");
  } finally {
    els.fileInput.value = "";
  }
}

/* ---------- History Drawer ---------- */

function renderHistoryList(items = loadHistory()) {
  if (items.length > 0) {
    els.historyCountBadge.textContent = String(items.length);
    els.historyCountBadge.classList.remove("hidden");
  } else {
    els.historyCountBadge.classList.add("hidden");
  }

  els.historyList.innerHTML = "";
  if (items.length === 0) {
    els.historyList.innerHTML = `<p style="color: var(--ink-muted); text-align:center; padding: 32px 12px; font-size:0.88rem;">No scans yet. Humanize text to save it here.</p>`;
    return;
  }

  items.forEach((item) => {
    const card = document.createElement("div");
    card.className = "history-item";
    card.innerHTML = `
      <div class="history-item-top">
        <span class="history-score">${item.verdict || `${item.ai_percentage}% AI`}</span>
        <span style="color: var(--ink-muted);">${formatRelativeTime(item.timestamp)}</span>
      </div>
      <p class="history-snippet"></p>
    `;
    card.querySelector(".history-snippet").textContent = item.snippet;

    card.addEventListener("click", () => {
      els.textarea.value = item.text;
      updateLiveMetrics();
      if (item.result?.data) {
        renderResult(item.result.data);
      }
      toggleDrawer(false);
    });

    els.historyList.appendChild(card);
  });
}

function toggleDrawer(open) {
  els.historyDrawer.classList.toggle("open", open);
  els.historyDrawer.setAttribute("aria-hidden", String(!open));
  els.drawerBackdrop.classList.toggle("hidden", !open);
}

/* ---------- Theme ---------- */

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  try {
    localStorage.setItem("humanink_theme", theme);
  } catch {
    // Ignore
  }
  if (theme === "dark") {
    els.themeIcon.textContent = "☀️";
    els.themeLabel.textContent = "LIGHT";
  } else {
    els.themeIcon.textContent = "🌙";
    els.themeLabel.textContent = "DARK";
  }
}

function initTheme() {
  let saved = null;
  try {
    saved = localStorage.getItem("humanink_theme");
  } catch {
    saved = null;
  }
  if (saved === "dark" || saved === "light") {
    applyTheme(saved);
  } else {
    const prefersDark = window.matchMedia?.("(prefers-color-scheme: dark)")?.matches;
    applyTheme(prefersDark ? "dark" : "light");
  }
}

/* ---------- Event Wiring ---------- */

function bindEvents() {
  els.textarea.addEventListener("input", updateLiveMetrics);

  els.textarea.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
      e.preventDefault();
      handleHumanize();
    }
  });

  // Samples
  document.querySelectorAll(".sample-chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      const key = chip.dataset.sample;
      if (SAMPLES[key]) {
        els.textarea.value = SAMPLES[key];
        els.uploadedPill.classList.add("hidden");
        updateLiveMetrics();
        handleHumanize();
      }
    });
  });

  // Paste & Clear
  els.pasteBtn.addEventListener("click", async () => {
    try {
      const text = await navigator.clipboard.readText();
      if (text) {
        els.textarea.value = text;
        updateLiveMetrics();
      }
    } catch {
      showToast("Clipboard permission denied — paste directly with Ctrl/⌘+V.", "error");
    }
  });

  els.clearBtn.addEventListener("click", () => {
    els.textarea.value = "";
    els.uploadedPill.classList.add("hidden");
    updateLiveMetrics();
    els.outputResults.classList.add("hidden");
    els.viewToggle.classList.add("hidden");
    els.outputEmpty.classList.remove("hidden");
    state.lastHumanized = null;
  });

  // Dropzone
  els.dropzone.addEventListener("click", () => els.fileInput.click());
  els.dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      els.fileInput.click();
    }
  });
  els.fileInput.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) handleFileUpload(file);
  });

  els.dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    els.dropzone.classList.add("drag-over");
  });
  els.dropzone.addEventListener("dragleave", () => {
    els.dropzone.classList.remove("drag-over");
  });
  els.dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    els.dropzone.classList.remove("drag-over");
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFileUpload(file);
  });

  // Primary Action
  els.humanizeBtn.addEventListener("click", handleHumanize);

  // Clean vs Diff View
  els.viewCleanBtn.addEventListener("click", () => {
    els.viewCleanBtn.classList.add("active");
    els.viewDiffBtn.classList.remove("active");
    els.humanizeCleanBox.classList.remove("hidden");
    els.humanizeDiffBox.classList.add("hidden");
  });

  els.viewDiffBtn.addEventListener("click", () => {
    els.viewDiffBtn.classList.add("active");
    els.viewCleanBtn.classList.remove("active");
    els.humanizeDiffBox.classList.remove("hidden");
    els.humanizeCleanBox.classList.add("hidden");
  });

  // Copy, Download, Re-Humanize
  els.copyHumanizedBtn.addEventListener("click", async () => {
    if (!state.lastHumanized) return;
    try {
      await navigator.clipboard.writeText(state.lastHumanized.humanized_text);
      showToast("Humanized text copied to clipboard!", "success");
    } catch {
      showToast("Could not copy to clipboard.", "error");
    }
  });

  els.downloadHumanizedBtn.addEventListener("click", () => {
    if (!state.lastHumanized) return;
    const blob = new Blob([state.lastHumanized.humanized_text], {
      type: "text/plain;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "humanink-rewritten.txt";
    a.click();
    URL.revokeObjectURL(url);
  });

  els.rescanHumanizedBtn.addEventListener("click", () => {
    if (!state.lastHumanized) return;
    els.textarea.value = state.lastHumanized.humanized_text;
    updateLiveMetrics();
    handleHumanize();
  });

  // History Drawer
  els.historyToggleBtn.addEventListener("click", () => toggleDrawer(true));
  els.closeHistoryBtn.addEventListener("click", () => toggleDrawer(false));
  els.drawerBackdrop.addEventListener("click", () => toggleDrawer(false));
  els.clearHistoryBtn.addEventListener("click", () => {
    clearHistory();
    renderHistoryList([]);
    showToast("Scan history cleared.");
  });

  // Theme Toggle
  els.themeToggleBtn.addEventListener("click", () => {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    applyTheme(current === "dark" ? "light" : "dark");
  });
}

async function init() {
  initTheme();
  bindEvents();
  updateLiveMetrics();
  renderHistoryList();

  try {
    const health = await fetchHealth();
    if (health.gemini_enabled) {
      els.enginePill.classList.add("ai-boost");
      els.engineText.textContent = "Gemini 3.5 Boost Active";
    } else {
      els.engineText.textContent = "Local Stylometry Ready";
    }
  } catch {
    els.engineText.textContent = "API Offline";
  }
}

init();
