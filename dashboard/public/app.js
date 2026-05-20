const state = {
  selectedPath: "RESEARCH_BRIEF.md",
  rawEventsVisible: false,
  rawStderrVisible: false,
  rawArtifactVisible: false,
  view: "overview",
};

const WORKFLOW_NODES = [
  { id: "T000", label: "Baseline" },
  { id: "T003", label: "Method" },
  { id: "T010", label: "Review" },
  { id: "T012", label: "Prototype" },
  { id: "T014", label: "Data" },
  { id: "T017C", label: "Crossover" },
  { id: "T015", label: "Clinical Proxy" },
  { id: "T008", label: "Paper" },
];

function text(el, value) {
  el.textContent = value;
}

async function fetchJson(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error(`Request failed: ${response.status}`);
  return response.json();
}

function renderSummary(summary) {
  const top = summary.status.topBullets;
  const phase = top["Current phase"] || "-";
  const status = cleanInline(top.Status || "unknown");
  const experimentState = getExperimentState(summary.experiment);
  const agentAlive = summary.run?.alive;

  text(document.getElementById("agent-pill"), agentAlive ? "Active" : "Ended");
  text(document.getElementById("status-pill"), status);
  text(document.getElementById("experiment-pill"), experimentState.label);
  text(document.getElementById("eta-pill"), formatEta(summary.experiment?.eta));
  text(document.getElementById("refreshed-at"), new Date(summary.refreshedAt).toLocaleTimeString());
  text(document.getElementById("sync-state"), `Last sync ${new Date(summary.refreshedAt).toLocaleTimeString()}`);
  text(document.getElementById("phase-label"), phase);
  text(document.getElementById("mission-text"), top.Mission || "-");
  text(document.getElementById("gate-state"), gateLabel(phase));
  text(document.getElementById("gate-urgency"), gateUrgency(summary));

  document.getElementById("agent-pill").dataset.state = agentAlive ? "active" : "ended";
  document.getElementById("status-pill").dataset.state = status.toLowerCase();
  document.getElementById("experiment-pill").dataset.state = experimentState.state;

  renderDecision(summary);
  renderBrief(summary);
  renderList("next-action", summary.status.nextAction, "No next action recorded.");
  text(document.getElementById("next-count"), String(summary.status.nextAction.length));
  renderWorkflow(summary);
  renderTodo(summary.todo);
  renderExperiment(summary.experiment);
  renderRisks(summary.status.blockers);
  renderEvidence(summary);
  renderRun(summary.run);
  renderArtifacts(summary.files);
}

function gateLabel(phase) {
  if (/crossover|frontier/i.test(phase)) return "Novelty frontier";
  if (/real-mask|isic/i.test(phase)) return "Real-mask validation";
  if (/prototype|smoke/i.test(phase)) return "Prototype validation";
  if (/review/i.test(phase)) return "Reviewer gate";
  return "Mission gate";
}

function gateUrgency(summary) {
  if (summary.experiment?.alive) return "experiment running";
  if (summary.run?.alive) return "agent running";
  if (summary.brief?.needsAgent) return "needs next agent";
  const blockers = summary.status.blockers || [];
  if (blockers.some((item) => /plain mask|novelty|frontier|decode|blocked/i.test(item))) return "claim risk";
  return "waiting";
}

function getExperimentState(experiment) {
  if (!experiment) return { state: "missing", label: "Missing" };
  if (experiment.alive) return { state: "active", label: "Running" };
  if (experiment.complete) return { state: "complete", label: "Complete" };
  if (experiment.partial) return { state: "partial", label: "Partial" };
  return { state: "idle", label: "Idle" };
}

