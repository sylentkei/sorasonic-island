"""Claude-Code-Hooks eintragen bzw. mit --remove entfernen (geht auch im Einstellungsfenster)."""
import sys

from core import claude_hooks

if __name__ == "__main__":
    remove = "--remove" in sys.argv
    claude_hooks.install(remove=remove)
    print(("Hooks entfernt aus " if remove else "Hooks eingetragen in ") + str(claude_hooks.SETTINGS))
