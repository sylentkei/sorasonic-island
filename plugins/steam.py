"""Steam-Downloads und -Updates: Fortschritt, Tempo, Restzeit – direkt aus Steams Bibliotheksdateien.
Kein Konto, kein Schlüssel nötig; Steam wird automatisch gefunden."""
from __future__ import annotations

import re
import time
import winreg
from pathlib import Path

from core.activity import BACKGROUND, NORMAL
from core.plugin import Plugin
from ui.fx import CYAN, GREEN, YELLOW

KV = re.compile(r'"([^"]+)"\s+"([^"]*)"')
DOWNLOADING = 256 | 1024 | 524288 | 1048576 | 2097152 | 4194304   # Update läuft/gestartet/Vorbelegen/Laden/Entpacken/Abschließen
PAUSED = 512


def steam_dir() -> Path | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            path = Path(winreg.QueryValueEx(k, "SteamPath")[0])
            return path if path.exists() else None
    except OSError:
        return None


def libraries(root: Path) -> list[Path]:
    libs = [root / "steamapps"]
    vdf = root / "steamapps" / "libraryfolders.vdf"
    try:
        for key, val in KV.findall(vdf.read_text(encoding="utf-8", errors="replace")):
            if key == "path":
                lib = Path(val.replace("\\\\", "\\")) / "steamapps"
                if lib.exists() and lib not in libs:
                    libs.append(lib)
    except OSError:
        pass
    return libs


def read_manifest(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    try:
        for key, val in KV.findall(path.read_text(encoding="utf-8", errors="replace")):
            data.setdefault(key, val)    # erste Fundstelle = oberste Ebene
    except OSError:
        pass
    return data


def fmt_bytes(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return ""


def fmt_eta(sec: float) -> str:
    sec = int(sec)
    if sec >= 3600:
        return f"{sec // 3600}:{sec % 3600 // 60:02d} h"
    return f"{max(1, sec // 60)} min"


class SteamPlugin(Plugin):
    name = "steam"
    title = "Steam"
    description = "Downloads und Updates mit Fortschritt, Tempo und Restzeit"

    @classmethod
    def detect(cls) -> str:
        root = steam_dir()
        return f"✓ Steam gefunden ({len(libraries(root))} Bibliothek{'en' if len(libraries(root)) != 1 else ''})" \
            if root else "✗ Steam nicht gefunden"

    def start(self) -> None:
        self.root = steam_dir()
        self.seen: dict[str, dict] = {}     # appid -> {"t":…, "bytes":…, "speed":…, "active":bool, "name":…}
        if self.root:
            self.every(3.0, self.poll)

    def poll(self) -> None:
        now = time.time()
        live: set[str] = set()
        for lib in libraries(self.root):
            for mf in lib.glob("appmanifest_*.acf"):
                m = read_manifest(mf)
                appid = m.get("appid") or mf.stem.split("_")[-1]
                flags = int(m.get("StateFlags", "4") or 4)
                info = self.seen.setdefault(appid, {"active": False, "speed": 0.0, "t": now, "bytes": 0})
                name = m.get("name") or f"App {appid}"
                if flags & (DOWNLOADING | PAUSED):
                    live.add(appid)
                    info["active"], info["name"] = True, name
                    self.show(appid, name, m, flags, info, now)
                elif info["active"]:
                    info["active"] = False
                    if flags & 4:
                        self.push(appid, alert=True, title=f"{name} ist bereit", subtitle="Download abgeschlossen",
                                  label="STEAM // FERTIG", compact_title=f"{name} bereit", compact="✓",
                                  icon="check", color=GREEN, priority=NORMAL, progress=1.0, ttl=25)
                    else:
                        self.clear(appid)
        for appid, info in self.seen.items():
            if info["active"] and appid not in live:    # Manifest verschwunden (deinstalliert)
                info["active"] = False
                self.clear(appid)

    def show(self, appid: str, name: str, m: dict, flags: int, info: dict, now: float) -> None:
        dl_total, dl_done = int(m.get("BytesToDownload", 0) or 0), int(m.get("BytesDownloaded", 0) or 0)
        st_total, st_done = int(m.get("BytesToStage", 0) or 0), int(m.get("BytesStaged", 0) or 0)
        staging = dl_total and dl_done >= dl_total and st_total and st_done < st_total
        total, done = (st_total, st_done) if staging else (dl_total, dl_done)
        progress = done / total if total else None
        # Tempo aus der Veränderung seit der letzten Abfrage (geglättet)
        dt = now - info["t"]
        if dt > 0 and done >= info["bytes"]:
            inst = (done - info["bytes"]) / dt
            info["speed"] = inst if info["speed"] == 0 else info["speed"] * 0.7 + inst * 0.3
        info["t"], info["bytes"] = now, done
        if flags & PAUSED:
            self.push(appid, title=name, subtitle=f"pausiert · {fmt_bytes(done)} von {fmt_bytes(total)}",
                      label="STEAM // PAUSIERT", compact_title=f"{name} pausiert",
                      compact=f"{int((progress or 0) * 100)}%", icon="download", color=YELLOW,
                      priority=BACKGROUND, progress=progress)
            return
        parts = [f"{fmt_bytes(done)} / {fmt_bytes(total)}" if total else "wird vorbereitet"]
        if info["speed"] > 1024 and total and not staging:
            parts.append(f"{fmt_bytes(info['speed'])}/s")
            parts.append(f"noch {fmt_eta((total - done) / info['speed'])}")
        word = "INSTALLIERT" if staging else "LÄDT"
        self.push(appid, title=name, subtitle=" · ".join(parts), label=f"STEAM // {word}",
                  compact_title=f"Steam · {name}", compact=f"{int(progress * 100)}%" if progress is not None else "…",
                  icon="download", color=CYAN, priority=NORMAL, progress=progress, busy=True)

    def on_click(self, act_id: str) -> None:
        import os
        try:
            os.startfile("steam://open/downloads")
        except OSError:
            pass
