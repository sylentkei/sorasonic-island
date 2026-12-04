"""Einstellungsfenster (öffnet sich beim ersten Start und über das Tray-Menü)."""
from __future__ import annotations

import os
import subprocess
import threading

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from core import __version__, bambu_net, claude_hooks, paths
from . import winutil

CSS = """
QDialog, QWidget#root { background: #06060b; }
QWidget { color: #e6ebff; font-family: Bahnschrift; font-size: 14px; }
QLabel#title { font-size: 26px; font-weight: bold; color: #05d9e8; letter-spacing: 4px; }
QLabel#subtitle { color: #6c7396; font-family: Consolas; font-size: 12px; letter-spacing: 2px; }
QLabel#head { color: #ff2a6d; font-family: Consolas; font-size: 12px; letter-spacing: 3px; font-weight: bold; }
QLabel#hint { color: #7c84a8; font-size: 12px; }
QLabel#ok { color: #39ff88; }
QLabel#err { color: #ff3355; }
QLabel#busy { color: #fcee0a; }
QFrame#card { background: #0b0b16; border: 1px solid #1b2340; border-left: 3px solid #05d9e8; }
QLineEdit, QComboBox { background: #04040a; border: 1px solid #263055; padding: 7px 9px; color: #ffffff;
                       selection-background-color: #05d9e8; selection-color: #000; }
QLineEdit:focus, QComboBox:focus { border: 1px solid #05d9e8; }
QComboBox QAbstractItemView { background: #07070d; border: 1px solid #05d9e8; selection-background-color: #10283a; }
QPushButton { background: #0d1a2a; border: 1px solid #05d9e8; color: #05d9e8; padding: 8px 16px;
              font-weight: bold; letter-spacing: 1px; }
QPushButton:hover { background: #05d9e8; color: #000; }
QPushButton:disabled { border-color: #263055; color: #3a4468; background: #07070d; }
QPushButton#primary { background: #ff2a6d; border-color: #ff2a6d; color: #000; }
QPushButton#primary:hover { background: #ff5c8d; }
QPushButton#flat { background: transparent; border: none; color: #7c84a8; text-decoration: underline; padding: 4px; }
QPushButton#flat:hover { color: #05d9e8; background: transparent; }
QCheckBox { spacing: 10px; }
QCheckBox::indicator { width: 16px; height: 16px; border: 1px solid #3a4468; background: #04040a; }
QCheckBox::indicator:checked { background: #05d9e8; border-color: #05d9e8; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: #06060b; width: 8px; }
QScrollBar::handle:vertical { background: #263055; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
"""


class GlitchLogo(QLabel):
    """Sorasonic-Logo; beim Drüberfahren flackert kurz die Glitch-Version auf."""

    SEQUENCE = ((True, 70), (False, 50), (True, 40), (False, 60), (True, 260), (False, 0))

    def __init__(self, clean: QPixmap, glitch: QPixmap) -> None:
        super().__init__()
        self.clean, self.glitch = clean, glitch
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setPixmap(clean)
        self.setMinimumHeight(max(clean.deviceIndependentSize().height(),
                                  glitch.deviceIndependentSize().height()) + 6)
        self._running = False

    def enterEvent(self, e) -> None:
        if not self._running and not self.glitch.isNull():
            self._running = True
            self._step(0)
        super().enterEvent(e)

    def _step(self, i: int) -> None:
        if i >= len(self.SEQUENCE):
            self._running = False
            return
        glitchy, ms = self.SEQUENCE[i]
        self.setPixmap(self.glitch if glitchy else self.clean)
        QTimer.singleShot(ms, lambda: self._step(i + 1))


def _logo_pixmap(name: str, width: int, dpr: float) -> QPixmap:
    pm = QPixmap(str(paths.APP_DIR / "assets" / name))
    if pm.isNull():
        return pm
    pm = pm.scaledToWidth(int(width * dpr), Qt.TransformationMode.SmoothTransformation)
    pm.setDevicePixelRatio(dpr)
    return pm


