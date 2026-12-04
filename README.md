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

In den Einstellungen setzt du einfach Häkchen – das meiste wird **automatisch erkannt**:

| Plugin | Zeigt | Einrichtung |
|---|---|---|
| **Claude Code** | woran Claude arbeitet, wie lange schon, wann es deine Freigabe braucht – mehrere Sitzungen teilen sich ein Feld | ein Klick |
| **Bambu Lab Drucker** | Fortschritt, Restzeit, Kamerabild, Filamentfarbe (AMS), Fehlermeldungen; Pause/Fehler/Fertig klappen auf | IP + Zugangscode |
| **Musik & Medien** | Titel, Cover, Play/Pause/Skip (Spotify, Browser, alles mit Windows-Mediensteuerung) | automatisch |
| **Steam** | Downloads und Updates mit Tempo und Restzeit, „Spiel ist bereit“ | automatisch |
| **Handy (KDE Connect)** | eingehende Anrufe und Nachrichten vom gekoppelten Handy | automatisch |
| **Downloads** | laufende Browser-Downloads mit Tempo; fertige per Klick im Explorer | automatisch |
| **GitHub** | neue Sterne, laufende und fehlgeschlagene Actions-Builds | automatisch über `gh` |
| **System** | nur wenn's brennt: CPU am Limit, RAM voll, CPU/GPU zu heiß (Temperaturen über HWiNFO) | automatisch |
| **Akku & Netzwerk** | Akku knapp, Netzteil an/aus, Internet weg/wieder da, VPN an/aus | automatisch |
| **Timer & Fokus** | Countdown und Pomodoro (25 Min Arbeit / 5 Min Pause) mit Glitch beim Wechsel | Tray-Menü |
| **Mikrofon & Kamera** | welche App gerade Mikro oder Kamera benutzt | automatisch |
| **Kalender** | „In 10 Min: Meeting“ mit Countdown | iCal-Link einfügen |
| **Regen-Warnung** | Regen oder Gewitter in der nächsten Stunde (Open-Meteo) | Ort eintippen |
| **Zwischenablage** | kurz, was kopiert wurde – Passwörter aus Passwort-Managern nie | standardmäßig aus |

### Alle Signale im Überblick

| | |
|---|---|
| ![Bambu: Kamerabild, Filamentfarbe, Fortschritt](docs/features/bambu.png)<br><sub>Bambu: Kamerabild, Filamentfarbe, Fortschritt</sub> | ![Steam-Download](docs/features/steam.png)<br><sub>Steam-Download</sub> |
| ![Anruf übers Handy (KDE Connect)](docs/features/phone.png)<br><sub>Anruf übers Handy (KDE Connect)</sub> | ![Browser-Download](docs/features/downloads.png)<br><sub>Browser-Download</sub> |
| ![Neuer GitHub-Stern](docs/features/github.png)<br><sub>Neuer GitHub-Stern</sub> | ![Fehlgeschlagener Build](docs/features/github_build.png)<br><sub>Fehlgeschlagener Build</sub> |
| ![CPU am Limit](docs/features/system.png)<br><sub>CPU am Limit</sub> | ![Akku wird knapp](docs/features/akku.png)<br><sub>Akku wird knapp</sub> |
| ![Internet weg](docs/features/netzwerk.png)<br><sub>Internet weg</sub> | ![VPN verbunden](docs/features/vpn.png)<br><sub>VPN verbunden</sub> |
| ![Nächster Termin](docs/features/kalender.png)<br><sub>Nächster Termin</sub> | ![Regen-Warnung](docs/features/regen.png)<br><sub>Regen-Warnung</sub> |
| ![Fokus-Modus](docs/features/fokus.png)<br><sub>Fokus-Modus</sub> | ![Zwischenablage](docs/features/zwischenablage.png)<br><sub>Zwischenablage</sub> |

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
(`claude`, `printer`, `music`, `timer`, `mic`, `cam`, `warn`, `check`, `clock`, `download`, `phone`, `chip`,
`battery`, `wifi`, `shield`, `calendar`, `rain`, `git`, `star`, `clip`, `focus`, `gamepad`, `dot` oder ein Emoji),
`color`, `swatch` (kleiner Farbfleck, z. B. `"#ff0000"`), `priority` (0 Hintergrund · 1 normal · 2 dringend),
`progress` (0–100), `busy`, `ttl` (Sekunden), `alert` (true = aufklappen + Glitch).

Fertige Vorlagen zum Kopieren liegen in [`beispiele/`](beispiele): PowerShell (`melden.ps1`),
Batch (`melden.bat`) und Python (`fortschritt.py`) – alle so gebaut, dass dein Skript weiterläuft,
auch wenn Island gerade nicht an ist.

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
