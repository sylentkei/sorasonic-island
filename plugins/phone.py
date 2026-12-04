"""Handy über KDE Connect: eingehende Anrufe und Nachrichten oben einblenden.
Nutzt das mitinstallierte kdeconnect-cli – das Handy muss in KDE Connect gekoppelt sein."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from core.activity import BACKGROUND, NORMAL, URGENT
from core.plugin import Plugin, run_hidden
from ui.fx import CYAN, GREEN, PINK, PURPLE

CALL_WORDS = ("anruf", "call", "klingelt", "ringing")
MSG_APPS = ("telefon", "phone", "dialer", "anruf", "nachrichten", "messages", "messaging", "sms", "whatsapp",
            "signal", "telegram", "threema", "discord", "instagram")


def find_cli() -> str | None:
    exe = shutil.which("kdeconnect-cli")
    if exe:
        return exe
    for base in (Path(r"C:\Program Files\KDE Connect\bin"), Path(r"C:\Program Files\KDE Connect")):
        if (base / "kdeconnect-cli.exe").exists():
            return str(base / "kdeconnect-cli.exe")
    return None


def daemon_running() -> bool:
    import psutil
    for proc in psutil.process_iter(["name"]):
        try:
            if (proc.info["name"] or "").lower() == "kdeconnectd.exe":
                return True
        except psutil.Error:
            continue
    return False


class PhonePlugin(Plugin):
    name = "phone"
    title = "Handy (KDE Connect)"
    description = "Anrufe und Nachrichten vom gekoppelten Handy"
    default_config = {"all_notifications": False}

    @classmethod
    def detect(cls) -> str:
        if not find_cli():
            return "✗ KDE Connect nicht installiert"
        return "✓ KDE Connect läuft" if daemon_running() else "✓ KDE Connect gefunden – meldet sich, sobald es läuft"

    def start(self) -> None:
        self.cli = find_cli()
        self.known: dict[str, set[str]] = {}     # Gerät -> schon gesehene Benachrichtigungen
        self.names: dict[str, str] = {}
        if self.cli:
            self.every(4.0, self.poll, first_delay=2.0)

    def devices(self) -> dict[str, str]:
        out = run_hidden([self.cli, "-a", "--id-name-only"], timeout=8)
        devs = {}
        for line in out.splitlines():
            parts = line.strip().split(" ", 1)
            if len(parts) == 2 and len(parts[0]) >= 8:
                devs[parts[0]] = parts[1]
        return devs

    def poll(self) -> None:
        # KDE Connect nie selbst starten – nur mitlesen, wenn der Dienst ohnehin läuft
        if not daemon_running():
            return
        try:
            devs = self.devices()
        except subprocess.TimeoutExpired:
            if not getattr(self, "_warned", False):
                self._warned = True
                self.log.warning("KDE Connect antwortet nicht – ggf. KDE Connect neu starten")
            return
        self._warned = False
        for dev_id, name in devs.items():
            if dev_id not in self.names:
                self.push(f"conn-{dev_id}", title=f"{name} verbunden", subtitle="KDE Connect",
                          label="HANDY // KDE CONNECT", compact_title=f"{name} verbunden", icon="phone",
                          color=GREEN, priority=BACKGROUND, ttl=5)
            self.names[dev_id] = name
            try:
                self.check_notifications(dev_id, name)
            except subprocess.TimeoutExpired:
                continue
        for dev_id in [d for d in self.names if d not in devs]:
            self.names.pop(dev_id)
            self.known.pop(dev_id, None)

    def check_notifications(self, dev_id: str, dev_name: str) -> None:
        out = run_hidden([self.cli, "-d", dev_id, "--list-notifications"], timeout=8)
        current = {line[2:].strip() for line in out.splitlines() if line.startswith("- ")}
        first = dev_id not in self.known
        new = current - self.known.get(dev_id, set())
        self.known[dev_id] = current
        if first:            # beim Start nicht alles Alte auf einmal zeigen
            return
        for entry in sorted(new):
            app, _, text = entry.partition(": ")
            low = f"{app} {text}".lower()
            is_call = any(w in low for w in CALL_WORDS)
            if not (is_call or self.config.get("all_notifications") or any(a in app.lower() for a in MSG_APPS)):
                continue
            title, _, body = text.partition(": ")
            key = f"n-{abs(hash(entry)) % 10**8}"
            if is_call:
                self.push(key, alert=True, title=title or "Anruf", subtitle=body or app,
                          label=f"{dev_name.upper()} // ANRUF", compact_title=f"Anruf · {title or app}",
                          icon="phone", color=PINK, priority=URGENT, busy=True, ttl=30)
            else:
                self.push(key, title=title or app, subtitle=body, label=f"{dev_name.upper()} // {app.upper()}",
                          compact_title=f"{app} · {title}" if title else app, icon="phone",
                          color=PURPLE if "whatsapp" not in app.lower() else CYAN, priority=NORMAL, ttl=12)
