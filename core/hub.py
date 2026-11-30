"""Zentrale Ablage aller Activities. Thread-sicher: push/remove dürfen aus jedem Thread kommen."""
from __future__ import annotations

import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal

from .activity import Activity


class Hub(QObject):
    changed = Signal()
    alert = Signal(str)          # Activity-ID, die das Island aufklappen soll
    dismissed = Signal(str, str) # (id, source) – Nutzer hat weggeklickt

    _push_sig = Signal(object, bool)
    _remove_sig = Signal(str)
    _call_sig = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.acts: dict[str, Activity] = {}
        self._push_sig.connect(self._on_push, Qt.ConnectionType.QueuedConnection)
        self._remove_sig.connect(self._on_remove, Qt.ConnectionType.QueuedConnection)
        self._call_sig.connect(lambda fn: fn(), Qt.ConnectionType.QueuedConnection)
        self._expiry = QTimer(self)
        self._expiry.timeout.connect(self._expire)
        self._expiry.start(500)

    # --- öffentlich, thread-sicher -------------------------------------
    def push(self, act: Activity, alert: bool = False) -> None:
        self._push_sig.emit(act, alert)

    def remove(self, act_id: str) -> None:
        self._remove_sig.emit(act_id)

    def call_in_ui(self, fn) -> None:
        """fn im UI-Thread ausführen (z.B. aus einem Hintergrund-Thread heraus)."""
        self._call_sig.emit(fn)

    # --- nur im UI-Thread ----------------------------------------------
    def sorted(self) -> list[Activity]:
        return sorted(self.acts.values(), key=lambda a: (-a.priority, a.created))

    def dismiss(self, act_id: str) -> None:
        act = self.acts.pop(act_id, None)
        if act:
            self.changed.emit()
            self.dismissed.emit(act_id, act.source)

    def _on_push(self, act: Activity, alert: bool) -> None:
        now = time.time()
        old = self.acts.get(act.id)
        act.created = old.created if old else now
        act.updated = now
        act.expires_at = now + act.ttl if act.ttl else None
        self.acts[act.id] = act
        self.changed.emit()
        if alert:
            self.alert.emit(act.id)

    def _on_remove(self, act_id: str) -> None:
        if self.acts.pop(act_id, None):
            self.changed.emit()

    def _expire(self) -> None:
        now = time.time()
        gone = [k for k, a in self.acts.items() if a.expires_at and a.expires_at < now]
        for k in gone:
            del self.acts[k]
        if gone:
            self.changed.emit()
