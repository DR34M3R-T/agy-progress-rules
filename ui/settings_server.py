import json
import os
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_PATH = os.path.join(PLUGIN_ROOT, "settings.json")
DEFAULT_SETTINGS = {
    "enabled": True,
    "everySteps": 5,
    "nudgePrompt": (
        "[Progress Nudge] You have executed {steps} consecutive silent steps "
        "without a user-facing update. Briefly narrate your current progress and next "
        "step in 1-3 sentences before continuing."
    ),
}

HTML_PAGE = """<!DOCTYPE html>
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
      --accent: #4f8cff;
      --accent-hover: #3b78e7;
      --success: #2ea043;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      display: flex;
      justify-content: center;
      padding: 40px 16px;
    }
    .card {
      width: 100%;
      max-width: 560px;
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 28px;
      box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
    }
    h1 {
      margin: 0 0 6px;
      font-size: 20px;
      font-weight: 600;
    }
    .subtitle {
      margin: 0 0 24px;
      font-size: 13px;
      color: var(--muted);
    }
    .field {
      margin-bottom: 20px;
    }
    label {
      display: block;
      font-size: 14px;
      font-weight: 500;
      margin-bottom: 8px;
    }
    .hint {
      font-size: 12px;
      color: var(--muted);
      margin-top: 6px;
    }
    .row {
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    input[type="number"], textarea {
      width: 100%;
      background: #10131a;
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
      font-size: 14px;
      font-family: inherit;
    }
    textarea {
      min-height: 110px;
      resize: vertical;
      line-height: 1.5;
    }
    input[type="checkbox"] {
      width: 18px;
      height: 18px;
      accent-color: var(--accent);
      cursor: pointer;
    }
    .actions {
      display: flex;
      gap: 10px;
      margin-top: 24px;
    }
    button {
      border: none;
      border-radius: 8px;
      padding: 10px 16px;
      font-size: 14px;
      font-weight: 500;
      cursor: pointer;
    }
    .btn-primary {
      background: var(--accent);
      color: #fff;
      flex: 1;
    }
    .btn-primary:hover { background: var(--accent-hover); }
    .btn-secondary {
      background: #252a36;
      color: var(--text);
    }
    .status {
      margin-top: 14px;
      font-size: 13px;
      color: var(--success);
      min-height: 18px;
    }
  </style>
</head>
<body>
  <div class="card">
    <h1>Progress Rules 设置</h1>
    <p class="subtitle">控制 Antigravity 连续静默工具调用的进度提醒行为（修改后即时生效）</p>

    <div class="field row">
      <div>
        <label for="enabled" style="margin-bottom: 2px;">启用进度提醒 (PreInvocation Hook)</label>
        <div class="hint" style="margin-top: 0;">关闭后仅保留 AGENTS.md 软规则，不再注入强提醒</div>
      </div>
      <input type="checkbox" id="enabled" />
    </div>

    <div class="field">
      <label for="everySteps">触发提醒的连续静默步数 (everySteps)</label>
      <input type="number" id="everySteps" min="1" max="50" />
      <div class="hint">当 Agent 连续执行指定次数无文本输出的工具调用后，注入一次进度汇报提醒。</div>
    </div>

    <div class="field">
      <label for="nudgePrompt">提醒提示词 (nudgePrompt)</label>
      <textarea id="nudgePrompt"></textarea>
      <div class="hint">支持使用 <code>{steps}</code> 占位符表示当前累计的连续静默步数。</div>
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

    async function load() {
      const res = await fetch("/api/settings");
      const data = await res.json();
      enabledEl.checked = data.enabled !== false;
      stepsEl.value = data.everySteps ?? 5;
      promptEl.value = data.nudgePrompt || DEFAULT_PROMPT;
    }

    document.getElementById("saveBtn").addEventListener("click", async () => {
      const payload = {
        enabled: enabledEl.checked,
        everySteps: Math.max(1, parseInt(stepsEl.value || "5", 10)),
        nudgePrompt: promptEl.value.trim() || DEFAULT_PROMPT
      };
      const res = await fetch("/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (res.ok) {
        statusEl.textContent = "已保存到 settings.json";
        setTimeout(() => { statusEl.textContent = ""; }, 2500);
      }
    });

    document.getElementById("resetBtn").addEventListener("click", () => {
      enabledEl.checked = true;
      stepsEl.value = 5;
      promptEl.value = DEFAULT_PROMPT;
    });

    load();
  </script>
</body>
</html>
""".replace("__DEFAULT_PROMPT__", json.dumps(DEFAULT_SETTINGS["nudgePrompt"]))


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


def write_settings(data: dict) -> None:
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


class SettingsHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/":
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/settings":
            body = json.dumps(read_settings(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_POST(self) -> None:
        if self.path == "/api/settings":
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            payload = json.loads(raw.decode("utf-8"))
            updated = {
                "enabled": bool(payload.get("enabled", True)),
                "everySteps": max(1, int(payload.get("everySteps", 5))),
                "nudgePrompt": str(payload.get("nudgePrompt") or DEFAULT_SETTINGS["nudgePrompt"]),
            }
            write_settings(updated)
            body = json.dumps(updated, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    server = HTTPServer(("127.0.0.1", 0), SettingsHandler)
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    print(f"Progress Rules Settings UI running at {url} (Ctrl+C to stop)")
    threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
