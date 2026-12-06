import json
import os
import sys

EVERY_STEPS = int(os.environ.get("PROGRESS_EVERY_STEPS", "5"))
TAIL_BYTES = 65536


def has_visible_text(entry: dict) -> bool:
    """Return True if an assistant/model transcript entry contains visible text."""
    # Check common top-level or nested message text fields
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
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print("{}")
        return

    transcript_path = payload.get("transcriptPath", "")
    silent_steps = count_trailing_silent_steps(transcript_path)

    if silent_steps >= EVERY_STEPS:
        out = {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": (
                            f"[Progress Nudge] You have executed {silent_steps} consecutive silent steps "
                            "without a user-facing update. Briefly narrate your current progress and next "
                            "step in 1-3 sentences before continuing."
                        )
                    }
                }
            ]
        }
        print(json.dumps(out))
    else:
        print("{}")


if __name__ == "__main__":
    main()
