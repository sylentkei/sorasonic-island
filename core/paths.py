"""Wo liegt was? Funktioniert als Skript und als gebaute Island.exe."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

FROZEN = getattr(sys, "frozen", False)
# Programmdateien (eingebaute Plugins, Schriften, Icon)
APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
# Benutzerdaten (Einstellungen, Log, eigene Plugins)
DATA_DIR = Path(os.environ.get("APPDATA") or Path.home()) / "Island"
CONFIG = DATA_DIR / "config.json"
LOG = DATA_DIR / "island.log"
USER_PLUGINS = DATA_DIR / "plugins"
USER_FONTS = DATA_DIR / "fonts"

PLUGIN_README = """Eigene Island-Plugins hier ablegen (eine .py-Datei pro Plugin).
Vorlage: _vorlage.py kopieren, umbenennen (ohne _ am Anfang), anpassen,
dann im Tray-Menue auf "Neu starten" klicken.
"""


def ensure_dirs() -> bool:
    """Legt die Ordner an. Gibt True zurück, wenn es noch keine Einstellungen gab (erster Start)."""
    first = not CONFIG.exists()
    for d in (DATA_DIR, USER_PLUGINS, USER_FONTS):
        d.mkdir(parents=True, exist_ok=True)
    # Einstellungen aus der alten Entwicklungs-Version übernehmen
    legacy = APP_DIR / "config.json"
    if first and not FROZEN and legacy.exists():
        shutil.move(str(legacy), CONFIG)
        first = False
    template = APP_DIR / "plugins" / "_vorlage.py"
    if template.exists() and not (USER_PLUGINS / "_vorlage.py").exists():
        shutil.copy2(template, USER_PLUGINS / "_vorlage.py")
    readme = USER_PLUGINS / "LIESMICH.txt"
    if not readme.exists():
        readme.write_text(PLUGIN_README, encoding="utf-8")
    return first


def launch_command() -> list[str]:
    """Befehl, mit dem Island (neu) gestartet wird."""
    if FROZEN:
        return [sys.executable]
    pyw = Path(sys.executable).with_name("pythonw.exe")
    return [str(pyw if pyw.exists() else sys.executable), str(APP_DIR / "main.py")]
