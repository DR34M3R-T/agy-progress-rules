import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const SETTINGS_PATH = path.join(__dirname, "settings.json");
const APP_URI = "ui://progress-rules/settings.html";

const DEFAULT_SETTINGS = {
  enabled: true,
  everySteps: 5,
  nudgePrompt:
    "[Progress Nudge] You have executed {steps} consecutive silent steps " +
    "without a user-facing update. Briefly narrate your current progress and next " +
    "step in 1-3 sentences before continuing.",
};

function readSettings() {
  const data = { ...DEFAULT_SETTINGS };
  if (fs.existsSync(SETTINGS_PATH)) {
    try {
      const loaded = JSON.parse(fs.readFileSync(SETTINGS_PATH, "utf8"));
      if (loaded && typeof loaded === "object") {
        Object.assign(data, loaded);
      }
    } catch {
      // ignore malformed file
    }
  }
  return data;
}

function writeSettings(payload) {
  const updated = {
    enabled: payload?.enabled !== undefined ? Boolean(payload.enabled) : true,
    everySteps: Math.max(1, Number.parseInt(payload?.everySteps ?? 5, 10) || 5),
    nudgePrompt: String(payload?.nudgePrompt || DEFAULT_SETTINGS.nudgePrompt),
  };
  fs.writeFileSync(SETTINGS_PATH, JSON.stringify(updated, null, 2) + "\n", "utf8");
  return updated;
}

