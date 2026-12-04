<div align="center">

# ◢ ISLAND

**Signale aus dem Hintergrund – oben in der Bildschirmmitte. Für Windows, im Cyberpunk-Look.**

![Island aufgeklappt](docs/expanded.png)

[**⬇ Download (Windows-Installer)**](../../releases/latest)

</div>

Island ist eine kleine Leiste am oberen Bildschirmrand, die zeigt, was gerade im Hintergrund passiert –
ohne dass du ein Fenster öffnen musst. Fährt man mit der Maus drüber, klappt sie auf.

Laufen mehrere Dinge gleichzeitig, wird die Leiste breiter und zeigt sie nebeneinander –
mehrere Claude-Sitzungen teilen sich dabei ein Feld („+1“):

![Mehrere Signale nebeneinander](docs/compact.png)

Oben hält Island einen schmalen **schwarzen Streifen** frei, damit maximierte Fenster und Browser-Tabs
nicht darunter verschwinden (abschaltbar in den Einstellungen: „Oben Platz freihalten“).

| Uhr (nichts los + Hover) | Druck fertig |
|---|---|
| ![uhr](docs/clock.png) | ![fertig](docs/done.png) |

Wichtige Meldungen klappen das Island von selbst auf – mit Glitch-Effekt:

![Glitch](docs/glitch.png)

## Was es anzeigt

| Plugin | Zeigt |
|---|---|
| **Claude Code** | woran Claude gerade arbeitet, wie lange schon, und wann es deine Freigabe braucht |
| **Bambu Lab Drucker** | Fortschritt, Restzeit, Schicht, Temperaturen; Pause/Fehler/Fertig klappen auf |
| **Musik & Medien** | Titel, Cover, Play/Pause/Skip (Spotify, Browser, alles mit Windows-Mediensteuerung) |
| **Timer** | Countdown mit +1 Min / Stopp, startbar übers Tray-Menü oder per API |
| **Mikrofon & Kamera** | welche App gerade Mikro oder Kamera benutzt |

Animationen: Feder-Physik beim Auf- und Zuklappen, wandernde Neon-Kante, Lauflichter,
Text-„Decoder“-Effekt, Glitch bei dringenden Meldungen, Scanlines. Bei Vollbild (Spiele, Videos) blendet es sich aus.

## Installieren

1. [`Island-Setup.exe`](../../releases/latest) herunterladen und starten – keine Admin-Rechte nötig.
   Windows-SmartScreen warnt evtl. „Unbekannter Herausgeber“ → *Weitere Informationen* → *Trotzdem ausführen*.
2. Beim ersten Start öffnet sich das Einstellungsfenster:

<img src="docs/settings.png" width="420" align="right">

- **Drucker:** IP-Adresse und Zugangscode vom Drucker-Display eintragen
  (Einstellungen → WLAN / „Nur LAN“), *Drucker verbinden & testen* klicken.
  Die Seriennummer wird automatisch erkannt, der Nur-LAN-Modus muss **nicht** an sein.
- **Claude Code:** *Verbinden* klicken – trägt einen kleinen Hook in `~/.claude/settings.json` ein,
  der Claude nie blockiert (auch nicht, wenn Island aus ist).
- Später: **Doppelklick aufs Tray-Symbol** öffnet die Einstellungen wieder.

**Bedienung:** Hover → aufklappen · Linksklick → Aktion (z. B. Play/Pause) · Rechtsklick → wegklicken

**Deinstallieren:** Windows-Einstellungen → Apps → Island. Entfernt auch Claude-Hook und Autostart.
Einstellungen bleiben in `%APPDATA%\Island`.

<br clear="right">

## Eigene Programme anbinden

Jedes Programm oder Skript kann per HTTP (nur lokal, `127.0.0.1`) etwas anzeigen:

```powershell
Invoke-RestMethod http://127.0.0.1:7777/activity -Method Post -ContentType application/json `
  -Body '{"id":"render","title":"Video rendert","compact":"40%","progress":40,"color":"#ff2a6d","busy":true}'

Invoke-RestMethod http://127.0.0.1:7777/activity/render -Method Delete

Invoke-RestMethod http://127.0.0.1:7777/plugin/timer -Method Post -ContentType application/json -Body '{"minutes":10,"label":"Pizza"}'
```

Felder: `title`, `subtitle`, `label`, `compact_title`, `compact`, `icon`
(`claude`, `printer`, `music`, `timer`, `mic`, `cam`, `warn`, `check`, `clock`, `dot` oder ein Emoji),
`color`, `priority` (0 Hintergrund · 1 normal · 2 dringend), `progress` (0–100), `busy`, `ttl` (Sekunden),
`alert` (true = aufklappen + Glitch).

### Eigene Plugins

`%APPDATA%\Island\plugins\_vorlage.py` kopieren, umbenennen (ohne `_`), anpassen, Tray → *Neu starten*.
Ein Plugin ist eine Python-Klasse mit `start()`/`stop()` und ruft `self.push(...)` auf – siehe
[plugins/_vorlage.py](plugins/_vorlage.py). Eigene Schriften: `.ttf` nach `%APPDATA%\Island\fonts`,
Name in `config.json` unter `font`.

## Aus dem Quellcode

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python main.py --demo          # starten (mit Beispieldaten)
.venv\Scripts\python tools\screenshots.py    # Screenshots in docs\ neu erzeugen
.venv\Scripts\python build.py                # baut dist\Island-Setup-<version>.exe (braucht Inno Setup 6)
```

Aufbau: `core/` (Hub, Plugin-System, lokale API, Config) · `ui/` (Island-Fenster, Animationen, Tray,
Einstellungen) · `plugins/` (eingebaute Plugins) · `installer/` (Inno-Setup-Skript).

---

<div align="center">
<img src="docs/logo.png" width="260"><br>
<sub>Made by Sorasonic · Code unter MIT-Lizenz (Logo ausgenommen)</sub>
</div>
