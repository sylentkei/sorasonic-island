"""Basis für Plugins. Ein Plugin ist eine .py-Datei im Ordner plugins/ mit einer Klasse,
die von Plugin erbt. Siehe plugins/_vorlage.py."""
from __future__ import annotations

import importlib.util
import inspect
import logging
import subprocess
import sys
import threading
import traceback
from pathlib import Path
from typing import Any

from .activity import Activity
from .config import Config
from .hub import Hub


class Plugin:
    name: str = ""                 # eindeutiger Kurzname, z.B. "bambu"
    title: str = ""                # Anzeigename im Tray-Menü
    description: str = ""
    enabled_by_default: bool = True
    default_config: dict[str, Any] = {}
    # Felder, die die Einstellungen unter dem Häkchen anzeigen: (Schlüssel, Beschriftung, Platzhalter)
    fields: list[tuple[str, str, str]] = []

    @classmethod
    def detect(cls) -> str:
        """Kurzer Status für die Einstellungen, z. B. "✓ Steam gefunden". Leer = nichts anzeigen."""
        return ""

    def __init__(self, hub: Hub, config: dict[str, Any], app_config: Config) -> None:
        self.hub = hub
        self.config = config
        self.app_config = app_config
        self.log = logging.getLogger(f"plugin.{self.name}")

    # --- Lebenszyklus (überschreiben) -----------------------------------
    def start(self) -> None: ...
    def stop(self) -> None: ...

    # --- Ereignisse (optional überschreiben) ----------------------------
    def on_action(self, act_id: str, action_id: str) -> None:
        """Ein Knopf (actions) im aufgeklappten Island wurde geklickt."""

    def on_click(self, act_id: str) -> None:
        """Eine Zeile wurde angeklickt."""

    def on_dismiss(self, act_id: str) -> None:
        """Nutzer hat die Activity per Rechtsklick weggeklickt."""

    def on_http(self, data: dict[str, Any]) -> dict[str, Any] | None:
        """POST http://127.0.0.1:7777/plugin/<name> landet hier (läuft im Server-Thread!)."""
        return None

    def tray_menu(self, menu) -> None:
        """Eigene Einträge ins Tray-Menü hängen (QMenu)."""

    # --- Helfer ---------------------------------------------------------
    def push(self, key: str = "main", alert: bool = False, **fields: Any) -> str:
        act = Activity(id=f"{self.name}:{key}", source=self.name, **fields)
        self.hub.push(act, alert)
        return act.id

    def clear(self, key: str = "main") -> None:
        self.hub.remove(f"{self.name}:{key}")

    def save_config(self) -> None:
        self.app_config.save()

    def every(self, seconds: float, fn, first_delay: float = 0.0) -> None:
        """fn alle `seconds` Sekunden in einem Hintergrund-Thread aufrufen (blockiert das Island nicht)."""
        if not hasattr(self, "_halt"):
            self._halt = threading.Event()
        halt = self._halt

        def loop() -> None:
            if halt.wait(first_delay):
                return
            while not halt.is_set():
                try:
                    fn()
                except Exception:
                    self.log.exception("Fehler beim Abfragen")
                if halt.wait(seconds):
                    return

        threading.Thread(target=loop, daemon=True, name=f"{self.name}-poll").start()

    def halt_threads(self) -> None:
        if hasattr(self, "_halt"):
            self._halt.set()


def clean_env() -> dict[str, str]:
    """Umgebung für fremde Programme ohne Islands eigene Qt/Python-Pfade.
    Sonst laden z. B. KDE Connect oder andere Qt-Programme Islands Qt-Bausteine und stürzen ab."""
    import os
    own = {os.path.normcase(os.path.abspath(p)) for p in
           (getattr(sys, "_MEIPASS", ""), os.path.dirname(sys.executable)) if p}
    env = {}
    for key, val in os.environ.items():
        up = key.upper()
        if up.startswith(("QT_", "QML", "PYTHON", "PYSIDE", "_MEI", "_PYI")):
            continue
        if up == "PATH":
            val = os.pathsep.join(part for part in val.split(os.pathsep)
                                  if part and not any(os.path.normcase(os.path.abspath(part)).startswith(o)
                                                      for o in own))
        env[key] = val
    return env


