"""Erzeugt die Screenshots in docs/ mit Demo-Daten (keine echten Einstellungen).

    .venv\\Scripts\\python.exe tools\\screenshots.py
"""
from __future__ import annotations

import math
import random
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import (QColor, QImage, QLinearGradient, QPainter, QPen,  # noqa: E402
                           QRadialGradient)
from PySide6.QtWidgets import QApplication, QScrollArea  # noqa: E402

app = QApplication(sys.argv)

from core import paths  # noqa: E402
from core.activity import Activity  # noqa: E402
from core.config import Config  # noqa: E402
from core.hub import Hub  # noqa: E402
from core.plugin import PluginManager  # noqa: E402
from demo import run_demo  # noqa: E402
from ui.fx import GREEN, ORANGE, YELLOW  # noqa: E402
from ui.island import IslandWindow  # noqa: E402
from ui.settings import SettingsDialog  # noqa: E402

OUT = ROOT / "docs"
OUT.mkdir(exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="island-shots-"))
cfg = Config(TMP / "config.json")          # frische Demo-Einstellungen, nicht deine echten
cfg.data["hide_in_fullscreen"] = False
hub = Hub()
win = IslandWindow(hub, cfg)
win._slow.stop()
# Für die Bilder keinen echten Bildschirmplatz reservieren – der Streifen wird nur ins Bild gemalt
win.appbar.set = lambda *a, **k: None
win.strip.show = lambda: None
FORCE: dict = {}


def run(sec: float) -> None:
    end = time.time() + sec
    while time.time() < end:
        app.processEvents()
        for k, v in FORCE.items():
            setattr(win, k, v)
        time.sleep(0.004)


def backdrop(w: int, h: int) -> QImage:
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, QColor(14, 10, 30))
    g.setColorAt(1, QColor(30, 12, 44))
    p.fillRect(img.rect(), g)
    for cx, cy, r, col in ((0.15, 1.1, 0.7, QColor(255, 42, 109, 90)), (0.9, 1.0, 0.6, QColor(5, 217, 232, 70)),
                           (0.55, -0.2, 0.5, QColor(185, 103, 255, 60))):
        rg = QRadialGradient(QPointF(w * cx, h * cy), w * r)
        rg.setColorAt(0, col)
        rg.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(img.rect(), rg)
    # Perspektiv-Gitter
    p.setPen(QPen(QColor(255, 42, 109, 38), 1))
    horizon = h * 0.55
    for i in range(-20, 21):
        p.drawLine(QPointF(w / 2 + i * 40, horizon), QPointF(w / 2 + i * 260, h))
    y, step = horizon, 6.0
    while y < h:
        p.drawLine(QPointF(0, y), QPointF(w, y))
        step *= 1.35
        y += step
    p.end()
    return img


def snap(name: str, height: int = 330, width: int = 1280) -> None:
    run(0.05)
    shot = win.grab().toImage()
    dpr = shot.devicePixelRatio()
    bg = backdrop(int(width * dpr), int(height * dpr))
    bg.setDevicePixelRatio(dpr)
    p = QPainter(bg)
    p.fillRect(QRectF(0, 0, width, win.COMPACT_H + 4), QColor(cfg.get("strip_color", "#000000")))
    p.drawImage(QPointF((width - win.width()) / 2, 0), shot)
    p.end()
    bg.save(str(OUT / f"{name}.png"))
    print("✓", name)


win.show()
run(0.6)

FORCE.update(hover=True)
run(1.0)
snap("clock", 120)
FORCE.update(hover=False, hover_until=0)

run_demo(hub, win)
FORCE["alert_until"] = 0
run(1.6)
snap("compact", 120)

FORCE.update(hover=True, mouse=QPointF(-1, -1))
run(1.6)
snap("expanded")

# Freigabe-Anfrage von Claude (dringend, gelb) + Glitch-Moment
FORCE.update(hover=False, hover_until=0)
hub.dismiss("demo:claude")
hub.push(Activity(id="demo:wait", source="claude_code", title="Braucht deine Freigabe",
                  subtitle="Claude needs your permission to use Bash", label="CLAUDE CODE // ISLAND",
                  compact_title="Claude wartet auf dich", compact="!", icon="warn", color=YELLOW, priority=2))
