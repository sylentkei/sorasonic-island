"""Island – Signale aus dem Hintergrund, oben in der Bildschirmmitte.

Entwicklung:  .venv\\Scripts\\pythonw.exe main.py      (--demo zeigt Beispieldaten)
Gebaut:       Island.exe                               (--uninstall räumt Hooks & Autostart auf)
"""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from core import paths  # noqa: E402


def setup_logging() -> None:
    handlers: list[logging.Handler] = [
        RotatingFileHandler(paths.LOG, maxBytes=500_000, backupCount=1, encoding="utf-8")]
    if sys.stderr:
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def scrub_environment(app) -> None:
    """Islands eigene Qt-Pfade aus der Umgebung nehmen, sobald Qt läuft.

    PyInstaller setzt QT_PLUGIN_PATH und hängt den Programmordner vorne an PATH. Programme, die Island
    startet (KDE Connect, Explorer-Ziele, Spiele …), würden das erben und Islands Qt laden – und abstürzen."""
    import os
    from PySide6.QtCore import QCoreApplication
    QCoreApplication.setLibraryPaths(app.libraryPaths())    # Island selbst behält seine Plugin-Ordner
    for key in ("QT_PLUGIN_PATH", "QML2_IMPORT_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
        os.environ.pop(key, None)
    own = getattr(sys, "_MEIPASS", "")
    if own:
        norm = os.path.normcase(os.path.abspath(own))
        os.environ["PATH"] = os.pathsep.join(
            p for p in os.environ.get("PATH", "").split(os.pathsep)
            if p and not os.path.normcase(os.path.abspath(p)).startswith(norm))


def uninstall_cleanup() -> int:
    """Wird vom Deinstallations-Programm aufgerufen."""
    from core import claude_hooks
    from ui import winutil
    try:
        if claude_hooks.installed():
            claude_hooks.install(remove=True)
    except Exception:
        pass
    try:
        winutil.set_autostart(False, "")
    except Exception:
        pass
    return 0


def ping_running(port: int) -> bool:
    """Läuft Island schon? Dann dort die Einstellungen öffnen."""
    import urllib.request
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/ui/settings", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=1).read()
        return True
    except Exception:
        return False


def quit_running(port: int = 7777) -> int:
    """Laufendes Island sauber beenden (gibt auch den reservierten Bildschirmstreifen frei)."""
    import socket
    import time
    import urllib.request
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/ui/quit", data=b"{}", method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=1).read()
    except Exception:
        return 0
    for _ in range(50):   # bis zu 5 s warten, bis der Port frei ist
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return 0
        time.sleep(0.1)
    return 1


def main() -> int:
    if "--uninstall" in sys.argv:
        quit_running()
        return uninstall_cleanup()
    if "--quit" in sys.argv:
        return quit_running()

    first_run = paths.ensure_dirs()
    setup_logging()
    log = logging.getLogger("island")

    from PySide6.QtCore import QProcess, QTimer
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import QApplication

    from core.config import Config
    from core.hub import Hub
    from core.plugin import PluginManager
    from core.server import ApiServer

    config = Config(paths.CONFIG)
    port = int(config.get("port", 7777))

    app = QApplication(sys.argv)
    scrub_environment(app)
    from PySide6.QtGui import QImageReader
    fmts = {bytes(f).decode() for f in QImageReader.supportedImageFormats()}
    logging.getLogger("island").info("Bildformate: JPEG %s", "ok" if "jpg" in fmts else "FEHLT")
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("Island")
    for folder in (paths.APP_DIR / "assets" / "fonts", paths.USER_FONTS):
        if folder.exists():
            for f in folder.iterdir():
                if f.suffix.lower() in (".ttf", ".otf"):
                    QFontDatabase.addApplicationFont(str(f))

    hub = Hub()
    plugins = PluginManager([paths.APP_DIR / "plugins", paths.USER_PLUGINS], config, hub)
    server = ApiServer(port, hub, plugins)
    try:
        server.start()
    except OSError:
        log.info("Island läuft schon – öffne dort die Einstellungen.")
        ping_running(port)
        return 0

    from ui.island import IslandWindow
    from ui.settings import SettingsDialog
    from ui.tray import Tray, make_icon

    app.setWindowIcon(make_icon())
    win = IslandWindow(hub, config)
    win.action.connect(plugins.route)
    win.show()
    plugins.start_all()

    dialog: dict = {}

    def open_settings(first: bool = False) -> None:
        d = dialog.get("d")
        if d is not None and d.isVisible():
            d.raise_()
            d.activateWindow()
            return
        d = SettingsDialog(config, plugins, win, first_run=first)
        dialog["d"] = d
        d.show()
        d.raise_()
        d.activateWindow()

    def restart() -> None:
        plugins.stop_all()
        server.stop()
        cmd = paths.launch_command()
        QProcess.startDetached(cmd[0], cmd[1:])
        app.quit()

    server.ui_handlers["settings"] = open_settings
    server.ui_handlers["quit"] = app.quit
    tray = Tray(app, config, plugins, win, hub, restart, open_settings)  # noqa: F841

    if first_run:
        QTimer.singleShot(400, lambda: open_settings(True))
    if "--demo" in sys.argv:
        from demo import run_demo
        QTimer.singleShot(600, lambda: run_demo(hub, win))

    app.aboutToQuit.connect(win.release_reserve)
    app.aboutToQuit.connect(plugins.stop_all)
    app.aboutToQuit.connect(server.stop)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
