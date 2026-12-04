"""Akku & Netzwerk: Akku wird knapp, Ladegerät ein/aus, Internet weg/wieder da, VPN verbunden/getrennt.
Alles wird automatisch erkannt."""
from __future__ import annotations

import time

import psutil

from core.activity import BACKGROUND, NORMAL, URGENT
from core.plugin import Plugin
from ui.fx import CYAN, GREEN, PURPLE, RED, YELLOW

VPN_WORDS = ("vpn", "wireguard", "tailscale", "openvpn", "tap-windows", "tap-", "tun", "nordlynx", "mullvad",
             "proton", "zerotier", "wintun", "fortinet", "anyconnect", "globalprotect")


def internet_state() -> tuple[bool, str]:
    """(online?, Netzwerkname) über Windows' eigene Verbindungsprüfung."""
    try:
        from winrt.windows.networking.connectivity import NetworkInformation
        prof = NetworkInformation.get_internet_connection_profile()
        if prof is None:
            return False, ""
        return int(prof.get_network_connectivity_level()) == 3, prof.profile_name or ""
    except Exception:
        stats = psutil.net_if_stats()
        up = any(s.isup for n, s in stats.items() if "loopback" not in n.lower())
        return up, ""


def vpn_names() -> set[str]:
    names = set()
    for name, st in psutil.net_if_stats().items():
        low = name.lower()
        if st.isup and any(w in low for w in VPN_WORDS):
            names.add(name)
    return names


def fmt_left(sec: int) -> str:
    if sec in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) or sec is None or sec < 0:
        return ""
    return f"noch {sec // 3600}:{sec % 3600 // 60:02d} h"


class PowerNetPlugin(Plugin):
    name = "power_net"
    title = "Akku & Netzwerk"
    description = "Akku knapp, Ladegerät, Internet weg, VPN an/aus"
    default_config = {"battery_warn": 20, "battery_alarm": 10}

    @classmethod
    def detect(cls) -> str:
        bat = psutil.sensors_battery()
        return "✓ Akku und Netzwerk erkannt" if bat else "✓ Netzwerk erkannt (kein Akku)"

    def start(self) -> None:
        self.plugged: bool | None = None
        self.full_shown = False
        self.alarmed = False
        self.online: bool | None = None
        self.offline_since = 0.0
        self.vpns: set[str] | None = None
        self.every(3.0, self.poll, first_delay=1.0)

    def poll(self) -> None:
        self.battery()
        self.network()
        self.vpn()

    def battery(self) -> None:
        bat = psutil.sensors_battery()
        if bat is None:
            return
        pct = int(round(bat.percent))
        prev, self.plugged = self.plugged, bool(bat.power_plugged)
        if prev is not None and prev != self.plugged:
            if self.plugged:
                self.push("plug", title=f"Lädt · {pct} %", subtitle="Netzteil angeschlossen", label="AKKU",
                          compact_title="Netzteil an", compact=f"{pct}%", icon="battery", color=GREEN,
                          priority=BACKGROUND, progress=pct / 100, busy=True, ttl=4)
            else:
                left = fmt_left(bat.secsleft)
                self.push("plug", title=f"Akkubetrieb · {pct} %", subtitle=left or "Netzteil getrennt", label="AKKU",
                          compact_title="Akkubetrieb", compact=f"{pct}%", icon="battery", color=CYAN,
                          priority=BACKGROUND, progress=pct / 100, ttl=4)
        if self.plugged:
            self.clear("low")
            self.alarmed = False
            if pct >= 100 and not self.full_shown:
                self.full_shown = True
                self.push("full", title="Akku voll", subtitle="Netzteil kann ab", label="AKKU", compact_title="Akku voll",
                          compact="100%", icon="battery", color=GREEN, priority=BACKGROUND, progress=1.0, ttl=8)
            if pct < 95:
                self.full_shown = False
            return
        warn, alarm = self.config.get("battery_warn", 20), self.config.get("battery_alarm", 10)
        if pct <= warn:
            critical = pct <= alarm
            self.push("low", alert=critical and not self.alarmed, title=f"Akku {'fast leer' if critical else 'wird knapp'} · {pct} %",
                      subtitle=fmt_left(bat.secsleft) or "Netzteil anschließen", label="AKKU",
                      compact_title="Akku fast leer" if critical else "Akku knapp", compact=f"{pct}%",
                      icon="battery", color=RED if critical else YELLOW, priority=URGENT if critical else NORMAL,
                      progress=pct / 100, busy=critical)
            self.alarmed = self.alarmed or critical
        else:
            self.clear("low")

    def network(self) -> None:
        online, name = internet_state()
        now = time.time()
        if online:
            if self.online is False and self.offline_since and now - self.offline_since > 6:
                self.push("net", title="Wieder online", subtitle=name, label="NETZWERK", compact_title="Wieder online",
                          icon="wifi", color=GREEN, priority=BACKGROUND, ttl=4)
            elif self.online is False:
                self.clear("net")
            self.offline_since = 0.0
        else:
            self.offline_since = self.offline_since or now
            if now - self.offline_since > 6:      # kurze Aussetzer ignorieren
                self.push("net", title="Keine Internetverbindung", subtitle=name or "WLAN / LAN prüfen",
                          label="NETZWERK", compact_title="Offline", icon="wifi", color=RED, priority=NORMAL, busy=True)
        self.online = online

    def vpn(self) -> None:
        now_vpns = vpn_names()
        prev, self.vpns = self.vpns, now_vpns
        if prev is None:
            return
        for n in now_vpns - prev:
            self.push("vpn", title="VPN verbunden", subtitle=n, label="NETZWERK // VPN", compact_title="VPN an",
                      icon="shield", color=PURPLE, priority=BACKGROUND, ttl=6)
        for n in prev - now_vpns:
            self.push("vpn", title="VPN getrennt", subtitle=n, label="NETZWERK // VPN", compact_title="VPN aus",
                      icon="shield", color=YELLOW, priority=BACKGROUND, ttl=6)
