"""Animations-Helfer: Federn (Spring-Physik), Text-Decoder-Effekt, Farben, Fonts."""
from __future__ import annotations

import math
import random

from PySide6.QtGui import QColor, QFont

# Cyberpunk-Palette
CYAN = "#05d9e8"
PINK = "#ff2a6d"
YELLOW = "#fcee0a"
GREEN = "#39ff88"
PURPLE = "#b967ff"
ORANGE = "#ff8a3d"
RED = "#ff3355"
BG_TOP = QColor(4, 4, 9, 250)
BG_BOTTOM = QColor(12, 10, 22, 250)
TEXT = QColor(236, 240, 255)
DIM = QColor(128, 136, 168)


class Spring:
    """Gedämpfte Feder – gibt dieses leicht überschießende iPhone-Gefühl."""

    def __init__(self, value: float, stiffness: float = 260.0, damping: float = 22.0) -> None:
        self.x = value
        self.v = 0.0
        self.target = value
        self.k = stiffness
        self.c = damping

    def step(self, dt: float) -> None:
        steps = max(1, int(dt / 0.004))
        h = dt / steps
        for _ in range(steps):
            a = self.k * (self.target - self.x) - self.c * self.v
            self.v += a * h
            self.x += self.v * h

    @property
    def settled(self) -> bool:
        return abs(self.target - self.x) < 0.05 and abs(self.v) < 0.05

    def snap(self, value: float) -> None:
        self.x = self.target = value
        self.v = 0.0


class ColorSpring:
    def __init__(self, color: str) -> None:
        c = QColor(color)
        self.rgb = [float(c.red()), float(c.green()), float(c.blue())]
        self.target = list(self.rgb)

    def set(self, color: str) -> None:
        c = QColor(color)
        if not c.isValid():
            c = QColor(CYAN)
        self.target = [float(c.red()), float(c.green()), float(c.blue())]

    def step(self, dt: float) -> None:
        f = 1.0 - math.exp(-dt * 6.0)
        self.rgb = [a + (b - a) * f for a, b in zip(self.rgb, self.target)]

    def color(self, alpha: int = 255) -> QColor:
        r, g, b = (int(max(0, min(255, v))) for v in self.rgb)
        return QColor(r, g, b, alpha)


GLYPHS = "!<>-_\\/[]{}=+*^?#01ABCDEFXZ$%&@"


class Scrambler:
    """Text "entschlüsselt" sich beim Ändern Zeichen für Zeichen."""

    def __init__(self) -> None:
        self.state: dict[str, tuple[str, float]] = {}

    def get(self, key: str, text: str, now: float, duration: float = 0.5) -> str:
        st = self.state.get(key)
        if st is None or st[0] != text:
            if len(self.state) > 300:
                self.state.clear()
            st = (text, now)
            self.state[key] = st
        elapsed = now - st[1]
        if elapsed >= duration or not text:
            return text
        n = len(text)
        out = []
        for i, ch in enumerate(text):
            reveal_at = duration * (0.25 + 0.75 * (i + 1) / (n + 1))
            if ch == " " or elapsed >= reveal_at:
                out.append(ch)
            else:
                out.append(random.choice(GLYPHS))
        return "".join(out)


def make_font(family: str, px: float, weight: QFont.Weight = QFont.Weight.Bold,
              spacing: float = 0.0, condensed: bool = False) -> QFont:
    f = QFont(family)
    f.setPixelSize(max(1, int(round(px))))
    f.setWeight(weight)
    if condensed:
        f.setStretch(QFont.Stretch.SemiCondensed)
    if spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


def with_alpha(c: QColor, a: int) -> QColor:
    c = QColor(c)
    c.setAlpha(max(0, min(255, int(a))))
    return c
