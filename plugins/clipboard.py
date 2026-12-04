"""Zwischenablage: zeigt kurz an, was gerade kopiert wurde.
Inhalte, die Passwort-Manager als geheim markieren (KeePass, Bitwarden, 1Password …), werden nie angezeigt."""
from __future__ import annotations

from PySide6.QtGui import QGuiApplication

from core.activity import BACKGROUND
from core.plugin import Plugin
from ui.fx import CYAN

SECRET_FORMATS = ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore",
                  "CanIncludeInClipboardHistory")


class ClipboardPlugin(Plugin):
    name = "clipboard"
    title = "Zwischenablage"
    description = "Kurz anzeigen, was kopiert wurde (Passwörter aus Passwort-Managern nie)"
    enabled_by_default = False

    @classmethod
    def detect(cls) -> str:
        return "aus Datenschutzgründen standardmäßig aus"

    def start(self) -> None:
        self.cb = QGuiApplication.clipboard()
        self.cb.dataChanged.connect(self.changed)

    def stop(self) -> None:
        try:
            self.cb.dataChanged.disconnect(self.changed)
        except (RuntimeError, TypeError):
            pass

    def changed(self) -> None:
        md = self.cb.mimeData()
        if md is None:
            return
        if any(any(s in f for s in SECRET_FORMATS) for f in md.formats()):
            return
        if md.hasImage():
            img = self.cb.image()
            self.push(title="Bild kopiert", subtitle=f"{img.width()} × {img.height()} px", label="ZWISCHENABLAGE",
                      compact_title="Bild kopiert", icon="clip", color=CYAN, priority=BACKGROUND, ttl=4)
            return
        if md.hasUrls() and md.urls() and md.urls()[0].isLocalFile():
            n = len(md.urls())
            first = md.urls()[0].fileName()
            self.push(title=f"{n} Datei{'en' if n != 1 else ''} kopiert", subtitle=first, label="ZWISCHENABLAGE",
                      compact_title=f"Kopiert · {first}" if n == 1 else f"{n} Dateien kopiert", icon="clip",
                      color=CYAN, priority=BACKGROUND, ttl=4)
            return
        text = (md.text() or "").strip()
        if not text:
            return
        one_line = " ".join(text.split())
        self.push(title=one_line[:120], subtitle=f"{len(text)} Zeichen", label="ZWISCHENABLAGE",
                  compact_title=f"Kopiert · {one_line[:40]}", icon="clip", color=CYAN, priority=BACKGROUND, ttl=4)
