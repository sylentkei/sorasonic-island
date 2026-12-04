"""Regen-Warnung: „Regen in ~20 Min“ – Vorhersage in 15-Minuten-Schritten von Open-Meteo (kostenlos, ohne Konto).
Einmal den Ort eintragen (z. B. „Berlin“ oder eine PLZ)."""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

from core.activity import NORMAL, URGENT
from core.plugin import Plugin
from ui.fx import CYAN, YELLOW

RAIN_MM = 0.1


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Island"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


class WeatherPlugin(Plugin):
    name = "weather"
    title = "Regen-Warnung"
    description = "Kündigt Regen und Gewitter für die nächste Stunde an"
    enabled_by_default = False
    default_config = {"place": "", "lat": None, "lon": None, "resolved": ""}
    fields = [("place", "Ort", "z. B. Berlin oder 10115")]

    @classmethod
    def detect(cls) -> str:
        return "Daten von open-meteo.com – nur der Ort wird übertragen"

    def start(self) -> None:
        if not str(self.config.get("place", "")).strip():
            return
        self.every(300, self.poll)

    def locate(self) -> bool:
        place = str(self.config.get("place", "")).strip()
        if self.config.get("resolved") == place and self.config.get("lat") is not None:
            return True
        q = urllib.parse.urlencode({"name": place, "count": 1, "language": "de", "format": "json"})
        res = _get(f"https://geocoding-api.open-meteo.com/v1/search?{q}").get("results") or []
        if not res:
            self.log.warning("Ort nicht gefunden: %s", place)
            return False
        self.config.update(lat=res[0]["latitude"], lon=res[0]["longitude"], resolved=place)
        self.hub.call_in_ui(self.save_config)
        return True

    def poll(self) -> None:
        if not self.locate():
            return
        q = urllib.parse.urlencode({"latitude": self.config["lat"], "longitude": self.config["lon"],
                                    "minutely_15": "precipitation,weather_code", "forecast_minutely_15": 8,
                                    "current": "precipitation,weather_code", "timezone": "auto"})
        data = _get(f"https://api.open-meteo.com/v1/forecast?{q}")
        cur = data.get("current", {})
        m15 = data.get("minutely_15", {})
        rain = m15.get("precipitation") or []
        codes = m15.get("weather_code") or []
        times = m15.get("time") or []
        raining_now = (cur.get("precipitation") or 0) >= RAIN_MM
        now = time.time()
        place = self.config.get("place", "")
        storm = next((i for i, c in enumerate(codes[:4]) if c and c >= 95), None)
        if storm is not None:
            mins = max(0, int((self._ts(times[storm]) - now) // 60)) if storm < len(times) else 0
            self.push("storm", alert=True, title="Gewitter" + (f" in ~{mins} Min" if mins > 5 else " in der Nähe"),
                      subtitle=f"{place} · Fenster zu, Drohnen landen", label="WETTER // GEWITTER",
                      compact_title="Gewitter" + (f" in {mins} Min" if mins > 5 else ""), icon="rain", color=YELLOW,
                      priority=URGENT, busy=True, ttl=900)
        else:
            self.clear("storm")
        if raining_now:
            self.clear()
            return
        first = next((i for i, mm in enumerate(rain[:4]) if (mm or 0) >= RAIN_MM), None)
        if first is None:
            self.clear()
            return
        mins = max(0, int((self._ts(times[first]) - now) // 60)) if first < len(times) else 15
        amount = max(rain[first:first + 4] or [0])
        word = "Starkregen" if amount >= 2 else "Regen"
        self.push(title=f"{word} in ~{max(5, mins)} Min", subtitle=f"{place} · bis {amount:.1f} mm je 15 Min",
                  label="WETTER // REGEN", compact_title=f"{word} in {max(5, mins)} Min", icon="rain", color=CYAN,
                  priority=NORMAL, busy=True, ttl=900)

    @staticmethod
    def _ts(iso: str) -> float:
        return time.mktime(time.strptime(iso, "%Y-%m-%dT%H:%M"))
