"""Lokale HTTP-Schnittstelle (nur 127.0.0.1), damit beliebige Programme etwas anzeigen können.

POST   /activity          {"id": "x", "title": "...", ...}   -> anzeigen/aktualisieren
DELETE /activity/<id>                                         -> entfernen
POST   /plugin/<name>     {...}                               -> an ein Plugin weiterreichen
GET    /state                                                 -> alles, was gerade angezeigt wird
"""
from __future__ import annotations

import json
import logging
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .activity import Activity

log = logging.getLogger("api")


class _ExclusiveServer(ThreadingHTTPServer):
    """Unter Windows würde SO_REUSEADDR zwei Islands auf demselben Port erlauben."""
    allow_reuse_address = False

    def server_bind(self) -> None:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class ApiServer:
    def __init__(self, port: int, hub, plugins) -> None:
        self.port = port
        self.hub = hub
        self.plugins = plugins
        self.httpd: ThreadingHTTPServer | None = None
        self.ui_handlers: dict = {}   # z.B. {"settings": fenster_oeffnen}

    def start(self) -> None:
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):  # still
                pass

            def _reply(self, code: int, body: dict | list) -> None:
                raw = json.dumps(body, ensure_ascii=False).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _guard(self) -> bool:
                # Webseiten im Browser dürfen nicht hierher schreiben
                if self.headers.get("Origin"):
                    self._reply(403, {"error": "forbidden"})
                    return False
                return True

            def _body(self) -> dict:
                n = int(self.headers.get("Content-Length") or 0)
                if n > 8_000_000:
                    raise ValueError("zu groß")
                raw = self.rfile.read(n) if n else b"{}"
                data = json.loads(raw.decode("utf-8-sig") or "{}")
                if not isinstance(data, dict):
                    raise ValueError("JSON-Objekt erwartet")
                return data

            def do_GET(self):
                if not self._guard():
                    return
                if self.path.rstrip("/") == "/state":
                    acts = [a.to_dict() for a in list(server.hub.acts.values())]
                    self._reply(200, {"activities": acts, "plugins": list(server.plugins.running)})
                else:
                    self._reply(200, {"island": "ok"})

            def do_POST(self):
                if not self._guard():
                    return
                try:
                    data = self._body()
                    parts = [p for p in self.path.split("?")[0].split("/") if p]
                    if parts == ["activity"]:
                        act = Activity.from_dict(data, source="api")
                        server.hub.push(act, bool(data.get("alert")))
                        self._reply(200, {"ok": True, "id": act.id})
                    elif len(parts) == 2 and parts[0] == "ui" and parts[1] in server.ui_handlers:
                        server.hub.call_in_ui(server.ui_handlers[parts[1]])
                        self._reply(200, {"ok": True})
                    elif len(parts) == 2 and parts[0] == "plugin":
                        res = server.plugins.http(parts[1], data)
                        self._reply(200, res or {"ok": True})
                    else:
                        self._reply(404, {"error": "unbekannter Pfad"})
                except KeyError as exc:
                    self._reply(404, {"error": f"Plugin nicht aktiv: {exc}"})
                except Exception as exc:
                    log.warning("API-Fehler: %s", exc)
                    self._reply(400, {"error": str(exc)})

            def do_DELETE(self):
                if not self._guard():
                    return
                parts = [p for p in self.path.split("/") if p]
                if len(parts) == 2 and parts[0] == "activity":
                    server.hub.remove(f"api:{parts[1]}")
                    self._reply(200, {"ok": True})
                else:
                    self._reply(404, {"error": "unbekannter Pfad"})

        self.httpd = _ExclusiveServer(("127.0.0.1", self.port), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True, name="api").start()
        log.info("API läuft auf http://127.0.0.1:%s", self.port)

    def stop(self) -> None:
        if self.httpd:
            self.httpd.shutdown()
            self.httpd.server_close()
            self.httpd = None