function renderDecision(summary) {
  const root = document.getElementById("decision-panel");
  const doing = summary.todo.rows.filter((row) => row.Status === "DOING");
  const experiment = summary.experiment || {};
  const run = summary.run || {};
  const progress = experiment.progress || { processed: 0, total: 32 };
  root.innerHTML = `
    <div class="metric-row">
      <span>Active tasks</span><strong>${doing.length}</strong>
    </div>
    <div class="metric-row">
      <span>Autopilot</span><strong>${summary.supervisor?.alive ? "supervising" : "off"}</strong>
    </div>
    <div class="metric-row">
      <span>Supervisor state</span><strong>${escapeHtml(summary.supervisor?.state?.status || "-")}</strong>
    </div>
    <div class="metric-row">
      <span>Agent check</span><strong>${escapeHtml(run.reason || "-")}</strong>
    </div>
    <div class="metric-row">
      <span>Continuation</span><strong>${escapeHtml(summary.watcher?.state?.status || "-")}</strong>
    </div>
    <div class="metric-row">
      <span>Experiment check</span><strong>${escapeHtml(experiment.reason || "-")}</strong>
    </div>
    <div class="metric-row">
      <span>smoke32 progress</span><strong>${escapeHtml(`${progress.processed || 0}/${progress.total || 32}`)}</strong>
    </div>
    <div class="metric-row">
      <span>Estimated finish</span><strong>${escapeHtml(formatEta(experiment.eta))}</strong>
    </div>
    <div class="metric-row">
      <span>Experiment worker</span><strong>${experiment.children?.length ? "python child active" : "no worker child"}</strong>
    </div>
  `;
}

function renderBrief(summary) {
  const brief = summary.brief || {};
  const review = brief.review || {};
  const progress = brief.progress || {};
  const userSummary = brief.userSummary || {};

  text(document.getElementById("review-verdict"), review.verdict || "-");
  text(document.getElementById("result-progress-label"), `${progress.resultProgress || 0}%`);
  text(document.getElementById("paper-progress-label"), `${progress.paperProgress || 0}%`);
  text(document.getElementById("attempt-count"), `${(brief.attempts || []).length} steps`);

  document.getElementById("mission-text").innerHTML = `
    <b>${escapeHtml(userSummary.currentQuestion || "Current question")}</b>
    <span>${escapeHtml(userSummary.currentAnswer || "")}</span>
  `;

  document.getElementById("review-brief").innerHTML = `
    <div class="review-headline">${escapeHtml(review.headline || "-")}</div>
    <div class="claim-box">
      <span>Safe claim boundary</span>
      <p>${escapeHtml(review.safeClaim || "-")}</p>
    </div>
    <div class="mustfix-list">
      ${(review.mustFix || []).map((item) => `<div>${escapeHtml(item)}</div>`).join("") || '<div class="muted">No must-fix items parsed.</div>'}
    </div>
  `;

  renderProgressCard("result-progress", progress.resultProgress || 0, progress.resultEta || "-", [
    ["Crossover", summary.experiment?.complete ? "done" : "running"],
    ["Frontier", brief.frontier?.exists ? "done" : "missing"],
    ["Claim write-back", taskStatus(summary.todo, "T017E") === "DONE" ? "done" : summary.run?.alive ? "running" : "pending"],
  ]);
  renderProgressCard("paper-progress", progress.paperProgress || 0, progress.paperEta || "-", [
    ["Deliverables", `${summary.status.deliverables?.filter((row) => /drafted|done|complete/i.test(row.Status || "")).length || 0}/${summary.status.deliverables?.length || 0}`],
    ["Clinical proxy", taskStatus(summary.todo, "T015")],
    ["Synthetic check", taskStatus(summary.todo, "T016")],
  ]);

  const timeline = document.getElementById("attempt-timeline");
  timeline.innerHTML = (brief.attempts || [])
    .map(
      (item, index) => `
        <article class="attempt-item ${String(item.status || "").toLowerCase()}">
          <span>${index + 1}</span>
          <div>
            <header><b>${escapeHtml(item.label || "")}</b><em>${escapeHtml(item.status || "")}</em></header>
            <p>${escapeHtml(item.detail || "")}</p>
          </div>
        </article>`,
    )
    .join("");
}