def _card(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("card")
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(18, 14, 18, 16)
    lay.setSpacing(10)
    head = QLabel(f"▸ {title}")
    head.setObjectName("head")
    lay.addWidget(head)
    return frame, lay


def _hint(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setObjectName("hint")
    lbl.setWordWrap(True)
    return lbl


class SettingsDialog(QDialog):
    _status = Signal(str, str)          # text, art (ok/err/busy)
    _serial_found = Signal(str)
    _detected = Signal(str, str)        # Plugin-Name, Erkennungs-Status

    def __init__(self, config, plugins, window, first_run: bool = False) -> None:
        super().__init__(None)
        self.config = config
        self.plugins = plugins
        self.window = window
        self.setWindowTitle("Island – Einstellungen")
        self.setStyleSheet(CSS)
        self.resize(620, 780)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        root = QWidget()
        root.setObjectName("root")
        scroll.setWidget(root)
        outer.addWidget(scroll)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(26, 22, 26, 22)
        lay.setSpacing(16)

        title = QLabel("◢ ISLAND")
        title.setObjectName("title")
        sub = QLabel("SETUP // WILLKOMMEN" if first_run else "SYS // EINSTELLUNGEN")
        sub.setObjectName("subtitle")
        lay.addWidget(title)
        lay.addWidget(sub)
        if first_run:
            lay.addWidget(_hint("Schön, dass du da bist! Island zeigt oben in der Bildschirmmitte an, was im "
                                "Hintergrund passiert. Richte hier kurz ein, was angezeigt werden soll – "
                                "alles lässt sich später über das Tray-Symbol unten rechts ändern."))

        lay.addWidget(self._printer_card())
        lay.addWidget(self._claude_card())
        lay.addWidget(self._plugin_card())
        lay.addWidget(self._general_card())
        lay.addStretch(1)

        bar = QHBoxLayout()
        folder = QPushButton("Ordner für eigene Plugins")
        folder.setObjectName("flat")
        folder.clicked.connect(lambda: os.startfile(paths.USER_PLUGINS))
        bar.addWidget(folder)
        bar.addStretch(1)
        cancel = QPushButton("Abbrechen")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Speichern")
        save.setObjectName("primary")
        save.clicked.connect(self.save)
        bar.addWidget(cancel)
        bar.addWidget(save)
        lay.addLayout(bar)
        lay.addWidget(self._logo())

        self._status.connect(self._set_status)
        self._serial_found.connect(self._on_serial)

    # ------------------------------------------------------------------ Karten
    def _printer_card(self) -> QFrame:
        frame, lay = _card("3D-DRUCKER  //  BAMBU LAB")
        bambu = self.config.data.get("plugins", {}).get("bambu", {})
        lay.addWidget(_hint("Am Drucker-Display unter Einstellungen → WLAN / „Nur LAN“ stehen IP und Zugangscode. "
                            "Der Nur-LAN-Modus muss nicht eingeschaltet sein."))
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(8)
        self.ip = QLineEdit(bambu.get("host", ""))
        self.ip.setPlaceholderText("z. B. 192.168.0.50")
        self.code = QLineEdit(bambu.get("access_code", ""))
        self.code.setEchoMode(QLineEdit.EchoMode.Password)
        self.code.setPlaceholderText("8 Ziffern")
        self.serial = QLineEdit(bambu.get("serial", ""))
        self.serial.setPlaceholderText("wird automatisch erkannt")
        self.pname = QLineEdit(bambu.get("name", "A1 mini"))
        form.addRow("IP-Adresse", self.ip)
        form.addRow("Zugangscode", self.code)
        form.addRow("Seriennummer", self.serial)
        form.addRow("Anzeigename", self.pname)
        lay.addLayout(form)
        row = QHBoxLayout()
        self.btn_test = QPushButton("Drucker verbinden && testen")
        self.btn_test.clicked.connect(self.test_printer)
        row.addWidget(self.btn_test)
        row.addStretch(1)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        return frame

    def _claude_card(self) -> QFrame:
        frame, lay = _card("CLAUDE CODE")
        lay.addWidget(_hint("Zeigt an, woran Claude Code gerade arbeitet und wann es deine Freigabe braucht. "
                            "Gilt für Claude-Sessions, die nach dem Verbinden gestartet werden."))
        row = QHBoxLayout()
        self.claude_state = QLabel()
        self.btn_claude = QPushButton()
        self.btn_claude.clicked.connect(self.toggle_claude)
        row.addWidget(self.claude_state, 1)
        row.addWidget(self.btn_claude)
        lay.addLayout(row)
        self._refresh_claude()
        return frame

    def _plugin_card(self) -> QFrame:
        frame, lay = _card("ANZEIGEN  //  HÄKCHEN SETZEN")
        lay.addWidget(_hint("Häkchen bei allem, was oben erscheinen soll. Fast alles wird automatisch erkannt. "
                            "Wird die Leiste zu voll, wandert der Rest in die Blase daneben."))
        self.plugin_boxes: dict[str, QCheckBox] = {}
        self.plugin_fields: dict[tuple[str, str], QLineEdit] = {}
        self.detect_labels: dict[str, QLabel] = {}
        for name, cls in sorted(self.plugins.classes.items(), key=lambda kv: (kv[1].title or kv[0]).lower()):
            section = self.plugins.section(name)
            box = QCheckBox((cls.title or name).replace("&", "&&"))
            box.setChecked(bool(section.get("enabled", True)))
            self.plugin_boxes[name] = box
            lay.addWidget(box)
            sub = QVBoxLayout()
            sub.setContentsMargins(28, 0, 0, 6)
            sub.setSpacing(3)
            if cls.description:
                sub.addWidget(_hint(cls.description))
            status = QLabel("")
            status.setWordWrap(True)
            status.setStyleSheet("color: #4a5274; font-size: 12px;")
            status.hide()
            sub.addWidget(status)
            self.detect_labels[name] = status
            for key, label, placeholder in getattr(cls, "fields", []):
                row = QHBoxLayout()
                cap = QLabel(label)
                cap.setMinimumWidth(80)
                edit = QLineEdit(str(section.get(key) or ""))
                edit.setPlaceholderText(placeholder)
                # wer etwas einträgt, will es auch sehen → Häkchen automatisch setzen
                edit.textEdited.connect(lambda txt, b=box: b.setChecked(True) if txt.strip() else None)
                row.addWidget(cap)
                row.addWidget(edit, 1)
                sub.addLayout(row)
                self.plugin_fields[(name, key)] = edit
            lay.addLayout(sub)
        self._detected.connect(self._on_detected)
        threading.Thread(target=self._run_detect, daemon=True).start()
        return frame

    def _run_detect(self) -> None:
        for name, cls in list(self.plugins.classes.items()):
            try:
                text = cls.detect()
            except Exception:
                text = ""
            try:
                self._detected.emit(name, text or "")
            except RuntimeError:        # Fenster schon zu
                return

    def _on_detected(self, name: str, text: str) -> None:
        lbl = self.detect_labels.get(name)
        if lbl is None or not text:
            return
        color = "#39ff88" if text.startswith("✓") else "#ff3355" if text.startswith("✗") else "#7c84a8"
        lbl.setStyleSheet(f"color: {color}; font-family: Consolas; font-size: 11px;")
        lbl.setText(text)
        lbl.show()

    def _general_card(self) -> QFrame:
        frame, lay = _card("ALLGEMEIN")
        self.autostart = QCheckBox("Mit Windows starten")
        self.autostart.setChecked(winutil.autostart_enabled())
        self.fullscreen = QCheckBox("Bei Vollbild (Spiele, Videos) ausblenden")
        self.fullscreen.setChecked(bool(self.config.get("hide_in_fullscreen", True)))
        self.reserve = QCheckBox("Oben Platz freihalten")
        self.reserve.setChecked(bool(self.config.get("reserve_space", True)))
        lay.addWidget(self.autostart)
        lay.addWidget(self.fullscreen)
        lay.addWidget(self.reserve)
        r_hint = _hint("Maximierte Fenster (z. B. Browser-Tabs) beginnen dann unter dem Island, "
                       "statt davon verdeckt zu werden – wie bei der Taskleiste. Oben bleibt dafür ein "
                       "schmaler schwarzer Streifen, und mehrere Signale stehen nebeneinander in der Leiste.")
        r_hint.setContentsMargins(28, 0, 0, 4)
        lay.addWidget(r_hint)
        form = QFormLayout()
        self.idle = QComboBox()
        self.idle.addItem("kleiner Leuchtstrich", "line")
        self.idle.addItem("ganz ausblenden", "hide")
        self.idle.setCurrentIndex(0 if self.config.get("idle_mode") != "hide" else 1)
        self.screen = QComboBox()
        for i, s in enumerate(QGuiApplication.screens()):
            g = s.geometry()
            self.screen.addItem(f"{i + 1}: {s.name()}  ({g.width()}×{g.height()})", i)
        self.screen.setCurrentIndex(min(int(self.config.get("screen", 0) or 0), self.screen.count() - 1))
        form.addRow("Wenn nichts los ist", self.idle)
        form.addRow("Bildschirm", self.screen)
        lay.addLayout(form)
        return frame

    def _logo(self) -> QWidget:
        box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 18, 0, 4)
        v.setSpacing(4)
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 transparent,"
                           " stop:0.5 #ff2a6d, stop:1 transparent);")
        v.addWidget(line)
        dpr = self.devicePixelRatioF() or 1.0
        clean = _logo_pixmap("sorasonic.png", 250, dpr)
        if not clean.isNull():
            v.addSpacing(8)
            v.addWidget(GlitchLogo(clean, _logo_pixmap("sorasonic_glitch.png", 256, dpr)))
        made = QLabel(f"MADE BY SORASONIC  //  ISLAND v{__version__}")
        made.setObjectName("subtitle")
        made.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(made)
        return box

    # ------------------------------------------------------------------ Aktionen
    def _set_status(self, text: str, kind: str) -> None:
        self.status.setText(text)
        self.status.setObjectName(kind)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        if kind != "busy":
            self.btn_test.setEnabled(True)

    def _on_serial(self, serial: str) -> None:
        self.serial.setText(serial)

    def test_printer(self) -> None:
        host, code, serial = self.ip.text().strip(), self.code.text().strip(), self.serial.text().strip()
        if not host or not code:
            self._set_status("Bitte IP-Adresse und Zugangscode eintragen.", "err")
            return
        self.btn_test.setEnabled(False)
        self._set_status("Suche Drucker …", "busy")

        def work() -> None:
            sn = serial
            if not sn:
                try:
                    sn = bambu_net.serial_from_certificate(host) or ""
                except Exception:
                    sn = ""
                if not sn:
                    found = bambu_net.serials_from_bambu_studio()
                    sn = found[0] if len(found) == 1 else ""
                if not sn:
                    self._status.emit("Drucker unter dieser IP nicht erreichbar. Ist er eingeschaltet und im selben Netz?", "err")
                    return
                self._serial_found.emit(sn)
            self._status.emit("Melde mich am Drucker an …", "busy")
            ok, msg = bambu_net.test_connection(host, sn, code)
            self._status.emit(("✓ " if ok else "✕ ") + msg, "ok" if ok else "err")

        threading.Thread(target=work, daemon=True).start()

    def _refresh_claude(self) -> None:
        on = claude_hooks.installed()
        self.claude_state.setText("● verbunden" if on else "○ nicht verbunden")
        self.claude_state.setObjectName("ok" if on else "hint")
        self.claude_state.style().unpolish(self.claude_state)
        self.claude_state.style().polish(self.claude_state)
        self.btn_claude.setText("Trennen" if on else "Verbinden")

    def toggle_claude(self) -> None:
        try:
            claude_hooks.install(int(self.config.get("port", 7777)), remove=claude_hooks.installed())
        except Exception as exc:
            self.claude_state.setText(f"Fehler: {exc}")
            return
        self._refresh_claude()

    def save(self) -> None:
        plugins = self.config.data.setdefault("plugins", {})
        bambu = plugins.setdefault("bambu", {})
        bambu.update(host=self.ip.text().strip(), access_code=self.code.text().strip(),
                     serial=self.serial.text().strip(), name=self.pname.text().strip() or "Drucker")
        for name, box in self.plugin_boxes.items():
            plugins.setdefault(name, {})["enabled"] = box.isChecked()
        for (name, key), edit in self.plugin_fields.items():
            plugins.setdefault(name, {})[key] = edit.text().strip()
        self.config.data["hide_in_fullscreen"] = self.fullscreen.isChecked()
        self.config.data["reserve_space"] = self.reserve.isChecked()
        self.config.data["idle_mode"] = self.idle.currentData()
        self.config.data["screen"] = self.screen.currentData()
        self.config.save()
        try:
            winutil.set_autostart(self.autostart.isChecked(), subprocess.list2cmdline(paths.launch_command()))
        except OSError:
            pass
        self.window.place()
        self.plugins.reload()
        self.accept()
