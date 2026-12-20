"""Der freigehaltene Streifen oben: eine schlichte Fläche über die ganze Breite (Standard: schwarz),
damit der reservierte Platz nicht als Loch im Desktop auffällt. Gehört Windows gegenüber als AppBar."""
from __future__ import annotations

from ctypes import wintypes

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from . import winutil


class StripWindow(QWidget):
    def __init__(self, on_appbar_moved, on_taskbar_restart=None) -> None:
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                 Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus |
                 Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Island Strip")
        self.color = QColor(0, 0, 0)
        self.on_appbar_moved = on_appbar_moved
        self.on_taskbar_restart = on_taskbar_restart

    def set_color(self, name: str) -> None:
        c = QColor(name)
        self.color = c if c.isValid() else QColor(0, 0, 0)
        self.update()

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), self.color)
        p.end()

    def nativeEvent(self, event_type, message):
        try:
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == winutil.APPBAR_CALLBACK and msg.wParam == winutil.ABN_POSCHANGED:
                self.on_appbar_moved()   # Taskleiste bewegt, Auflösung geändert …
            elif msg.message == winutil.TASKBAR_CREATED and self.on_taskbar_restart:
                self.on_taskbar_restart()   # Explorer neu gestartet → Platz neu reservieren
        except Exception:
            pass
        return super().nativeEvent(event_type, message)
