const http = require("http");
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");
const { URL } = require("url");

const HOST = process.env.ARIS_DASHBOARD_HOST || "127.0.0.1";
const PORT = Number(process.env.ARIS_DASHBOARD_PORT || 3217);

const DASHBOARD_ROOT = __dirname;
const PROJECT_ROOT = path.resolve(DASHBOARD_ROOT, "..");
const PUBLIC_DIR = path.join(DASHBOARD_ROOT, "public");
const RUNS_DIR = path.join(PROJECT_ROOT, ".aris", "runs");
const EVAL_ROOT = "/data/wyt/datasets/medtrace-aris/eval";
const FALLBACK_EXPERIMENT_DIR = path.join(EVAL_ROOT, "isic_smoke32_crossover_gate");
const REMOTE_231_EXPERIMENT_DIR = path.join(EVAL_ROOT, "lcdp_search_validation100_proxy_aware");
const REMOTE_231_WATCH_STATE = path.join(PROJECT_ROOT, ".aris", "remote_231_proxy_aware_scaleup_watch_state.json");
const REMOTE_231_WATCH_PID = path.join(PROJECT_ROOT, ".aris", "remote_231_proxy_aware_scaleup_watcher.pid");
const REMOTE_231_WATCH_LOG = path.join(PROJECT_ROOT, ".aris", "remote_231_proxy_aware_scaleup_watch.log");
const CODEX_COMMAND_PATTERNS = [/codex/i, /@openai\/codex/i];
const EXPERIMENT_COMMAND_PATTERNS = [
  /eval_isic_batch\.py/,
  /eval_lcdp_search\.py/,
  /eval_lesion_proxy\.py/,
  /isic_smoke32_crossover_gate/,
  /lcdp_search_smoke32/,
  /lcdp_search_validation100/,
  /lesion_proxy_lcdp/,
];
const REVIEW_PATH = path.join(PROJECT_ROOT, "review-stage", "REAL_MASK_GATE_REVIEW.md");
const FRONTIER_PATH = path.join(FALLBACK_EXPERIMENT_DIR, "analysis_full", "frontier_summary_jpeg70.md");

const REQUIRED_FILES = [
  "RESEARCH_BRIEF.md",
  "AGENTS.md",
  "BASELINE_SELECTION.md",
  "DATA_PLAN.md",
  "RELATED_WORK_SUMMARY.md",
  "PROBLEM_DEFINITION.md",
  "METHOD_DESIGN.md",
  "EXPERIMENT_PLAN.md",
  "INITIAL_RESULTS_TABLE.md",
  "ROBUSTNESS_EXPERIMENT_DESIGN.md",
  "PAPER_PLAN.md",
  "FINAL_STAGE_REPORT.md",
  ".aris/BIBM_STATUS.md",
  ".aris/TODO_QUEUE.md",
  ".aris/BIBM_TASK_PROMPT.md",
  ".aris/LIVE_PROGRESS.md",
];

const ALLOWED_EXTENSIONS = new Set([
  ".md",
  ".jsonl",
  ".log",
  ".txt",
  ".yml",
  ".yaml",
  ".sh",
]);

function sendJson(res, statusCode, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(statusCode, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  });
  res.end(body);
}

function sendText(res, statusCode, text, contentType = "text/plain; charset=utf-8") {
  res.writeHead(statusCode, {
    "Content-Type": contentType,
    "Cache-Control": "no-store",
  });
  res.end(text);
}

function safeRead(filePath) {
  try {
    return fs.readFileSync(filePath, "utf8");
  } catch {
    return null;
  }
}

function statInfo(filePath) {
  try {
    const stat = fs.statSync(filePath);
    return {
      exists: true,
      size: stat.size,
      mtime: stat.mtime.toISOString(),
    };
  } catch {
    return {
      exists: false,
      size: 0,
      mtime: null,
    };
  }
}

function extractSection(markdown, heading) {
  const pattern = new RegExp(`^## ${escapeRegex(heading)}\\n([\\s\\S]*?)(?=^## |\\Z)`, "m");
  const match = markdown.match(pattern);
  return match ? match[1].trim() : "";
}

