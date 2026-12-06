import json
import os
import sys

PLUGIN_ROOT = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(PLUGIN_ROOT, "settings.json")
APP_URI = "ui://progress-rules/settings.html"

DEFAULT_SETTINGS = {
    "enabled": True,
    "everySteps": 5,
    "nudgePrompt": (
        "[Progress Nudge] You have executed {steps} consecutive silent steps "
        "without a user-facing update. Briefly narrate your current progress and next "
        "step in 1-3 sentences before continuing."
    ),
}


def read_settings() -> dict:
    data = dict(DEFAULT_SETTINGS)
    if os.path.isfile(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                data.update(loaded)
        except Exception:
            pass
    return data


def write_settings(payload: dict) -> dict:
    updated = {
        "enabled": bool(payload.get("enabled", True)),
        "everySteps": max(1, int(payload.get("everySteps", 5))),
        "nudgePrompt": str(payload.get("nudgePrompt") or DEFAULT_SETTINGS["nudgePrompt"]),
    }
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(updated, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return updated


APP_HTML = """<!DOCTYPE html>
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
    const DEFAULT_PROMPT = __DEFAULT_PROMPT__;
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
</html>
""".replace("__DEFAULT_PROMPT__", json.dumps(DEFAULT_SETTINGS["nudgePrompt"]))


TOOLS = [
    {
        "name": "open_settings",
        "title": "Progress Rules 设置",
        "description": "Open the Progress Rules settings UI to configure enabled state, silent step threshold, and nudge prompt.",
        "inputSchema": {"type": "object", "properties": {}},
        "_meta": {
            "ui": {"resourceUri": APP_URI},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "aux_pane", "title": "Progress Rules"},
                    {"type": "global", "title": "Progress Rules"},
                ]
            },
        },
    },
    {
        "name": "get_settings",
        "title": "Get Progress Rules Settings",
        "description": "Read current Progress Rules settings.",
        "inputSchema": {"type": "object", "properties": {}},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "save_settings",
        "title": "Save Progress Rules Settings",
        "description": "Save Progress Rules settings to settings.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "enabled": {"type": "boolean"},
                "everySteps": {"type": "integer"},
                "nudgePrompt": {"type": "string"},
            },
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]


def send_response(msg_id, result=None, error=None) -> None:
    resp = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        resp["error"] = error
    else:
        resp["result"] = result
    sys.stdout.write(json.dumps(resp, ensure_ascii=True) + "\n")
    sys.stdout.flush()


def handle_request(req: dict) -> None:
    msg_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if msg_id is None:
        return  # Notification, no response needed

    if method == "initialize":
        send_response(
            msg_id,
            {
                "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": {"name": "progress-rules", "version": "1.0.0"},
            },
        )
    elif method == "tools/list":
        send_response(msg_id, {"tools": TOOLS})
    elif method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name in ("open_settings", "get_settings"):
            data = read_settings()
            send_response(
                msg_id,
                {
                    "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                    "structuredContent": data,
                },
            )
        elif name == "save_settings":
            data = write_settings(args)
            send_response(
                msg_id,
                {
                    "content": [{"type": "text", "text": "Settings saved."}],
                    "structuredContent": data,
                },
            )
        else:
            send_response(msg_id, error={"code": -32601, "message": f"Unknown tool: {name}"})
    elif method == "resources/list":
        send_response(
            msg_id,
            {
                "resources": [
                    {
                        "uri": APP_URI,
                        "name": "Progress Rules Settings",
                        "mimeType": "text/html;profile=mcp-app",
                    }
                ]
            },
        )
    elif method == "resources/read":
        uri = params.get("uri")
        if uri == APP_URI:
            send_response(
                msg_id,
                {
                    "contents": [
                        {
                            "uri": APP_URI,
                            "mimeType": "text/html;profile=mcp-app",
                            "text": APP_HTML,
                            "_meta": {"ui": {"prefersBorder": False}},
                        }
                    ]
                },
            )
        else:
            send_response(msg_id, error={"code": -32002, "message": f"Resource not found: {uri}"})
    else:
        send_response(msg_id, error={"code": -32601, "message": f"Method not found: {method}"})


def main() -> None:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            handle_request(req)
        except Exception as e:
            sys.stderr.write(f"MCP error: {e}\n")
            sys.stderr.flush()


if __name__ == "__main__":
    main()
