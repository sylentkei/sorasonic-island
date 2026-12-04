"""Zeigt Beispiel-Signale an (python main.py --demo)."""
from core.activity import Activity
from ui.fx import CYAN, ORANGE, PURPLE


def run_demo(hub, win) -> None:
    hub.push(Activity(id="demo:claude", source="claude_code", title="bearbeitet island.py",
                      subtitle="läuft seit 02:14", label="CLAUDE CODE // ISLAND",
                      compact_title="Claude arbeitet", compact="02:14", icon="claude",
                      color=ORANGE, priority=1, busy=True))
    hub.push(Activity(id="demo:bambu", source="demo.bambu", title="Benchy_PLA_0.2mm",
                      subtitle="noch 42 min · fertig 14:32 · 220° / 65°",
                      label="A1 MINI // SCHICHT 118/164", compact_title="A1 mini · 42 min",
                      compact="73%", icon="printer", color=CYAN, priority=1, progress=0.73, busy=True))
    hub.push(Activity(id="demo:media", source="demo.media", title="Midnight Overdrive", subtitle="Neon Arcade",
                      label="SPOTIFY", compact_title="Midnight Overdrive", icon="music", color=PURPLE,
                      priority=0, busy=True, progress=0.4,
                      actions=[{"id": "prev", "icon": "prev"}, {"id": "play", "icon": "pause"},
                               {"id": "next", "icon": "next"}]), True)