function escapeRegex(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function parseMarkdownTable(sectionText) {
  const lines = sectionText
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.startsWith("|"));

  if (lines.length < 2) {
    return [];
  }

  const headers = splitTableRow(lines[0]);
  const rows = [];

  for (const line of lines.slice(2)) {
    const values = splitTableRow(line);
    if (!values.length) {
      continue;
    }
    const row = {};
    headers.forEach((header, index) => {
      row[header] = normalizeCell(values[index] || "");
    });
    rows.push(row);
  }

  return rows;
}

function splitTableRow(line) {
  return line
    .split("|")
    .slice(1, -1)
    .map((cell) => cell.trim());
}

function normalizeCell(value) {
  return value.replace(/`/g, "").trim();
}

function parseStatus(markdown) {
  const topBullets = {};
  const topSection = markdown.split(/^## /m)[0] || "";
  for (const line of topSection.split("\n")) {
    const match = line.match(/^- ([^:]+):\s*(.+)$/);
    if (match) {
      topBullets[match[1].trim()] = normalizeCell(match[2].trim());
    }
  }

  const deliverables = parseMarkdownTable(extractSection(markdown, "Deliverables"));
  const blockers = extractBulletList(extractSection(markdown, "Current Risks / Blockers"));
  const nextAction = extractBulletList(extractSection(markdown, "Next Concrete Action"));

  return {
    topBullets,
    deliverables,
    blockers,
    nextAction,
  };
}

function extractBulletList(sectionText) {
  return sectionText
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.startsWith("- "))
    .map((line) => line.slice(2).trim());
}

function extractNumberedList(sectionText) {
  return sectionText
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => /^\d+\.\s+/.test(line))
    .map((line) => line.replace(/^\d+\.\s+/, "").trim());
}

function parseTodo(markdown) {
  const rows = parseMarkdownTable(markdown);
  const counts = {};
  for (const row of rows) {
    const status = row.Status || "UNKNOWN";
    counts[status] = (counts[status] || 0) + 1;
  }
  return { rows, counts };
}

function latestRunDir() {
  const latestLink = path.join(RUNS_DIR, "latest");
  try {
    const resolved = fs.realpathSync(latestLink);
    return resolved;
  } catch {
    return null;
  }
}

function tailLines(text, maxLines) {
  const lines = text.split("\n").filter(Boolean);
  return lines.slice(-maxLines).join("\n");
}

function newestFirstLines(text) {
  return text
    .split("\n")
    .filter(Boolean)
    .reverse()
    .join("\n");
}

function parseDate(value) {
  if (!value || !String(value).trim()) {
    return null;
  }
  const timestamp = Date.parse(value);
  return Number.isNaN(timestamp) ? null : new Date(timestamp);
}

function estimateExperimentEta(root, summary, total, progressJson = null) {
  const startedAtText = (safeRead(path.join(root, "started_at")) || "").trim();
  const finishedAt = (safeRead(path.join(root, "finished_at")) || "").trim();
  const log =
    safeRead(path.join(root, "run.log")) ||
    safeRead(path.join(root, "run_232_validation100.log")) ||
    safeRead(path.join(root, "run_231_validation100.log")) ||
    "";
  const startedAt = parseDate(startedAtText);
  const processed = Number(progressJson?.processed_images || summary?.num_images || 0);
  const resumeMatch = log.match(/Resuming with (\d+) completed images/);
  const initialCompleted = resumeMatch ? Number(resumeMatch[1]) : 0;
  const activeProcessed = Math.max(processed - initialCompleted, 0);
  const nowMs = Date.now();
  const elapsedSeconds = startedAt ? Math.max((nowMs - startedAt.getTime()) / 1000, 0) : 0;
  const secondsPerImage = activeProcessed ? elapsedSeconds / activeProcessed : null;
  const remaining = Math.max(total - processed, 0);
  const etaAt =
    finishedAt ||
    (secondsPerImage && remaining ? new Date(nowMs + remaining * secondsPerImage * 1000).toISOString() : "");
  return {
    generatedAt: new Date(nowMs).toISOString(),
    startedAt: startedAtText,
    processed,
    total,
    initialCompleted,
    activeProcessed,
    remaining,
    elapsedSeconds: Math.round(elapsedSeconds),
    secondsPerImage: secondsPerImage ? Math.round(secondsPerImage) : null,
    etaAt,
  };
}

function readProcCmdline(pid) {
  try {
    return fs.readFileSync(`/proc/${Number(pid)}/cmdline`, "utf8").replace(/\0/g, " ").trim();
  } catch {
    return "";
  }
}

function readProcStat(pid) {
  try {
    const stat = fs.readFileSync(`/proc/${Number(pid)}/stat`, "utf8");
    const match = stat.match(/^\d+\s+\(.+\)\s+(\S+)/);
    return match ? match[1] : "";
  } catch {
    return "";
  }
}

function processExists(pid) {
  if (!pid || !/^\d+$/.test(String(pid))) {
    return false;
  }
  try {
    process.kill(Number(pid), 0);
    return true;
  } catch {
    return false;
  }
}

function processAlive(pid, patterns = []) {
  const exists = processExists(pid);
  const state = exists ? readProcStat(pid) : "";
  const cmdline = exists ? readProcCmdline(pid) : "";
  const zombie = state === "Z";
  const matches = !patterns.length || patterns.some((pattern) => pattern.test(cmdline));
  return {
    pid: String(pid || ""),
    exists,
    state,
    zombie,
    cmdline,
    matches,
    alive: Boolean(exists && !zombie && matches),
  };
}

function childProcesses(pid) {
  if (!pid || !/^\d+$/.test(String(pid))) {
    return [];
  }
  try {
    const output = execFileSync("pgrep", ["-P", String(pid), "-a"], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
    });
    return output
      .split("\n")
      .filter(Boolean)
      .map((line) => {
        const match = line.match(/^(\d+)\s*(.*)$/);
        return {
          pid: match ? match[1] : "",
          cmdline: match ? match[2] : line,
        };
      });
  } catch {
    return [];
  }
}

function tmuxSessionInfo(sessionName) {
  try {
    const output = execFileSync(
      "tmux",
      ["list-panes", "-t", sessionName, "-F", "#{session_name}\t#{pane_pid}\t#{pane_current_command}\t#{pane_dead}"],
      { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] },
    );
    const panes = output
      .split("\n")
      .filter(Boolean)
      .map((line) => {
        const [session, panePid, command, dead] = line.split("\t");
        return {
          session,
          panePid,
          command,
          dead: dead === "1",
        };
      });
    return {
      exists: panes.length > 0,
      panes,
    };
  } catch {
    return {
      exists: false,
      panes: [],
    };
  }
}

function parseLaunchMeta(meta) {
  const out = {};
  for (const line of meta.split("\n")) {
    const match = line.match(/^([^=]+)=(.*)$/);
    if (match) {
      out[match[1].trim()] = match[2].trim();
    }
  }
  return out;
}

function anyChildMatches(children, patterns) {
  return children.some((child) => patterns.some((pattern) => pattern.test(child.cmdline || "")));
}

function agentReason(processInfo, childMatch, sessionInfo) {
  if (processInfo.alive) {
    return "codex pid active";
  }
  if (childMatch) {
    return "codex child active";
  }
  if (sessionInfo.exists && sessionInfo.panes.some((pane) => !pane.dead && /codex/i.test(pane.command || ""))) {
    return "codex tmux pane active";
  }
  if (!processInfo.exists) {
    return "pid not found";
  }
  if (processInfo.zombie) {
    return "pid is zombie";
  }
  return processInfo.matches ? "not running" : "pid command mismatch";
}

function experimentReason({ exitCode, finishedAt, processInfo, childMatch, tmuxInfo }) {
  if (exitCode || finishedAt) {
    return `finished${exitCode ? ` exit ${exitCode}` : ""}`;
  }
  if (processInfo.exists && !processInfo.zombie && childMatch) {
    return tmuxInfo.exists ? "python worker active with tmux pane" : "python worker active; tmux not visible";
  }
  if (!processInfo.exists) {
    return "launcher pid not found";
  }
  if (processInfo.zombie) {
    return "launcher pid is zombie";
  }
  return childMatch ? "worker match without launcher" : "no matching python worker";
}

function readRunInfo() {
  const runDir = latestRunDir();
  if (!runDir) {
    return {
      available: false,
    };
  }

  const meta = safeRead(path.join(runDir, "launch_meta.txt")) || "";
  const events = safeRead(path.join(runDir, "events.jsonl")) || "";
  const stderr = safeRead(path.join(runDir, "stderr.log")) || "";
  const lastMessage = safeRead(path.join(runDir, "last_message.txt")) || "";
  const pid = (safeRead(path.join(runDir, "pid")) || "").trim();
  const metaInfo = parseLaunchMeta(meta);
  const sessionInfo = metaInfo.session ? tmuxSessionInfo(metaInfo.session) : { exists: false, panes: [] };
  const processInfo = processAlive(pid, CODEX_COMMAND_PATTERNS);
  const children = childProcesses(pid);
  const childMatch = anyChildMatches(children, CODEX_COMMAND_PATTERNS);
  const tmuxCodexLive = sessionInfo.exists && sessionInfo.panes.some((pane) => !pane.dead && /codex/i.test(pane.command || ""));
  const alive = Boolean(processInfo.alive || childMatch || tmuxCodexLive);

  return {
    available: true,
    runDir,
    meta,
    metaInfo,
    pid,
    alive,
    reason: agentReason(processInfo, childMatch, sessionInfo),
    processInfo,
    children,
    tmux: sessionInfo,
    eventsTail: newestFirstLines(events),
    stderrTail: newestFirstLines(stderr),
    lastMessage,
    timeline: parseEventTimeline(events),
  };
}

function readWatcherInfo() {
  const statePath = path.join(PROJECT_ROOT, ".aris", "crossover_watch_state.json");
  const pidPath = path.join(PROJECT_ROOT, ".aris", "crossover_watcher.pid");
  const logPath = path.join(PROJECT_ROOT, ".aris", "crossover_watch.log");
  const etaPath = path.join(PROJECT_ROOT, ".aris", "crossover_eta.json");
  const state = readJson(statePath) || {};
  const pid = (safeRead(pidPath) || "").trim();
  const processInfo = processAlive(pid);
  return {
    state,
    pid,
    alive: processInfo.exists && !processInfo.zombie,
    processInfo,
    logTail: newestFirstLines(safeRead(logPath) || ""),
    eta: readJson(etaPath) || null,
  };
}

function readRemote231WatcherInfo() {
  const pid = (safeRead(REMOTE_231_WATCH_PID) || "").trim();
  const processInfo = processAlive(pid);
  return {
    state: readJson(REMOTE_231_WATCH_STATE) || {},
    pid,
    alive: processInfo.exists && !processInfo.zombie,
    processInfo,
    logTail: newestFirstLines(safeRead(REMOTE_231_WATCH_LOG) || ""),
  };
}

function readAutopilotSupervisorInfo() {
  const statePath = path.join(PROJECT_ROOT, ".aris", "autopilot_supervisor_state.json");
  const pidPath = path.join(PROJECT_ROOT, ".aris", "autopilot_supervisor.pid");
  const metaPath = path.join(PROJECT_ROOT, ".aris", "autopilot_supervisor.meta");
  const logPath = path.join(PROJECT_ROOT, ".aris", "autopilot_supervisor.log");
  const pid = (safeRead(pidPath) || "").trim();
  const processInfo = processAlive(pid);
  const meta = safeRead(metaPath) || "";
  const metaInfo = parseLaunchMeta(meta);
  const sessionInfo = metaInfo.session ? tmuxSessionInfo(metaInfo.session) : { exists: false, panes: [] };
  const alive = Boolean(processInfo.exists && !processInfo.zombie) || Boolean(sessionInfo.exists);
  return {
    state: readJson(statePath) || {},
    pid,
    metaInfo,
    alive,
    processInfo,
    tmux: sessionInfo,
    logTail: newestFirstLines(safeRead(logPath) || ""),
  };
}

function readExperimentInfo() {
  const root = findCurrentExperimentRoot();
  const remoteStatus = readJson(path.join(root, "remote_status.json")) || null;
  const remoteWatcher = root === REMOTE_231_EXPERIMENT_DIR ? readRemote231WatcherInfo() : null;
  const pid = (safeRead(path.join(root, "pid")) || "").trim() || String(remoteStatus?.remote_python_pid || "");
  const progressJson = readJson(path.join(root, "progress.json"));
  const summary = readJson(path.join(root, "summary.partial.json")) || readJson(path.join(root, "summary.json")) || progressJson;
  const finalSummary = readJson(path.join(root, "summary.json"));
  const candidateSummary =
    readJson(path.join(root, "candidate_crossover.partial.json")) || readJson(path.join(root, "candidate_crossover.json"));
  const candidateRows = countCsvRows(path.join(root, "candidate_metrics.partial.csv")) || countCsvRows(path.join(root, "candidate_metrics.csv"));
  const log =
    safeRead(path.join(root, "run.log")) ||
    safeRead(path.join(root, "run_232_validation100.log")) ||
    safeRead(path.join(root, "run_231_validation100.log")) ||
    "";
  const err = safeRead(path.join(root, "run.err")) || "";
  const progress = experimentProgress(summary, candidateSummary, progressJson, candidateRows);
  const eta = estimateExperimentEta(root, summary, progress.total, progressJson);
  const exitCode = (safeRead(path.join(root, "exit_code")) || "").trim();
  const finishedAt = (safeRead(path.join(root, "finished_at")) || "").trim();
  const processInfo = processAlive(pid);
  const children = childProcesses(pid);
  const childMatch = anyChildMatches(children, EXPERIMENT_COMMAND_PATTERNS);
  const tmuxInfo = findExperimentTmuxInfo(root);
  const remoteAlive = Boolean(
    root === REMOTE_231_EXPERIMENT_DIR &&
      !exitCode &&
      !finishedAt &&
      progressJson?.status === "running" &&
      remoteStatus?.remote_process_alive &&
      remoteWatcher?.alive
  );
  const alive = Boolean(remoteAlive || (!exitCode && !finishedAt && processInfo.exists && !processInfo.zombie && childMatch));
  const reason = remoteAlive
    ? `remote ${remoteStatus.host || "231"} python ${remoteStatus.remote_python_pid || "active"}; watcher active`
    : experimentReason({ exitCode, finishedAt, processInfo, childMatch, tmuxInfo });
  return {
    name: path.basename(root),
    root,
    pid,
    alive,
    reason,
    processInfo,
    children: remoteAlive
      ? [{ pid: String(remoteStatus.remote_python_pid || ""), cmdline: remoteStatus.remote_cmdline || "remote eval_lcdp_search.py" }]
      : children,
    tmux: tmuxInfo,
    remote: remoteStatus ? { ...remoteStatus, watcher: remoteWatcher } : null,
    progress,
    eta,
    partial: Boolean(summary && !finalSummary && progressJson?.status !== "complete"),
    complete: Boolean(finalSummary || progressJson?.status === "complete" || finishedAt),
    summary,
    candidateSummary,
    logTail: newestFirstLines(log),
    errTail: newestFirstLines(err),
    startedAt: (safeRead(path.join(root, "started_at")) || "").trim(),
    finishedAt,
    exitCode,
  };
}

function readJson(filePath) {
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf8"));
  } catch {
    return null;
  }
}

function countCsvRows(filePath) {
  try {
    const text = fs.readFileSync(filePath, "utf8").trim();
    if (!text) {
      return 0;
    }
    return Math.max(text.split("\n").length - 1, 0);
  } catch {
    return 0;
  }
}

function experimentMtime(root) {
  const candidates = [
    "progress.json",
    "remote_status.json",
    "summary.json",
    "summary.partial.json",
    "run.log",
    "run_232_validation100.log",
    "run_231_validation100.log",
    "per_variant_metrics.partial.csv",
    "per_variant_metrics.csv",
  ];
  let latest = 0;
  for (const name of candidates) {
    try {
      latest = Math.max(latest, fs.statSync(path.join(root, name)).mtimeMs);
    } catch {
      // ignore missing files
    }
  }
  return latest;
}

function findCurrentExperimentRoot() {
  try {
    const remoteProgress = readJson(path.join(REMOTE_231_EXPERIMENT_DIR, "progress.json"));
    const remoteStatus = readJson(path.join(REMOTE_231_EXPERIMENT_DIR, "remote_status.json"));
    if (remoteProgress?.status === "running" || remoteStatus?.remote_process_alive) {
      return REMOTE_231_EXPERIMENT_DIR;
    }

    const dirs = fs
      .readdirSync(EVAL_ROOT, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => path.join(EVAL_ROOT, entry.name))
      .filter((dir) => {
        return (
          fs.existsSync(path.join(dir, "progress.json")) ||
          fs.existsSync(path.join(dir, "summary.json")) ||
          fs.existsSync(path.join(dir, "summary.partial.json")) ||
          fs.existsSync(path.join(dir, "run.log"))
        );
      });

    const running = dirs
      .map((dir) => ({ dir, progress: readJson(path.join(dir, "progress.json")), mtime: experimentMtime(dir) }))
      .filter((item) => item.progress?.status === "running")
      .sort((a, b) => b.mtime - a.mtime);
    if (running.length) {
      return running[0].dir;
    }

    const latest = dirs.sort((a, b) => experimentMtime(b) - experimentMtime(a));
    return latest[0] || FALLBACK_EXPERIMENT_DIR;
  } catch {
    return FALLBACK_EXPERIMENT_DIR;
  }
}

function findExperimentTmuxInfo(root) {
  const base = path.basename(root);
  const candidates = [
    "aris_smoke32_crossover",
    `aris_${base}`,
    base,
  ];
  for (const session of candidates) {
    const info = tmuxSessionInfo(session);
    if (info.exists) {
      return info;
    }
  }
  return { exists: false, panes: [] };
}

function readReviewInfo() {
  const markdown = safeRead(REVIEW_PATH) || "";
  const verdictMatches = [...markdown.matchAll(/\*\*Verdict\*\*:\s*`?([^`\n]+)`?/g)];
  const latestVerdict = verdictMatches.length ? verdictMatches[verdictMatches.length - 1][1].trim() : "unknown";
  const mustFix =
    extractNumberedList(extractSection(markdown, "Must-Fix Items From Follow-Up Review")) ||
    extractNumberedList(extractSection(markdown, "Must-Fix Items"));
  const safeClaimSection = extractSection(markdown, "Safe Claim Boundary After Follow-Up Review");
  const safeClaim = extractBulletList(safeClaimSection)[0] || "redistribution remains conditional until full frontier evidence is interpreted";
  return {
    path: path.relative(PROJECT_ROOT, REVIEW_PATH),
    verdict: latestVerdict,
    headline: "Claude blocked the redistribution-novelty claim until a full smoke32 crossover frontier proves a real feasible-envelope gain.",
    safeClaim,
    mustFix: mustFix.slice(0, 4),
  };
}

function readFrontierInfo() {
  const markdown = safeRead(FRONTIER_PATH) || "";
  const verdictLine =
    markdown
      .split("\n")
      .map((line) => line.trim())
      .find((line) => /^- Verdict:/i.test(line)) || "";
  return {
    path: FRONTIER_PATH,
    exists: Boolean(markdown),
    verdict: verdictLine.replace(/^- Verdict:\s*/i, "") || "not available yet",
  };
}

function buildUserProgress({ status, todo, experiment, run }) {
  const rows = todo.rows || [];
  const done = (id) => rows.some((row) => row.ID === id && row.Status === "DONE");
  const doneCount = rows.filter((row) => row.Status === "DONE").length;
  const totalCount = rows.length || 1;
  const activeCount = rows.filter((row) => row.Status === "DOING").length;
  const deliverables = status.deliverables || [];
  const drafted = deliverables.filter((row) => /drafted|done|complete/i.test(row.Status || "")).length;
  const resultProgress = Math.min(
    100,
    Math.round(
      ((experiment?.complete ? 38 : 20) +
        (drafted / Math.max(deliverables.length, 1)) * 28 +
        (doneCount / totalCount) * 24 +
        (run?.alive ? 6 : 0)) /
        0.96,
    ),
  );
  const paperProgress = Math.min(
    100,
    Math.round(
      (drafted / Math.max(deliverables.length, 1)) * 45 +
        (experiment?.complete ? 15 : 5) +
        (rows.some((row) => row.ID === "T015" && row.Status === "DONE") ? 15 : 0) +
        (rows.some((row) => row.ID === "T016" && row.Status === "DONE") ? 10 : 0) +
        (run?.alive ? 5 : 0),
    ),
  );
  const remaining = rows.filter((row) => ["TODO", "DOING", "BLOCKED"].includes(row.Status));
  const paperEta = paperProgress >= 80 ? "hours to 1 day for a first paper draft" : "1-2 focused days after proxy/synthetic checks";
  return {
    resultProgress,
    paperProgress,
    activeCount,
    doneCount,
    totalCount,
    paperEta,
    resultEta:
      experiment?.complete && done("T017E")
        ? "crossover evidence and claim write-back are complete; next usable result depends on T015"
        : experiment?.complete
          ? "usable crossover evidence is available; claim write-back still needs confirmation"
          : "waiting for current experiment",
    remaining: remaining.slice(0, 6),
  };
}

function buildAttemptTimeline({ todo, experiment, watcher, run }) {
  const rows = todo.rows || [];
  const statusFor = (id) => rows.find((row) => row.ID === id)?.Status || "TODO";
  return [
    {
      label: "smoke1 real-mask gate",
      status: statusFor("T014A"),
      detail: "First real lesion-mask check exposed that ours and plain mask scaling were effectively tied.",
    },
    {
      label: "smoke32 crossover batch",
      status: experiment?.complete ? "DONE" : statusFor("T017C"),
      detail: `${experiment?.progress?.processed || 0}/${experiment?.progress?.total || 32} images, ${experiment?.progress?.candidatePoints || 0} candidate rows.`,
    },
    {
      label: "full frontier artifact",
      status: readFrontierInfo().exists ? "DONE" : statusFor("T017E"),
      detail: readFrontierInfo().verdict,
    },
    {
      label: "claim write-back",
      status: run?.alive ? "DOING" : statusFor("T017E"),
      detail:
        statusFor("T017E") === "DONE"
          ? "Results, method, paper plan, and final report were updated after the completed frontier gate."
          : watcher?.state?.status === "continued"
            ? "Continuation agent launched to update results, method, paper plan, and final report."
            : "Waiting for continuation.",
    },
    {
      label: "next evidence blocks",
      status: rows.some((row) => row.ID === "T015" && row.Status === "DONE") ? "DONE" : "TODO",
      detail: "Clinical proxy and synthetic generated-image scope check remain the next BIBM-facing evidence gaps.",
    },
  ];
}

function buildDashboardBrief({ status, todo, experiment, run, watcher }) {
  const review = readReviewInfo();
  const frontier = readFrontierInfo();
  const progress = buildUserProgress({ status, todo, experiment, run });
  const openTasks = (todo.rows || []).filter((row) => ["DOING", "TODO", "BLOCKED"].includes(row.Status));
  const operationalState = run?.alive
    ? "agent-running"
    : experiment?.alive
      ? "experiment-running"
      : experiment?.complete
        ? "between-runs"
        : "idle";
  return {
    review,
    frontier,
    progress,
    operationalState,
    needsAgent: !run?.alive && !experiment?.alive && openTasks.length > 0,
    attempts: buildAttemptTimeline({ todo, experiment, watcher, run }),
    userSummary: {
      currentQuestion: "Can redistribution claim real novelty beyond simple mask scaling?",
      currentAnswer: frontier.exists
        ? "Not yet. Full smoke32 frontier shows no clear Pareto dominance; the safer paper story is lesion-aware post-hoc control."
        : "Still under test. Need the full crossover frontier before locking claims.",
      nextDecision: run?.alive
        ? "Let the active ARIS agent continue the T015/T016 evidence work; do not interrupt unless it records a hard blocker."
        : experiment?.complete
          ? "No ARIS agent or experiment is active now. Start the next bounded evidence block: T015 lesion-analysis proxy."
        : "Start the next bounded evidence block: clinical proxy or synthetic generated-image scope check.",
    },
  };
}

function experimentProgress(summary, candidateSummary, progressJson, candidateRows) {
  const processed = Number(progressJson?.processed_images || summary?.num_images || 0);
  const total = Number(progressJson?.total_images || 32);
  const candidatePoints = candidateRows || candidateSummary?.variants?.ours?.num_rows || summary?.lcdp_candidate_rows || 0;
  return {
    processed,
    total,
    percent: total ? Math.round((processed / total) * 100) : 0,
    candidatePoints,
  };
}

function parseEventTimeline(eventsText) {
  const lines = eventsText.split("\n").filter(Boolean);
  const out = [];
  for (const line of lines) {
    try {
      const parsed = JSON.parse(line);
      if (parsed.type === "item.completed" && parsed.item?.type === "agent_message") {
        out.push({ kind: "agent", text: parsed.item.text || "" });
      } else if (parsed.type === "item.completed" && parsed.item?.type === "command_execution") {
        out.push({
          kind: "command",
          text: parsed.item.command || "",
          exitCode: parsed.item.exit_code,
        });
      } else if (parsed.type === "item.completed" && parsed.item?.type === "mcp_tool_call") {
        out.push({
          kind: "tool",
          text: `${parsed.item.server}:${parsed.item.tool}`,
        });
      } else if (parsed.type === "error") {
        out.push({ kind: "error", text: parsed.message || "Unknown error" });
      }
    } catch {
      // ignore malformed lines
    }
  }
  return out;
}

function listArtifactFiles() {
  return REQUIRED_FILES.map((relativePath) => {
    const absolutePath = path.join(PROJECT_ROOT, relativePath);
    return {
      path: relativePath,
      ...statInfo(absolutePath),
    };
  });
}

function allowedFilePath(relativePath) {
  const requested = path.normalize(relativePath).replace(/^(\.\.(\/|\\|$))+/, "");
  const absolute = path.resolve(PROJECT_ROOT, requested);
  const ext = path.extname(absolute);

  if (!absolute.startsWith(PROJECT_ROOT)) {
    return null;
  }
  if (!ALLOWED_EXTENSIONS.has(ext)) {
    return null;
  }
  if (!fs.existsSync(absolute) || !fs.statSync(absolute).isFile()) {
    return null;
  }
  return absolute;
}

function buildSummary() {
  const statusMarkdown = safeRead(path.join(PROJECT_ROOT, ".aris", "BIBM_STATUS.md")) || "";
  const todoMarkdown = safeRead(path.join(PROJECT_ROOT, ".aris", "TODO_QUEUE.md")) || "";
  const status = parseStatus(statusMarkdown);
  const todo = parseTodo(todoMarkdown);
  const run = readRunInfo();
  const experiment = readExperimentInfo();
  const watcher = readWatcherInfo();
  const supervisor = readAutopilotSupervisorInfo();

  return {
    projectRoot: PROJECT_ROOT,
    refreshedAt: new Date().toISOString(),
    status,
    todo,
    run,
    experiment,
    watcher,
    supervisor,
    brief: buildDashboardBrief({ status, todo, experiment, run, watcher }),
    files: listArtifactFiles(),
  };
}

function serveStatic(reqPath, res) {
  const relative = reqPath === "/" ? "/index.html" : reqPath;
  const absolute = path.join(PUBLIC_DIR, relative);

  if (!absolute.startsWith(PUBLIC_DIR) || !fs.existsSync(absolute) || !fs.statSync(absolute).isFile()) {
    sendText(res, 404, "Not found");
    return;
  }

  const ext = path.extname(absolute);
  const types = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
  };

  sendText(res, 200, fs.readFileSync(absolute, "utf8"), types[ext] || "text/plain; charset=utf-8");
}

const server = http.createServer((req, res) => {
  const requestUrl = new URL(req.url, `http://${req.headers.host || `${HOST}:${PORT}`}`);

  if (requestUrl.pathname === "/api/summary") {
    sendJson(res, 200, buildSummary());
    return;
  }

  if (requestUrl.pathname === "/api/file") {
    const rel = requestUrl.searchParams.get("path") || "";
    const absolute = allowedFilePath(rel);
    if (!absolute) {
      sendJson(res, 404, { error: "File not found or not allowed." });
      return;
    }
    sendJson(res, 200, {
      path: rel,
      content: safeRead(absolute) || "",
      ...statInfo(absolute),
    });
    return;
  }

  serveStatic(requestUrl.pathname, res);
});

server.listen(PORT, HOST, () => {
  console.log(`ARIS dashboard running at http://${HOST}:${PORT}`);
});
