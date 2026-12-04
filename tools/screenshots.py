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
