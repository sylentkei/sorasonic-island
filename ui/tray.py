from __future__ import annotations

import os
import subprocess

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from core import paths
from core.activity import Activity
from . import winutil
from .fx import CYAN, PINK

MENU_CSS = """
QMenu { background: #07070d; color: #e6ebff; border: 1px solid #05d9e8; padding: 6px;
        font-family: Bahnschrift; font-size: 13px; }
QMenu::item { padding: 6px 22px 6px 22px; }
QMenu::item:selected { background: #10283a; color: #05d9e8; }
QMenu::item:disabled { color: #ff2a6d; font-weight: bold; letter-spacing: 2px; }
QMenu::separator { height: 1px; background: #1c2440; margin: 5px 8px; }
QMenu::indicator { width: 12px; height: 12px; margin-left: 4px; }
QMenu::indicator:checked { background: #05d9e8; }
QMenu::indicator:unchecked { border: 1px solid #3a4468; }
"""


def make_icon() -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.moveTo(4, 18)
    path.lineTo(60, 18)
    path.lineTo(60, 38)
    path.lineTo(52, 46)
    path.lineTo(12, 46)
    path.lineTo(4, 38)
    path.closeSubpath()
    p.fillPath(path, QColor(6, 6, 12))
    p.strokePath(path, QPen(QColor(CYAN), 4))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(PINK))
    p.drawEllipse(QPointF(18, 32), 5, 5)
    p.fillRect(QRectF(28, 29, 24, 6), QColor(CYAN))
    p.end()
    return QIcon(pm)


class Tray:
    def __init__(self, app, config, plugins, window, hub, on_restart, on_settings) -> None:
        self.app = app
        self.on_settings = on_settings
        self.config = config
        self.plugins = plugins
        self.window = window
        self.hub = hub
        self.on_restart = on_restart
        self.icon = QSystemTrayIcon(make_icon())
        self.icon.setToolTip("Island")
        self.icon.activated.connect(
            lambda reason: self.on_settings() if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
        self.menu = QMenu()
        self.menu.setStyleSheet(MENU_CSS)
        self.menu.aboutToShow.connect(self.rebuild)
        self.icon.setContextMenu(self.menu)
        self.icon.show()
        self.rebuild()

    def rebuild(self) -> None:
        m = self.menu
        m.clear()
        head = m.addAction("◢ ISLAND")
        head.setEnabled(False)

        # Plugin-Menüs (z.B. Timer)
        for plugin in self.plugins.running.values():
            try:
                plugin.tray_menu(m)
            except Exception:
                pass
        m.addSeparator()

        sub = m.addMenu("Plugins")
        sub.setStyleSheet(MENU_CSS)
        for name, cls in sorted(self.plugins.classes.items()):
            label = (cls.title or name).replace("&", "&&")
            if name in self.plugins.errors:
                label += "  (Fehler, siehe island.log)"
            a = QAction(label, sub)
            a.setCheckable(True)
            a.setChecked(name in self.plugins.running)
            a.toggled.connect(lambda on, n=name: self.plugins.set_enabled(n, on))
            sub.addAction(a)
        sub.addSeparator()
        sub.addAction("Ordner für eigene Plugins", lambda: os.startfile(paths.USER_PLUGINS))
        sub.addAction("Erweiterte Einstellungen (config.json)", lambda: os.startfile(self.config.path))

        m.addAction("Einstellungen …", self.on_settings)
        m.addAction("Test-Signal senden", self.test_signal)
        auto = QAction("Mit Windows starten", m)
        auto.setCheckable(True)
        auto.setChecked(winutil.autostart_enabled())
        auto.toggled.connect(self.toggle_autostart)
        m.addAction(auto)
        m.addSeparator()
        m.addAction("Neu starten", self.on_restart)
        m.addAction("Beenden", self.app.quit)

    def toggle_autostart(self, on: bool) -> None:
        winutil.set_autostart(on, subprocess.list2cmdline(paths.launch_command()))

    def test_signal(self) -> None:
        self.hub.push(Activity(id="api:test", source="api", title="Verbindung hergestellt",
                               subtitle="Das ist ein Test-Signal vom Tray-Menü",
                               label="SYSTEM // TEST", compact_title="Test-Signal", compact="OK",
                               icon="check", color=PINK, priority=2, ttl=8), True)
