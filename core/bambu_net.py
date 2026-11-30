"""Netzwerk-Helfer für Bambu-Lab-Drucker (Seriennummer erkennen, Verbindung testen)."""
from __future__ import annotations

import json
import os
import re
import socket
import ssl
import tempfile
import threading
from pathlib import Path


def _ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE   # Drucker nutzt ein selbstsigniertes Zertifikat
    return ctx


def serial_from_certificate(host: str, timeout: float = 4.0) -> str | None:
    """Der Drucker trägt seine Seriennummer als Namen in seinem TLS-Zertifikat."""
    with socket.create_connection((host, 8883), timeout=timeout) as raw, _ctx().wrap_socket(raw) as tls:
        der = tls.getpeercert(binary_form=True)
    fd, name = tempfile.mkstemp(suffix=".pem")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(ssl.DER_cert_to_PEM_cert(der))
        info = ssl._ssl._test_decode_cert(name)  # type: ignore[attr-defined]
    finally:
        os.unlink(name)
    for rdn in info.get("subject", ()):
        for key, value in rdn:
            if key == "commonName" and re.fullmatch(r"[0-9A-Z]{10,20}", value):
                return value
    return None


def serials_from_bambu_studio() -> list[str]:
    conf = Path(os.environ.get("APPDATA", "")) / "BambuStudio" / "BambuStudio.conf"
    try:
        text = conf.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    return sorted(set(re.findall(r'"(0[0-9A-Z]{14})"', text)))


def test_connection(host: str, serial: str, code: str, timeout: float = 8.0) -> tuple[bool, str]:
    """Meldet sich am Drucker an und wartet auf einen Statusbericht."""
    import paho.mqtt.client as mqtt

    done = threading.Event()
    result: dict = {}

    def on_connect(c, u, f, reason, p):
        if reason.is_failure:
            result["err"] = "Zugangscode falsch oder Zugriff abgelehnt"
            done.set()
            return
        c.subscribe(f"device/{serial}/report")
        c.publish(f"device/{serial}/request",
                  json.dumps({"pushing": {"sequence_id": "0", "command": "pushall"}}))

    def on_message(c, u, msg):
        try:
            p = json.loads(msg.payload).get("print", {})
        except ValueError:
            return
        if "gcode_state" in p or "nozzle_temper" in p:
            result["print"] = p
            done.set()

    def on_disconnect(c, u, f, reason, p):
        if not done.is_set():
            result.setdefault("err", "Verbindung getrennt – Seriennummer falsch?")
            done.set()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="island-setup")
    client.username_pw_set("bblp", code)
    client.tls_set_context(_ctx())
    client.on_connect, client.on_message, client.on_disconnect = on_connect, on_message, on_disconnect
    try:
        client.connect(host, 8883, keepalive=10)
    except Exception as exc:
        return False, f"Drucker nicht erreichbar ({exc.__class__.__name__})"
    client.loop_start()
    done.wait(timeout)
    client.loop_stop()
    try:
        client.disconnect()
    except Exception:
        pass
    if "print" in result:
        p = result["print"]
        state = {"IDLE": "bereit", "RUNNING": "druckt", "PAUSE": "pausiert", "FINISH": "fertig",
                 "FAILED": "Fehler", "PREPARE": "bereitet vor"}.get(str(p.get("gcode_state")), str(p.get("gcode_state", "?")))
        noz = p.get("nozzle_temper")
        temp = f", Düse {noz:.0f} °C" if isinstance(noz, (int, float)) else ""
        return True, f"Verbunden – Drucker {state}{temp}"
    return False, result.get("err", "Keine Antwort vom Drucker")
