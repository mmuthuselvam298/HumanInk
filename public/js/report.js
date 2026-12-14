/**
 * Colorful Neo-Brutalist PDF Report Generator for HumanInk.
 */

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/**
 * Extract neat paired phrase changes (removed -> added) via word-level LCS.
 */
function extractChangePairs(originalText, rewrittenText) {
  const left = originalText.trim().split(/\s+/).filter(Boolean);
  const right = rewrittenText.trim().split(/\s+/).filter(Boolean);

  if (left.length * right.length > 400000) {
    return [{ before: "Full original draft", after: "Full rewritten draft" }];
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

  const pairs = [];
  let idx = 0;
  while (idx < ops.length) {
    if (ops[idx].type === "same") {
      idx++;
      continue;
    }
    const dels = [];
    const adds = [];
    while (idx < ops.length && ops[idx].type !== "same") {
      if (ops[idx].type === "del") dels.push(ops[idx].token);
      else adds.push(ops[idx].token);
      idx++;
    }
    pairs.push({
      before: dels.length ? dels.join(" ") : "—",
      after: adds.length ? adds.join(" ") : "—",
    });
  }
  return pairs;
}

export function exportPdfReport(data) {
  const beforeAi = Number(data.before_ai_percentage || 0);
  const afterAi = Number(data.after_ai_percentage || 0);
  const afterHuman = Math.max(0, Number((100 - afterAi).toFixed(1)));
  const delta = Number(data.improvement_delta || (beforeAi - afterAi)).toFixed(1);
  const pairs = extractChangePairs(data.original_text, data.humanized_text);
  const timestamp = new Date().toLocaleString();

  const rowsHtml = pairs.length
    ? pairs
        .map(
          (p, i) => `
          <tr>
            <td class="col-num">${i + 1}</td>
            <td class="col-before"><span class="pill-red">${escapeHtml(p.before)}</span></td>
            <td class="col-after"><span class="pill-green">${escapeHtml(p.after)}</span></td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="3" style="text-align:center;padding:14px;">No word changes detected.</td></tr>`;

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>HumanInk Report — Designed by Muthuselvam</title>
  <style>
    * { box-sizing: border-box; }
    @page { margin: 14mm; }
    body {
      margin: 0;
      padding: 20px;
      font-family: "Space Grotesk", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: #fffdf5;
      color: #111111;
      -webkit-print-color-adjust: exact !important;
      print-color-adjust: exact !important;
    }
    .report-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 16px 20px;
      background: #ffe600;
      border: 3px solid #111111;
      box-shadow: 5px 5px 0 #111111;
      border-radius: 10px;
      margin-bottom: 18px;
    }
    .brand-title {
      font-size: 24px;
      font-weight: 800;
      letter-spacing: -0.02em;
      margin: 0;
    }
    .brand-sub {
      font-size: 12px;
      font-weight: 700;
      margin: 2px 0 0;
    }
    .credit-box {
      text-align: right;
    }
    .credit-badge {
      display: inline-block;
      background: #b388ff;
      color: #111111;
      border: 2.5px solid #111111;
      padding: 5px 12px;
      font-weight: 800;
      font-size: 12px;
      border-radius: 6px;
      box-shadow: 3px 3px 0 #111111;
    }
    .timestamp {
      font-size: 11px;
      font-weight: 700;
      margin-top: 6px;
    }
    .score-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      margin-bottom: 18px;
    }
    .score-card {
      padding: 14px 16px;
      border: 3px solid #111111;
      border-radius: 10px;
      box-shadow: 4px 4px 0 #111111;
    }
    .card-red { background: #ff4d6d; color: #111111; }
    .card-green { background: #2ee59d; color: #111111; }
    .card-cyan { background: #00e5ff; color: #111111; }
    .score-label {
      font-size: 11px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .score-val {
      font-size: 26px;
      font-weight: 800;
      margin-top: 4px;
    }
    .score-sub {
      font-size: 11px;
      font-weight: 700;
      margin-top: 2px;
    }
    .text-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      margin-bottom: 18px;
    }
    .text-panel {
      border: 3px solid #111111;
      border-radius: 10px;
      box-shadow: 4px 4px 0 #111111;
      background: #ffffff;
      overflow: hidden;
    }
    .panel-head {
      padding: 9px 14px;
      font-size: 12px;
      font-weight: 800;
      border-bottom: 3px solid #111111;
      text-transform: uppercase;
    }
    .head-red { background: #ffd6de; color: #990f2b; }
    .head-green { background: #c9fae5; color: #075e3c; }
    .panel-body {
      padding: 12px 14px;
      font-size: 13px;
      line-height: 1.6;
      white-space: pre-wrap;
    }
    .table-card {
      border: 3px solid #111111;
      border-radius: 10px;
      box-shadow: 4px 4px 0 #111111;
      background: #ffffff;
      overflow: hidden;
      margin-bottom: 18px;
    }
    .table-head {
      padding: 10px 14px;
      background: #00e5ff;
      border-bottom: 3px solid #111111;
      font-size: 13px;
      font-weight: 800;
      text-transform: uppercase;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12.5px;
    }
    th {
      background: #f7f4ea;
      text-align: left;
      padding: 9px 12px;
      border-bottom: 2.5px solid #111111;
      font-weight: 800;
      text-transform: uppercase;
      font-size: 11px;
    }
    td {
      padding: 8px 12px;
      border-bottom: 1.5px solid #e0dac8;
      vertical-align: top;
    }
    .col-num {
      width: 36px;
      font-weight: 800;
      text-align: center;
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
      font-size: 12px;
      font-weight: 800;
      padding: 12px;
      background: #ffe600;
      border: 3px solid #111111;
      border-radius: 8px;
    }
    @media print {
      body { padding: 0; }
      .text-panel, .score-card, .table-card { break-inside: avoid; }
    }
  </style>
</head>
<body>
  <header class="report-header">
    <div>
      <h1 class="brand-title">HUMANINK</h1>
      <p class="brand-sub">AI DETECTION &amp; HUMANIZATION REPORT</p>
    </div>
    <div class="credit-box">
      <div class="credit-badge">Designed by Muthuselvam</div>
      <div class="timestamp">${escapeHtml(timestamp)}</div>
    </div>
  </header>

  <section class="score-grid">
    <div class="score-card card-red">
      <div class="score-label">BEFORE (ORIGINAL)</div>
      <div class="score-val">${beforeAi}% AI</div>
      <div class="score-sub">Detected AI Signal</div>
    </div>
    <div class="score-card card-green">
      <div class="score-label">AFTER (HUMANIZED)</div>
      <div class="score-val">${afterHuman}% HUMAN</div>
      <div class="score-sub">${afterAi}% AI Remaining</div>
    </div>
    <div class="score-card card-cyan">
      <div class="score-label">FINAL IMPROVEMENT</div>
      <div class="score-val">${Number(delta) >= 0 ? `-${delta}%` : `+${Math.abs(delta)}%`}</div>
      <div class="score-sub">${escapeHtml(data.engine || "HumanInk Engine")}</div>
    </div>
  </section>

  <section class="text-grid">
    <div class="text-panel">
      <div class="panel-head head-red">Before Text (Original · ${beforeAi}% AI)</div>
      <div class="panel-body">${escapeHtml(data.original_text)}</div>
    </div>
    <div class="text-panel">
      <div class="panel-head head-green">Humanized Text (After · ${afterHuman}% Human)</div>
      <div class="panel-body">${escapeHtml(data.humanized_text)}</div>
    </div>
  </section>

  <section class="table-card">
    <div class="table-head">Word &amp; Phrase Changes (${pairs.length})</div>
    <table>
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

  const win = window.open("", "_blank", "width=980,height=780");
  if (win) {
    win.document.open();
    win.document.write(html);
    win.document.close();
  } else {
    // Fallback if popup is blocked: download standalone HTML report
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "humanink-report.html";
    a.click();
    URL.revokeObjectURL(url);
  }
}
