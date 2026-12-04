"""Baut Island.exe (PyInstaller) und den Installer Island-Setup-x.y.z.exe (Inno Setup).

    .venv\\Scripts\\python.exe build.py
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from core import __version__  # noqa: E402

ICO = ROOT / "assets" / "island.ico"
ISCC_CANDIDATES = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe",
]


def make_ico() -> None:
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPainterPath, QPen, QPixmap
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841
    size = 256
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 64, size / 64)
    path = QPainterPath()
    for i, (x, y) in enumerate([(4, 16), (60, 16), (60, 40), (52, 48), (12, 48), (4, 40)]):
        path.moveTo(x, y) if i == 0 else path.lineTo(x, y)
    path.closeSubpath()
    p.fillPath(path, QColor(6, 6, 12))
    p.strokePath(path, QPen(QColor("#05d9e8"), 3.5))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ff2a6d"))
    p.drawEllipse(QPointF(18, 32), 5.5, 5.5)
    p.fillRect(QRectF(28, 29, 24, 6), QColor("#05d9e8"))
    p.end()
    ICO.parent.mkdir(exist_ok=True)
    if not pm.save(str(ICO), "ICO"):
        raise SystemExit("Icon konnte nicht erzeugt werden")


def pyinstaller() -> None:
    sep = os.pathsep
    args = [
        sys.executable, "-m", "PyInstaller", "main.py",
        "--name", "Island", "--windowed", "--noconfirm", "--clean",
        "--icon", str(ICO),
        "--add-data", f"plugins{sep}plugins",
        "--add-data", f"assets{sep}assets",
        "--collect-all", "winrt",
        "--collect-all", "icalendar",
        "--collect-all", "recurring_ical_events",
        "--collect-all", "x_wr_timezone",
        "--collect-data", "tzdata",
        "--hidden-import", "demo",
        "--version-file", str(ROOT / "installer" / "version.txt"),
    ]
    # Module, die Plugins brauchen (auch eigene Plugins können sie benutzen)
    for mod in ("paho.mqtt.client", "winsound", "winreg", "asyncio", "urllib.request", "http.client",
                "csv", "sqlite3", "subprocess", "xml.etree.ElementTree", "uuid", "hashlib", "zipfile",
                "psutil", "icalendar", "recurring_ical_events", "dateutil", "zoneinfo", "ssl", "socket",
                "struct", "mmap", "ctypes.wintypes", "webbrowser"):
        args += ["--hidden-import", mod]
    for mod in ("tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
                "PySide6.QtQuick", "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtPdf"):
        args += ["--exclude-module", mod]
    subprocess.run(args, cwd=ROOT, check=True)


def version_file() -> None:
    parts = (__version__.split(".") + ["0", "0", "0"])[:4]
    tup = ", ".join(parts)
    (ROOT / "installer").mkdir(exist_ok=True)
    (ROOT / "installer" / "version.txt").write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers=({tup}), prodvers=({tup})),
  kids=[StringFileInfo([StringTable('040704B0', [
    StringStruct('FileDescription', 'Island'),
    StringStruct('ProductName', 'Island'),
    StringStruct('FileVersion', '{__version__}'),
    StringStruct('ProductVersion', '{__version__}'),
    StringStruct('OriginalFilename', 'Island.exe')])]),
    VarFileInfo([VarStruct('Translation', [0x0407, 1200])])])
""", encoding="utf-8")


def installer() -> Path:
    iscc = next((p for p in ISCC_CANDIDATES if p.exists()), None)
    if not iscc:
        raise SystemExit("Inno Setup (ISCC.exe) nicht gefunden")
    subprocess.run([str(iscc), f"/DAppVersion={__version__}", str(ROOT / "installer" / "island.iss")],
                   cwd=ROOT, check=True)
    return ROOT / "dist" / f"Island-Setup-{__version__}.exe"


if __name__ == "__main__":
    shutil.rmtree(ROOT / "dist" / "Island", ignore_errors=True)
    make_ico()
    version_file()
    pyinstaller()
    out = installer()
    print(f"\nFERTIG: {out}  ({out.stat().st_size / 1e6:.1f} MB)")