def run_hidden(args: list[str], timeout: float = 15) -> str:
    """Konsolenprogramm ohne aufblitzendes Fenster und mit sauberer Umgebung ausführen, Ausgabe zurückgeben."""
    out = subprocess.run(args, capture_output=True, timeout=timeout, env=clean_env(),
                         stdin=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    raw = out.stdout or b""
    for enc in ("utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


class PluginManager:
    def __init__(self, folders: list[Path], config: Config, hub: Hub) -> None:
        self.folders = folders
        self.config = config
        self.hub = hub
        self.classes: dict[str, type[Plugin]] = {}
        self.running: dict[str, Plugin] = {}
        self.errors: dict[str, str] = {}
        self.log = logging.getLogger("plugins")
        hub.dismissed.connect(self._on_dismissed)

    def discover(self) -> None:
        self.classes.clear()
        paths = [p for folder in self.folders if folder.exists() for p in sorted(folder.iterdir())]
        for path in paths:
            if path.name.startswith(("_", ".")):
                continue
            if path.is_dir() and (path / "__init__.py").exists():
                file = path / "__init__.py"
            elif path.suffix == ".py":
                file = path
            else:
                continue
            mod_name = f"island_plugins.{path.parent.name}.{path.stem}"
            try:
                spec = importlib.util.spec_from_file_location(mod_name, file,
                    submodule_search_locations=[str(path)] if path.is_dir() else None)
                mod = importlib.util.module_from_spec(spec)
                sys.modules[mod_name] = mod
                spec.loader.exec_module(mod)
            except Exception:
                self.errors[path.stem] = traceback.format_exc()
                self.log.error("Plugin %s konnte nicht geladen werden:\n%s", path.name, self.errors[path.stem])
                continue
            for obj in vars(mod).values():
                if inspect.isclass(obj) and issubclass(obj, Plugin) and obj is not Plugin and obj.name:
                    self.classes[obj.name] = obj

    def section(self, name: str) -> dict[str, Any]:
        cls = self.classes[name]
        return self.config.plugin(name, {"enabled": cls.enabled_by_default, **cls.default_config})

    def start_all(self) -> None:
        self.discover()
        for name in self.classes:
            if self.section(name).get("enabled", True):
                self.start(name)
        self.config.save()

    def start(self, name: str) -> None:
        if name in self.running:
            return
        cls = self.classes[name]
        try:
            plugin = cls(self.hub, self.section(name), self.config)
            plugin.start()
            self.running[name] = plugin
            self.errors.pop(name, None)
            self.log.info("Plugin gestartet: %s", name)
        except Exception:
            self.errors[name] = traceback.format_exc()
            self.log.error("Plugin %s Startfehler:\n%s", name, self.errors[name])

    def stop(self, name: str) -> None:
        plugin = self.running.pop(name, None)
        if plugin:
            try:
                plugin.halt_threads()
                plugin.stop()
            except Exception:
                self.log.exception("Plugin %s Stopfehler", name)
        for act_id in [k for k, a in self.hub.acts.items() if a.source == name]:
            self.hub.remove(act_id)

    def stop_all(self) -> None:
        for name in list(self.running):
            self.stop(name)

    def reload(self) -> None:
        """Alle Plugins mit den aktuellen Einstellungen neu starten."""
        self.stop_all()
        self.start_all()

    def set_enabled(self, name: str, on: bool) -> None:
        self.section(name)["enabled"] = on
        self.config.save()
        self.start(name) if on else self.stop(name)

    def http(self, name: str, data: dict[str, Any]) -> dict[str, Any] | None:
        plugin = self.running.get(name)
        if not plugin:
            raise KeyError(name)
        return plugin.on_http(data)

    def route(self, act_id: str, kind: str, action_id: str = "") -> None:
        act = self.hub.acts.get(act_id)
        source = act.source if act else act_id.split(":", 1)[0]
        plugin = self.running.get(source)
        if kind == "dismiss":
            self.hub.dismiss(act_id)
            return
        if not plugin:
            return
        try:
            if kind == "action":
                plugin.on_action(act_id, action_id)
            elif kind == "click":
                plugin.on_click(act_id)
        except Exception:
            self.log.exception("Plugin %s Fehler bei %s", source, kind)

    def _on_dismissed(self, act_id: str, source: str) -> None:
        plugin = self.running.get(source)
        if plugin:
            try:
                plugin.on_dismiss(act_id)
            except Exception:
                self.log.exception("on_dismiss")
