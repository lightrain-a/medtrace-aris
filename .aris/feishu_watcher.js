const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const http = require("http");
const https = require("https");

const PROJECT_ROOT = "/home/wyt/code/medtrace-aris";
const STATUS_FILE = path.join(PROJECT_ROOT, ".aris", "BIBM_STATUS.md");
const TODO_FILE = path.join(PROJECT_ROOT, ".aris", "TODO_QUEUE.md");
const FEISHU_CONFIG = "/home/wyt/.config/aris/feishu.json";
const STATE_FILE = path.join(PROJECT_ROOT, ".aris", "feishu_watcher_state.json");
const SNAPSHOT_FILE = path.join(PROJECT_ROOT, ".aris", "LIVE_PROGRESS.md");

const POLL_MS = Number(process.env.ARIS_FEISHU_POLL_MS || 15000);
const FORCE_SEND_ON_START = process.env.ARIS_FEISHU_FORCE_SEND_ON_START === "1";
let currentTemplateForSend = "blue";

function readJson(filePath) {
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf8"));
  } catch {
    return null;
  }
}

function readText(filePath) {
  try {
    return fs.readFileSync(filePath, "utf8");
  } catch {
    return "";
  }
}

function sha(input) {
  return crypto.createHash("sha256").update(input).digest("hex");
}

