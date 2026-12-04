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


# --- weitere Signal-Icons -------------------------------------------------
def _download(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(color, 1.8 * u))
    tray = QPainterPath()
    tray.moveTo(-10 * u, 3 * u)
    tray.lineTo(-10 * u, 9 * u)
    tray.lineTo(10 * u, 9 * u)
    tray.lineTo(10 * u, 3 * u)
    p.drawPath(tray)
    off = ((t * 1.4) % 1.0) * 6 * u - 3 * u if busy else 0.0
    if busy:
        glow_dot(p, QPointF(0, off), 7 * u, color)
    p.setPen(_pen(color, 2.0 * u))
    p.drawLine(QPointF(0, -10 * u + off), QPointF(0, 3 * u + off))
    p.drawLine(QPointF(-4.5 * u, -1.5 * u + off), QPointF(0, 3 * u + off))
    p.drawLine(QPointF(4.5 * u, -1.5 * u + off), QPointF(0, 3 * u + off))


def _phone(p, s, color, t, busy, progress):
    u = s / 24.0
    shake = math.sin(t * 40) * 1.6 * u if busy and int(t * 2) % 2 == 0 else 0.0
    p.translate(shake, 0)
    if busy:
        glow_dot(p, QPointF(0, 0), 11 * u, color)
    p.setPen(_pen(color, 1.8 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(-6 * u, -10.5 * u, 12 * u, 21 * u), 2.5 * u, 2.5 * u)
    p.drawLine(QPointF(-2 * u, 7.5 * u), QPointF(2 * u, 7.5 * u))
    if busy:
        for i, r in enumerate((9.5, 12.5)):
            p.setPen(_pen(with_alpha(color, 200 - 70 * i), 1.3 * u))
            p.drawArc(QRectF(-r * u, -r * u, 2 * r * u, 2 * r * u), -35 * 16, 70 * 16)


def _chip(p, s, color, t, busy, progress):
    u = s / 24.0
    if busy:
        glow_dot(p, QPointF(0, 0), (9 + 2 * math.sin(t * 6)) * u, color)
    p.setPen(_pen(color, 1.7 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(QRectF(-6.5 * u, -6.5 * u, 13 * u, 13 * u))
    p.setPen(_pen(with_alpha(color, 170), 1.2 * u))
    for i in (-3.5, 0, 3.5):
        for a, b in (((i, -6.5), (i, -10)), ((i, 6.5), (i, 10)), ((-6.5, i), (-10, i)), ((6.5, i), (10, i))):
            p.drawLine(QPointF(a[0] * u, a[1] * u), QPointF(b[0] * u, b[1] * u))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRect(QRectF(-2.5 * u, -2.5 * u, 5 * u, 5 * u))


def _battery(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setPen(_pen(color, 1.7 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(-10 * u, -5.5 * u, 18 * u, 11 * u), 2 * u, 2 * u)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRect(QRectF(8.5 * u, -2.5 * u, 2.2 * u, 5 * u))
    frac = 0.5 if progress is None else max(0.04, min(1.0, progress))
    a = 255 if not busy or int(t * 2.5) % 2 == 0 else 110
    p.setBrush(with_alpha(color, a))
    p.drawRect(QRectF(-8 * u, -3.5 * u, 14 * u * frac, 7 * u))


def _wifi(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setBrush(Qt.BrushStyle.NoBrush)
    for i, r in enumerate((4.5, 9.0, 13.5)):
        on = not busy or (int(t * 3) % 4) > i
        p.setPen(_pen(with_alpha(color, 255 if on else 60), 1.9 * u))
        p.drawArc(QRectF(-r * u, -r * u + 6 * u, 2 * r * u, 2 * r * u), 45 * 16, 90 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawEllipse(QPointF(0, 6 * u), 1.7 * u, 1.7 * u)


def _shield(p, s, color, t, busy, progress):
    u = s / 24.0
    glow_dot(p, QPointF(0, 0), 10 * u, color)
    path = QPainterPath()
    path.moveTo(0, -10.5 * u)
    path.lineTo(8.5 * u, -7 * u)
    path.cubicTo(8.5 * u, 3 * u, 4 * u, 8 * u, 0, 10.5 * u)
    path.cubicTo(-4 * u, 8 * u, -8.5 * u, 3 * u, -8.5 * u, -7 * u)
    path.closeSubpath()
    p.setPen(_pen(color, 1.8 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    p.drawLine(QPointF(0, -6 * u), QPointF(0, 6 * u))


def _calendar(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setPen(_pen(color, 1.7 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(-9.5 * u, -7.5 * u, 19 * u, 17 * u), 2 * u, 2 * u)
    p.drawLine(QPointF(-9.5 * u, -2.5 * u), QPointF(9.5 * u, -2.5 * u))
    p.drawLine(QPointF(-4.5 * u, -10.5 * u), QPointF(-4.5 * u, -5 * u))
    p.drawLine(QPointF(4.5 * u, -10.5 * u), QPointF(4.5 * u, -5 * u))
    a = 255 if not busy or int(t * 2) % 2 == 0 else 90
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(with_alpha(color, a))
    p.drawRect(QRectF(1.5 * u, 1.5 * u, 5 * u, 4.5 * u))


def _rain(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setPen(_pen(color, 1.7 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    cloud = QPainterPath()
    cloud.moveTo(-8 * u, 2 * u)
    cloud.cubicTo(-12 * u, 2 * u, -12 * u, -5 * u, -6.5 * u, -5 * u)
    cloud.cubicTo(-5 * u, -11 * u, 4 * u, -11 * u, 5 * u, -5.5 * u)
    cloud.cubicTo(11 * u, -6 * u, 12 * u, 2 * u, 7 * u, 2 * u)
    cloud.closeSubpath()
    p.drawPath(cloud)
    for i, x in enumerate((-5, 0, 5)):
        ph = ((t * 1.6 + i * 0.33) % 1.0) if busy else 0.4
        y = 4.5 * u + ph * 6 * u
        p.setPen(_pen(with_alpha(color, int(255 * (1 - ph * 0.7))), 1.6 * u))
        p.drawLine(QPointF(x * u, y), QPointF(x * u - 1.2 * u, y + 2.6 * u))


def _git(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setPen(_pen(color, 1.8 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(-5 * u, -6 * u), QPointF(-5 * u, 6 * u))
    branch = QPainterPath()
    branch.moveTo(5 * u, -3.5 * u)
    branch.cubicTo(5 * u, 2 * u, -5 * u, 0, -5 * u, 5 * u)
    p.drawPath(branch)
    for pt in (QPointF(-5 * u, -8.5 * u), QPointF(-5 * u, 8.5 * u), QPointF(5 * u, -6 * u)):
        p.drawEllipse(pt, 2.4 * u, 2.4 * u)
    if busy:
        ph = (t * 0.9) % 1.0
        glow_dot(p, QPointF(-5 * u, -6 * u + ph * 12 * u), 4 * u, color)


def _star(p, s, color, t, busy, progress):
    u = s / 24.0
    glow_dot(p, QPointF(0, 0), (10 + 2 * math.sin(t * 5)) * u, color)
    path = QPainterPath()
    for i in range(10):
        r = (10 if i % 2 == 0 else 4.3) * u
        a = math.radians(-90 + i * 36)
        pt = QPointF(math.cos(a) * r, math.sin(a) * r)
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    p.setPen(_pen(color, 1.6 * u))
    p.setBrush(with_alpha(color, 80))
    p.drawPath(path)


def _clip(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setPen(_pen(color, 1.7 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(QRectF(-8 * u, -8 * u, 16 * u, 18.5 * u), 2 * u, 2 * u)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(-4 * u, -10.5 * u, 8 * u, 4.5 * u), 1.2 * u, 1.2 * u)
    p.setPen(_pen(with_alpha(color, 160), 1.3 * u))
    for y in (-1.0, 3.0, 7.0):
        p.drawLine(QPointF(-4.5 * u, y * u), QPointF(4.5 * u if y < 7 else 1 * u, y * u))


def _focus(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setBrush(Qt.BrushStyle.NoBrush)
    pulse = (0.5 + 0.5 * math.sin(t * 3)) if busy else 0.0
    for i, r in enumerate((10.5, 6.5)):
        p.setPen(_pen(with_alpha(color, 255 - 90 * i), 1.7 * u))
        p.drawEllipse(QPointF(0, 0), (r + pulse * (1 - i)) * u, (r + pulse * (1 - i)) * u)
    glow_dot(p, QPointF(0, 0), 5 * u, color)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawEllipse(QPointF(0, 0), 2.2 * u, 2.2 * u)
    if progress is not None:
        p.setPen(_pen(color, 2.2 * u))
        p.setBrush(Qt.BrushStyle.NoBrush)
        r = 10.5 * u
        p.drawArc(QRectF(-r, -r, 2 * r, 2 * r), 90 * 16, int(-max(0.0, 1 - progress) * 360 * 16))


def _gamepad(p, s, color, t, busy, progress):
    u = s / 24.0
    p.setPen(_pen(color, 1.7 * u))
    p.setBrush(Qt.BrushStyle.NoBrush)
    body = QPainterPath()
    body.addRoundedRect(QRectF(-11 * u, -6 * u, 22 * u, 12 * u), 6 * u, 6 * u)
    p.drawPath(body)
    p.drawLine(QPointF(-6.5 * u, -2.5 * u), QPointF(-6.5 * u, 2.5 * u))
    p.drawLine(QPointF(-9 * u, 0), QPointF(-4 * u, 0))
    a = 255 if not busy or int(t * 3) % 2 == 0 else 90
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(with_alpha(color, a))
    p.drawEllipse(QPointF(5 * u, -1.5 * u), 1.5 * u, 1.5 * u)
    p.setBrush(color)
    p.drawEllipse(QPointF(7.8 * u, 1.3 * u), 1.5 * u, 1.5 * u)


_ICONS = {
    "claude": _claude, "printer": _printer, "music": _music, "timer": _timer,
    "mic": _mic, "cam": _cam, "warn": _warn, "check": _check, "clock": _clock,
    "dot": _dot, "play": _play, "pause": _pause, "next": _next, "prev": _prev,
    "stop": _stop, "plus": _plus, "close": _close,
    "download": _download, "phone": _phone, "chip": _chip, "battery": _battery, "wifi": _wifi,
    "shield": _shield, "calendar": _calendar, "rain": _rain, "git": _git, "star": _star,
    "clip": _clip, "focus": _focus, "gamepad": _gamepad,
}
