"""System-Wächter: meldet sich nur, wenn etwas auffällig ist – CPU dauerhaft am Limit, RAM fast voll,
CPU/GPU zu heiß. Temperaturen kommen aus HWiNFO (dort „Shared Memory Support“ einschalten), falls es läuft."""
from __future__ import annotations

import mmap
import struct
import time

import psutil

from core.activity import NORMAL, URGENT
from core.plugin import Plugin
from ui.fx import ORANGE, RED, YELLOW

HEADER = struct.Struct("<IIIqIIIIII")
READING = struct.Struct("<III128s128s16sdddd")


def hwinfo_temps() -> dict[str, float] | None:
    """Höchste CPU- und GPU-Temperatur aus HWiNFOs Shared Memory (None = HWiNFO nicht verfügbar)."""
    try:
        mm = mmap.mmap(-1, HEADER.size, tagname="Global\\HWiNFO_SENS_SM2", access=mmap.ACCESS_READ)
    except (OSError, ValueError):
        return None
    with mm:
        sig, _v, _r, _t, _so, _ss, _sn, r_off, r_size, r_num = HEADER.unpack(mm[:HEADER.size])
    if sig != 0x53695748 or not r_num:       # "SiWH"
        return None
    total = r_off + r_size * r_num
    try:
        mm = mmap.mmap(-1, total, tagname="Global\\HWiNFO_SENS_SM2", access=mmap.ACCESS_READ)
    except (OSError, ValueError):
        return None
    temps: dict[str, float] = {}
    with mm:
        for i in range(r_num):
            off = r_off + i * r_size
            kind, _s, _id, orig, user, _unit, value, *_ = READING.unpack(mm[off:off + READING.size])
            if kind != 1 or not (0 < value < 150):
                continue
            label = (user.split(b"\0")[0] or orig.split(b"\0")[0]).decode("latin-1")
            low = label.lower()
            if low.startswith("cpu") and any(k in low for k in ("tctl", "tdie", "package", "die", "cpu (")):
                temps["CPU"] = max(temps.get("CPU", 0.0), value)
            elif low.startswith("gpu") and ("temperature" in low or "hot spot" in low or low == "gpu"):
                temps["GPU"] = max(temps.get("GPU", 0.0), value)
    return temps


class SystemPlugin(Plugin):
    name = "system"
    title = "System"
    description = "Meldet sich nur bei CPU am Limit, vollem RAM oder Hitze (Temperaturen über HWiNFO)"
    default_config = {"cpu_percent": 90, "cpu_seconds": 20, "ram_percent": 92, "cpu_temp": 90, "gpu_temp": 85}

    @classmethod
    def detect(cls) -> str:
        temps = hwinfo_temps()
        if temps:
            return "✓ CPU/RAM aktiv · Temperaturen über HWiNFO"
        return "✓ CPU/RAM aktiv · für Temperaturen HWiNFO mit „Shared Memory“ starten"

    def start(self) -> None:
        psutil.cpu_percent(None)
        self.high_since = 0.0
        self.warned_hot: set[str] = set()
        self.every(2.0, self.poll, first_delay=2.0)

    def top_process(self, by: str) -> str:
        best, val = "", -1.0
        for proc in psutil.process_iter(["name", "cpu_percent", "memory_info"]):
            try:
                v = proc.info["cpu_percent"] if by == "cpu" else proc.info["memory_info"].rss
            except (psutil.Error, AttributeError, TypeError):
                continue
            name = proc.info.get("name") or ""
            if v is not None and v > val and name.lower() not in ("system idle process", "idle", "system"):
                best, val = name, v
        return best.removesuffix(".exe")

    def poll(self) -> None:
        c = self.config
        now = time.time()
        cpu = psutil.cpu_percent(None)
        if cpu >= c.get("cpu_percent", 90):
            self.high_since = self.high_since or now
        elif cpu < c.get("cpu_percent", 90) - 15:
            self.high_since = 0.0
        if self.high_since and now - self.high_since >= c.get("cpu_seconds", 20):
            top = self.top_process("cpu")
            self.push("cpu", title=f"CPU am Limit · {cpu:.0f} %", subtitle=f"größter Verbraucher: {top}" if top else "",
                      label="SYSTEM // CPU", compact_title=f"CPU · {top}" if top else "CPU am Limit",
                      compact=f"{cpu:.0f}%", icon="chip", color=ORANGE, priority=NORMAL, progress=cpu / 100, busy=True)
        else:
            self.clear("cpu")

        mem = psutil.virtual_memory()
        if mem.percent >= c.get("ram_percent", 92):
            top = self.top_process("ram")
            self.push("ram", title=f"Arbeitsspeicher fast voll · {mem.percent:.0f} %",
                      subtitle=f"{mem.used / 2**30:.1f} von {mem.total / 2**30:.1f} GB · am meisten: {top}",
                      label="SYSTEM // RAM", compact_title="RAM fast voll", compact=f"{mem.percent:.0f}%",
                      icon="chip", color=YELLOW, priority=NORMAL, progress=mem.percent / 100)
        elif mem.percent < c.get("ram_percent", 92) - 5:
            self.clear("ram")

        temps = hwinfo_temps() or {}
        for part, limit in (("CPU", c.get("cpu_temp", 90)), ("GPU", c.get("gpu_temp", 85))):
            v = temps.get(part)
            if v is not None and v >= limit:
                self.push(f"hot-{part}", alert=part not in self.warned_hot, title=f"{part} sehr heiß · {v:.0f} °C",
                          subtitle=f"Grenze {limit} °C · Lüfter und Last prüfen", label=f"SYSTEM // {part}-TEMPERATUR",
                          compact_title=f"{part} heiß", compact=f"{v:.0f}°", icon="chip", color=RED,
                          priority=URGENT, busy=True)
                self.warned_hot.add(part)
            elif v is None or v < limit - 5:
                self.clear(f"hot-{part}")
                self.warned_hot.discard(part)
