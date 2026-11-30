"""Bambu-Lab-Drucker über lokales MQTT (Port 8883, Benutzer bblp, Passwort = Access Code).

In config.json unter plugins.bambu eintragen:
  host        IP-Adresse des Druckers (Drucker-Display: Einstellungen → WLAN)
  serial      Seriennummer (Einstellungen → Gerät)
  access_code Zugangscode (Einstellungen → WLAN / LAN)
"""
from __future__ import annotations

import json
import random
import ssl
import time

from core.activity import NORMAL, URGENT
from core.plugin import Plugin
from ui.fx import CYAN, GREEN, RED, YELLOW

ACTIVE = {"RUNNING", "PREPARE", "SLICING", "PAUSE"}


def fmt_minutes(m: int) -> str:
    if m is None:
        return "?"
    return f"{m // 60}:{m % 60:02d} h" if m >= 60 else f"{m} min"


class BambuPlugin(Plugin):
    name = "bambu"
    title = "Bambu Lab Drucker"
    description = "Druckfortschritt per MQTT im Heimnetz"
    default_config = {"host": "", "serial": "", "access_code": "", "name": "A1 mini"}

    def start(self) -> None:
        self.state: dict = {}
        self.prev_gs = ""
        self.client = None
        c = self.config
        if not (c.get("host") and c.get("serial") and c.get("access_code")):
            self.push("setup", title="Drucker noch nicht eingerichtet",
                      subtitle="IP, Seriennummer und Access Code in config.json eintragen",
                      label="BAMBU LAB", compact_title="Bambu einrichten", icon="printer",
                      color=YELLOW, priority=NORMAL, ttl=12)
            self.log.warning("Bambu nicht konfiguriert")
            return

        import paho.mqtt.client as mqtt

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                             client_id=f"island-{random.randint(1000, 9999)}")
        client.username_pw_set("bblp", str(c["access_code"]))
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE   # Drucker nutzt ein selbstsigniertes Zertifikat
        client.tls_set_context(ctx)
        client.on_connect = self._on_connect
        client.on_message = self._on_message
        client.on_disconnect = self._on_disconnect
        client.reconnect_delay_set(2, 60)
        client.connect_async(str(c["host"]), 8883, keepalive=30)
        client.loop_start()
        self.client = client

    def stop(self) -> None:
        if self.client:
            self.client.loop_stop()
            try:
                self.client.disconnect()
            except Exception:
                pass
            self.client = None

    # --- MQTT ----------------------------------------------------------------
    def _on_connect(self, client, userdata, flags, reason, props) -> None:
        if reason.is_failure:
            self.log.error("Verbindung abgelehnt: %s (Access Code richtig? LAN-Modus?)", reason)
            self.push("conn", title="Drucker lehnt Verbindung ab", subtitle=str(reason),
                      label=f"{self.config.get('name', 'BAMBU')} // MQTT", compact_title="Bambu: Zugriff verweigert",
                      icon="warn", color=RED, priority=NORMAL, ttl=20)
            return
        self.log.info("Mit Drucker verbunden")
        serial = self.config["serial"]
        client.subscribe(f"device/{serial}/report")
        client.publish(f"device/{serial}/request",
                       json.dumps({"pushing": {"sequence_id": "0", "command": "pushall"}}))

    def _on_disconnect(self, client, userdata, flags, reason, props) -> None:
        self.log.info("Verbindung zum Drucker getrennt: %s", reason)

    def _on_message(self, client, userdata, msg) -> None:
        try:
            data = json.loads(msg.payload)
        except ValueError:
            return
        p = data.get("print")
        if not isinstance(p, dict):
            return
        self.state.update(p)
        self.render()

    # --- Anzeige -------------------------------------------------------------
    def render(self) -> None:
        s = self.state
        gs = str(s.get("gcode_state", "")).upper()
        name = self.config.get("name") or "Drucker"
        job = str(s.get("subtask_name") or "Druck")
        pct = int(s.get("mc_percent") or 0)
        rem = s.get("mc_remaining_time")
        layer, total = s.get("layer_num"), s.get("total_layer_num")
        noz, bed = s.get("nozzle_temper"), s.get("bed_temper")
        temps = f"{noz:.0f}° / {bed:.0f}°" if isinstance(noz, (int, float)) and isinstance(bed, (int, float)) else ""
        layers = f"SCHICHT {layer}/{total}" if total else ""
        label = f"{name.upper()} // {layers}" if layers else name.upper()
        prev, self.prev_gs = self.prev_gs, gs

        if gs in ("RUNNING", "PREPARE", "SLICING"):
            eta = ""
            if isinstance(rem, int) and rem > 0:
                eta = time.strftime("%H:%M", time.localtime(time.time() + rem * 60))
            parts = [f"noch {fmt_minutes(rem)}" if rem else "", f"fertig {eta}" if eta else "", temps]
            prep = gs != "RUNNING"
            self.push(title="Druck wird vorbereitet" if prep else job,
                      subtitle=job if prep else " · ".join(x for x in parts if x),
                      label=label, compact_title=f"{name} · " + ("Vorbereitung" if prep else fmt_minutes(rem)),
                      compact="PREP" if prep else f"{pct}%", icon="printer", color=CYAN,
                      priority=NORMAL, progress=pct / 100.0, busy=True)
        elif gs == "PAUSE":
            self.push(alert=prev != "PAUSE", title="Druck pausiert", subtitle=f"{job} · bei {pct}% · bitte prüfen",
                      label=label, compact_title=f"{name} pausiert", compact=f"{pct}%", icon="warn",
                      color=YELLOW, priority=URGENT, progress=pct / 100.0)
        elif gs == "FAILED":
            if prev in ACTIVE:
                self.push(alert=True, title="Druck fehlgeschlagen", subtitle=job, label=label,
                          compact_title=f"{name}: Fehler", compact="✕", icon="warn", color=RED,
                          priority=URGENT, ttl=1800)
        elif gs == "FINISH":
            if prev in ACTIVE:
                self.push(alert=True, title="Druck fertig!", subtitle=f"{job} · Bett abkühlen lassen",
                          label=name.upper(), compact_title=f"{name} fertig", compact="100%", icon="check",
                          color=GREEN, priority=NORMAL, progress=1.0, ttl=900)
        else:
            self.clear()
