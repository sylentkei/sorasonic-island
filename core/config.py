from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "port": 7777,
    "screen": 0,
    "font": "Bahnschrift",
    "mono_font": "Consolas",
    "idle_mode": "line",          # "line" = kleiner Leuchtstrich, "hide" = ganz weg
    "hide_in_fullscreen": True,
    "reserve_space": True,        # oben Platz freihalten, damit Fenster/Browser-Tabs nicht verdeckt werden
    "strip_color": "#000000",     # Farbe des freigehaltenen Streifens
    "auto_expand_seconds": 5,
    "plugins": {},
}


class Config:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self.data: dict[str, Any] = json.loads(json.dumps(DEFAULTS))
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                self.data.update(loaded)
            except Exception:  # kaputte Datei sichern statt abstürzen
                path.replace(path.with_suffix(".kaputt.json"))
        self.save()

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def plugin(self, name: str, defaults: dict[str, Any]) -> dict[str, Any]:
        section = self.data.setdefault("plugins", {}).setdefault(name, {})
        for k, v in defaults.items():
            section.setdefault(k, v)
        return section

    def save(self) -> None:
        with self._lock:
            self.path.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
