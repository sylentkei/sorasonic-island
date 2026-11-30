"""Zeigt an, wenn ein Programm gerade Mikrofon oder Kamera benutzt (wie die Punkte beim iPhone)."""
from __future__ import annotations

import winreg

from PySide6.QtCore import QTimer

from core.activity import BACKGROUND
from core.plugin import Plugin
from ui.fx import GREEN, ORANGE

BASE = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"


def _in_use(key) -> bool:
    try:
        start = winreg.QueryValueEx(key, "LastUsedTimeStart")[0]
        stop = winreg.QueryValueEx(key, "LastUsedTimeStop")[0]
        return bool(start) and stop == 0
    except OSError:
        return False


def _subkeys(key):
    i = 0
    while True:
        try:
            yield winreg.EnumKey(key, i)
        except OSError:
            return
        i += 1


def users_of(capability: str) -> list[str]:
    apps: list[str] = []
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, f"{BASE}\\{capability}")
    except OSError:
        return apps
    with root:
        for name in _subkeys(root):
            try:
                with winreg.OpenKey(root, name) as k:
                    if name == "NonPackaged":
                        for exe in _subkeys(k):
                            with winreg.OpenKey(k, exe) as k2:
                                if _in_use(k2):
                                    apps.append(exe.split("#")[-1].removesuffix(".exe").removesuffix(".EXE"))
                    elif _in_use(k):
                        apps.append(name.split("_")[0].split(".")[-1])
            except OSError:
                continue
    return apps


class PrivacyPlugin(Plugin):
    name = "privacy"
    title = "Mikrofon & Kamera"
    description = "Hinweis, wenn Mikrofon oder Kamera benutzt werden"
    default_config = {"ignore": []}

    def start(self) -> None:
        self.timer = QTimer()
        self.timer.timeout.connect(self.check)
        self.timer.start(2000)
        self.check()

    def stop(self) -> None:
        self.timer.stop()

    def check(self) -> None:
        ignore = {x.lower() for x in self.config.get("ignore", [])}
        for cap, key, icon, color, word in (("microphone", "mic", "mic", ORANGE, "Mikrofon"),
                                             ("webcam", "cam", "cam", GREEN, "Kamera")):
            apps = [a for a in users_of(cap) if a.lower() not in ignore]
            if apps:
                names = ", ".join(dict.fromkeys(apps))
                self.push(key, title=f"{word} aktiv", subtitle=names, label=f"PRIVACY // {word.upper()}",
                          compact_title=f"{word} · {names}", icon=icon, color=color,
                          priority=BACKGROUND, busy=True)
            else:
                self.clear(key)