const APP_HTML = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Progress Rules Settings</title>
  <style>
    :root {
      --bg: #0f1117;
      --card: #181b23;
      --border: #2a2f3d;
      --text: #e6e8ef;
      --muted: #9aa0b0;
      --btn-sec-bg: #252a36;
      --accent: #4f8cff;
      --accent-hover: #3b78e7;
      --success: #2ea043;
    }
    @media (prefers-color-scheme: light) {
      :root:not([data-theme="dark"]) {
        --bg: #ffffff;
        --card: #f6f8fa;
        --border: #d0d7de;
        --text: #1f2328;
        --muted: #656d76;
        --btn-sec-bg: #eaeef2;
      }
    }
    :root[data-theme="light"] {
      --bg: #ffffff;
      --card: #f6f8fa;
      --border: #d0d7de;
      --text: #1f2328;
      --muted: #656d76;
      --btn-sec-bg: #eaeef2;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
      background: transparent;
      color: var(--text);
      padding: 16px;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 20px;
    }
    h2 { margin: 0 0 4px; font-size: 16px; font-weight: 600; }
    .subtitle { margin: 0 0 18px; font-size: 12px; color: var(--muted); }
    .field { margin-bottom: 16px; }
    label { display: block; font-size: 13px; font-weight: 500; margin-bottom: 6px; }
    .hint { font-size: 11px; color: var(--muted); margin-top: 4px; }
    .row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    input[type="number"], textarea {
      width: 100%;
      background: var(--bg);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px 10px;
      font-size: 13px;
      font-family: inherit;
    }
    textarea { min-height: 96px; resize: vertical; line-height: 1.45; }
    input[type="checkbox"] { width: 16px; height: 16px; accent-color: var(--accent); cursor: pointer; }
    .actions { display: flex; gap: 8px; margin-top: 18px; }
    button {
      border: none;
      border-radius: 6px;
      padding: 8px 14px;
      font-size: 13px;
      font-weight: 500;
      cursor: pointer;
    }
    .btn-primary { background: var(--accent); color: #fff; flex: 1; }
    .btn-primary:hover { background: var(--accent-hover); }
    .btn-secondary { background: var(--btn-sec-bg); color: var(--text); }
    .status { margin-top: 10px; font-size: 12px; color: var(--success); min-height: 16px; }
  </style>
</head>
<body>
  <div class="card">
    <h2>Progress Rules 设置</h2>
    <p class="subtitle">控制 Antigravity 连续静默工具调用的进度提醒（保存后即时生效）</p>

    <div class="field row">
      <div>
        <label for="enabled" style="margin-bottom: 2px;">启用进度提醒 (PreInvocation Hook)</label>
        <div class="hint" style="margin-top: 0;">关闭后仅保留 AGENTS.md 软规则</div>
      </div>
      <input type="checkbox" id="enabled" />
    </div>

    <div class="field">
      <label for="everySteps">连续静默步数阈值 (everySteps)</label>
      <input type="number" id="everySteps" min="1" max="50" />
      <div class="hint">连续执行指定次数无文本输出的工具调用后注入提醒。</div>
    </div>

    <div class="field">
      <label for="nudgePrompt">提醒提示词 (nudgePrompt)</label>
      <textarea id="nudgePrompt"></textarea>
      <div class="hint">支持 <code>{steps}</code> 占位符表示当前连续静默步数。</div>
    </div>

    <div class="actions">
      <button class="btn-secondary" id="resetBtn" type="button">恢复默认</button>
      <button class="btn-primary" id="saveBtn" type="button">保存设置</button>
    </div>
    <div class="status" id="status"></div>
  </div>

  <script>
    const DEFAULT_PROMPT = ${JSON.stringify(DEFAULT_SETTINGS.nudgePrompt)};
    const enabledEl = document.getElementById("enabled");
    const stepsEl = document.getElementById("everySteps");
    const promptEl = document.getElementById("nudgePrompt");
    const statusEl = document.getElementById("status");

    let nextId = 1;
    const pending = new Map();

    function rpcRequest(method, params) {
      const id = nextId++;
      return new Promise((resolve, reject) => {
        pending.set(id, { resolve, reject });
        window.parent.postMessage({ jsonrpc: "2.0", id, method, params }, "*");
      });
    }

    function applyData(data) {
      if (!data) return;
      enabledEl.checked = data.enabled !== false;
      stepsEl.value = data.everySteps ?? 5;
      promptEl.value = data.nudgePrompt || DEFAULT_PROMPT;
    }

    function applyHostContext(ctx) {
      if (!ctx) return;
      if (ctx.theme === "light" || ctx.theme === "dark") {
        document.documentElement.setAttribute("data-theme", ctx.theme);
        document.documentElement.style.colorScheme = ctx.theme;
      }
      const vars = ctx.styles && ctx.styles.variables;
      if (vars && typeof vars === "object") {
        const root = document.documentElement.style;
        if (vars["--color-background-primary"]) root.setProperty("--bg", vars["--color-background-primary"]);
        if (vars["--color-background-secondary"]) root.setProperty("--card", vars["--color-background-secondary"]);
        if (vars["--color-border-primary"]) root.setProperty("--border", vars["--color-border-primary"]);
        if (vars["--color-text-primary"]) root.setProperty("--text", vars["--color-text-primary"]);
        if (vars["--color-text-secondary"]) root.setProperty("--muted", vars["--color-text-secondary"]);
      }
    }

    window.addEventListener("message", (event) => {
      const msg = event.data;
      if (!msg || msg.jsonrpc !== "2.0") return;
      if (msg.id !== undefined && pending.has(msg.id)) {
        const { resolve, reject } = pending.get(msg.id);
        pending.delete(msg.id);
        if (msg.error) reject(msg.error);
        else resolve(msg.result);
        return;
      }
      if (msg.method === "ui/notifications/host-context-changed") {
        applyHostContext(msg.params);
      } else if (msg.method === "ui/notifications/tool-result" && msg.params && msg.params.structuredContent) {
        applyData(msg.params.structuredContent);
      }
    });

    async function init() {
      try {
        const initRes = await rpcRequest("ui/initialize", {
          appInfo: { name: "progress-rules-settings", version: "1.0.0" },
          appCapabilities: {},
          protocolVersion: "2026-01-26"
        });
        if (initRes && initRes.hostContext) {
          applyHostContext(initRes.hostContext);
        }
        window.parent.postMessage({ jsonrpc: "2.0", method: "ui/notifications/initialized", params: {} }, "*");
        const res = await rpcRequest("tools/call", { name: "get_settings", arguments: {} });
        if (res && res.structuredContent) applyData(res.structuredContent);
      } catch (e) {
        statusEl.textContent = "初始化失败: " + (e.message || e);
      }
    }

    document.getElementById("saveBtn").addEventListener("click", async () => {
      const args = {
        enabled: enabledEl.checked,
        everySteps: Math.max(1, parseInt(stepsEl.value || "5", 10)),
        nudgePrompt: promptEl.value.trim() || DEFAULT_PROMPT
      };
      try {
        const res = await rpcRequest("tools/call", { name: "save_settings", arguments: args });
        if (res && res.structuredContent) applyData(res.structuredContent);
        statusEl.textContent = "已保存到 settings.json";
        setTimeout(() => { statusEl.textContent = ""; }, 2500);
      } catch (e) {
        statusEl.textContent = "保存失败: " + (e.message || e);
      }
    });

    document.getElementById("resetBtn").addEventListener("click", () => {
      enabledEl.checked = true;
      stepsEl.value = 5;
      promptEl.value = DEFAULT_PROMPT;
    });

    init();
  </script>
</body>
</html>`;

const TOOLS = [
  {
    name: "open_settings",
    title: "Progress Rules 设置",
    description:
      "Open the Progress Rules settings UI to configure enabled state, silent step threshold, and nudge prompt.",
    inputSchema: { type: "object", properties: {} },
    _meta: {
      ui: { resourceUri: APP_URI },
      "com.google.antigravity/ui": {
        entrypoints: [
          { type: "aux_pane", title: "Progress Rules" },
          { type: "global", title: "Progress Rules" },
        ],
      },
    },
  },
  {
    name: "get_settings",
    title: "Get Progress Rules Settings",
    description: "Read current Progress Rules settings.",
    inputSchema: { type: "object", properties: {} },
    _meta: { ui: { visibility: ["app"] } },
  },
  {
    name: "save_settings",
    title: "Save Progress Rules Settings",
    description: "Save Progress Rules settings to settings.json.",
    inputSchema: {
      type: "object",
      properties: {
        enabled: { type: "boolean" },
        everySteps: { type: "integer" },
        nudgePrompt: { type: "string" },
      },
    },
    _meta: { ui: { visibility: ["app"] } },
  },
];

function sendResponse(id, result, error) {
  const resp = { jsonrpc: "2.0", id };
  if (error !== undefined) resp.error = error;
  else resp.result = result;
  process.stdout.write(JSON.stringify(resp) + "\n");
}

function handleRequest(req) {
  const { id, method = "", params = {} } = req;
  if (id === undefined || id === null) return;

  if (method === "initialize") {
    sendResponse(id, {
      protocolVersion: params.protocolVersion || "2024-11-05",
      capabilities: { tools: {}, resources: {} },
      serverInfo: { name: "progress-rules", version: "1.0.0" },
    });
  } else if (method === "tools/list") {
    sendResponse(id, { tools: TOOLS });
  } else if (method === "tools/call") {
    const name = params.name;
    const args = params.arguments || {};
    if (name === "open_settings" || name === "get_settings") {
      const data = readSettings();
      sendResponse(id, {
        content: [{ type: "text", text: JSON.stringify(data) }],
        structuredContent: data,
      });
    } else if (name === "save_settings") {
      const data = writeSettings(args);
      sendResponse(id, {
        content: [{ type: "text", text: "Settings saved." }],
        structuredContent: data,
      });
    } else {
      sendResponse(id, undefined, { code: -32601, message: `Unknown tool: ${name}` });
    }
  } else if (method === "resources/list") {
    sendResponse(id, {
      resources: [
        {
          uri: APP_URI,
          name: "Progress Rules Settings",
          mimeType: "text/html;profile=mcp-app",
        },
      ],
    });
  } else if (method === "resources/read") {
    if (params.uri === APP_URI) {
      sendResponse(id, {
        contents: [
          {
            uri: APP_URI,
            mimeType: "text/html;profile=mcp-app",
            text: APP_HTML,
            _meta: { ui: { prefersBorder: false } },
          },
        ],
      });
    } else {
      sendResponse(id, undefined, { code: -32002, message: `Resource not found: ${params.uri}` });
    }
  } else {
    sendResponse(id, undefined, { code: -32601, message: `Method not found: ${method}` });
  }
}

const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on("line", (line) => {
  const trimmed = line.trim();
  if (!trimmed) return;
  try {
    handleRequest(JSON.parse(trimmed));
  } catch (err) {
    process.stderr.write(`MCP error: ${err?.message || err}\n`);
  }
});
