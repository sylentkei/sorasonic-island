"""Eine "Activity" ist alles, was das Island gerade anzeigt."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

# Prioritäten
BACKGROUND = 0   # z.B. Musik, Mikrofon-Anzeige
NORMAL = 1       # z.B. Druck läuft, Claude arbeitet
URGENT = 2       # z.B. Claude braucht Freigabe, Druckfehler


@dataclass
class Activity:
    id: str
    source: str = "api"
    title: str = ""
    subtitle: str = ""
    label: str = ""            # kleine Zeile über dem Titel (aufgeklappt)
    compact_title: str = ""    # Text in der kleinen Pille (sonst: title)
    compact: str = ""          # rechter Text in der Pille, z.B. "73%"
    icon: str = "dot"          # claude, printer, music, timer, mic, cam, warn, check, clock, dot oder 1-2 Zeichen
    color: str = "#05d9e8"
    priority: int = NORMAL
    progress: float | None = None   # 0..1
    busy: bool = False         # animierte Lauflicht-Kante
    ttl: float | None = None   # Sekunden bis zum automatischen Verschwinden
    actions: list[dict] = field(default_factory=list)  # [{"id": "next", "icon": "next"}]
    image: bytes | None = None # z.B. Album-Cover
    image_wide: bool = False   # Bild im Querformat zeigen (z.B. Druckerkamera)
    swatch: str = ""           # kleiner Farbfleck neben dem Wert, z.B. Filamentfarbe "#ff0000"
    created: float = 0.0
    updated: float = 0.0
    expires_at: float | None = None

    ALLOWED = ("title", "subtitle", "label", "compact_title", "compact", "icon",
               "color", "priority", "progress", "busy", "ttl", "swatch")

    @classmethod
    def from_dict(cls, data: dict[str, Any], source: str = "api") -> "Activity":
        if not isinstance(data, dict) or not str(data.get("id", "")).strip():
            raise ValueError("'id' fehlt")
        kw: dict[str, Any] = {}
        for key in cls.ALLOWED:
            if key in data and data[key] is not None:
                kw[key] = data[key]
        for key in ("title", "subtitle", "label", "compact_title", "compact", "icon", "color", "swatch"):
            if key in kw:
                kw[key] = str(kw[key])[:200]
        if "priority" in kw:
            kw["priority"] = max(0, min(2, int(kw["priority"])))
        if "progress" in kw:
            p = float(kw["progress"])
            kw["progress"] = p / 100.0 if p > 1.0 else max(0.0, p)
        if "ttl" in kw:
            kw["ttl"] = float(kw["ttl"])
        if "busy" in kw:
            kw["busy"] = bool(kw["busy"])
        return cls(id=f"{source}:{data['id']}", source=source, **kw)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "source": self.source, "title": self.title,
            "subtitle": self.subtitle, "label": self.label, "compact": self.compact,
            "priority": self.priority, "progress": self.progress, "busy": self.busy,
            "age": round(time.time() - self.created, 1) if self.created else 0,
        }