function renderProgressCard(id, percent, etaText, facts) {
  const value = Math.max(0, Math.min(100, Number(percent || 0)));
  const root = document.getElementById(id);
  root.innerHTML = `
    <div class="big-progress">
      <strong>${value}%</strong>
      <div class="progress-bar"><span style="width:${value}%"></span></div>
    </div>
    <p>${escapeHtml(etaText)}</p>
    <div class="mini-facts">
      ${facts.map(([label, value]) => `<div><span>${escapeHtml(label)}</span><b>${escapeHtml(value)}</b></div>`).join("")}
    </div>
  `;
}

function taskStatus(todo, id) {
  return todo?.rows?.find((row) => row.ID === id)?.Status || "TODO";
}

function renderWorkflow(summary) {
  const root = document.getElementById("workflow-map");
  const rows = summary.todo.rows || [];
  const deliverables = summary.status.deliverables || [];
  const drafted = deliverables.filter((row) => /drafted|done|complete/i.test(row.Status || "")).length;
  text(document.getElementById("workflow-summary"), `${drafted}/${deliverables.length} drafted`);
  root.innerHTML = WORKFLOW_NODES.map((node, index) => {
    const row = rows.find((item) => item.ID === node.id);
    const status = row?.Status || (index < 5 ? "DONE" : "TODO");
    return `
      <article class="workflow-node ${status.toLowerCase()}">
        <span>${index + 1}</span>
        <strong>${escapeHtml(node.label)}</strong>
        <small>${escapeHtml(status)}</small>
      </article>`;
  }).join("");
}

function renderTodo(todo) {
  const counts = document.getElementById("todo-counts");
  const statusOrder = ["DOING", "BLOCKED", "TODO", "DONE"];
  counts.innerHTML = statusOrder
    .filter((key) => todo.counts[key] !== undefined)
    .map((key) => `<span class="count-chip ${key.toLowerCase()}">${key} <b>${todo.counts[key]}</b></span>`)
    .join("");
  text(document.getElementById("todo-summary"), `${todo.counts.DOING || 0} active / ${todo.rows.length} total`);

  const priority = { DOING: 0, BLOCKED: 1, TODO: 2, DONE: 3 };
  const focusRows = todo.rows
    .slice()
    .reverse()
    .sort((a, b) => (priority[a.Status] ?? 9) - (priority[b.Status] ?? 9));
  const root = document.getElementById("todo-focus");
  root.innerHTML = focusRows.length
    ? focusRows
        .map(
          (row) => `
            <article class="todo-item ${String(row.Status || "").toLowerCase()}">
              <header><b>${escapeHtml(row.ID || "")}</b><span>${escapeHtml(row.Status || "")}</span></header>
              <p>${escapeHtml(row.Task || "")}</p>
              <small>${escapeHtml(row["Target Artifact"] || "")}</small>
            </article>`,
        )
        .join("")
    : '<p class="muted">No active tasks.</p>';
}

function renderExperiment(experiment) {
  const root = document.getElementById("experiment-panel");
  const progress = experiment?.progress || { processed: 0, total: 32, percent: 0, candidatePoints: 0 };
  const stateText = experiment?.alive ? "running" : experiment?.complete ? "complete" : "idle";
  text(document.getElementById("experiment-state"), stateText);
  text(document.getElementById("experiment-progress-label"), `${progress.processed}/${progress.total}`);
  root.innerHTML = `
    <div class="metric-row">
      <span>Name</span><strong>${escapeHtml(experiment?.name || "-")}</strong>
    </div>
    <div class="progress-block">
      <div class="progress-head"><span>Progress</span><strong>${progress.processed}/${progress.total}</strong></div>
      <div class="progress-bar"><span style="width:${progress.percent}%"></span></div>
    </div>
    <div class="metric-grid">
      <div><span>PID</span><strong>${escapeHtml(experiment?.pid || "-")}</strong></div>
      <div><span>Alive</span><strong>${experiment?.alive ? "yes" : "no"}</strong></div>
      <div><span>Worker</span><strong>${escapeHtml(experiment?.children?.[0]?.pid || "-")}</strong></div>
      <div><span>tmux</span><strong>${experiment?.tmux?.exists ? "yes" : "no"}</strong></div>
      <div><span>Check</span><strong>${escapeHtml(experiment?.reason || "-")}</strong></div>
      <div><span>Candidate rows</span><strong>${escapeHtml(progress.candidatePoints || 0)}</strong></div>
      <div><span>ETA</span><strong>${escapeHtml(formatEta(experiment?.eta))}</strong></div>
      <div><span>Speed</span><strong>${escapeHtml(formatSpeed(experiment?.eta))}</strong></div>
      <div><span>Exit</span><strong>${escapeHtml(experiment?.exitCode || "-")}</strong></div>
    </div>
    <div class="path-box">${escapeHtml(experiment?.root || "-")}</div>
  `;
  text(document.getElementById("experiment-log"), [experiment?.logTail || "", experiment?.errTail || ""].filter(Boolean).join("\n"));
}

