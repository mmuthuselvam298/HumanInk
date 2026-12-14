/**
 * Colorful Neo-Brutalist PDF Report Generator (DupliChecker-inspired layout).
 */

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function computeDiffOps(originalText, rewrittenText) {
  const left = originalText.trim().split(/\s+/).filter(Boolean);
  const right = rewrittenText.trim().split(/\s+/).filter(Boolean);

  if (left.length * right.length > 400000) {
    return {
      pairs: [{ before: "Full original draft", after: "Full rewritten draft" }],
      highlightedBefore: escapeHtml(originalText),
      highlightedAfter: escapeHtml(rewrittenText),
    };
  }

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

  const ops = [];
  let i = 0;
  let j = 0;
  while (i < m && j < n) {
    if (left[i] === right[j]) {
      ops.push({ type: "same", token: right[j] });
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      ops.push({ type: "del", token: left[i++] });
    } else {
      ops.push({ type: "add", token: right[j++] });
    }
  }
  while (i < m) ops.push({ type: "del", token: left[i++] });
  while (j < n) ops.push({ type: "add", token: right[j++] });

  // Build paired table rows + inline-highlighted before/after HTML
  const pairs = [];
  const beforeParts = [];
  const afterParts = [];
  let idx = 0;

  while (idx < ops.length) {
    if (ops[idx].type === "same") {
      const same = [];
      while (idx < ops.length && ops[idx].type === "same") {
        same.push(escapeHtml(ops[idx].token));
        idx++;
      }
      const chunk = same.join(" ");
      beforeParts.push(chunk);
      afterParts.push(chunk);
    } else {
      const dels = [];
      const adds = [];
      while (idx < ops.length && ops[idx].type !== "same") {
        if (ops[idx].type === "del") dels.push(ops[idx].token);
        else adds.push(ops[idx].token);
        idx++;
      }
      if (dels.length) {
        beforeParts.push(`<span class="hl-red">${escapeHtml(dels.join(" "))}</span>`);
      }
      if (adds.length) {
        afterParts.push(`<span class="hl-green">${escapeHtml(adds.join(" "))}</span>`);
      }
      pairs.push({
        before: dels.length ? dels.join(" ") : "—",
        after: adds.length ? adds.join(" ") : "—",
      });
    }
  }

  return {
    pairs,
    highlightedBefore: beforeParts.join(" "),
    highlightedAfter: afterParts.join(" "),
  };
}

function makeDonutSvg(percent, strokeColor) {
  const r = 24;
  const c = 2 * Math.PI * r;
  const clamped = Math.max(0, Math.min(100, percent));
  const offset = c * (1 - clamped / 100);
  return `
    <svg width="64" height="64" viewBox="0 0 64 64" aria-hidden="true">
      <circle cx="32" cy="32" r="${r}" fill="none" stroke="#e6e2d3" stroke-width="7"/>
      <circle cx="32" cy="32" r="${r}" fill="none" stroke="${strokeColor}" stroke-width="7"
        stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${offset.toFixed(1)}"
        transform="rotate(-90 32 32)" stroke-linecap="butt"/>
    </svg>
  `;
}

