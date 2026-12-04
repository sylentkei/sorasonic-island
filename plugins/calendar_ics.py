"""Nächster Termin: „In 10 Min: Meeting“ mit Countdown, aus einem iCal-Link (.ics).

Google Kalender: Einstellungen → dein Kalender → „Privatadresse im iCal-Format“.
Outlook: Kalender → Freigeben → „Kalender veröffentlichen“ → ICS-Link. Mehrere Links mit Komma trennen.
"""
from __future__ import annotations

import datetime as dt
import threading
import urllib.request

from core.activity import NORMAL, URGENT
from core.plugin import Plugin
from ui.fx import CYAN, PINK, PURPLE


def _as_dt(value) -> dt.datetime:
    if isinstance(value, dt.datetime):
        return value if value.tzinfo else value.astimezone()
    return dt.datetime.combine(value, dt.time.min).astimezone()     # ganztägig


class CalendarPlugin(Plugin):
    name = "calendar"
    title = "Kalender"
    description = "Nächster Termin mit Countdown – einmal den iCal-Link (.ics) einfügen"
    enabled_by_default = False
    default_config = {"ics_url": "", "lead_minutes": 15}
    fields = [("ics_url", "iCal-Link", "https://calendar.google.com/…/basic.ics")]

    @classmethod
    def detect(cls) -> str:
        return "Google: Kalender-Einstellungen → „Privatadresse im iCal-Format“"

    def start(self) -> None:
        self.urls = [u.strip() for u in str(self.config.get("ics_url", "")).split(",") if u.strip().startswith("http")]
        self.events: list[tuple[dt.datetime, dt.datetime, str, str]] = []
        self.lock = threading.Lock()
        self.alerted: set[str] = set()
        if not self.urls:
            return
        self.every(600, self.fetch)          # alle 10 Minuten neu laden
        self.every(5, self.render, first_delay=3)

    def fetch(self) -> None:
        import icalendar
        import recurring_ical_events
        now = dt.datetime.now().astimezone()
        events = []
        for url in self.urls:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Island"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    cal = icalendar.Calendar.from_ical(r.read())
                for ev in recurring_ical_events.of(cal).between(now - dt.timedelta(hours=12), now + dt.timedelta(days=2)):
                    start = ev.get("DTSTART")
                    if start is None or not isinstance(start.dt, dt.datetime):
                        continue                 # ganztägige Termine nicht als Countdown zeigen
                    end = ev.get("DTEND")
                    s = _as_dt(start.dt)
                    e = _as_dt(end.dt) if end is not None else s + dt.timedelta(hours=1)
                    events.append((s, e, str(ev.get("SUMMARY", "Termin")), str(ev.get("LOCATION", "") or "")))
            except Exception as exc:
                self.log.warning("Kalender konnte nicht geladen werden: %s", exc)
        events.sort()
        with self.lock:
            self.events = events

    def render(self) -> None:
        now = dt.datetime.now().astimezone()
        lead = dt.timedelta(minutes=float(self.config.get("lead_minutes", 15)))
        with self.lock:
            events = list(self.events)
        upcoming = next(((s, e, t, loc) for s, e, t, loc in events if now - dt.timedelta(minutes=5) <= s <= now + lead), None)
        running = next(((s, e, t, loc) for s, e, t, loc in events if s <= now < e), None)
        if upcoming and upcoming[0] > now:
            s, e, title, loc = upcoming
            mins = int((s - now).total_seconds() // 60) + 1
            key = f"{s.isoformat()}|{title}"
            alert = mins <= 5 and key not in self.alerted
            if alert:
                self.alerted.add(key)
            self.push(title=title, subtitle=f"um {s:%H:%M}" + (f" · {loc}" if loc else ""),
                      label=f"KALENDER // IN {mins} MIN", compact_title=f"In {mins} Min: {title}",
                      compact=f"{s:%H:%M}", icon="calendar", color=PINK if mins <= 5 else PURPLE,
                      priority=URGENT if mins <= 2 else NORMAL, busy=mins <= 5, alert=alert,
                      progress=1 - (s - now) / lead)
        elif running:
            s, e, title, loc = running
            left = int((e - now).total_seconds() // 60) + 1
            if (now - s).total_seconds() < 600:       # nur die ersten 10 Minuten eines Termins zeigen
                self.push(title=title, subtitle=f"läuft · noch {left} min" + (f" · {loc}" if loc else ""),
                          label="KALENDER // JETZT", compact_title=f"Jetzt: {title}", compact=f"{left}m",
                          icon="calendar", color=CYAN, priority=NORMAL,
                          progress=(now - s) / (e - s) if e > s else None)
            else:
                self.clear()
        else:
            self.clear()
