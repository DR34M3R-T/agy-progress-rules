import json
import os
import sys

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_PATH = os.path.join(PLUGIN_ROOT, "settings.json")
DEFAULT_PROMPT = (
    "[Progress Nudge] You have executed {steps} consecutive silent steps "
    "without a user-facing update. Briefly narrate your current progress and next "
    "step in 1-3 sentences before continuing."
)
TAIL_BYTES = 65536


def load_settings() -> dict:
    settings = {
        "enabled": True,
        "everySteps": 5,
        "nudgePrompt": DEFAULT_PROMPT,
    }
    if os.path.isfile(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                settings.update(data)
        except Exception:
            pass
    if "PROGRESS_EVERY_STEPS" in os.environ:
        try:
            settings["everySteps"] = int(os.environ["PROGRESS_EVERY_STEPS"])
        except ValueError:
            pass
    return settings


def has_visible_text(entry: dict) -> bool:
    """Return True if an assistant/model transcript entry contains visible text."""
    for key in ("text", "content", "message"):
        val = entry.get(key)
        if isinstance(val, str) and val.strip():
            return True
    parts = entry.get("parts") or (entry.get("content") if isinstance(entry.get("content"), list) else None)
    if isinstance(parts, list):
        for p in parts:
            if isinstance(p, dict) and isinstance(p.get("text"), str) and p["text"].strip():
                return True
    return False


def is_silent_assistant_step(entry: dict) -> bool:
    """Return True if the entry is an assistant/tool step with no visible text."""
    role = (entry.get("role") or entry.get("author") or "").lower()
    step_type = (entry.get("type") or "").lower()

    if role in ("user", "system") or "user" in step_type:
        return False

    has_tools = bool(entry.get("toolCalls") or entry.get("tool_calls") or "tool" in step_type)
    if has_tools and not has_visible_text(entry):
        return True
    return False


def count_trailing_silent_steps(transcript_path: str) -> int:
    if not transcript_path or not os.path.isfile(transcript_path):
        return 0
    try:
        size = os.path.getsize(transcript_path)
        with open(transcript_path, "rb") as f:
            if size > TAIL_BYTES:
                f.seek(size - TAIL_BYTES)
                f.readline()  # discard partial first line
            lines = f.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return 0

    silent = 0
    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue

        if is_silent_assistant_step(entry):
            silent += 1
        elif has_visible_text(entry) or (entry.get("role") or "").lower() == "user":
            break
    return silent


def main() -> None:
    settings = load_settings()
    if not settings.get("enabled", True):
        print("{}")
        return

    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return

    transcript_path = payload.get("transcriptPath", "")
    silent_steps = count_trailing_silent_steps(transcript_path)
    every_steps = max(1, int(settings.get("everySteps", 5)))

    if silent_steps >= every_steps:
        prompt_tpl = settings.get("nudgePrompt") or DEFAULT_PROMPT
        prompt_text = prompt_tpl.replace("{steps}", str(silent_steps))
        out = {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": prompt_text
                    }
                }
            ]
        }
        print(json.dumps(out))
    else:
        print("{}")


if __name__ == "__main__":
    main()
