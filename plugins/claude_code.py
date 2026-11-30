"""Zeigt, was Claude Code gerade tut. Die Daten kommen über Hooks (hooks/claude_hook.py)."""
from __future__ import annotations

import os
import threading
import time

from PySide6.QtCore import QTimer

from core.activity import BACKGROUND, NORMAL, URGENT
from core.plugin import Plugin
from ui.fx import GREEN, ORANGE, YELLOW

VERBS = {
    "Read": "liest", "Edit": "bearbeitet", "MultiEdit": "bearbeitet", "Write": "schreibt",
    "NotebookEdit": "bearbeitet", "Bash": "führt aus", "PowerShell": "führt aus",
    "Grep": "durchsucht Code", "Glob": "sucht Dateien", "WebFetch": "liest Webseite",
    "WebSearch": "recherchiert", "Task": "Subagent", "Agent": "Subagent",
    "TodoWrite": "plant", "Skill": "nutzt Skill",
}


def describe(tool: str, inp: dict) -> str:
    verb = VERBS.get(tool)
    if tool.startswith("mcp__"):
        short = tool.split("__")[-1].replace("_", " ")
        return f"Tool: {short}"
    detail = ""
    if inp.get("file_path") or inp.get("notebook_path"):
        detail = os.path.basename(str(inp.get("file_path") or inp.get("notebook_path")))
    elif inp.get("description"):
        detail = str(inp["description"])
    elif inp.get("command"):
        detail = str(inp["command"]).splitlines()[0]
    elif inp.get("pattern"):
        detail = str(inp["pattern"])
    elif inp.get("query"):
        detail = str(inp["query"])
    elif inp.get("url"):
        detail = str(inp["url"]).split("//")[-1].split("/")[0]
    if verb is None:
        verb = tool
    return f"{verb} {detail}".strip()[:120]


def fmt_elapsed(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60:02d}:{sec % 60:02d}"


class ClaudeCodePlugin(Plugin):
    name = "claude_code"
    title = "Claude Code"
    description = "Status aller Claude-Code-Sessions über Hooks"
    default_config = {"show_done_seconds": 10, "stale_minutes": 20}

    def start(self) -> None:
        self.sessions: dict[str, dict] = {}
        self.lock = threading.Lock()
        self.timer = QTimer()
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)

    def stop(self) -> None:
        self.timer.stop()

    # Hook-Ereignisse kommen per POST /plugin/claude_code (Server-Thread)
    def on_http(self, data: dict) -> dict:
        # kommt direkt von Claude Code (hook_event_name) oder vom alten Python-Hook (event)
        event = data.get("hook_event_name") or data.get("event", "")
        if not isinstance(data.get("tool_input"), dict):
            data["tool_input"] = {}
        sid = str(data.get("session_id") or "default")[:64]
        now = time.time()
        with self.lock:
            s = self.sessions.setdefault(sid, {"state": "idle", "since": now, "detail": "",
                                                "project": "", "last": now, "alerted": False})
            s["last"] = now
            if data.get("cwd"):
                s["project"] = os.path.basename(str(data["cwd"]).rstrip("\\/")) or str(data["cwd"])
            if event == "UserPromptSubmit":
                s.update(state="working", since=now, detail="denkt nach …", alerted=False)
            elif event == "PreToolUse":
                if s["state"] != "working":
                    s.update(state="working", since=now)
                s["detail"] = describe(str(data.get("tool_name", "")), data.get("tool_input") or {})
                s["alerted"] = False
            elif event == "PostToolUse":
                if s["state"] == "waiting":
                    s["state"] = "working"
            elif event == "Notification":
                msg = str(data.get("message", ""))
                ntype = str(data.get("notification_type", ""))
                if "permission" in msg.lower() or ntype == "permission_prompt" or "erlaubnis" in msg.lower():
                    s.update(state="waiting", detail=msg or "braucht deine Freigabe", alerted=False)
            elif event == "Stop":
                s.update(state="done", done_at=now, alerted=False)
            elif event == "SessionEnd":
                self.sessions.pop(sid, None)
                self.clear(sid)
                return {"ok": True}
        self.refresh()
        return {"ok": True}

    def on_dismiss(self, act_id: str) -> None:
        sid = act_id.split(":", 1)[1]
        with self.lock:
            s = self.sessions.get(sid)
            if s and s["state"] in ("done", "waiting"):
                s["state"] = "idle"

    def refresh(self) -> None:
        with self.lock:
            self._refresh()

    def _refresh(self) -> None:
        now = time.time()
        done_for = float(self.config.get("show_done_seconds", 10))
        stale = float(self.config.get("stale_minutes", 20)) * 60
        items = list(self.sessions.items())
        many = len([1 for _, s in items if s["state"] != "idle"]) > 1
        for sid, s in items:
            state = s["state"]
            project = s["project"] or "Claude"
            label = f"CLAUDE CODE // {project}"
            if state == "working" and now - s["last"] > stale:
                state = s["state"] = "idle"
            if state == "done" and now - s.get("done_at", now) > done_for:
                state = s["state"] = "idle"
            if state == "idle":
                self.clear(sid)
                continue
            elapsed = fmt_elapsed(now - s["since"])
            ctitle = f"{project} · Claude" if many else "Claude arbeitet"
            if state == "working":
                self.push(sid, title=s["detail"] or "arbeitet …", subtitle=f"läuft seit {elapsed}",
                          label=label, compact_title=ctitle, compact=elapsed, icon="claude",
                          color=ORANGE, priority=NORMAL, busy=True)
            elif state == "waiting":
                alert = not s["alerted"]
                s["alerted"] = True
                self.push(sid, alert=alert, title="Braucht deine Freigabe", subtitle=s["detail"],
                          label=label, compact_title=f"{project} wartet" if many else "Claude wartet auf dich",
                          compact="!", icon="warn", color=YELLOW, priority=URGENT)
            elif state == "done":
                alert = not s["alerted"]
                s["alerted"] = True
                self.push(sid, alert=False, title="Fertig", subtitle=f"nach {elapsed} · {project}",
                          label=label, compact_title=f"{project} fertig" if many else "Claude ist fertig",
                          compact="✓", icon="check", color=GREEN, priority=BACKGROUND)
