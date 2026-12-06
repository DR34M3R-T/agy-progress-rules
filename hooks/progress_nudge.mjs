import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PLUGIN_ROOT = path.dirname(__dirname);
const SETTINGS_PATH = path.join(PLUGIN_ROOT, "settings.json");
const DEFAULT_PROMPT =
  "[Progress Nudge] You have executed {steps} consecutive silent steps " +
  "without a user-facing update. Briefly narrate your current progress and next " +
  "step in 1-3 sentences before continuing.";
const TAIL_BYTES = 65536;

function loadSettings() {
  const settings = {
    enabled: true,
    everySteps: 5,
    nudgePrompt: DEFAULT_PROMPT,
  };
  if (fs.existsSync(SETTINGS_PATH)) {
    try {
      const data = JSON.parse(fs.readFileSync(SETTINGS_PATH, "utf8"));
      if (data && typeof data === "object") {
        Object.assign(settings, data);
      }
    } catch {
      // ignore malformed settings
    }
  }
  if (process.env.PROGRESS_EVERY_STEPS) {
    const n = Number.parseInt(process.env.PROGRESS_EVERY_STEPS, 10);
    if (!Number.isNaN(n)) settings.everySteps = n;
  }
  return settings;
}

function hasVisibleText(entry) {
  for (const key of ["text", "content", "message"]) {
    const val = entry[key];
    if (typeof val === "string" && val.trim()) return true;
  }
  const parts = entry.parts || (Array.isArray(entry.content) ? entry.content : null);
  if (Array.isArray(parts)) {
    for (const p of parts) {
      if (p && typeof p === "object" && typeof p.text === "string" && p.text.trim()) {
        return true;
      }
    }
  }
  return false;
}

function isSilentAssistantStep(entry) {
  const role = String(entry.role || entry.author || "").toLowerCase();
  const stepType = String(entry.type || "").toLowerCase();
  if (role === "user" || role === "system" || stepType.includes("user")) {
    return false;
  }
  const hasTools = Boolean(entry.toolCalls || entry.tool_calls || stepType.includes("tool"));
  return hasTools && !hasVisibleText(entry);
}

function countTrailingSilentSteps(transcriptPath) {
  if (!transcriptPath || !fs.existsSync(transcriptPath)) return 0;
  let lines = [];
  try {
    const stat = fs.statSync(transcriptPath);
    const fd = fs.openSync(transcriptPath, "r");
    try {
      const start = Math.max(0, stat.size - TAIL_BYTES);
      const len = stat.size - start;
      const buf = Buffer.alloc(len);
      fs.readSync(fd, buf, 0, len, start);
      let text = buf.toString("utf8");
      if (start > 0) {
        const nl = text.indexOf("\n");
        text = nl >= 0 ? text.slice(nl + 1) : "";
      }
      lines = text.split(/\r?\n/);
    } finally {
      fs.closeSync(fd);
    }
  } catch {
    return 0;
  }

  let silent = 0;
  for (let i = lines.length - 1; i >= 0; i--) {
    const line = lines[i].trim();
    if (!line) continue;
    let entry;
    try {
      entry = JSON.parse(line);
    } catch {
      continue;
    }
    if (isSilentAssistantStep(entry)) {
      silent += 1;
    } else if (hasVisibleText(entry) || String(entry.role || "").toLowerCase() === "user") {
      break;
    }
  }
  return silent;
}

function main() {
  const settings = loadSettings();
  if (settings.enabled === false) {
    process.stdout.write("{}\n");
    return;
  }

  let payload = {};
  try {
    const raw = fs.readFileSync(0, "utf8");
    payload = JSON.parse(raw);
  } catch {
    process.stdout.write("{}\n");
    return;
  }

  const silentSteps = countTrailingSilentSteps(payload.transcriptPath || "");
  const everySteps = Math.max(1, Number.parseInt(settings.everySteps ?? 5, 10) || 5);

  if (silentSteps >= everySteps) {
    const tpl = settings.nudgePrompt || DEFAULT_PROMPT;
    const promptText = tpl.replaceAll("{steps}", String(silentSteps));
    const out = {
      injectSteps: [
        {
          systemMessage: {
            systemMessage: promptText,
          },
        },
      ],
    };
    process.stdout.write(JSON.stringify(out) + "\n");
  } else {
    process.stdout.write("{}\n");
  }
}

main();
