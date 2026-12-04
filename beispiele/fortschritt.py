"""Beispiel: Fortschritt einer langen Python-Aufgabe oben im Island zeigen (nur Standardbibliothek)."""
import json
import time
import urllib.request

API = "http://127.0.0.1:7777/activity"


def island(**fields) -> None:
    try:
        req = urllib.request.Request(API, data=json.dumps(fields).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=2).close()
    except OSError:
        pass        # Island läuft nicht – Aufgabe trotzdem weitermachen


for i in range(0, 101, 5):
    island(id="aufgabe", title="Daten werden verarbeitet", subtitle=f"Schritt {i // 5} von 20",
           compact=f"{i}%", progress=i, icon="chip", color="#b967ff", busy=True)
    time.sleep(0.5)
island(id="aufgabe", title="Fertig!", compact="✓", icon="check", color="#39ff88", ttl=15, alert=True)