function renderRisks(values) {
  const root = document.getElementById("blockers");
  text(document.getElementById("risk-count"), String(values.length));
  if (!values.length) {
    root.innerHTML = '<li class="muted">No recorded risks.</li>';
    return;
  }
  root.innerHTML = rankRisks(values)
    .map(
      (risk) => `
        <li class="${risk.level}">
          <span>${escapeHtml(risk.label)}</span>
          <p>${escapeHtml(risk.text)}</p>
        </li>`,
    )
    .join("");
}

function rankRisks(values) {
  return values.map((value) => {
    const lower = value.toLowerCase();
    if (/frontier|plain mask|redistribution|novelty|decode|hard gate/.test(lower)) {
      return { text: value, level: "high", label: "Method risk" };
    }
    if (/synthetic|proxy|unimplemented|running|batch|runtime|partial/.test(lower)) {
      return { text: value, level: "medium", label: "Evidence gap" };
    }
    return { text: value, level: "low", label: "Context" };
  });
}

function renderEvidence(summary) {
  const root = document.getElementById("evidence-panel");
  const blockers = summary.status.blockers || [];
  const verdict = blockers.some((item) => /plain mask|frontier|novelty/i.test(item)) ? "Narrow claim" : "Open";
  text(document.getElementById("evidence-state"), verdict);
  const items = [
    ["Primary gate", /crossover|frontier/i.test(summary.status.topBullets["Current phase"] || "") ? "Crossover frontier" : "Real-mask validation"],
    ["Current verdict", verdict],
    ["Data", blockers.some((item) => /training archives/i.test(item)) ? "ISIC ready" : "Validation subset"],
    ["Reviewer", summary.status.topBullets.Reviewer || "-"],
  ];
  root.innerHTML = items
    .map(([label, value]) => `<div class="metric-row"><span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong></div>`)
    .join("");
}

function renderRun(run) {
  text(document.getElementById("events-log"), run.eventsTail || "");
  text(document.getElementById("stderr-log"), run.stderrTail || "");
  text(document.getElementById("last-message"), run.lastMessage || "");
  renderEventStream(run.timeline || []);
  renderStderrSummary(run.stderrTail || "");
  syncRawToggle();
  syncStderrToggle();
}

function renderEventStream(items) {
  const root = document.getElementById("event-stream");
  if (!items.length) {
    root.innerHTML = '<div class="muted">No event stream yet.</div>';
    return;
  }
  root.innerHTML = items
    .slice()
    .reverse()
    .map((item) => {
      const kind = item.kind || "event";
      const full = item.text || "";
      const summary = summarizeEvent(item);
      const extra =
        kind === "command" && item.exitCode !== undefined && item.exitCode !== null
          ? `<span class="event-badge">exit ${escapeHtml(item.exitCode)}</span>`
          : "";
      const details =
        full.length > summary.length + 8 ? `<details><summary>details</summary><pre>${escapeHtml(full)}</pre></details>` : "";
      return `<article class="event-card ${kind}"><span>${escapeHtml(kindLabel(kind))}</span><p>${escapeHtml(summary)}</p>${extra}${details}</article>`;
    })
    .join("");
}

