"""Das Island-Fenster: randlos, transparent, immer oben, mittig am oberen Bildschirmrand."""
from __future__ import annotations

import dataclasses
import logging
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QFont, QFontMetricsF, QGuiApplication,
                           QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import QWidget

from core.activity import URGENT, Activity
from . import icons, winutil
from .strip import StripWindow
from .fx import (BG_BOTTOM, BG_TOP, CYAN, DIM, PINK, RED, TEXT, ColorSpring, Scrambler, Spring,
                 make_font, with_alpha)

WEEKDAYS = ["MO", "DI", "MI", "DO", "FR", "SA", "SO"]


def qcolor(name: str) -> QColor:
    c = QColor(name)
    return c if c.isValid() else QColor(CYAN)


class IslandWindow(QWidget):
    action = Signal(str, str, str)   # act_id, kind ("click"/"action"/"dismiss"), action_id

    WIN_W, WIN_H = 1180, 400
    MAX_SEGS = 4            # so viele Signale passen nebeneinander in die Leiste
    MULTI_MAX_W = 1080.0
    EAR = 13.0
    CUT = 11.0
    COMPACT_H = 38.0
    ROW_H = 64.0
    EXP_W = 480.0
    BUBBLE = 40.0
    GAP = 9.0
    MAX_ROWS = 5

    def __init__(self, hub, config) -> None:
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                 Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus |
                 Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setFixedSize(self.WIN_W, self.WIN_H)
        self.setWindowTitle("Island")

        self.hub = hub
        self.cfg = config
        fam = config.get("font", "Bahnschrift")
        mono = config.get("mono_font", "Consolas")
        W = QFont.Weight
        self.f_title_c = make_font(fam, 13.5, W.Bold, 1.6, condensed=True)
        self.f_comp_c = make_font(fam, 14, W.Bold, 0.6)
        self.f_label = make_font(mono, 10, W.Normal, 1.2)
        self.f_title = make_font(fam, 16.5, W.DemiBold, 0.4)
        self.f_sub = make_font(fam, 12.5, W.Normal, 0.3)
        self.f_big = make_font(fam, 20, W.Bold, 0.4)
        self.f_foot = make_font(mono, 9, W.Normal, 1.6)
        self.f_clock = make_font(fam, 18, W.Bold, 2.5)

        self.sw = Spring(110.0)
        self.sh = Spring(6.0)
        self.sbw = Spring(0.0)
        self.vis = Spring(1.0, stiffness=90, damping=18)
        self.accent = ColorSpring(CYAN)
        self.scr = Scrambler()

        self.hover = False
        self.hover_until = 0.0
        self.alert_until = 0.0
        self.glitch_until = 0.0
        self.fs_hidden = False
        self.content_key: tuple = ("idle",)
        self.pending_key: tuple | None = None
        self.content_alpha = 1.0
        self.slide = 0.0
        self.cache: dict[str, Activity] = {}
        self.images: dict[int, QImage] = {}
        self.hits: list[tuple[QRectF, str, str, str]] = []
        self.mouse = QPointF(-1, -1)
        self.mode = "idle"
        self.acts: list[Activity] = []
        self._last = time.perf_counter()
        self._frame = 0

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        self._slow = QTimer(self)
        self._slow.timeout.connect(self._housekeeping)
        self._slow.start(1000)

        hub.alert.connect(self._on_alert)
        self.appbar = winutil.AppBar()
        self.strip = StripWindow(self.appbar.reposition, lambda: self.reserve_again("Taskleiste neu gestartet"))
        self._last_fix = 0.0
        self._fixes = 0
        self._multi_view: dict[str, Activity] = {}
        self._overflow: list[Activity] = []
        self.bubble_act: Activity | None = None
        self.bubble_more = 0
        self.place()

    # ------------------------------------------------------------------ setup
    def place(self) -> None:
        screens = QGuiApplication.screens()
        idx = int(self.cfg.get("screen", 0) or 0)
        scr = screens[idx] if 0 <= idx < len(screens) else QGuiApplication.primaryScreen()
        g = scr.geometry()
        self.move(g.x() + (g.width() - self.WIN_W) // 2, g.y())
        self.apply_reserve()

    @property
    def reserving(self) -> bool:
        return bool(self.cfg.get("reserve_space", True))

    def apply_reserve(self) -> None:
        """Platz oben freihalten (AppBar), damit maximierte Fenster unter dem Island beginnen.
        Der Streifen wird mit einer schlichten Fläche (Standard schwarz) gefüllt."""
        if not self.isVisible():
            return
        if self.reserving:
            scr = self.screen() or QGuiApplication.primaryScreen()
            g = scr.geometry()
            height = self.COMPACT_H + 4
            self.strip.set_color(str(self.cfg.get("strip_color", "#000000")))
            self.strip.setGeometry(g.x(), g.y(), g.width(), int(height))
            if not self.fs_hidden:
                self.strip.show()
            self.appbar.set(int(self.strip.winId()), round(height * scr.devicePixelRatio()))
            self._stack()
        else:
            self.release_reserve()

    def reserve_again(self, why: str) -> None:
        now = time.time()
        wait = 3 if self._fixes < 5 else 60   # nicht im Sekundentakt gegen Windows ankämpfen
        if now - self._last_fix < wait:
            return
        self._last_fix = now
        self._fixes += 1
        logging.getLogger("island").info("%s – reserviere neu", why)
        self.appbar.remove()
        self.apply_reserve()

    def release_reserve(self) -> None:
        self.appbar.remove()
        self.strip.hide()

    def _stack(self) -> None:
        """Streifen oben halten, das Island darüber."""
        winutil.keep_on_top(int(self.winId()))
        if self.strip.isVisible():
            winutil.place_below(int(self.strip.winId()), int(self.winId()))

    def showEvent(self, e) -> None:
        super().showEvent(e)
        QTimer.singleShot(0, self.apply_reserve)

    def _on_alert(self, act_id: str) -> None:
        now = time.time()
        self.alert_until = now + float(self.cfg.get("auto_expand_seconds", 5))
        self.glitch_until = now + 0.38

    def demo_glitch(self) -> None:
        self.glitch_until = time.time() + 0.38

    def _housekeeping(self) -> None:
        hwnd = int(self.winId())
        hide = bool(self.cfg.get("hide_in_fullscreen", True)) and winutil.foreground_is_fullscreen(hwnd)
        self.fs_hidden = hide
        if self.reserving:
            if hide and self.strip.isVisible():
                self.strip.hide()
            elif not hide:
                if not self.strip.isVisible():
                    self.strip.show()
                elif not winutil.really_visible(int(self.strip.winId())):
                    winutil.show_no_activate(int(self.strip.winId()))
                # Selbstkontrolle: Windows verwirft die Reservierung manchmal (z. B. direkt nach dem
                # Hochfahren, wenn der Explorer noch startet) – dann einfach neu anmelden
                if self.appbar.holds_space():
                    self._fixes = 0
                else:
                    self.reserve_again("Platz oben war nicht reserviert")
        if not hide:
            self._stack()

    # ------------------------------------------------------------------ logic
    def _measure_compact(self, a: Activity) -> float:
        title = (a.compact_title or a.title).upper()
        w = 46 + QFontMetricsF(self.f_title_c).horizontalAdvance(title) + 20
        if a.compact:
            w += QFontMetricsF(self.f_comp_c).horizontalAdvance(a.compact) + 14
        if a.swatch:
            w += 16
        return max(170.0, min(400.0, w))

    def _seg_width(self, a: Activity) -> float:
        return max(150.0, min(320.0, self._measure_compact(a) - 4))

    def _multi_rows(self, acts: list[Activity]) -> tuple[list[Activity], list[float]]:
        """Signale, die nebeneinander in die breite Leiste passen."""
        # pro Quelle nur ein Segment (z. B. alle Claude-Sitzungen zusammen); das wichtigste Signal
        # der Quelle steht vorn, die übrigen werden als „+n“ angehängt
        groups: dict[str, list[Activity]] = {}
        for a in acts:
            groups.setdefault(a.source, []).append(a)
        self._multi_view = {}
        self._overflow = []
        rows, widths = [], []
        leaders = list(groups.values())
        for gi, members in enumerate(leaders):
            if len(rows) >= self.MAX_SEGS:
                self._overflow = [m[0] for m in leaders[gi:]]
                break
            a = members[0]
            if len(members) > 1:
                a = dataclasses.replace(a, compact_title=f"{a.compact_title or a.title} +{len(members) - 1}")
            self._multi_view[a.id] = a
            w = self._seg_width(a)
            if rows and sum(widths) + w > self._multi_max_w():
                self._overflow = [m[0] for m in leaders[gi:]]
                break
            rows.append(a)
            widths.append(w)
        return rows, widths

    def _multi_max_w(self) -> float:
        """Platz für die breite Leiste: nie breiter als der Bildschirm (abzüglich Rand + Blase)."""
        scr = self.screen()
        avail = scr.geometry().width() - 2 * (self.GAP + self.BUBBLE) - 60 if scr else self.MULTI_MAX_W
        return max(320.0, min(self.MULTI_MAX_W, float(avail)))

    def _tick(self) -> None:
        now_p = time.perf_counter()
        dt = min(now_p - self._last, 1 / 20)
        self._last = now_p
        t = time.time()

        acts = self.hub.sorted()
        self.acts = acts
        for a in acts:
            self.cache[a.id] = a
        hover = self.hover or t < self.hover_until
        if not acts:
            mode = "clock" if hover else "idle"
        elif hover or t < self.alert_until:
            mode = "expanded"
        else:
            mode = "compact"
        self.mode = mode
        primary = acts[0] if acts else None

        if mode == "idle":
            tw, th = (0.0, 0.0) if self.cfg.get("idle_mode") == "hide" else (110.0, 6.0)
            key: tuple = ("idle",)
        elif mode == "clock":
            tw, th = 330.0, self.COMPACT_H
            key = ("clock",)
        elif mode == "compact" and self.reserving and len(acts) > 1:
            # Leiste wird breiter: mehrere Signale nebeneinander statt Blase
            rows, widths = self._multi_rows(acts)
            tw, th = sum(widths), self.COMPACT_H
            key = ("m", tuple(a.id for a in rows))
        elif mode == "compact":
            tw, th = self._measure_compact(primary), self.COMPACT_H
            key = ("c", primary.id)
        else:
            rows = acts[: self.MAX_ROWS]
            tw, th = self.EXP_W, 16 + len(rows) * self.ROW_H + 24
            key = ("e", tuple(a.id for a in rows))

        self.sw.target, self.sh.target = tw, th
        # Blase daneben: im Kompakt-Modus das zweite Signal, in der breiten Leiste das, was nicht mehr passt
        if key[0] == "c" and len(acts) > 1:
            self.bubble_act, self.bubble_more = acts[1], len(acts) - 2
        elif key[0] == "m" and self._overflow:
            self.bubble_act, self.bubble_more = self._overflow[0], len(self._overflow) - 1
        else:
            self.bubble_act, self.bubble_more = None, 0
        self.sbw.target = self.BUBBLE if self.bubble_act is not None else 0.0
        self.vis.target = 0.0 if self.fs_hidden else 1.0
        self.accent.set(primary.color if primary and mode != "clock" else CYAN)
        for s in (self.sw, self.sh, self.sbw, self.vis):
            s.step(dt)
        self.accent.step(dt)

        # Inhalt weich überblenden, wenn sich das Angezeigte ändert
        if key != self.content_key and key != self.pending_key:
            self.pending_key = key
        if self.pending_key is not None:
            self.content_alpha -= dt * 9.0
            if self.content_alpha <= 0.0:
                self.content_alpha = 0.0
                self.content_key = self.pending_key
                self.pending_key = None
                self.slide = -7.0
        else:
            self.content_alpha = min(1.0, self.content_alpha + dt * 4.5)
            self.slide *= math.exp(-dt * 12.0)

        if len(self.cache) > 50:
            live = {a.id for a in acts} | set(self.content_key[1] if self.content_key[0] in ("e", "m") else self.content_key[1:])
            self.cache = {k: v for k, v in self.cache.items() if k in live}

        moving = not (self.sw.settled and self.sh.settled and self.sbw.settled and self.vis.settled)
        moving = moving or self.pending_key is not None or self.content_alpha < 1 or abs(self.slide) > 0.1
        moving = moving or t < self.glitch_until
        lively = bool(acts) or mode == "clock"
        self._frame += 1
        if moving or (lively and self._frame % 2 == 0) or self._frame % 30 == 0:
            self.update()

    # ------------------------------------------------------------------ mouse
    def _shape_rect(self) -> QRectF:
        cx = self.WIN_W / 2
        w, h = self.sw.x, self.sh.x
        right = cx + w / 2 + (self.GAP + self.sbw.x if self.sbw.x > 1 else 0)
        return QRectF(cx - w / 2 - self.EAR - 6, 0, right - (cx - w / 2) + 2 * self.EAR + 12, max(h, 10) + 10)

    def _set_hover(self, pos: QPointF) -> None:
        self.mouse = pos
        inside = self._shape_rect().contains(pos)
        if inside:
            self.hover = True
            self.hover_until = 0.0
        elif self.hover:
            self.hover = False
            self.hover_until = time.time() + 0.35
        over_btn = any(k == "action" and r.contains(pos) for r, k, _, _ in self.hits)
        self.setCursor(Qt.CursorShape.PointingHandCursor if over_btn else Qt.CursorShape.ArrowCursor)

    def mouseMoveEvent(self, e) -> None:
        self._set_hover(e.position())

    def enterEvent(self, e) -> None:
        self._set_hover(e.position())

    def leaveEvent(self, e) -> None:
        self.mouse = QPointF(-1, -1)
        if self.hover:
            self.hover = False
            self.hover_until = time.time() + 0.35

    def mousePressEvent(self, e) -> None:
        pos = e.position()
        for rect, kind, act_id, action_id in reversed(self.hits):
            if rect.contains(pos):
                if e.button() == Qt.MouseButton.RightButton:
                    self.action.emit(act_id, "dismiss", "")
                else:
                    self.action.emit(act_id, kind, action_id)
                self.glitch_until = time.time() + 0.12
                return

    # ------------------------------------------------------------------ paint
    def _shape(self, cx: float, w: float, h: float) -> tuple[QPainterPath, QPainterPath]:
        e = min(self.EAR, h * 0.6)
        cut = min(self.CUT, h * 0.38, w * 0.25)
        l, r = cx - w / 2, cx + w / 2
        border = QPainterPath()
        border.moveTo(l - e, 0)
        border.quadTo(l, 0, l, e)
        border.lineTo(l, h - cut)
        border.lineTo(l + cut, h)
        border.lineTo(r - cut, h)
        border.lineTo(r, h - cut)
        border.lineTo(r, e)
        border.quadTo(r, 0, r + e, 0)
        body = QPainterPath(border)
        body.closeSubpath()
        return body, border

    def paintEvent(self, _ev) -> None:
        w, h = self.sw.x, self.sh.x
        self.hits = []
        if w < 2 or h < 1 or self.vis.x < 0.01:
            return
        t = time.time()
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing |
                         QPainter.RenderHint.SmoothPixmapTransform)
        vis = max(0.0, min(1.0, self.vis.x))
        p.setOpacity(vis)
        cx = self.WIN_W / 2
        accent = self.accent.color()
        primary = self.acts[0] if self.acts else None
        glitch = t < self.glitch_until

        body, border = self._shape(cx, w, h)
        urgent = bool(primary and primary.priority >= URGENT)
        busy = bool(primary and primary.busy) or self.mode == "expanded"
        self._draw_body(p, body, border, cx, h, accent, t, busy, urgent, glitch)

        # Inhalt (abgeschnitten auf die Form)
        p.save()
        p.setClipPath(body)
        p.setOpacity(vis * self.content_alpha)
        p.translate(0, self.slide)
        if glitch:
            self._paint_glitched(p, cx, w, h, t)
        else:
            self._paint_content(p, cx, w, h, t)
        p.restore()

        # zweite Aktivität als Blase daneben
        bw = self.sbw.x
        second = self.bubble_act
        if bw > 2 and second is not None:
            bh = self.COMPACT_H * min(1.0, bw / self.BUBBLE)
            bcx = cx + w / 2 + self.GAP + bw / 2
            bbody, bborder = self._shape(bcx, bw, bh)
            col = qcolor(second.color)
            p.setOpacity(vis)
            self._draw_body(p, bbody, bborder, bcx, bh, col, t, second.busy, second.priority >= URGENT, False)
            p.save()
            p.setClipPath(bbody)
            p.setOpacity(vis * min(1.0, bw / self.BUBBLE))
            icons.draw(p, second.icon, QPointF(bcx, bh / 2), 19, col, t, second.busy, second.progress)
            if second.progress is not None:
                self._progress_line(p, bcx - bw / 2 + 6, bcx + bw / 2 - 6, bh - 2.5, second.progress, col)
            p.restore()
            if self.bubble_more > 0:
                # kleines „+n“-Abzeichen, wenn noch mehr Signale warten
                txt = f"+{self.bubble_more}"
                p.setFont(self.f_label)
                fm = QFontMetricsF(self.f_label)
                tw_ = fm.horizontalAdvance(txt) + 8
                br = QRectF(bcx + bw / 2 - tw_ + 3, bh - 13, tw_, 13)
                p.fillPath(self._chamfer_rect(br, 3), QColor(5, 5, 10, 235))
                p.strokePath(self._chamfer_rect(br, 3), QPen(with_alpha(col, 200), 1))
                p.setPen(TEXT)
                p.drawText(br, Qt.AlignmentFlag.AlignCenter, txt)
            self.hits.append((QRectF(bcx - bw / 2, 0, bw, bh), "click", second.id, ""))
        p.end()

    def _draw_body(self, p: QPainter, body, border, cx, h, accent: QColor, t, busy, urgent, glitch) -> None:
        boost = 1.0 + (0.8 * (0.5 + 0.5 * math.sin(t * 7.0)) if urgent else 0.0)
        for width, alpha in ((18.0, 10), (10.0, 24), (5.0, 55)):
            pen = QPen(with_alpha(accent, alpha * boost), width)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.strokePath(border, pen)

        grad = QLinearGradient(0, 0, 0, max(h, 1))
        grad.setColorAt(0, BG_TOP)
        grad.setColorAt(1, BG_BOTTOM)
        p.fillPath(body, grad)

        if h > 14:
            p.save()
            p.setClipPath(body)
            # leichter Farbschimmer von unten
            rg = QRadialGradient(QPointF(cx, h + 10), max(60.0, h * 1.3))
            rg.setColorAt(0, with_alpha(accent, 34))
            rg.setColorAt(1, with_alpha(accent, 0))
            p.fillRect(body.boundingRect(), rg)
            # Scanlines
            p.setPen(QPen(QColor(255, 255, 255, 7), 1))
            br = body.boundingRect()
            y = 1.5
            while y < h:
                p.drawLine(QPointF(br.left(), y), QPointF(br.right(), y))
                y += 3.0
            p.restore()

        # Neon-Kante mit wanderndem Farbverlauf
        second = QColor(PINK) if accent.red() < 200 or accent.blue() > 150 else QColor(CYAN)
        cg = QConicalGradient(QPointF(cx, h / 2), (t * 70.0) % 360)
        cg.setColorAt(0.0, accent)
        cg.setColorAt(0.3, with_alpha(second, 230))
        cg.setColorAt(0.55, accent)
        cg.setColorAt(0.8, with_alpha(accent.lighter(150), 255))
        cg.setColorAt(1.0, accent)
        p.strokePath(border, QPen(QBrush(cg), 1.4))

        if glitch:
            for dx, col in ((-2.5, QColor(RED)), (2.5, QColor(CYAN))):
                p.save()
                p.translate(dx, random.uniform(-1, 1))
                p.strokePath(border, QPen(with_alpha(col, 150), 1.2))
                p.restore()

        if busy and h > 12:
            for off in (0.0, 0.5):
                pos = (t * 0.28 + off) % 1.0
                pt = border.pointAtPercent(pos)
                icons.glow_dot(p, pt, 16, accent)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(255, 255, 255, 230))
                p.drawEllipse(pt, 1.6, 1.6)

    # --- Glitch: Inhalt in Streifen zerschneiden und verschieben ---------------
    def _paint_glitched(self, p: QPainter, cx, w, h, t) -> None:
        dpr = self.devicePixelRatioF()
        img = QImage(int(self.WIN_W * dpr), int(self.WIN_H * dpr), QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(0)
        ip = QPainter(img)
        ip.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self._paint_content(ip, cx, w, h, t)
        ip.end()
        y = 0.0
        while y < h:
            band = random.uniform(3, 14)
            dx = random.choice((0, 0, 0, random.uniform(-14, 14)))
            src = QRectF(0, y * dpr, self.WIN_W * dpr, band * dpr)
            p.drawImage(QRectF(dx, y, self.WIN_W, band), img, src)
            y += band
        p.save()
        p.setOpacity(p.opacity() * 0.35)
        p.drawImage(QPointF(-3, 0), img)
        p.restore()
        for _ in range(4):
            p.fillRect(QRectF(random.uniform(cx - w / 2, cx + w / 2), random.uniform(0, h),
                              random.uniform(6, 40), random.uniform(1, 3)), with_alpha(self.accent.color(), 160))

    # --- Inhalt ------------------------------------------------------------------
    def _paint_content(self, p: QPainter, cx, w, h, t) -> None:
        kind = self.content_key[0]
        if kind == "idle":
            return
        if kind == "clock":
            self._paint_clock(p, cx, w, h, t)
        elif kind == "c":
            a = self.cache.get(self.content_key[1])
            if a:
                self._paint_compact(p, a, cx, w, h, t)
        elif kind == "e":
            rows = [self.cache[i] for i in self.content_key[1] if i in self.cache]
            self._paint_expanded(p, rows, cx, w, h, t)
        elif kind == "m":
            rows = [self._multi_view.get(i) or self.cache[i] for i in self.content_key[1] if i in self.cache]
            self._paint_multi(p, rows, cx, w, h, t)

    @staticmethod
    def _baseline(fm: QFontMetricsF, center_y: float) -> float:
        return center_y + (fm.ascent() - fm.descent()) / 2

    def _paint_clock(self, p, cx, w, h, t) -> None:
        l, r = cx - w / 2, cx + w / 2
        lt = time.localtime(t)
        icons.draw(p, "clock", QPointF(l + 23, h / 2), 19, QColor(CYAN), t)
        p.setFont(self.f_clock)
        fm = QFontMetricsF(self.f_clock)
        hhmm = time.strftime("%H:%M", lt)
        by = self._baseline(fm, h / 2)
        p.setPen(TEXT)
        p.drawText(QPointF(l + 44, by), hhmm)
        p.setFont(self.f_label)
        p.setPen(with_alpha(QColor(CYAN), 220))
        p.drawText(QPointF(l + 46 + fm.horizontalAdvance(hhmm), by), f":{lt.tm_sec:02d}")
        date = f"{WEEKDAYS[lt.tm_wday]} {lt.tm_mday:02d}.{lt.tm_mon:02d}. // STANDBY"
        fl = QFontMetricsF(self.f_label)
        p.setPen(DIM)
        p.drawText(QPointF(r - 16 - fl.horizontalAdvance(date), self._baseline(fl, h / 2)), date)

    def _paint_compact(self, p, a: Activity, cx, w, h, t) -> None:
        self._paint_segment(p, a, cx - w / 2, cx + w / 2, h, t, True, True)

    def _paint_multi(self, p, rows: list[Activity], cx, w, h, t) -> None:
        """Mehrere Signale nebeneinander in der breiten Leiste."""
        if not rows:
            return
        widths = [self._seg_width(a) for a in rows]
        scale = w / max(1.0, sum(widths))      # während die Leiste noch wächst/schrumpft
        x = cx - w / 2
        for i, (a, sw) in enumerate(zip(rows, widths)):
            seg = sw * scale
            if i:
                # schräger Neon-Trenner zwischen den Signalen
                col = qcolor(a.color)
                p.setPen(QPen(with_alpha(col, 60), 5))
                p.drawLine(QPointF(x + 3, 9), QPointF(x - 3, h - 9))
                p.setPen(QPen(with_alpha(col, 200), 1.3))
                p.drawLine(QPointF(x + 3, 9), QPointF(x - 3, h - 9))
            self._paint_segment(p, a, x, x + seg, h, t, i == 0, i == len(rows) - 1)
            x += seg

    def _paint_segment(self, p, a: Activity, l, r, h, t, first: bool, last: bool) -> None:
        col = qcolor(a.color)
        icons.draw(p, a.icon, QPointF(l + 23, h / 2), 20, col, t, a.busy, a.progress)
        x = l + 44
        right = r - 16
        if a.compact:
            p.setFont(self.f_comp_c)
            fm = QFontMetricsF(self.f_comp_c)
            cw = fm.horizontalAdvance(a.compact)
            p.setPen(col)
            p.drawText(QPointF(right - cw, self._baseline(fm, h / 2)), a.compact)
            right -= cw + 12
        if a.swatch:
            self._swatch(p, QPointF(right - 3, h / 2), 4.5, a.swatch)
            right -= 16
        p.setFont(self.f_title_c)
        fm = QFontMetricsF(self.f_title_c)
        title = self.scr.get(a.id + ":ct", (a.compact_title or a.title).upper(), t)
        title = fm.elidedText(title, Qt.TextElideMode.ElideRight, max(10.0, right - x))
        p.setPen(TEXT)
        p.drawText(QPointF(x, self._baseline(fm, h / 2)), title)
        if a.progress is not None:
            self._progress_line(p, l + (self.CUT + 2 if first else 9), r - (self.CUT + 2 if last else 9),
                                h - 2.6, a.progress, col)
        self.hits.append((QRectF(l, 0, r - l, h), "click", a.id, ""))

    def _swatch(self, p, c: QPointF, r: float, color: str) -> None:
        """Kleine Raute in einer Farbe (z. B. Filament), mit hellem Rand, damit auch Schwarz sichtbar bleibt."""
        q = QColor(color)
        if not q.isValid():
            return
        path = QPainterPath()
        path.moveTo(c.x(), c.y() - r)
        path.lineTo(c.x() + r, c.y())
        path.lineTo(c.x(), c.y() + r)
        path.lineTo(c.x() - r, c.y())
        path.closeSubpath()
        p.fillPath(path, q)
        p.strokePath(path, QPen(with_alpha(TEXT, 170), 1))

    def _progress_line(self, p, x0, x1, y, prog, col: QColor) -> None:
        prog = max(0.0, min(1.0, prog))
        p.setPen(QPen(with_alpha(col, 40), 2))
        p.drawLine(QPointF(x0, y), QPointF(x1, y))
        xe = x0 + (x1 - x0) * prog
        glow = QPen(with_alpha(col, 70), 6)
        glow.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(glow)
        p.drawLine(QPointF(x0, y), QPointF(xe, y))
        p.setPen(QPen(col, 2))
        p.drawLine(QPointF(x0, y), QPointF(xe, y))
        icons.glow_dot(p, QPointF(xe, y), 7, col)

    def _paint_expanded(self, p, rows: list[Activity], cx, w, h, t) -> None:
        l, r = cx - w / 2, cx + w / 2
        y = 16.0
        for i, a in enumerate(rows):
            self._paint_row(p, a, QRectF(l, y, w, self.ROW_H), t)
            if i < len(rows) - 1:
                pen = QPen(with_alpha(DIM, 55), 1, Qt.PenStyle.DashLine)
                pen.setDashPattern([2, 4])
                p.setPen(pen)
                p.drawLine(QPointF(l + 20, y + self.ROW_H - 0.5), QPointF(r - 20, y + self.ROW_H - 0.5))
            y += self.ROW_H
        # HUD-Fußzeile
        accent = self.accent.color()
        p.setFont(self.f_foot)
        fm = QFontMetricsF(self.f_foot)
        by = h - 9
        p.setPen(with_alpha(accent, 150))
        left_txt = f"◢ ISLAND//SYS   {len(self.acts):02d} SIGNAL{'E' if len(self.acts) != 1 else ''}"
        p.drawText(QPointF(l + 20, by), left_txt)
        clock = time.strftime("%H:%M:%S", time.localtime(t))
        p.setPen(with_alpha(DIM, 200))
        p.drawText(QPointF(r - 20 - fm.horizontalAdvance(clock), by), clock)
        # kleine Markierung unten mittig
        p.setPen(QPen(with_alpha(accent, 200), 2))
        p.drawLine(QPointF(cx - 14, h - 3.5), QPointF(cx + 14, h - 3.5))

    def _chamfer_rect(self, r: QRectF, c: float) -> QPainterPath:
        path = QPainterPath()
        path.moveTo(r.left() + c, r.top())
        path.lineTo(r.right(), r.top())
        path.lineTo(r.right(), r.bottom() - c)
        path.lineTo(r.right() - c, r.bottom())
        path.lineTo(r.left(), r.bottom())
        path.lineTo(r.left(), r.top() + c)
        path.closeSubpath()
        return path

    def _image(self, data: bytes) -> QImage | None:
        key = hash(data)
        img = self.images.get(key)
        if img is None:
            img = QImage.fromData(data)
            if img.isNull():
                return None
            if len(self.images) > 16:
                self.images.clear()
            self.images[key] = img
        return img

    def _paint_row(self, p, a: Activity, rect: QRectF, t) -> None:
        col = qcolor(a.color)
        self.hits.append((QRectF(rect), "click", a.id, ""))
        x0, top = rect.left() + 20, rect.top()

        img = self._image(a.image) if a.image else None
        wide = img is not None and a.image_wide
        box = QRectF(x0, top + 10, 78 if wide else 44, 44)
        cp = self._chamfer_rect(box, 8)
        if img is not None:
            p.save()
            p.setClipPath(cp, Qt.ClipOperation.IntersectClip)
            if wide:     # Querformat (z. B. Druckerkamera) passend zuschneiden
                sh = min(img.height(), img.width() * box.height() / box.width())
                sw = sh * box.width() / box.height()
                src = QRectF((img.width() - sw) / 2, (img.height() - sh) / 2, sw, sh)
            else:
                s = min(img.width(), img.height())
                src = QRectF((img.width() - s) / 2, (img.height() - s) / 2, s, s)
            p.drawImage(box, img, src)
            p.restore()
            p.strokePath(cp, QPen(with_alpha(col, 160), 1.2))
            # kleines Icon in der Ecke
            p.fillRect(QRectF(box.right() - 15, box.bottom() - 15, 15, 15), QColor(5, 5, 10, 220))
            icons.draw(p, a.icon, QPointF(box.right() - 7.5, box.bottom() - 7.5), 11, col, t, a.busy, a.progress)
        else:
            p.fillPath(cp, with_alpha(col, 20))
            p.strokePath(cp, QPen(with_alpha(col, 110), 1.1))
            icons.draw(p, a.icon, box.center(), 26, col, t, a.busy, a.progress)

        tx = box.right() + 14
        rx = rect.right() - 20
        # rechte Seite: großer Wert + Knöpfe
        f_big = QFontMetricsF(self.f_big)
        cw = f_big.horizontalAdvance(a.compact) if a.compact else 0.0
        n = len(a.actions)
        aw = n * 30 + max(0, n - 1) * 6
        right_w = max(cw, aw)
        text_right = rx - right_w - (16 if right_w else 0)

        if a.compact:
            p.setFont(self.f_big)
            p.setPen(col)
            p.drawText(QPointF(rx - cw, top + (31 if n else 39)), a.compact)
        if n:
            by = top + (38 if a.compact else 22)
            bx = rx - aw
            for act in a.actions:
                br = QRectF(bx, by, 30, 21)
                bp = self._chamfer_rect(br, 5)
                hov = br.contains(self.mouse)
                p.fillPath(bp, with_alpha(col, 90 if hov else 26))
                p.strokePath(bp, QPen(with_alpha(col, 200 if hov else 110), 1))
                icons.draw(p, act.get("icon", "dot"), br.center(), 15, TEXT if hov else col, t)
                self.hits.append((br, "action", a.id, str(act.get("id", ""))))
                bx += 36

        width = max(20.0, text_right - tx)
        label = (a.label or a.source).upper()
        p.setFont(self.f_label)
        fl = QFontMetricsF(self.f_label)
        lx = tx
        if a.swatch:
            self._swatch(p, QPointF(tx + 4, top + 16.5), 4.2, a.swatch)
            lx += 13
        p.setPen(with_alpha(col, 200))
        p.drawText(QPointF(lx, top + 20), fl.elidedText("▸ " + label, Qt.TextElideMode.ElideRight, width - (lx - tx)))

        p.setFont(self.f_title)
        ft = QFontMetricsF(self.f_title)
        title = self.scr.get(a.id + ":t", a.title, t)
        p.setPen(TEXT)
        p.drawText(QPointF(tx, top + 39), ft.elidedText(title, Qt.TextElideMode.ElideRight, width))

        if a.subtitle:
            p.setFont(self.f_sub)
            fs = QFontMetricsF(self.f_sub)
            sub = self.scr.get(a.id + ":s", a.subtitle, t, 0.35)
            p.setPen(DIM)
            p.drawText(QPointF(tx, top + (53 if a.progress is not None else 56)),
                       fs.elidedText(sub, Qt.TextElideMode.ElideRight, width))

        if a.progress is not None:
            self._segment_bar(p, tx, text_right if right_w else rx, top + 58, a.progress, col, t)

    def _segment_bar(self, p, x0, x1, y, prog, col: QColor, t) -> None:
        prog = max(0.0, min(1.0, prog))
        seg, gap = 5.0, 2.0
        n = max(1, int((x1 - x0 + gap) / (seg + gap)))
        filled = prog * n
        head = int(filled)
        p.setPen(Qt.PenStyle.NoPen)
        glow_w = (x1 - x0) * prog
        if glow_w > 1:
            p.fillRect(QRectF(x0, y - 2, glow_w, 7), with_alpha(col, 28))
        for i in range(n):
            x = x0 + i * (seg + gap)
            if i < head:
                c = col
            elif i == head and prog < 1:
                c = with_alpha(col, int(90 + 140 * (0.5 + 0.5 * math.sin(t * 10))))
            else:
                c = with_alpha(col, 34)
            p.fillRect(QRectF(x, y, seg, 3), c)