FORCE["alert_until"] = time.time() + 60
run(1.6)
snap("alert", 300)
random.seed(7)
win.glitch_until = time.time() + 5
run(0.12)
snap("glitch", 300)
win.glitch_until = 0

# Druck fertig
hub.dismiss("demo:wait")
for _id in ("demo:media", "demo:steam", "demo:star", "demo:rain"):
    hub.dismiss(_id)
hub.push(Activity(id="demo:bambu", source="demo.bambu", title="Druck fertig!", subtitle="Benchy_PLA_0.2mm · Bett abkühlen lassen",
                  label="A1 MINI", compact_title="A1 mini fertig", compact="100%", icon="check", color=GREEN,
                  progress=1.0))
FORCE.update(alert_until=0, hover=False)
run(1.6)
snap("done", 120)

# --- Einzelbilder aller Signale (docs/features/) -----------------------------
FEAT = OUT / "features"
FEAT.mkdir(exist_ok=True)


def fake_camera() -> bytes:
    """Erfundenes Kamerabild (Druckbett mit halbem Boot) – kein echtes Foto."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    W, H = 640, 360
    img = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, QColor(18, 16, 28))
    g.setColorAt(1, QColor(40, 34, 44))
    p.fillRect(img.rect(), g)
    p.setPen(QPen(QColor(90, 90, 110), 1))
    for i in range(-8, 9):                                # Druckbett in Perspektive
        p.drawLine(QPointF(W / 2 + i * 22, 170), QPointF(W / 2 + i * 60, H))
    for y in (200, 240, 290, 350):
        p.drawLine(QPointF(0, y), QPointF(W, y))
    for i in range(14):                                   # Boot-Schichten
        y = 268 - i * 7
        half = 120 - i * 2.2 if i < 9 else 70 - (i - 9) * 4
        p.setPen(QPen(QColor(255, 42 + i * 4, 109), 6))
        p.drawLine(QPointF(W / 2 - half, y), QPointF(W / 2 + half * 0.8, y))
    p.fillRect(QRectF(W / 2 - 40, 60, 80, 70), QColor(30, 30, 36))   # Druckkopf
    p.setPen(QPen(QColor(5, 217, 232), 2))
    p.drawRect(QRectF(W / 2 - 40, 60, 80, 70))
    p.end()
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "JPG", 85)
    return bytes(ba)


def feature(name: str, act: Activity) -> None:
    for k in list(hub.acts):
        hub.remove(k)
    run(0.3)
    hub.push(act)
    FORCE.update(hover=True, mouse=QPointF(-1, -1), alert_until=0)
    run(1.4)
    snap(f"features/{name}", 118, 620)


C = "#05d9e8"
feature("bambu", Activity(id="f:bambu", source="bambu", title="Benchy_PLA_0.2mm",
        subtitle="noch 42 min · fertig 14:32 · PLA · 220° / 65°", label="A1 MINI // SCHICHT 118/164",
        compact="73%", icon="printer", color=C, progress=0.73, busy=True, swatch="#ff2a6d",
        image=fake_camera(), image_wide=True))
feature("steam", Activity(id="f:steam", source="steam", title="Neon Racer 2077",
        subtitle="6.4 GB / 14.2 GB · 38.5 MB/s · noch 4 min", label="STEAM // LÄDT", compact="45%",
        icon="download", color=C, progress=0.45, busy=True))
feature("phone", Activity(id="f:phone", source="phone", title="Mia", subtitle="Eingehender Anruf",
        label="HANDY // ANRUF", icon="phone", color="#ff2a6d", priority=2, busy=True))
feature("downloads", Activity(id="f:dl", source="downloads", title="synthwave_pack.zip",
        subtitle="248.3 MB · 12.4 MB/s", label="DOWNLOAD // LÄUFT", compact="248 MB", icon="download",
        color=C, busy=True))
feature("github", Activity(id="f:gh", source="github", title="Neuer Stern für island!", subtitle="jetzt 42 Sterne",
        label="GITHUB // STERN", compact="+1", icon="star", color=YELLOW))
feature("github_build", Activity(id="f:gh2", source="github", title="Build fehlgeschlagen",
        subtitle="island · klicken zum Öffnen", label="GITHUB // ACTIONS", compact="✕", icon="git",
        color="#ff3355", priority=2))
feature("system", Activity(id="f:sys", source="system", title="CPU am Limit · 97 %",
        subtitle="größter Verbraucher: blender", label="SYSTEM // CPU", compact="97%", icon="chip",
        color=ORANGE, progress=0.97, busy=True))
feature("akku", Activity(id="f:bat", source="power_net", title="Akku wird knapp · 18 %",
        subtitle="noch 0:42 h", label="AKKU", compact="18%", icon="battery", color=YELLOW, progress=0.18))
feature("netzwerk", Activity(id="f:net", source="power_net", title="Keine Internetverbindung",
        subtitle="WLAN / LAN prüfen", label="NETZWERK", icon="wifi", color="#ff3355", busy=True))
feature("vpn", Activity(id="f:vpn", source="power_net", title="VPN verbunden", subtitle="WireGuard",
        label="NETZWERK // VPN", icon="shield", color="#b967ff"))
feature("kalender", Activity(id="f:cal", source="calendar", title="Band-Probe", subtitle="um 19:00 · Proberaum 3",
        label="KALENDER // IN 8 MIN", compact="19:00", icon="calendar", color="#b967ff", progress=0.47))
feature("regen", Activity(id="f:rain", source="weather", title="Regen in ~20 Min",
        subtitle="Neo-Tokio · bis 1.4 mm je 15 Min", label="WETTER // REGEN", icon="rain", color=C, busy=True))
feature("fokus", Activity(id="f:focus", source="timer", title="Fokus", subtitle="bis 15:25 · dann Pause",
        label="FOKUS // RUNDE 2", compact="18:42", icon="focus", color="#ff2a6d", progress=0.25, busy=True,
        actions=[{"id": "skip", "icon": "next"}, {"id": "stop", "icon": "stop"}]))
feature("zwischenablage", Activity(id="f:clip", source="clipboard", title="git push origin main",
        subtitle="20 Zeichen", label="ZWISCHENABLAGE", icon="clip", color=C))
FORCE.update(hover=False, hover_until=0)

# Einstellungsfenster mit Beispieldaten
class _Win:
    def place(self) -> None: ...


cfg.data["hide_in_fullscreen"] = True
cfg.data.setdefault("plugins", {})["bambu"] = {"host": "192.168.0.50", "access_code": "12345678",
                                                "serial": "", "name": "A1 mini"}
pm = PluginManager([paths.APP_DIR / "plugins"], cfg, Hub())
pm.discover()
dlg = SettingsDialog(cfg, pm, _Win(), first_run=True)
dlg.show()
end = time.time() + 6          # Erkennung läuft im Hintergrund – kurz warten
while time.time() < end:
    app.processEvents()
    time.sleep(0.01)
root = dlg.findChild(QScrollArea).widget()
root.resize(620, root.sizeHint().height())
for _ in range(10):
    app.processEvents()
root.grab().save(str(OUT / "settings.png"))
print("✓ settings")

# Logo auf dunklem Grund (Neon-Logo wäre auf hellem GitHub schlecht sichtbar)
src = QImage(str(paths.APP_DIR / "assets" / "sorasonic.png"))
W, H = 640, 300
logo = QImage(W, H, QImage.Format.Format_ARGB32)
logo.fill(QColor(6, 6, 11))
p = QPainter(logo)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
glow = QRadialGradient(QPointF(W / 2, H / 2), W * 0.45)
glow.setColorAt(0, QColor(5, 217, 232, 45))
glow.setColorAt(1, QColor(5, 217, 232, 0))
p.fillRect(logo.rect(), glow)
p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
lw = 520
lh = lw * src.height() / src.width()
p.drawImage(QRectF((W - lw) / 2, (H - lh) / 2 - 6, lw, lh), src)
p.setPen(QPen(QColor(255, 42, 109), 2))
p.drawLine(QPointF(W * 0.2, H - 14), QPointF(W * 0.8, H - 14))
p.end()
logo.save(str(OUT / "logo.png"))
print("✓ logo")
