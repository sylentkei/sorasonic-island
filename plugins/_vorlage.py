"""VORLAGE für ein eigenes Plugin.

So geht's:
1. Diese Datei kopieren, z.B. nach plugins/mein_plugin.py (ohne _ vorne, sonst wird sie ignoriert).
2. name/title anpassen und in start() deine Logik einbauen.
3. Island neu starten (Tray → Neu starten). Das Plugin erscheint unter Tray → Plugins.

Mit self.push(...) zeigst du etwas an, mit self.clear() verschwindet es wieder.
Felder für push:
  title, subtitle, label        Texte (aufgeklappt)
  compact_title, compact        Texte in der kleinen Pille (compact = rechter Wert, z.B. "73%")
  icon     claude, printer, music, timer, mic, cam, warn, check, clock, dot  oder ein Emoji
  color    z.B. "#05d9e8" (Cyan), "#ff2a6d" (Pink), "#fcee0a" (Gelb), "#39ff88" (Grün)
  priority 0 = Hintergrund, 1 = normal, 2 = dringend
  progress 0.0 bis 1.0 (Fortschrittsbalken)
  busy     True = Lauflicht und animiertes Icon
  ttl      Sekunden, nach denen es von selbst verschwindet
  actions  Knöpfe, z.B. [{"id": "stop", "icon": "stop"}]  → landen in on_action()
  alert=True  klappt das Island kurz auf (mit Glitch-Effekt)

Für Abfragen alle paar Sekunden: QTimer (siehe unten). Für dauernd blockierende Dinge
(Netzwerk, Sockets): eigenen threading.Thread starten – push() ist thread-sicher.
QTimer & Co. aus einem anderen Thread (auch on_http!) bitte über self.hub.call_in_ui(funktion) starten.
"""
from PySide6.QtCore import QTimer

from core.plugin import Plugin


class BeispielPlugin(Plugin):
    name = "beispiel"
    title = "Beispiel"
    default_config = {"intervall_sekunden": 5}

    def start(self) -> None:
        self.timer = QTimer()
        self.timer.timeout.connect(self.check)
        self.timer.start(int(self.config["intervall_sekunden"] * 1000))

    def stop(self) -> None:
        self.timer.stop()

    def check(self) -> None:
        self.push(title="Hallo aus dem Plugin", compact_title="Beispiel", compact="42", icon="dot")

    def on_action(self, act_id: str, action_id: str) -> None:
        pass
