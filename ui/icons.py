"""Animierte Vektor-Icons, direkt mit QPainter gezeichnet."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QRadialGradient

from .fx import with_alpha


def _pen(color: QColor, w: float) -> QPen:
    pen = QPen(color, w)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def glow_dot(p: QPainter, c: QPointF, r: float, color: QColor) -> None:
    g = QRadialGradient(c, r)
    g.setColorAt(0.0, with_alpha(color, 200))
    g.setColorAt(0.35, with_alpha(color, 90))
    g.setColorAt(1.0, with_alpha(color, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(c, r, r)


def draw(p: QPainter, name: str, c: QPointF, s: float, color: QColor, t: float,
         busy: bool = False, progress: float | None = None) -> None:
    """Icon `name` mittig auf c mit Größe s zeichnen."""
    p.save()
    p.translate(c)
    fn = _ICONS.get(name)
    if fn:
        fn(p, s, color, t, busy, progress)
    elif name and len(name) <= 2:
        from .fx import make_font
        p.setPen(color)
        p.setFont(make_font("Segoe UI Emoji", s * 0.8))
        p.drawText(QRectF(-s, -s, 2 * s, 2 * s), Qt.AlignmentFlag.AlignCenter, name)
    else:
        _dot(p, s, color, t, busy, progress)
    p.restore()


def _claude(p, s, color, t, busy, progress):
    # Sternchen mit 8 Strahlen; dreht und pulsiert beim Arbeiten
    rot = (t * 140.0) % 360 if busy else 0.0
    pulse = 1.0 + (0.12 * math.sin(t * 6.0) if busy else 0.0)
    if busy:
        glow_dot(p, QPointF(0, 0), s * 0.75, color)
    p.rotate(rot)
    for i in range(8):
        ang = math.radians(i * 45)
        length = s * (0.46 if i % 2 == 0 else 0.3) * pulse
        p.setPen(_pen(color, s * 0.11))
        p.drawLine(QPointF(math.cos(ang) * s * 0.08, math.sin(ang) * s * 0.08),
                   QPointF(math.cos(ang) * length, math.sin(ang) * length))


def _printer(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setPen(_pen(color, 1.6 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    sway = math.sin(t * 3.2) * 4 * u if busy else 0.0
    # Druckkopf
    head = QPainterPath()
    head.addRoundedRect(QRectF(-5 * u + sway, -11 * u, 10 * u, 7 * u), 1.5 * u, 1.5 * u)
    p.drawPath(head)
    noz = QPainterPath()
    noz.moveTo(-2.5 * u + sway, -4 * u)
    noz.lineTo(2.5 * u + sway, -4 * u)
    noz.lineTo(sway, 0)
    noz.closeSubpath()
    p.setBrush(color)
    p.drawPath(noz)
    # Bett + Schichten
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(-11 * u, 10 * u), QPointF(11 * u, 10 * u))
    layers = 4 if progress is None else max(1, int(round(progress * 5)))
    for i in range(layers):
        y = 7.5 * u - i * 2.2 * u
        w = 7 * u
        p.setPen(_pen(with_alpha(color, 120 + 25 * i), 1.4 * u))
        p.drawLine(QPointF(-w, y), QPointF(w, y))
    if busy and int(t * 4) % 2 == 0:
        glow_dot(p, QPointF(sway, 1.5 * u), 3 * u, color)


def _music(p, s, color, t, busy, progress):
    u = s / 24.0
    phases = (0.0, 1.7, 0.6, 2.4)
    speeds = (7.0, 9.3, 6.1, 8.2)
    for i in range(4):
        h = (0.25 + 0.75 * abs(math.sin(t * speeds[i] + phases[i]))) if busy else 0.25
        x = -8 * u + i * 5.4 * u
        hh = h * 18 * u
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(x - 1.6 * u, 9 * u - hh, 3.2 * u, hh), 1.2 * u, 1.2 * u)


def _timer(p, s, color, t, busy, progress):
    u = s / 24.0
    r = 10 * u
    p.setPen(_pen(with_alpha(color, 70), 2 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(0, 0), r, r)
    frac = 1.0 if progress is None else max(0.0, 1.0 - progress)
    p.setPen(_pen(color, 2.2 * u))
    p.drawArc(QRectF(-r, -r, 2 * r, 2 * r), 90 * 16, int(-frac * 360 * 16))
    ang = math.radians(t * 360 / 2.0 - 90) if busy else math.radians(-90)
    p.drawLine(QPointF(0, 0), QPointF(math.cos(ang) * r * 0.6, math.sin(ang) * r * 0.6))


def _mic(p, s, color, t, busy, progress):
    u = s / 24.0
    if busy:
        glow_dot(p, QPointF(0, -2 * u), (9 + 2 * math.sin(t * 4)) * u, color)
    p.setPen(_pen(color, 1.8 * u))
    p.setBrush(color)
    p.drawRoundedRect(QRectF(-3.5 * u, -10 * u, 7 * u, 13 * u), 3.5 * u, 3.5 * u)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(-7 * u, -7 * u, 14 * u, 14 * u), 200 * 16, 140 * 16)
    p.drawLine(QPointF(0, 7 * u), QPointF(0, 10 * u))


def _cam(p, s, color, t, busy, progress):
    u = s / 24.0
    if busy:
        glow_dot(p, QPointF(0, 0), (10 + 2 * math.sin(t * 4)) * u, color)
    p.setPen(_pen(color, 1.8 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(-10 * u, -6 * u, 14 * u, 12 * u), 2.5 * u, 2.5 * u)
    lens = QPainterPath()
    lens.moveTo(5 * u, -2 * u)
    lens.lineTo(10 * u, -5 * u)
    lens.lineTo(10 * u, 5 * u)
    lens.lineTo(5 * u, 2 * u)
    lens.closeSubpath()
    p.setBrush(color)
    p.drawPath(lens)


def _warn(p, s, color, t, busy, progress):
    u = s / 24.0
    a = 255 if int(t * 3) % 2 == 0 else 150
    col = with_alpha(color, a)
    glow_dot(p, QPointF(0, 1 * u), 11 * u, color)
    tri = QPainterPath()
    tri.moveTo(0, -10 * u)
    tri.lineTo(10.5 * u, 9 * u)
    tri.lineTo(-10.5 * u, 9 * u)
    tri.closeSubpath()
    p.setPen(_pen(col, 1.9 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(tri)
    p.drawLine(QPointF(0, -3 * u), QPointF(0, 3 * u))
    p.drawPoint(QPointF(0, 6 * u))


def _check(p, s, color, t, busy, progress):
    u = s / 24.0
    glow_dot(p, QPointF(0, 0), 11 * u, color)
    p.setPen(_pen(color, 2.4 * u))
    path = QPainterPath()
    path.moveTo(-7 * u, 0)
    path.lineTo(-2 * u, 5 * u)
    path.lineTo(8 * u, -6 * u)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)


def _clock(p, s, color, t, busy, progress):
    u = s / 24.0
    lt = time.localtime()
    r = 10 * u
    p.setPen(_pen(color, 1.8 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(0, 0), r, r)
    for frac, length, w in (((lt.tm_hour % 12 + lt.tm_min / 60) / 12, 5 * u, 2.0 * u),
                            ((lt.tm_min + lt.tm_sec / 60) / 60, 7.5 * u, 1.6 * u),
                            ((lt.tm_sec + (t % 1)) / 60, 8.5 * u, 0.9 * u)):
        ang = math.radians(frac * 360 - 90)
        p.setPen(_pen(color, w))
        p.drawLine(QPointF(0, 0), QPointF(math.cos(ang) * length, math.sin(ang) * length))


def _dot(p, s, color, t, busy, progress):
    r = s * (0.22 + (0.05 * math.sin(t * 5) if busy else 0))
    glow_dot(p, QPointF(0, 0), s * 0.6, color)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawEllipse(QPointF(0, 0), r, r)


# --- kleine Knopf-Symbole ------------------------------------------------
def _play(p, s, color, *_):
    path = QPainterPath()
    path.moveTo(-s * 0.25, -s * 0.32)
    path.lineTo(s * 0.33, 0)
    path.lineTo(-s * 0.25, s * 0.32)
    path.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawPath(path)


def _pause(p, s, color, *_):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRect(QRectF(-s * 0.26, -s * 0.3, s * 0.17, s * 0.6))
    p.drawRect(QRectF(s * 0.09, -s * 0.3, s * 0.17, s * 0.6))


def _next(p, s, color, *_):
    p.translate(-s * 0.06, 0)
    p.scale(0.8, 0.8)
    _play(p, s, color)
    p.drawRect(QRectF(s * 0.36, -s * 0.32, s * 0.12, s * 0.64))


def _prev(p, s, color, *_):
    p.scale(-1, 1)
    _next(p, s, color)


def _stop(p, s, color, *_):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRect(QRectF(-s * 0.25, -s * 0.25, s * 0.5, s * 0.5))


def _plus(p, s, color, *_):
    p.setPen(_pen(color, s * 0.12))
    p.drawLine(QPointF(-s * 0.28, 0), QPointF(s * 0.28, 0))
    p.drawLine(QPointF(0, -s * 0.28), QPointF(0, s * 0.28))


def _close(p, s, color, *_):
    p.setPen(_pen(color, s * 0.12))
    p.drawLine(QPointF(-s * 0.24, -s * 0.24), QPointF(s * 0.24, s * 0.24))
    p.drawLine(QPointF(-s * 0.24, s * 0.24), QPointF(s * 0.24, -s * 0.24))


_ICONS = {
    "claude": _claude, "printer": _printer, "music": _music, "timer": _timer,
    "mic": _mic, "cam": _cam, "warn": _warn, "check": _check, "clock": _clock,
    "dot": _dot, "play": _play, "pause": _pause, "next": _next, "prev": _prev,
    "stop": _stop, "plus": _plus, "close": _close,
}