export function exportPdfReport(data) {
  const beforeAi = Number(data.before_ai_percentage || 0);
  const afterAi = Number(data.after_ai_percentage || 0);
  const afterHuman = Math.max(0, Number((100 - afterAi).toFixed(1)));
  const delta = Number(data.improvement_delta || beforeAi - afterAi).toFixed(1);

  const words = data.humanized_text.trim().split(/\s+/).filter(Boolean).length;
  const chars = data.humanized_text.length;
  const sentences = data.humanized_text.split(/[.!?]+/).filter((s) => s.trim()).length;
  const paragraphs = data.humanized_text.split(/\n{2,}/).filter((p) => p.trim()).length || 1;
  const readMin = Math.max(1, Math.round(words / 220));
  const speakMin = Math.max(1, Math.round(words / 140));

  const { pairs, highlightedBefore, highlightedAfter } = computeDiffOps(
    data.original_text,
    data.humanized_text
  );

  const now = new Date();
  const dateStr = now.toLocaleDateString("en-GB").replace(/\//g, "-");

  const keyPoints = [
    `Original text scored <strong>${beforeAi}% AI</strong>; after humanization it dropped to <strong>${afterAi}% AI (${afterHuman}% Human)</strong>.`,
    `Net AI signal reduction of <strong>${Number(delta) >= 0 ? `-${delta}%` : `+${Math.abs(delta)}%`}</strong> using <strong>${escapeHtml(data.engine || "HumanInk Engine")}</strong>.`,
    `Applied <strong>${pairs.length}</strong> word and phrase-level humanization edits (removing AI patterns, varying sentence length, and adding natural quirks/contractions).`,
    ...(data.changes || []).map((note) => escapeHtml(note)),
  ];

  const rowsHtml = pairs.length
    ? pairs
        .map(
          (p, i) => `
          <tr>
            <td class="col-num">${i + 1}</td>
            <td><span class="pill-red">${escapeHtml(p.before)}</span></td>
            <td><span class="pill-green">${escapeHtml(p.after)}</span></td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="3" style="text-align:center;padding:12px;">No word changes detected.</td></tr>`;

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>HumanInk Report — Designed by Muthuselvam</title>
  <style>
    * { box-sizing: border-box; }
    @page { margin: 12mm; }
    body {
      margin: 0;
      padding: 18px;
      font-family: "Space Grotesk", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #fffdf5;
      color: #111111;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }

    /* Top Bar (DupliChecker-style header in Neo-Brutalism) */
    .top-bar {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 12px 18px;
      background: #ffe600;
      border: 3px solid #111111;
      box-shadow: 4px 4px 0 #111111;
      border-radius: 8px;
      margin-bottom: 16px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .brand-icon {
      width: 34px;
      height: 34px;
      background: #111111;
      color: #ffe600;
      display: grid;
      place-items: center;
      font-weight: 800;
      font-size: 16px;
      border-radius: 6px;
    }
    .brand-name {
      font-size: 20px;
      font-weight: 800;
      letter-spacing: -0.02em;
    }
    .top-meta {
      text-align: right;
      font-size: 12px;
      font-weight: 700;
    }
    .designer-pill {
      display: inline-block;
      background: #b388ff;
      border: 2px solid #111111;
      padding: 2px 9px;
      border-radius: 5px;
      margin-bottom: 3px;
      font-weight: 800;
    }

    .section-heading {
      font-size: 15px;
      font-weight: 800;
      margin: 0 0 10px;
      text-transform: uppercase;
      letter-spacing: 0.02em;
    }

    /* 4-Column DupliChecker Summary Row */
    .summary-grid {
      display: grid;
      grid-template-columns: 1.05fr 1fr 1fr 1.25fr;
      gap: 10px;
      margin-bottom: 18px;
    }
    .sum-box {
      background: #ffffff;
      border: 3px solid #111111;
      border-radius: 8px;
      box-shadow: 3px 3px 0 #111111;
      padding: 12px;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .donut-card {
      gap: 10px;
    }
    .donut-text strong {
      display: block;
      font-size: 22px;
      font-weight: 800;
      line-height: 1.1;
    }
    .donut-text span {
      font-size: 12px;
      font-weight: 700;
    }
    .text-red { color: #cf1f42; }
    .text-green { color: #077549; }

    .mini-stack {
      flex-direction: column;
      gap: 8px;
      align-items: stretch;
      justify-content: center;
    }
    .mini-row {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 6px 8px;
      border: 2px solid #111111;
      border-radius: 6px;
      font-size: 11.5px;
      font-weight: 800;
    }
    .bg-pink { background: #ffd6de; }
    .bg-mint { background: #c9fae5; }

    .stats-box {
      padding: 8px 12px;
      display: block;
      background: #00e5ff;
    }
    .stats-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 11.5px;
      font-weight: 700;
    }
    .stats-table td {
      padding: 2.5px 0;
    }
    .stats-table td:last-child {
      text-align: right;
      font-weight: 800;
    }

    /* Full-width Document Panels (like Content Checked For Plagiarism) */
    .doc-card {
      background: #ffffff;
      border: 3px solid #111111;
      border-radius: 8px;
      box-shadow: 4px 4px 0 #111111;
      margin-bottom: 16px;
      overflow: hidden;
    }
    .doc-head {
      padding: 9px 14px;
      font-size: 12.5px;
      font-weight: 800;
      text-transform: uppercase;
      border-bottom: 3px solid #111111;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .head-red { background: #ff4d6d; color: #111111; }
    .head-green { background: #2ee59d; color: #111111; }
    .head-yellow { background: #ffe600; color: #111111; }
    .head-cyan { background: #00e5ff; color: #111111; }

    .doc-body {
      padding: 14px 16px;
      font-size: 13px;
      line-height: 1.68;
      white-space: pre-wrap;
    }
    .hl-red {
      background: #ffd6de;
      color: #990f2b;
      padding: 1px 4px;
      border-radius: 3px;
      border-bottom: 2px solid #ff4d6d;
    }
    .hl-green {
      background: #c9fae5;
      color: #075e3c;
      padding: 1px 4px;
      border-radius: 3px;
      border-bottom: 2px solid #2ee59d;
      font-weight: 700;
    }

    /* Key Points List */
    .points-list {
      margin: 0;
      padding: 14px 18px 14px 32px;
      font-size: 13px;
      line-height: 1.65;
    }
    .points-list li + li {
      margin-top: 5px;
    }

    /* Word Changes Table */
    .changes-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12.5px;
    }
    .changes-table th {
      background: #f7f4ea;
      text-align: left;
      padding: 9px 12px;
      border-bottom: 2.5px solid #111111;
      font-weight: 800;
      text-transform: uppercase;
      font-size: 11px;
    }
    .changes-table td {
      padding: 8px 12px;
      border-bottom: 1.5px solid #e2dccb;
      vertical-align: top;
    }
    .col-num {
      width: 38px;
      text-align: center;
      font-weight: 800;
    }
    .pill-red {
      display: inline-block;
      background: #ffd6de;
      color: #990f2b;
      border: 1.5px solid #ff4d6d;
      padding: 2px 7px;
      border-radius: 4px;
      font-weight: 600;
    }
    .pill-green {
      display: inline-block;
      background: #c9fae5;
      color: #075e3c;
      border: 1.5px solid #2ee59d;
      padding: 2px 7px;
      border-radius: 4px;
      font-weight: 700;
    }

    .report-footer {
      text-align: center;
      padding: 10px 14px;
      background: #b388ff;
      border: 3px solid #111111;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 800;
    }

    @media print {
      body { padding: 0; }
      .sum-box, .doc-card { break-inside: avoid; }
    }
  </style>
</head>
<body>
  <header class="top-bar">
    <div class="brand">
      <div class="brand-icon">H</div>
      <div>
        <div class="brand-name">HUMANINK</div>
        <div style="font-size:11px;font-weight:700;">AI Detection &amp; Humanization Report</div>
      </div>
    </div>
    <div class="top-meta">
      <div class="designer-pill">Designed by Muthuselvam</div>
      <div>Date: ${escapeHtml(dateStr)}</div>
    </div>
  </header>

  <h2 class="section-heading">Final Score &amp; Text Summary</h2>
  <section class="summary-grid">
    <div class="sum-box donut-card">
      ${makeDonutSvg(beforeAi, "#ff4d6d")}
      <div class="donut-text">
        <strong class="text-red">${beforeAi}%</strong>
        <span>AI (Before)</span>
      </div>
    </div>

    <div class="sum-box mini-stack">
      <div class="mini-row bg-mint">
        <span>Signal Drop</span>
        <span>${Number(delta) >= 0 ? `-${delta}%` : `+${Math.abs(delta)}%`}</span>
      </div>
      <div class="mini-row bg-pink">
        <span>Word Edits</span>
        <span>${pairs.length}</span>
      </div>
    </div>

    <div class="sum-box donut-card">
      ${makeDonutSvg(afterHuman, "#2ee59d")}
      <div class="donut-text">
        <strong class="text-green">${afterHuman}%</strong>
        <span>Human (After)</span>
      </div>
    </div>

    <div class="sum-box stats-box">
      <table class="stats-table">
        <tr><td>Words</td><td>${words}</td></tr>
        <tr><td>Characters</td><td>${chars}</td></tr>
        <tr><td>Sentences</td><td>${sentences}</td></tr>
        <tr><td>Paragraphs</td><td>${paragraphs}</td></tr>
        <tr><td>Read Time</td><td>${readMin} minute(s)</td></tr>
        <tr><td>Speak Time</td><td>${speakMin} minute(s)</td></tr>
      </table>
    </div>
  </section>

  <section class="doc-card">
    <div class="doc-head head-yellow">
      <span>Key Points &amp; Analysis</span>
      <span>Final Score: ${afterHuman}% Human (${afterAi}% AI)</span>
    </div>
    <ul class="points-list">
      ${keyPoints.map((pt) => `<li>${pt}</li>`).join("")}
    </ul>
  </section>

  <section class="doc-card">
    <div class="doc-head head-red">
      <span>Before Text (Original Input)</span>
      <span>${beforeAi}% AI</span>
    </div>
    <div class="doc-body">${highlightedBefore}</div>
  </section>

  <section class="doc-card">
    <div class="doc-head head-green">
      <span>Humanized Text (Final Output)</span>
      <span>${afterHuman}% Human</span>
    </div>
    <div class="doc-body">${highlightedAfter}</div>
  </section>

  <section class="doc-card">
    <div class="doc-head head-cyan">
      <span>Word &amp; Phrase Changes Table</span>
      <span>${pairs.length} Changes</span>
    </div>
    <table class="changes-table">
      <thead>
        <tr>
          <th>#</th>
          <th>Original (AI)</th>
          <th>Humanized (New)</th>
        </tr>
      </thead>
      <tbody>
        ${rowsHtml}
      </tbody>
    </table>
  </section>

  <footer class="report-footer">
    HUMANINK · AI Content Detector &amp; Text Humanizer · Designed by Muthuselvam
  </footer>

  <script>
    window.addEventListener("load", () => {
      setTimeout(() => window.print(), 250);
    });
  </script>
</body>
</html>`;

  const win = window.open("", "_blank", "width=1020,height=800");
  if (win) {
    win.document.open();
    win.document.write(html);
    win.document.close();
  } else {
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "humanink-report.html";
    a.click();
    URL.revokeObjectURL(url);
  }
}