function summarizeEvent(item) {
  if (item.kind === "command") return summarizeCommand(item.text || "");
  if (item.kind === "tool") return (item.text || "").replace("claude-review:", "Claude review · ");
  const compact = (item.text || "").replace(/\s+/g, " ").trim();
  if (/current round is complete/i.test(compact)) return "Round completed; waiting for full smoke32 frontier.";
  if (/implemented the next substantive/i.test(compact)) return "Instrumentation added; partial frontier supports narrower claim.";
  return compact.length > 160 ? `${compact.slice(0, 160)}...` : compact;
}

function summarizeCommand(commandText) {
  const normalized = commandText.replace(/^\/bin\/bash -lc\s+/, "").replace(/\s+/g, " ").trim();
  const rules = [
    [/analyze_crossover_gate\.py/, "Generated crossover frontier analysis"],
    [/eval_isic_batch\.py/, "Ran ISIC batch evaluation"],
    [/candidate_crossover|frontier_summary/, "Inspected crossover frontier outputs"],
    [/per_variant_metrics|summary\.partial/, "Checked partial evaluation metrics"],
    [/REAL_MASK_GATE_REVIEW/, "Read real-mask Claude review"],
    [/INITIAL_RESULTS_TABLE/, "Updated or inspected initial results"],
    [/METHOD_DESIGN/, "Reviewed method claim boundary"],
    [/TODO_QUEUE|BIBM_STATUS/, "Updated ARIS state files"],
  ];
  for (const [pattern, label] of rules) {
    if (pattern.test(normalized)) return label;
  }
  return normalized.length > 92 ? `${normalized.slice(0, 92)}...` : normalized;
}

function renderStderrSummary(stderrText) {
  const root = document.getElementById("stderr-summary");
  const lines = stderrText.split("\n").map((line) => line.trim()).filter(Boolean);
  root.innerHTML = lines.length
    ? lines.map((line) => `<div class="stderr-line">${escapeHtml(line)}</div>`).join("")
    : '<div class="muted">No stderr output.</div>';
}

function renderList(id, values, emptyText) {
  const root = document.getElementById(id);
  root.innerHTML = values.length
    ? values.slice(0, 5).map((value) => `<li>${escapeHtml(value)}</li>`).join("")
    : `<li class="muted">${escapeHtml(emptyText || "None")}</li>`;
}

function renderArtifacts(files) {
  const root = document.getElementById("artifact-list");
  root.innerHTML = files
    .map((file) => {
      const active = file.path === state.selectedPath ? "active" : "";
      const status = file.exists ? "present" : "missing";
      return `
        <li>
          <button class="artifact-link ${active}" data-path="${escapeAttr(file.path)}">
            <span>${escapeHtml(file.path)}</span>
            <small>${status}${file.exists ? ` · ${formatBytes(file.size)}` : ""}</small>
          </button>
        </li>`;
    })
    .join("");

  root.querySelectorAll("button[data-path]").forEach((button) => {
    button.addEventListener("click", () => {
      state.selectedPath = button.dataset.path;
      loadArtifact(state.selectedPath).catch(showPreviewError);
      renderArtifacts(files);
    });
  });
}

async function loadArtifact(relativePath) {
  const payload = await fetchJson(`/api/file?path=${encodeURIComponent(relativePath)}`);
  text(document.getElementById("preview-meta"), `${payload.path} · ${formatDate(payload.mtime)} · ${formatBytes(payload.size)}`);
  text(document.getElementById("artifact-preview"), payload.content || "");
  renderArtifactMarkdown(payload.content || "");
  syncArtifactToggle();
}

function renderArtifactMarkdown(markdownText) {
  const root = document.getElementById("artifact-rendered");
  if (!markdownText.trim()) {
    root.innerHTML = '<p class="muted">Empty document.</p>';
    return;
  }
  root.innerHTML = window.marked ? window.marked.parse(markdownText) : `<pre>${escapeHtml(markdownText)}</pre>`;
}

