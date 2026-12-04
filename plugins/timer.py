"""Countdown-Timer. Start übers Tray-Menü oder per API:
POST http://127.0.0.1:7777/plugin/timer  {"minutes": 5, "label": "Tee"}   bzw.  {"stop": true}
Fokus-Modus (Pomodoro): {"focus": true}  – 25 Min Arbeit, 5 Min Pause, nach 4 Runden 15 Min Pause.
"""
from __future__ import annotations

import time
import winsound

from PySide6.QtCore import QTimer

from core.activity import NORMAL, URGENT
from core.plugin import Plugin
from ui.fx import GREEN, PINK, YELLOW


class TimerPlugin(Plugin):
    name = "timer"
    title = "Timer"
    description = "Countdown und Fokus-Modus (25 Min Arbeit / 5 Min Pause)"
    default_config = {"presets": [1, 5, 10, 15, 25, 45, 60], "focus_work": 25, "focus_break": 5,
                      "focus_long_break": 15}

    def start(self) -> None:
        self.end = 0.0
        self.duration = 0.0
        self.label = ""
        self.tick = QTimer()
        self.tick.timeout.connect(self.update)
        self.ring = QTimer()
        self.ring.timeout.connect(self._beep)
        self.rings = 0
        self.focus: dict | None = None     # {"round": 1, "phase": "work" | "break"}

    def stop(self) -> None:
        self.tick.stop()
        self.ring.stop()

    def begin_focus(self) -> None:
        self.focus = {"round": 1, "phase": "work"}
        self.begin(float(self.config.get("focus_work", 25)), "Fokus", keep_focus=True)

    def _focus_next(self) -> None:
        f = self.focus
        if f["phase"] == "work":
            long = f["round"] % 4 == 0
            f["phase"] = "break"
            mins = float(self.config.get("focus_long_break" if long else "focus_break", 15 if long else 5))
            self.begin(mins, "Lange Pause" if long else "Pause", keep_focus=True)
        else:
            f["round"] += 1
            f["phase"] = "work"
            self.begin(float(self.config.get("focus_work", 25)), "Fokus", keep_focus=True)

    def begin(self, minutes: float, label: str = "", keep_focus: bool = False) -> None:
        if not keep_focus:
            self.focus = None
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
        self.focus = None
        self.clear()

    def update(self) -> None:
        left = self.end - time.time()
        if left <= 0 and self.focus:
            # Phasenwechsel im Fokus-Modus: kurz klingeln, aufklappen, nächste Phase starten
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            was_work = self.focus["phase"] == "work"
            self._focus_next()
            self.push(alert=True, title="Pause!" if was_work else "Weiter geht's", subtitle=self._focus_sub(),
                      label=self._focus_label(), compact_title=self.label, compact=self._fmt(self.end - time.time()),
                      icon="focus", color=GREEN if was_work else PINK, priority=URGENT, progress=0.0, busy=True,
                      actions=[{"id": "skip", "icon": "next"}, {"id": "stop", "icon": "stop"}])
            return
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
        txt = self._fmt(left)
        if self.focus:
            work = self.focus["phase"] == "work"
            self.push(title=self.label, subtitle=self._focus_sub(), label=self._focus_label(),
                      compact_title=self.label, compact=txt, icon="focus", color=PINK if work else GREEN,
                      priority=NORMAL, progress=1 - left / self.duration, busy=work,
                      actions=[{"id": "skip", "icon": "next"}, {"id": "stop", "icon": "stop"}])
            return
        self.push(title=self.label, subtitle=time.strftime("endet um %H:%M", time.localtime(self.end)),
                  label="TIMER", compact_title=self.label, compact=txt, icon="timer", color=YELLOW,
                  priority=NORMAL, progress=1 - left / self.duration, busy=True,
                  actions=[{"id": "plus", "icon": "plus"}, {"id": "stop", "icon": "stop"}])

    @staticmethod
    def _fmt(left: float) -> str:
        m, s = divmod(int(max(0.0, left) + 0.999), 60)
        return f"{m // 60}:{m % 60:02d}:{s:02d}" if m >= 60 else f"{m:02d}:{s:02d}"

    def _focus_label(self) -> str:
        return f"FOKUS // RUNDE {self.focus['round']}" + (" // PAUSE" if self.focus["phase"] == "break" else "")

    def _focus_sub(self) -> str:
        return time.strftime("bis %H:%M", time.localtime(self.end)) +             (" · dann Pause" if self.focus["phase"] == "work" else " · dann Fokus")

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
        elif action_id == "skip" and self.focus:
            self._focus_next()

    def on_dismiss(self, act_id: str) -> None:
        self.cancel()

    def on_http(self, data: dict) -> dict:
        if data.get("stop"):
            self.hub.call_in_ui(self.cancel)
        elif data.get("focus"):
            self.hub.call_in_ui(self.begin_focus)
        else:
            minutes = float(data.get("minutes", 5))
            label = str(data.get("label", ""))[:60]
            self.hub.call_in_ui(lambda: self.begin(minutes, label))
        return {"ok": True}

    def tray_menu(self, menu) -> None:
        sub = menu.addMenu("Timer starten")
        sub.setStyleSheet(menu.styleSheet())
        sub.addAction("Fokus-Modus (25 / 5)", self.begin_focus)
        sub.addSeparator()
        for m in self.config.get("presets", [5, 10, 25]):
            text = f"{m} Minuten" + ("  (Pomodoro)" if m == 25 else "")
            sub.addAction(text, lambda m=m: self.begin(float(m)))
        if self.end:
            sub.addSeparator()
            sub.addAction("Timer stoppen", self.cancel)
