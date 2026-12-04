"""Browser-Downloads: beobachtet den Download-Ordner (Brave, Chrome, Edge, Firefox …).
Zeigt laufende Downloads mit Größe und Tempo; fertige Downloads per Klick im Explorer zeigen."""
from __future__ import annotations

import os
import subprocess
import time
import winreg
from pathlib import Path

from core.activity import BACKGROUND, NORMAL
from core.plugin import Plugin
from ui.fx import CYAN, GREEN

TEMP_SUFFIXES = (".crdownload", ".part", ".partial", ".download", ".opdownload")
DOWNLOADS_GUID = "{374DE290-123F-4565-9164-39C4925E467B}"


def downloads_dir() -> Path:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            path = Path(os.path.expandvars(winreg.QueryValueEx(k, DOWNLOADS_GUID)[0]))
            if path.exists():
                return path
    except OSError:
        pass
    return Path.home() / "Downloads"


def fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return ""


def final_name(tmp: Path) -> str:
    name = tmp.name
    for suf in TEMP_SUFFIXES:
        if name.lower().endswith(suf):
            name = name[: -len(suf)]
            break
    return name


class DownloadsPlugin(Plugin):
    name = "downloads"
    title = "Downloads"
    description = "Laufende Browser-Downloads mit Tempo; fertige per Klick im Explorer zeigen"

    @classmethod
    def detect(cls) -> str:
        return f"✓ beobachtet {downloads_dir().name}"

    def start(self) -> None:
        self.folder = downloads_dir()
        self.active: dict[str, dict] = {}     # tmp-Pfad -> {"size", "t", "speed", "since", "name"}
        self.done: dict[str, Path] = {}       # Activity-Schlüssel -> fertige Datei
        self.every(1.5, self.poll, first_delay=1.0)

    def poll(self) -> None:
        now = time.time()
        found: set[str] = set()
        try:
            entries = list(os.scandir(self.folder))
        except OSError:
            return
        for e in entries:
            if not e.name.lower().endswith(TEMP_SUFFIXES):
                continue
            try:
                size = e.stat().st_size
            except OSError:
                continue
            found.add(e.path)
            info = self.active.get(e.path)
            if info is None:
                info = self.active[e.path] = {"size": size, "t": now, "speed": 0.0, "since": now,
                                              "name": final_name(Path(e.path))}
            dt = now - info["t"]
            if dt > 0:
                inst = max(0.0, (size - info["size"]) / dt)
                info["speed"] = inst if info["speed"] == 0 else info["speed"] * 0.6 + inst * 0.4
            info["size"], info["t"] = size, now
            if now - info["since"] < 2 and size < 512 * 1024:
                continue        # winzige Sofort-Downloads nicht anzeigen
            name = info["name"]
            sub = fmt_bytes(size) + (f" · {fmt_bytes(info['speed'])}/s" if info["speed"] > 1024 else " · wartet")
            self.push(self.key(e.path), title=name, subtitle=sub, label="DOWNLOAD // LÄUFT",
                      compact_title=f"Download · {name}", compact=fmt_bytes(size), icon="download", color=CYAN,
                      priority=NORMAL, busy=True)
        for path in [p for p in self.active if p not in found]:
            info = self.active.pop(path)
            key = self.key(path)
            target = self.folder / info["name"]
            if target.exists() and now - info["since"] >= 2:
                self.done[key] = target
                self.push(key, title=f"{info['name']}", subtitle=f"fertig · {fmt_bytes(target.stat().st_size)} · klicken zum Zeigen",
                          label="DOWNLOAD // FERTIG", compact_title=f"Fertig · {info['name']}", compact="✓",
                          icon="check", color=GREEN, priority=BACKGROUND, ttl=20,
                          actions=[{"id": "open", "icon": "play"}])
            else:
                self.clear(key)       # abgebrochen

    @staticmethod
    def key(path: str) -> str:
        return f"d{abs(hash(path.lower())) % 10**9}"

    def _target(self, act_id: str) -> Path | None:
        return self.done.get(act_id.split(":", 1)[1])

    def on_click(self, act_id: str) -> None:
        target = self._target(act_id)
        if target and target.exists():
            subprocess.Popen(["explorer", "/select,", str(target)])

    def on_action(self, act_id: str, action_id: str) -> None:
        target = self._target(act_id)
        if action_id == "open" and target and target.exists():
            os.startfile(str(target))
