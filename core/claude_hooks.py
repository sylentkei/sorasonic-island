"""Claude-Code-Hooks in ~/.claude/settings.json ein-/austragen.

Der Hook nutzt das in Windows eingebaute curl.exe und schickt das Ereignis direkt an das Island.
Läuft das Island nicht, passiert nichts (Exit-Code wird auf 0 gesetzt)."""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

SETTINGS = Path.home() / ".claude" / "settings.json"
EVENTS = ["UserPromptSubmit", "PreToolUse", "PostToolUse", "Notification", "Stop", "SessionEnd"]
TOOL_EVENTS = {"PreToolUse", "PostToolUse"}
MARKS = ("/plugin/claude_code", "claude_hook.py")


def command(port: int = 7777) -> str:
    curl = "C:/Windows/System32/curl.exe"
    return (f'"{curl}" -s -m 2 -o NUL -X POST -H "Content-Type: application/json" '
            f'--data-binary @- http://127.0.0.1:{port}/plugin/claude_code || exit 0')


def _ours(group: dict) -> bool:
    return any(m in h.get("command", "") for h in group.get("hooks", []) for m in MARKS)


def _load() -> dict:
    if SETTINGS.exists():
        return json.loads(SETTINGS.read_text(encoding="utf-8") or "{}")
    return {}


def installed() -> bool:
    try:
        hooks = _load().get("hooks", {})
    except Exception:
        return False
    return any(_ours(g) for g in hooks.get("PreToolUse", []))


def install(port: int = 7777, remove: bool = False) -> None:
    data = _load()
    if SETTINGS.exists():
        backup = SETTINGS.with_name(f"settings.backup-{time.strftime('%Y%m%d-%H%M%S')}.json")
        shutil.copy2(SETTINGS, backup)
    hooks = data.setdefault("hooks", {})
    for event in EVENTS:
        groups = [g for g in hooks.get(event, []) if not _ours(g)]
        if not remove:
            group: dict = {"hooks": [{"type": "command", "command": command(port), "timeout": 5}]}
            if event in TOOL_EVENTS:
                group = {"matcher": "*", **group}
            groups.append(group)
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if not hooks:
        data.pop("hooks", None)
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