function syncRawToggle() {
  const shell = document.getElementById("raw-events-shell");
  const button = document.getElementById("toggle-raw-events");
  shell.classList.toggle("hidden", !state.rawEventsVisible);
  button.textContent = state.rawEventsVisible ? "Hide raw events" : "Raw events";
}

function syncStderrToggle() {
  const shell = document.getElementById("raw-stderr-shell");
  const button = document.getElementById("toggle-raw-stderr");
  shell.classList.toggle("hidden", !state.rawStderrVisible);
  button.textContent = state.rawStderrVisible ? "Hide raw stderr" : "Raw stderr";
}

function syncArtifactToggle() {
  const shell = document.getElementById("artifact-raw-shell");
  const rendered = document.getElementById("artifact-rendered");
  const button = document.getElementById("toggle-raw-artifact");
  shell.classList.toggle("hidden", !state.rawArtifactVisible);
  rendered.classList.toggle("hidden", state.rawArtifactVisible);
  button.textContent = state.rawArtifactVisible ? "Rendered Markdown" : "Raw Markdown";
}

function setView(view) {
  state.view = view;
  document.querySelectorAll(".view").forEach((node) => node.classList.toggle("active", node.id === `view-${view}`));
  document.querySelectorAll(".nav-item").forEach((node) => node.classList.toggle("active", node.dataset.view === view));
  const activeView = document.getElementById(`view-${view}`);
  text(document.getElementById("page-title"), activeView?.dataset.title || "Overview");
  window.location.hash = view;
}

function showPreviewError(error) {
  text(document.getElementById("preview-meta"), "Preview unavailable");
  text(document.getElementById("artifact-preview"), String(error));
  document.getElementById("artifact-rendered").innerHTML = `<p class="muted">${escapeHtml(String(error))}</p>`;
}

function kindLabel(kind) {
  return { agent: "Agent", command: "Run", tool: "Review", error: "Error" }[kind] || "Event";
}

function cleanInline(value) {
  return String(value).replaceAll("`", "").trim();
}

function formatDate(value) {
  return value ? new Date(value).toLocaleString() : "unknown time";
}

function formatBytes(value) {
  const bytes = Number(value || 0);
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatEta(eta) {
  if (!eta?.etaAt) return "-";
  const when = new Date(eta.etaAt);
  if (Number.isNaN(when.getTime())) return eta.etaAt;
  const remainingSeconds = Math.max(Math.round((when.getTime() - Date.now()) / 1000), 0);
  const minutes = Math.floor(remainingSeconds / 60);
  const seconds = remainingSeconds % 60;
  return `${when.toLocaleTimeString()} (${minutes}m ${seconds}s)`;
}

function formatSpeed(eta) {
  if (!eta?.secondsPerImage) return "-";
  return `${eta.secondsPerImage}s/img`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function escapeAttr(value) {
  return escapeHtml(value);
}

async function refresh() {
  try {
    const summary = await fetchJson("/api/summary");
    renderSummary(summary);
    if (summary.files.some((file) => file.path === state.selectedPath && file.exists)) {
      await loadArtifact(state.selectedPath);
    }
  } catch (error) {
    text(document.getElementById("status-pill"), "error");
    text(document.getElementById("sync-state"), String(error));
  }
}

document.querySelectorAll(".nav-item").forEach((button) => {
  button.addEventListener("click", () => setView(button.dataset.view));
});

document.getElementById("toggle-raw-events").addEventListener("click", () => {
  state.rawEventsVisible = !state.rawEventsVisible;
  syncRawToggle();
});

document.getElementById("toggle-raw-stderr").addEventListener("click", () => {
  state.rawStderrVisible = !state.rawStderrVisible;
  syncStderrToggle();
});

document.getElementById("toggle-raw-artifact").addEventListener("click", () => {
  state.rawArtifactVisible = !state.rawArtifactVisible;
  syncArtifactToggle();
});

document.getElementById("manual-refresh").addEventListener("click", () => refresh());

setView(window.location.hash.replace("#", "") || "overview");
refresh();
setInterval(refresh, 300000);
