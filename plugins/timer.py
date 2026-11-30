"""Countdown-Timer. Start übers Tray-Menü oder per API:
POST http://127.0.0.1:7777/plugin/timer  {"minutes": 5, "label": "Tee"}   bzw.  {"stop": true}
"""
from __future__ import annotations

import time
import winsound

from PySide6.QtCore import QTimer

from core.activity import NORMAL, URGENT
from core.plugin import Plugin
from ui.fx import PINK, YELLOW


class TimerPlugin(Plugin):
    name = "timer"
    title = "Timer"
    default_config = {"presets": [1, 5, 10, 15, 25, 45, 60]}

    def start(self) -> None:
        self.end = 0.0
        self.duration = 0.0
        self.label = ""
        self.tick = QTimer()
        self.tick.timeout.connect(self.update)
        self.ring = QTimer()
        self.ring.timeout.connect(self._beep)
        self.rings = 0

    def stop(self) -> None:
        self.tick.stop()
        self.ring.stop()

    def begin(self, minutes: float, label: str = "") -> None:
        self.duration = max(1.0, minutes * 60)
        self.end = time.time() + self.duration
        self.label = label or ("Pomodoro" if minutes == 25 else f"{minutes:g}-Minuten-Timer")
        self.ring.stop()
        self.tick.start(250)
        self.update()

    def cancel(self) -> None:
        self.tick.stop()
        self.ring.stop()
        self.end = 0
        self.clear()

    def update(self) -> None:
        left = self.end - time.time()
        if left <= 0:
            self.tick.stop()
            self.push(alert=True, title="Zeit abgelaufen!", subtitle=self.label, label="TIMER // 00:00",
                      compact_title=f"{self.label} – fertig", compact="00:00", icon="timer", color=PINK,
                      priority=URGENT, progress=1.0, ttl=60, busy=True,
                      actions=[{"id": "stop", "icon": "close"}])
            self.rings = 0
            self.ring.start(900)
            self._beep()
            return
        m, s = divmod(int(left + 0.999), 60)
        txt = f"{m // 60}:{m % 60:02d}:{s:02d}" if m >= 60 else f"{m:02d}:{s:02d}"
        self.push(title=self.label, subtitle=time.strftime("endet um %H:%M", time.localtime(self.end)),
                  label="TIMER", compact_title=self.label, compact=txt, icon="timer", color=YELLOW,
                  priority=NORMAL, progress=1 - left / self.duration, busy=True,
                  actions=[{"id": "plus", "icon": "plus"}, {"id": "stop", "icon": "stop"}])

    def _beep(self) -> None:
        self.rings += 1
        if self.rings > 4:
            self.ring.stop()
            return
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)

    def on_action(self, act_id: str, action_id: str) -> None:
        if action_id == "plus" and self.end:
            self.end += 60
            self.duration += 60
            self.update()
        elif action_id == "stop":
            self.cancel()

    def on_dismiss(self, act_id: str) -> None:
        self.cancel()

    def on_http(self, data: dict) -> dict:
        if data.get("stop"):
            self.hub.call_in_ui(self.cancel)
        else:
            minutes = float(data.get("minutes", 5))
            label = str(data.get("label", ""))[:60]
            self.hub.call_in_ui(lambda: self.begin(minutes, label))
        return {"ok": True}

    def tray_menu(self, menu) -> None:
        sub = menu.addMenu("Timer starten")
        sub.setStyleSheet(menu.styleSheet())
        for m in self.config.get("presets", [5, 10, 25]):
            text = f"{m} Minuten" + ("  (Pomodoro)" if m == 25 else "")
            sub.addAction(text, lambda m=m: self.begin(float(m)))
        if self.end:
            sub.addSeparator()
            sub.addAction("Timer stoppen", self.cancel)
