"""Bambu-Lab-Drucker über lokales MQTT (Port 8883, Benutzer bblp, Passwort = Access Code).

In config.json unter plugins.bambu eintragen:
  host        IP-Adresse des Druckers (Drucker-Display: Einstellungen → WLAN)
  serial      Seriennummer (Einstellungen → Gerät)
  access_code Zugangscode (Einstellungen → WLAN / LAN)
"""
from __future__ import annotations

import json
import random
import socket
import ssl
import struct
import threading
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
    description = "Fortschritt, Kamerabild, Filamentfarbe und Fehlermeldungen im Heimnetz"
    default_config = {"host": "", "serial": "", "access_code": "", "name": "A1 mini", "camera": True}

    @classmethod
    def detect(cls) -> str:
        return "Einrichtung oben unter 3D-DRUCKER"

    def start(self) -> None:
        self.state: dict = {}
        self.ams: dict = {}
        self.vt_tray: dict = {}
        self.hms_seen: set[str] = set()
        self.frame: bytes | None = None
        self.cam_thread: threading.Thread | None = None
        self.cam_stop = threading.Event()
        self.cam_fail = 0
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
        self.cam_stop.set()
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
        ams = p.pop("ams", None)
        if isinstance(ams, dict):
            if ams.get("ams"):
                self.ams["units"] = ams["ams"]
            if "tray_now" in ams:
                self.ams["tray_now"] = ams["tray_now"]
        if isinstance(p.get("vt_tray"), dict):
            self.vt_tray = p["vt_tray"]
        self.state.update(p)
        self.check_hms(p.get("hms"))
        self.render()

    # --- AMS / Fehler ----------------------------------------------------------
    def current_filament(self) -> tuple[str, str]:
        """(Filamenttyp, Farbe als #rrggbb) der gerade benutzten Spule."""
        try:
            now = int(self.ams.get("tray_now", 255))
        except (TypeError, ValueError):
            return "", ""
        tray: dict = {}
        if now == 254:
            tray = self.vt_tray
        elif 0 <= now < 64:
            for unit in self.ams.get("units", []):
                if int(unit.get("id", -1)) == now // 4:
                    tray = next((t for t in unit.get("tray", []) if int(t.get("id", -1)) == now % 4), {})
        col = str(tray.get("tray_color") or "")
        return str(tray.get("tray_type") or ""), f"#{col[:6]}" if len(col) >= 6 else ""

    def check_hms(self, hms) -> None:
        if not isinstance(hms, list):
            return
        name = self.config.get("name") or "Drucker"
        current = set()
        for h in hms:
            try:
                attr, code = int(h.get("attr", 0)), int(h.get("code", 0))
            except (TypeError, ValueError, AttributeError):
                continue
            full = f"{attr >> 16:04X}_{attr & 0xFFFF:04X}_{code >> 16:04X}_{code & 0xFFFF:04X}"
            current.add(full)
            if full not in self.hms_seen:
                self.push(f"hms-{full}", alert=True, title="Drucker meldet ein Problem", subtitle=f"HMS {full} · Details am Display",
                          label=f"{name.upper()} // HMS", compact_title=f"{name}: Hinweis", compact="!", icon="warn",
                          color=YELLOW, priority=URGENT, ttl=1800)
        for gone in self.hms_seen - current:
            self.clear(f"hms-{gone}")
        self.hms_seen = current

    # --- Kamera (A1 / P1: JPEG-Stream auf Port 6000) -----------------------------
    def camera_wanted(self, active: bool) -> None:
        if not self.config.get("camera", True):
            return
        if active and (self.cam_thread is None or not self.cam_thread.is_alive()) and self.cam_fail < 3:
            self.cam_stop = threading.Event()
            self.cam_thread = threading.Thread(target=self._camera_loop, args=(self.cam_stop,), daemon=True,
                                               name="bambu-cam")
            self.cam_thread.start()
        elif not active and self.cam_thread is not None:
            self.cam_stop.set()
            self.cam_thread = None
            self.frame = None
            self.cam_fail = 0

    def _camera_loop(self, stop: threading.Event) -> None:
        host, code = str(self.config["host"]), str(self.config["access_code"])
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        last = 0.0
        while not stop.is_set() and self.cam_fail < 3:
            try:
                with socket.create_connection((host, 6000), timeout=8) as raw, \
                        ctx.wrap_socket(raw, server_hostname=host) as sock:
                    sock.sendall(struct.pack("<IIII", 0x40, 0x3000, 0, 0)
                                 + b"bblp".ljust(32, b"\0") + code.encode().ljust(32, b"\0"))
                    sock.settimeout(12)
                    while not stop.is_set():
                        size = struct.unpack("<I", self._recv(sock, 16)[:4])[0]
                        if not 0 < size < 8_000_000:
                            raise ValueError("ungültige Bildgröße")
                        jpg = self._recv(sock, size)
                        self.cam_fail = 0
                        if time.time() - last >= 4 and jpg[:2] == b"\xff\xd8":
                            last = time.time()
                            self.frame = self._shrink(jpg)
                            self.render()
            except Exception as exc:
                self.cam_fail += 1
                self.log.info("Kamera nicht erreichbar (%s) – am Drucker ggf. „LAN-Liveview“ aktivieren", exc)
                if stop.wait(10):
                    return
        if self.cam_fail >= 3:
            self.log.info("Kamera: gebe für diesen Druck auf")

    @staticmethod
    def _recv(sock, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = sock.recv(min(65536, n - len(buf)))
            if not chunk:
                raise ConnectionError("Verbindung beendet")
            buf += chunk
        return bytes(buf)

    @staticmethod
    def _shrink(jpg: bytes) -> bytes:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt as _Qt
        from PySide6.QtGui import QImage
        img = QImage.fromData(jpg)
        if img.isNull():
            return jpg
        img = img.scaledToWidth(320, _Qt.TransformationMode.SmoothTransformation)
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        img.save(buf, "JPG", 80)
        return bytes(ba)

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
        fil_type, fil_col = self.current_filament()
        self.camera_wanted(gs in ("RUNNING", "PREPARE", "PAUSE"))
        cam = {"image": self.frame, "image_wide": True} if self.frame else {}

        if gs in ("RUNNING", "PREPARE", "SLICING"):
            eta = ""
            if isinstance(rem, int) and rem > 0:
                eta = time.strftime("%H:%M", time.localtime(time.time() + rem * 60))
            parts = [f"noch {fmt_minutes(rem)}" if rem else "", f"fertig {eta}" if eta else "", fil_type, temps]
            prep = gs != "RUNNING"
            self.push(title="Druck wird vorbereitet" if prep else job,
                      subtitle=job if prep else " · ".join(x for x in parts if x),
                      label=label, compact_title=f"{name} · " + ("Vorbereitung" if prep else fmt_minutes(rem)),
                      compact="PREP" if prep else f"{pct}%", icon="printer", color=CYAN,
                      priority=NORMAL, progress=pct / 100.0, busy=True, swatch=fil_col, **cam)
        elif gs == "PAUSE":
            self.push(alert=prev != "PAUSE", title="Druck pausiert", subtitle=f"{job} · bei {pct}% · bitte prüfen",
                      label=label, compact_title=f"{name} pausiert", compact=f"{pct}%", icon="warn",
                      color=YELLOW, priority=URGENT, progress=pct / 100.0, swatch=fil_col, **cam)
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