function extractTopBullets(markdown) {
  const out = {};
  let inRoundLog = false;
  for (const line of markdown.split("\n")) {
    if (line.startsWith("## Round Log")) {
      inRoundLog = true;
      continue;
    }
    if (inRoundLog && line.startsWith("## ")) {
      inRoundLog = false;
    }
    if (inRoundLog) {
      continue;
    }
    const m = line.match(/^- ([^:]+):\s*(.+)$/);
    if (m) {
      out[m[1].trim()] = m[2].trim().replace(/`/g, "");
    }
  }
  return out;
}

function extractSection(markdown, heading) {
  const re = new RegExp(`^## ${heading}\\n([\\s\\S]*?)(?=^## |\\Z)`, "m");
  const m = markdown.match(re);
  return m ? m[1].trim() : "";
}

function extractBullets(text) {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.startsWith("- "))
    .map((line) => line.slice(2).trim());
}

function parseTodoCounts(markdown) {
  const lines = markdown.split("\n").filter((line) => line.trim().startsWith("|"));
  const counts = {};
  if (lines.length < 3) {
    return counts;
  }
  const headers = lines[0].split("|").slice(1, -1).map((s) => s.trim());
  const statusIndex = headers.indexOf("Status");
  if (statusIndex < 0) {
    return counts;
  }
  for (const line of lines.slice(2)) {
    const cells = line.split("|").slice(1, -1).map((s) => s.trim().replace(/`/g, ""));
    const status = cells[statusIndex];
    if (!status) continue;
    counts[status] = (counts[status] || 0) + 1;
  }
  return counts;
}

function buildPayload() {
  const statusMd = readText(STATUS_FILE);
  const todoMd = readText(TODO_FILE);
  const top = extractTopBullets(statusMd);
  const blockers = extractBullets(extractSection(statusMd, "Current Risks / Blockers"));
  const next = extractBullets(extractSection(statusMd, "Next Concrete Action"));
  const counts = parseTodoCounts(todoMd);

  const digest = sha(statusMd + "\n---\n" + todoMd);

  return {
    digest,
    title: `ARIS ${top.Status || "status"} · ${top["Current phase"] || "unknown phase"}`,
    template: pickTemplate(top["Current phase"] || "", blockers),
    markdown: [
      `**Mission**: ${top.Mission || "BIBM task"}`,
      `**Phase**: ${top["Current phase"] || "-"}`,
      `**Executor/Reviewer**: ${top.Executor || "-"} / ${top.Reviewer || "-"}`,
      "",
      `**TODO counts**: DONE=${counts.DONE || 0}, DOING=${counts.DOING || 0}, TODO=${counts.TODO || 0}, BLOCKED=${counts.BLOCKED || 0}`,
      "",
      `**Next**: ${next[0] || "No next action recorded."}`,
      blockers.length ? "" : null,
      blockers.length ? `**Blockers**:` : null,
      ...blockers.slice(0, 3).map((x) => `- ${x}`),
    ]
      .filter(Boolean)
      .join("\n"),
    top,
    counts,
    blockers,
    next,
  };
}

function pickTemplate(phase, blockers) {
  const normalized = String(phase || "").toLowerCase();
  if (blockers.length >= 3) return "red";
  if (blockers.length > 0) return "orange";
  if (normalized.includes("implementation") || normalized.includes("prototype")) return "purple";
  if (normalized.includes("review")) return "blue";
  if (normalized.includes("done") || normalized.includes("complete")) return "green";
  return "blue";
}

function writeSnapshot(payload) {
  const lines = [
    "# ARIS Live Progress",
    "",
    `- Updated: ${new Date().toISOString()}`,
    `- Status: ${payload.top.Status || "-"}`,
    `- Phase: ${payload.top["Current phase"] || "-"}`,
    `- Mission: ${payload.top.Mission || "-"}`,
    `- Executor: ${payload.top.Executor || "-"}`,
    `- Reviewer: ${payload.top.Reviewer || "-"}`,
    "",
    "## TODO Counts",
    "",
    `- DONE: ${payload.counts.DONE || 0}`,
    `- DOING: ${payload.counts.DOING || 0}`,
    `- TODO: ${payload.counts.TODO || 0}`,
    `- BLOCKED: ${payload.counts.BLOCKED || 0}`,
    "",
    "## Next Action",
    "",
    ...(payload.next.length ? payload.next.map((x) => `- ${x}`) : ["- None"]),
    "",
    "## Risks / Blockers",
    "",
    ...(payload.blockers.length ? payload.blockers.map((x) => `- ${x}`) : ["- None"]),
    "",
    "## Feishu Summary",
    "",
    payload.markdown,
    "",
  ];
  fs.writeFileSync(SNAPSHOT_FILE, lines.join("\n"));
}

function sendFeishu(webhookUrl, title, markdown) {
  return new Promise((resolve, reject) => {
    const body = JSON.stringify({
      msg_type: "interactive",
      card: {
        header: {
          title: { tag: "plain_text", content: `ARIS ${title}` },
          template: currentTemplateForSend,
        },
        elements: [{ tag: "markdown", content: markdown }],
      },
    });

    const url = new URL(webhookUrl);
    const client = url.protocol === "https:" ? https : http;
    const req = client.request(
      {
        method: "POST",
        hostname: url.hostname,
        port: url.port || (url.protocol === "https:" ? 443 : 80),
        path: `${url.pathname}${url.search}`,
        headers: {
          "Content-Type": "application/json",
          "Content-Length": Buffer.byteLength(body),
        },
      },
      (res) => {
        let data = "";
        res.on("data", (chunk) => {
          data += chunk;
        });
        res.on("end", () => {
          resolve({ statusCode: res.statusCode, body: data });
        });
      },
    );

    req.on("error", reject);
    req.write(body);
    req.end();
  });
}

async function tick(force = false) {
  const cfg = readJson(FEISHU_CONFIG);
  if (!cfg || cfg.mode !== "push" || !cfg.webhook_url) {
    return;
  }

  const state = readJson(STATE_FILE) || {};
  const payload = buildPayload();
  writeSnapshot(payload);

  if (!force && state.lastDigest === payload.digest) {
    return;
  }

  currentTemplateForSend = payload.template;
  const result = await sendFeishu(cfg.webhook_url, payload.title, payload.markdown);
  fs.writeFileSync(
    STATE_FILE,
    JSON.stringify(
      {
        lastDigest: payload.digest,
        lastSentAt: new Date().toISOString(),
        lastTitle: payload.title,
        lastTemplate: payload.template,
        lastResult: result,
      },
      null,
      2,
    ),
  );
  console.log(`[feishu-watcher] sent update ${payload.digest.slice(0, 8)} status=${result.statusCode}`);
}

async function main() {
  try {
    await tick(FORCE_SEND_ON_START);
  } catch (error) {
    console.error("[feishu-watcher] initial send failed:", error);
  }

  setInterval(async () => {
    try {
      await tick(false);
    } catch (error) {
      console.error("[feishu-watcher] poll failed:", error);
    }
  }, POLL_MS);
}

main();
