"""Zeigt Beispiel-Signale an (python main.py --demo)."""
from core.activity import Activity
from ui.fx import CYAN, ORANGE, PINK, PURPLE, YELLOW


def run_demo(hub, win) -> None:
    hub.push(Activity(id="demo:claude", source="claude_code", title="bearbeitet island.py",
                      subtitle="läuft seit 02:14", label="CLAUDE CODE // ISLAND",
                      compact_title="Claude arbeitet", compact="02:14", icon="claude",
                      color=ORANGE, priority=1, busy=True))
    hub.push(Activity(id="demo:bambu", source="demo.bambu", title="Benchy_PLA_0.2mm",
                      subtitle="noch 42 min · fertig 14:32 · 220° / 65°",
                      label="A1 MINI // SCHICHT 118/164", compact_title="A1 mini · 42 min",
                      compact="73%", icon="printer", color=CYAN, priority=1, progress=0.73, busy=True,
                      swatch=PINK))
    hub.push(Activity(id="demo:steam", source="demo.steam", title="Neon Racer 2077",
                      subtitle="6.4 GB / 14.2 GB · 38.5 MB/s · noch 4 min", label="STEAM // LÄDT",
                      compact_title="Steam · Neon Racer", compact="45%", icon="download", color=CYAN,
                      priority=1, progress=0.45, busy=True))
    hub.push(Activity(id="demo:star", source="demo.github", title="Neuer Stern für island!",
                      subtitle="jetzt 42 Sterne", label="GITHUB // STERN", compact_title="★ island",
                      compact="+1", icon="star", color=YELLOW, priority=1))
    hub.push(Activity(id="demo:rain", source="demo.weather", title="Regen in ~20 Min",
                      subtitle="Neo-Tokio · bis 1.4 mm je 15 Min", label="WETTER // REGEN",
                      compact_title="Regen in 20 Min", icon="rain", color=CYAN, priority=0, busy=True))
    hub.push(Activity(id="demo:media", source="demo.media", title="Midnight Overdrive", subtitle="Neon Arcade",
                      label="SPOTIFY", compact_title="Midnight Overdrive", icon="music", color=PURPLE,
                      priority=0, busy=True, progress=0.4,
                      actions=[{"id": "prev", "icon": "prev"}, {"id": "play", "icon": "pause"},
                               {"id": "next", "icon": "next"}]), True)
